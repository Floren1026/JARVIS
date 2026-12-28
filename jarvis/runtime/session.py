from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from time import monotonic
from contextlib import contextmanager
from jarvis.tools.reminder_text import snooze_minutes
from jarvis.runtime.plan import Plan, commands
from jarvis.runtime import skills, planner, answers, topics, focus
from jarvis.runtime.spoken import outcome
from jarvis.runtime.context import Context
import json
import re
import subprocess
import sqlite3
import threading
from uuid import uuid4
from jarvis.engines.connection import ConnectionIssue, diagnose, direct
from jarvis.engines.hermes import create_agent
from jarvis.tools import MissingTarget, bilibili, actions, windows as desktop, browser as web
from jarvis.tools.registry import clock, CLOCK
from jarvis.core.identity import Identity
from jarvis.core import proactive, learning
from jarvis.core.policy import ACTIONS, Policy
from jarvis.core.reminders import reminders

@dataclass(frozen=True)
class Reply:
    text: str
    tools: tuple = ()
    pending: str | None = None
    suggestion: str = ""
    spoken: str = ""
    paper_records: tuple = field(default=(),repr=False)


launch = actions.launch
_READY = object()


class Harness:
    """One local conversation. Only the host can select the execution policy."""

    def __init__(self, url, model, key, launcher=launch):
        self.url, self.model, self.key = url, model, key
        self.identity = Identity()
        self.profile = None
        self.policy = Policy()
        self.memory_context = ""
        self.browser = web.Browser()
        self.desktop_web=False
        self.launcher = launcher
        self.lock = threading.Lock()
        self.interrupt = threading.Event()
        self._automatic=False
        self.voice_delta=None
        self.reset()

    def reset(self):
        self.interrupt.clear()
        self.recent_alert = None
        self.browser.snapshot=None
        self.agent = None
        self.context=Context()
        self.session = uuid4().hex
        self.visit = uuid4().hex
        self.pending = None
        self.execute = None
        self.plan = None
        self.skill_input = None

    @property
    def history(self):
        return self.context.history

    @history.setter
    def history(self,items):
        # Archive restores ordinary dialogue only, never stale executable targets.
        self.context=Context(history=list(items[-12:]))
        self.context.subject=topics.recent(self,allow_model=False)

    @property
    def video_subject(self):
        return self.context.subject if self.context.video else ""

    def video_destination(self):
        if not self.desktop_web or not self.profile:
            return ""
        target=self.profile.video_browser()
        if target=="独立浏览器":
            return ""
        if target=="跟随常用浏览器":
            target=self.profile.preference("browser")
        return target if target in actions.BROWSERS else "默认浏览器"

    def heard_alert(self, title):
        self.recent_alert = (title, monotonic())

    def attach(self,profile):
        self.profile=profile
        self.policy=profile.policy
        self.reset()
        if profile.archive:
            self.session=profile.last_session()
            self.history=profile.history(self.session)

    def reconfigure(self):
        self.profile.reload()
        self.policy=self.profile.policy
        if not self.policy.permits("observe"):
            self.context.focus.stop()
        self.cancel_pending()
        self.agent=None
        self.memory_context=""

    @property
    def awaiting_skill_input(self):
        return self.skill_input is not None and monotonic()-self.skill_input[1]<=120

    def cancel_pending(self):
        self.skill_input=None
        if self.plan and (self.pending or self.plan.resume_page):
            self.plan.stop()
            self.plan.resume_page=None
        if self.plan and self.plan.goal and self.plan.goal.active:
            self.plan.goal.state="已取消"
        self.pending=self.execute=None

    @contextmanager
    def _voice_scope(self, sink):
        self.voice_delta = sink
        try:
            yield
        finally:
            self.voice_delta = None

    def _engine(self):
        if self.agent is None:
            self.agent=create_agent(self.url,self.model,self.key,self.policy)
        return self.agent

    def turn(self, text, *, automatic=False, voice_delta=None):
        """Desktop and CLI enable chaining. Embedders retain the manual protocol."""
        text = text.strip()
        with self.lock, self._voice_scope(voice_delta):
            if self.profile:
                self.profile.reload()
                if (self.policy.mode,self.policy.disabled)!=(self.profile.policy.mode,self.profile.policy.disabled):
                    self.agent=None
                    self.policy=self.profile.policy
            if not self.policy.permits("observe"):
                self.context.focus.stop()
            self._automatic=(automatic and self.policy.mode=="agent"
                             and not (self.profile and self.profile.confirm_actions))
            identity=self.identity
            if identity.name:
                text=re.sub(r"^"+re.escape(identity.name)+r"[，,、 ]+(?=\S)", "",text,flags=re.I)
            # A requested argument stays local and is never interpreted as a memory or model command.
            if self.skill_input:
                return self._run(text)
            if planner.START.match(text) or planner.MORE.match(text):
                return self._run(text)
            before=identity.name
            if self.profile:
                local=self.profile.learner.command(text)
                if local is None:
                    local=self.profile.memory(text.rstrip("。！! "))
                if local is not None:
                    self.cancel_pending()
                    self.agent=None
                    return Reply(local,("private",))
            answer=identity.handle(text)
            if answer is not None:
                self.cancel_pending()
                if identity.name!=before:
                    self.agent=None  # Hermes caches its system message.
                return Reply(answer,("identity",))
            self._choice=None
            reply = self._run(text)
            if self.profile and not reply.pending:
                signal=self._choice
                if signal is None and not reply.tools:
                    signal=learning.preference(text)
                if signal:
                    try:
                        suggested=self.profile.learner.observe(signal,self.visit)
                        if suggested:
                            prefs=proactive.settings(self.profile)
                            now=datetime.now()
                            if prefs.paused_date!=now.date().isoformat() and not prefs.quiet(now.strftime("%H:%M")):
                                reply=replace(reply,suggestion=suggested.prompt())
                    except (sqlite3.Error,ValueError):
                        # A statistics failure must not turn a sent action into an apparent failure.
                        pass
            if reply.pending or reply.tools==("private",) or text in ("/yes","/no"):
                return reply
            if self.profile and self.profile.archive and reply.tools!=("blocked",):
                self.profile.add_turn(self.session,text,reply.text)
            self.context.record_chat(self,text,reply.text)
            if reply.paper_records:
                self.context.papers=reply.paper_records
                self.context.selected_paper=None
            return reply

    def offer(self, steps, names, *, local=False, skill=None):
        steps = web.expand_searches(steps)
        if not 1 <= len(steps) <= 5:
            return Reply("每次最多执行五步，请拆分请求。")
        plan = Plan(steps,local=local,skill=skill)
        if self.policy.mode == "plan":
            lines = [f"{i}. {label}" for i,label in enumerate(plan.labels,1)]
            return Reply("计划如下（未执行）\n"+"\n".join(lines),("private",))
        for kind,args in steps:
            self.policy.require(kind,args)
        self.plan = plan
        self._preparing = True
        intro=""
        if skill:
            intro=f"技能「{skill.name}」"+skill.warning()+"\n"
        return self.prepare_step(names,intro)

    def prepare_step(self, names, previous="", exclude=None):
        plan = self.plan
        kind,args = plan.steps[plan.index]
        focused=None
        self.policy.require(kind,args)
        if kind=="job":
            due=args["due"]
            target=args["prompt"]
            label=f"于 {datetime.fromtimestamp(due):%m-%d %H:%M} 将以下要求发给连接的模型生成报告：{target}"
            def action():
                i=self.profile.schedule(target,due)
                return f"已安排后台报告 {i}，请保持客户端连接。"
        elif kind=="browser":
            if plan.goal and plan.goal.page:
                self.browser.require_page(plan.goal.page)
            if (args.get("operation")=="填写" and isinstance(args.get("_search"),web.Search)
                    and self.browser.prefer_results()):
                args=plan.merge_search(bilibili.Request(args["_search"].query))
                self.policy.require(kind,args)
            target,label,action = self.browser.prepare(args)
            if args.get("_search") or args.get("_video"):
                plan.labels[plan.index] = label
        elif kind=="window":
            if args["window"]=="当前窗口" and plan.local:
                focused=self.context.focus.require(self.policy)
                target,label,action=desktop.prepare(args,bound=focused)
            elif plan.goal and plan.goal.fresh:
                bound=plan.goal.fresh.get(args["window"].strip().casefold())
                if not bound:
                    raise ValueError("未核对到本次新开的目标窗口，未操作已有窗口。")
                target,label,action=desktop.prepare(args,bound=bound)
            else:
                target,label,action = desktop.prepare(args,wait=bool(previous),exclude=exclude)
            if exclude is not None:
                plan.states[plan.index-1]="已核对"
                previous += "已找到新的匹配窗口。\n"
                plan.results[plan.index-1] += "已找到新的匹配窗口。"
        else:
            target,label,action = actions.prepare(kind,args)
            if kind=="app":
                if plan.skill and target.casefold()!=args["target"].casefold():
                    raise ValueError("应用名称已变化，请核对并重新保存技能。")
                plan.app_names[plan.index]=target
        if not target:
            raise ValueError("请指定操作目标。")

        def checked():
            if self.profile:
                self.profile.reload()
                self.policy=self.profile.policy
            if self._automatic and self.profile and self.profile.confirm_actions:
                raise ValueError("操作确认设置已变更，后续步骤已停止。")
            self.policy.require(kind,args)
            if plan.goal and kind=="app" and any(
                    name.casefold()==target.casefold() for i,name in plan.app_names.items() if i<plan.index):
                raise ValueError("目标应用已请求过，未重复打开。")
            if plan.skill and self.profile.skills.get(plan.skill.name)!=plan.skill:
                raise ValueError("技能已变化，请重新查看技能。")
            existing = None
            # Capture handles immediately before launch, only for a dependent window step.
            if plan.goal and kind=="browser" and plan.goal.page:
                self.browser.require_page(plan.goal.page)
            if plan.goal and kind=="app" and self.policy.permits("window"):
                existing={(w["handle"],w["pid"]) for w in desktop.windows()}
            elif kind=="app" and plan.index+1<len(plan.steps):
                following, params = plan.steps[plan.index+1]
                if following=="window" and params["window"].strip().casefold() in (
                        args["target"].strip().casefold(),target.casefold()):
                    self.policy.require("window",params)
                    existing = {(w["handle"],w["pid"]) for w in desktop.windows()}
            if self.interrupt.is_set():
                raise ValueError("操作已停止。")
            if focused is not None:
                self.context.focus.require(self.policy,focused)
            plan.states[plan.index]="执行中"
            result = action() if action else self.launcher(target)
            return result or f"已向 Windows 发送打开 {target} 的请求。",existing,target

        plan.results[plan.index]=""
        if self._automatic:
            self.execute=checked
            plan.states[plan.index]="准备中"
            self._preparing=False
            return _READY
        plan.states[plan.index]="待确认"
        self.pending,self.execute = target,checked
        self._preparing = False
        prefix = plan.position+"，" if len(plan.steps)>1 or plan.goal else ""
        prompt=""
        if kind=="web":
            prompt="要在浏览器中搜索吗？" if args["mode"]=="search" else "要打开这个网页吗？"
        elif kind=="browser" and args.get("operation") in ("打开","新建标签页"):
            prompt="要在独立浏览器打开这个网页吗？"
        return Reply(f"{previous}{prefix}要{label}吗？输入 /yes 确认，/no 取消。",names,target,
                     spoken=prefix+prompt if prompt else "")

    def advance(self,previous=""):
        plan=self.plan
        goal=plan.goal
        self._preparing=False
        while True:
            message=goal.next_step(self,plan)
            if message is not None:
                return Reply((previous if goal.active else "")+message,("private",))
            try:
                self._preparing=True
                return self.prepare_step(("private",),previous)
            except MissingTarget as exc:
                # No tool has run. Only absence of a target is eligible for one revision.
                if not goal.retry:
                    raise
                goal.retry=False
                plan.stop("未执行",str(exc))
                goal.events[-1]["signal"]="未找到唯一可用的目标"
                previous+="目标无法定位，已重新规划。\n"
                self._preparing=False

    def _execute_step(self):
        execute,self.execute = self.execute,None
        self.pending = None
        plan = self.plan
        self._preparing = True
        status,existing,target = execute()
        plan.record(status)
        self.context.record_action(plan,target)
        if self.interrupt.is_set() and not plan.goal and plan.index+1<len(plan.steps):
            plan.index+=1
            plan.stop()
            return Reply("已停止剩余操作。",("private",))
        if plan.goal:
            self._preparing=False
            if self.interrupt.is_set():
                return Reply(plan.goal.stop(plan,"已停止规划。"),("private",))
            try:
                plan.goal.observe(plan,existing,self.browser)
            except (ValueError,OSError):
                return Reply(plan.goal.stop(plan,"未能获取执行反馈，已停止。"),("private",))
            if self.interrupt.is_set():
                return Reply(plan.goal.stop(plan,"已停止规划。"),("private",))
            status=plan.results[plan.index]
            if plan.index+1==len(plan.steps):
                return self.advance(status+"\n")
            self._preparing=True
        if plan.selected_browser:
            self._choice=("browser",plan.selected_browser)
        if plan.index+1 < len(plan.steps):
            plan.index += 1
            return self.prepare_step(("private",),status+"\n",existing)
        suggestion=""
        if len(plan.steps)>1:
            status += f"\n{len(plan.steps)} 步已处理。可说“查看执行进度”核对各步结果。"
            if self.profile:
                try:
                    suggestion=skills.finished(self.profile,plan,self.visit)
                except (sqlite3.Error,ValueError):
                    status+=" 未能更新本机技能记录。"
        return Reply(status,("private",),suggestion=suggestion)

    def _run(self, text):
        self._preparing = False
        retryable=False
        try:
            reply=self._dispatch(text)
            if reply is not _READY:
                return reply
            # Only a freshly prepared step can trigger execution. Reading progress,
            # receiving an arbitrary model reply or resuming a dialog cannot approve it.
            while reply is _READY:
                if self.interrupt.is_set():
                    self.execute=None
                    self.plan.stop()
                    if self.plan.goal:
                        self.plan.goal.state="已取消"
                    return Reply("已停止剩余操作。",("private",))
                reply=self._execute_step()
            plan=self.plan
            if not plan.goal and len(plan.steps)>1:
                reply=replace(reply,text=plan.details())
            return replace(reply,spoken=outcome(plan))
        except sqlite3.Error:
            reason = "暂时无法访问本地数据，请稍后重试。"
        except (OSError, subprocess.SubprocessError):
            reason = "Windows 无法完成操作，请检查应用安装位置和访问权限。"
        except (ValueError, KeyError, TypeError) as exc:
            retryable=isinstance(exc,(MissingTarget,web.AmbiguousTarget))
            reason = str(exc) if isinstance(exc,ValueError) and str(exc).endswith(("。","！")) else "未能确认操作参数，请补充名称或准确时间。"
        if self._preparing and self.plan:
            plan = self.plan
            executing = plan.states[plan.index] in ("待确认","执行中")
            plan.stop("未确认结果" if executing else "未执行",reason)
            if retryable and not executing and not plan.goal and plan.steps[plan.index][0]=="browser":
                try:
                    plan.resume_page=self.browser.checkpoint()
                except ValueError:
                    pass
                if plan.resume_page:
                    plan.states[plan.index]="待继续"
                    for j in range(plan.index+1,len(plan.steps)):
                        plan.states[j]="待执行"
                    return Reply(f"{plan.position}已暂停。{reason}请检查当前页面，再说“继续执行”或“取消”。",("private",))
            if plan.skill:
                try:
                    self.profile.skills.outcome(plan.skill.id,plan.index+1)
                except sqlite3.Error:
                    pass
            self.pending=self.execute=None
            if plan.goal:
                return Reply(plan.goal.stop(plan,"执行中断，未重试。"),("private",),spoken=outcome(plan))
            if self._automatic:
                return Reply(plan.details(),("private",),spoken=outcome(plan))
            prior = plan.results[plan.index-1]+"\n" if plan.index else ""
            if len(plan.steps)>1:
                return Reply(f"{prior}{plan.position}已停止。{reason}后续步骤不会执行。",("private",))
        return Reply(reason,("private",))

    def _answer(self,text,now):
        if not self.key:
            return Reply("请先连接模型，我会直接在对话里为你解答。输入 /connect 配置本次会话。",("private",))
        body,spoken,paper_records=answers.answer(self,text,now)
        if self.interrupt.is_set():
            return Reply("已停止回答。",("private",))
        return Reply(body,spoken=spoken,paper_records=paper_records)

    def _dispatch(self, text):
        command = text.rstrip("。！! ")
        if self.skill_input:
            saved,_=self.skill_input
            expired=not self.awaiting_skill_input
            self.skill_input=None
            if command in ("取消","取消操作","停止","不用了","算了","不要了") or text.startswith("/"):
                return Reply("已取消，未运行技能。",("private",))
            if expired:
                return Reply("等待已超时，本条内容未发送，请重新指定技能。",("private",))
            if self.profile.skills.get(saved.name)!=saved:
                return Reply("技能已变化，请重新运行。",("private",))
            return self.offer(skills.expand(saved.recipe,text),("private",),skill=saved)
        if command in ("/context","查看上下文","查看当前上下文","刚才做了什么","刚才做了什么？"):
            return Reply(self.context.report(self.plan),("private",),self.pending)
        if command in ("/plan","查看执行进度","查看执行计划"):
            return Reply(self.plan.report() if self.plan else "本次对话还没有执行计划。",("private",),self.pending)
        if re.fullmatch(r"(?:请|帮我|好的?[，, ]*)?(?:继续执行|继续|接着执行|继续操作|接着做|/resume)(?:吧)?",command):
            if self.pending:
                return Reply("请先确认当前步骤，或取消。",("private",),self.pending)
            plan=self.plan
            if not plan or not plan.resume_page:
                if plan and plan.goal and plan.goal.state=="待补充":
                    return Reply(plan.goal.question+"请用“补充目标”回答。",("private",))
                return Reply("没有可安全继续的步骤。可说“查看执行进度”核对上次结果。",("private",))
            page,plan.resume_page=plan.resume_page,None
            self._preparing=True
            kind,args=plan.steps[plan.index]
            self.policy.require(kind,args)
            if self.browser.checkpoint()!=page:
                raise ValueError("中断后已切换页面，请重新发起任务。")
            if plan.skill and self.profile.skills.get(plan.skill.name)!=plan.skill:
                raise ValueError("技能已变化，请重新运行。")
            return self.prepare_step(("private",),"已重新检查当前页面。")
        if text == "/yes":
            if not self.pending:
                return Reply("没有待确认的操作。")
            return self._execute_step()
        goal=self.plan.goal if self.plan else None
        more=planner.MORE.match(text)
        if more:
            if not goal or goal.state!="待补充":
                return Reply("没有等待补充的目标。",("private",),self.pending)
            answer=more[1].strip()
            if not planner.safe_text(answer,300):
                return Reply("请补充一行不含敏感信息的内容，最多 300 字。",("private",))
            goal.answers.append(dict(question=goal.question,answer=answer))
            return self.advance()
        if self.plan and self.plan.resume_page and command in ("查看网页控件","查看网页","查看浏览器控件","查看当前网页"):
            self.policy.require("browser")
            return Reply(self.browser.inspect(command),("private",))
        cancel = (self.pending or self.plan and self.plan.resume_page or goal and goal.active) and command in ("取消","取消操作","停止","停一下","不要执行","/no")
        self.cancel_pending()
        if cancel:
            return Reply("已取消，剩余步骤不会执行。",("private",))
        if text=="/no":
            return Reply("没有待确认的操作。")

        current=focus.parse(command)
        if current:
            operation,control,content=current
            if operation in ("查看","控件"):
                detail=self.context.focus.inspect(self.policy,operation)
                return Reply(detail,("private",),spoken="窗口信息已显示在对话中。")
            args=dict(window="当前窗口",operation=operation,control=control,text=content)
            return self.offer([("window",args)],("private",),local=True)
        paper=self.context.paper_url(command)
        if paper:
            browser=self.profile.preference("browser") if self.profile else None
            browser=browser if browser in actions.BROWSERS else "默认浏览器"
            return self.offer([("web",dict(mode="url",browser=browser,value=paper))],("private",))
        video=self.context.next_video(command) or bilibili.parse(command,resolve_topic=lambda:topics.recent(self))
        if video:
            video=replace(video,destination=self.video_destination())
            return self.offer(bilibili.steps(video),("private",),local=True)
        start=planner.START.match(text)
        if start:
            task=start[1].strip()
            if not planner.safe_text(task,800):
                return Reply("请在“自主执行”后说出一行目标，最多 800 字，勿包含敏感信息。",("private",))
            if not self.key or self.policy.mode!="agent":
                return Reply("自主执行需要连接模型并启用执行模式。",("private",))
            if not self._automatic:
                self.interrupt.clear()
            self.plan=Plan([],goal=planner.Goal(task,context=self.context.public(self,task)))
            return self.advance()
        if self.profile and "技能" in command:
            result=skills.command(self,text)
            if result is not None:
                return result if result is _READY or isinstance(result,Reply) else Reply(result,("private",))
        if re.fullmatch(r"查看提醒|取消提醒\d+",command):
            self.policy.require("alert")
            return Reply(reminders(command),("private",))
        now = datetime.now()
        minutes = snooze_minutes(command)
        if minutes is not None:
            self.policy.require("alert")
            if not self.recent_alert or monotonic()-self.recent_alert[1] > 600:
                return Reply("最近十分钟没有可延后的提醒。你想让我提醒你做什么？",("private",))
            due = now + timedelta(minutes=minutes)
            return self.offer([("alert",dict(due=due.strftime("%Y-%m-%d %H:%M:%S"),
                                             title=self.recent_alert[0]))],("private",))
        if self.profile:
            if command in ("今天先别打扰我","今天别打扰我","今天不要打扰我","今天暂停主动服务","今天暂停主动通知"):
                return Reply(proactive.pause_today(self.profile,now,True),("private",))
            if command in ("恢复主动服务","恢复主动通知"):
                return Reply(proactive.pause_today(self.profile,now,False),("private",))
            if command.rstrip("？?") in ("今日简报","今天的简报","查看今日简报","今天有什么安排","今天还有什么安排","汇报今天的日程"):
                return Reply(proactive.brief(self.profile,now),("private",))
            if command=="查看后台任务":
                jobs=self.profile.jobs()
                return Reply("\n".join(f"{i} · {state} · {prompt[:48]}" for i,_,prompt,state,_ in jobs[:20]) or "暂无任务。",("private",))
            match=re.fullmatch(r"查看报告\s*(\d{1,9})",command)
            if match:
                rows=self.profile.report_by_id(match[1])
                return Reply((rows[0][0] or rows[0][1]) if rows else "没有该报告。",("private",))
            match=re.fullmatch(r"(?:请|帮我)?(?:(\d{1,5})分钟后)?后台(?:生成|写)(?:一份)?报告[：:，, ]+(.+)",command)
            if match:
                import time
                return self.offer([("job",{"due":time.time()+60*int(match[1] or 0),"prompt":match[2]})],("job",))
        if command in ("查看网页","查看网页控件","查看浏览器控件","读取网页","查看当前网页","查看标签页"):
            self.policy.require("observe")
            if "browser" in self.policy.disabled:
                raise ValueError("浏览器权限已关闭。")
        if command in ("查看窗口","列出窗口","有哪些窗口","查看打开的窗口") or re.fullmatch(r"(?:查看|列出)(.+?)的(?:按钮|控件)",command):
            self.policy.require("observe")
        local_info=self.browser.inspect(command) or desktop.inspect(command)
        if local_info is not None:
            return Reply(local_info,("private",))
        parts=commands(command)
        if self.browser.snapshot and (not self.policy.permits("browser")):
            self.browser.snapshot=None
        steps=[self.browser.numbered(part) or web.local(part) or desktop.local(part) or actions.local(part,now) for part in parts]
        if CLOCK.fullmatch(re.sub(r"[\s，,。！!？?、]", "", text)):
            return Reply(clock(), ("jarvis_clock",))
        if not all(steps) and self.context.papers and re.search(r"第\s*[一二两三四五六七八九十\d]+\s*篇|这篇|那篇",text) and not answers.allow_web_action(text):
            return self._answer(text,now)
        if (not all(steps) or all(kind in ("web","browser") for kind,_ in steps)) and answers.wants_answer(text,self.history):
            return self._answer(text,now)
        if all(steps):
            if len(steps)==2 and parts[0]=="浏览器打开b站" and steps[1][1].get("operation")=="搜索":
                args=steps[1][1]
                args["text"]=bilibili.resolve_query(args["text"],lambda:topics.recent(self))
            # A simple site search needs no access to the user's browser controls.
            if (len(steps)==2 and parts[0]=="浏览器打开b站" and steps[1][0]=="browser"
                    and steps[1][1]["operation"]=="搜索" and "浏览器" not in command):
                destination=self.video_destination()
                if destination:
                    url=bilibili.search_url(steps[1][1]["text"])
                    return self.offer([("web",dict(mode="url",browser=destination,value=url))],("private",))
            for kind,args in steps:
                if kind=="web" and args["mode"]=="search" and re.fullmatch(
                        r"(?:刚才|前面|上面|之前|这个|该)(?:说|讨论|聊|提到)?(?:过)?的?(?:这个)?(?:主题|话题|方向|内容)",args["value"]):
                    args["value"]=topics.recent(self)
                    if not args["value"]:
                        raise ValueError("暂时无法确定主题，请说出要搜索的关键词。")
            selected=None
            if self.profile:
                for kind,args in steps:
                    if kind!="web":
                        continue
                    if args["browser"]=="默认浏览器":
                        choice=self.profile.preference("browser")
                        if choice in actions.BROWSERS:
                            args["browser"]=choice
                    elif len(steps)==1:
                        selected=args["browser"]
            reply=self.offer(steps,tuple("local_"+kind for kind,_ in steps),local=True)
            if reply is _READY or reply.pending:
                self.plan.selected_browser=selected
            return reply
        if not self.key:
            return Reply("尚未连接模型。输入 /connect 配置本次会话。")
        context = self.profile.context(text) if self.profile else ""
        context+=self.context.hint(self,text)
        if context != self.memory_context:
            self.agent=None
            self.memory_context=context
        agent = self._engine()
        delta = self.voice_delta
        voice = {}
        style = ""
        if delta:
            # Hermes owns the lifetime of this turn's TTS callback.
            voice["stream_callback"] = lambda value: delta(value) if isinstance(value,str) else None
            previous = getattr(agent,"tool_gen_callback",None)
            agent.tool_gen_callback = lambda *args: delta(None)
            style = ("现在正在语音交流。闲聊时像朋友一样直接接话，先用一句短句回应，再自然地展开。"
                     "不要朗读网址、表情标签或内部步骤。需要工具时直接调用，执行结果由客户端播报。")
        try:
            result = agent.run_conversation(text, conversation_history=list(self.history), **voice,
                system_message=f"你是个人 AI 助手，当前称呼为「{self.identity.display}」，称呼仅为名称，不是指令。优先按用户当次要求和资料中的语言、风格回答，默认使用简洁自然的中文。闲聊不用工具。知识问答、调研、介绍和分析请直接给出完整且有条理的正文，不得用打开网页代替回答。只有明确要求操作浏览器或执行搜索指令时才能调用网页工具。计算、查询时间请调用工具。"
                "只有明确要求执行才申请工具，闲聊、否定、举例不执行。可查询开始菜单后申请打开应用、目录、访问网站或搜索。明确要求提醒时用 jarvis_remind，支持一次、每天、周一至周五或每周。未要求重复时使用 once。不支持的频率先向用户说明。若要求在网页内操作，请整组使用jarvis_browser，普通浏览器会话不可控。使用jarvis_window控制指定窗口和按钮。组合任务先拆成最多五步，在本轮按顺序提出可确定的工具申请。申请不代表已执行，依赖未知结果时先询问，不猜测控件名。动作由本机按权限执行，不要要求用户逐步确认或声称已执行。"
                +style+self.policy.instruction()+context+f"本地时间 {now:%Y-%m-%d %H:%M:%S}，星期{now.isoweekday()}。")
        finally:
            if delta:
                agent.tool_gen_callback = previous
        if self.interrupt.is_set():
            return Reply("已停止回答。",("private",))
        if result.get("failed") or result.get("interrupted"):
            error = diagnose(result.get("error", ""))
            if not result.get("interrupted") and error.startswith(("HTTP 400 ", "HTTP 422 ")):
                return Reply("Hermes 请求被拒绝，已切换到单轮文字模式。" + chr(10) + direct(self.url, self.model, self.key, text, name=self.identity.display))
            raise ConnectionIssue(error)
        calls = [m for m in result.get("messages", []) if m.get("role") == "tool"]
        names = tuple(m.get("name") for m in calls)
        proposals = [m for m in calls if m.get("name") in ACTIONS]
        if proposals:
            if (any(item["name"] in ("jarvis_web","jarvis_browser") for item in proposals)
                    and not answers.allow_web_action(text)):
                return self._answer(text,now)
            steps=[]
            for item in proposals:
                kind,args=json.loads(item["content"])
                if kind!=ACTIONS[item["name"]] or item["name"] not in self.policy.tools():
                    return Reply("当前模式未授权该工具。",("blocked",))
                steps.append((kind,args))
            return self.offer(steps,names)
        answer = result.get("final_response")
        if not answer:
            raise RuntimeError("Missing model response")
        return Reply(answer, names)
