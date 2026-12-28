"""Reduce completed local plans to a small, data-only set of reusable actions."""
import json
from datetime import datetime
from time import monotonic
from jarvis.core import proactive
import re
from jarvis.core.memory import SENSITIVE
from jarvis.tools import actions, browser

SITES={url:key for key,url in actions.SITES.items()}
SITES[actions.SITES["b站"]]="B站"
ARGUMENTS={"search":"搜索词","write":"记事本正文"}


def site(value):
    return SITES.get(actions.SITES.get(value.casefold(),value))


def capture(plan):
    """All or nothing. Never copy arbitrary text, URLs, selectors or model arguments."""
    if not plan or not plan.local or not 2<=len(plan.steps)<=5:
        return
    if any(state not in ("已请求","已核对") for state in plan.states):
        return
    parts=[]
    for i,(kind,args) in enumerate(plan.steps):
        if kind=="app":
            name=plan.app_names.get(i,"")
            if not 1<=len(name)<=96 or not name.isprintable() or SENSITIVE.search(name):
                return
            parts.append(["app",name])
        elif kind=="web" and args["mode"]=="url" and site(args["value"]):
            parts.append(["web",site(args["value"]),args["browser"]])
        elif kind=="browser" and args["operation"]=="打开" and site(args["target"]):
            parts.append(["site",site(args["target"])])
        elif kind=="browser" and isinstance(args.get("_search"),browser.Search):
            if args["operation"] in ("填写","视频搜索"):
                if not parts or parts[-1][0]!="site":
                    return
                parts.append(["search"])
            elif args["operation"]!="点击" or not parts or parts[-1]!=["search"]:
                return
        elif (kind=="window" and args["operation"]=="输入" and args["window"]=="记事本"
              and not args["control"] and parts and parts[-1]==["app","记事本"]):
            parts.append(["write"])
        else:
            return
    if sum(part[0] in ARGUMENTS for part in parts)>1:
        return
    return json.dumps(parts,ensure_ascii=False,separators=(",",":"))


def unpack(recipe):
    """Validate local data on every preview and replay before preparing any tool."""
    try:
        parts=json.loads(recipe)
    except (ValueError,TypeError):
        parts=None
    invalid=ValueError("技能内容无效，请重新保存。")
    if not isinstance(parts,list) or not 2<=len(parts)<=5:
        raise invalid
    previous=None
    args=0
    cost=len(parts)
    for part in parts:
        if not isinstance(part,list) or not part or not all(isinstance(v,str) for v in part):
            raise invalid
        kind=part[0]
        if kind=="app" and len(part)==2 and 1<=len(part[1])<=96 and part[1].isprintable():
            pass
        elif kind=="web" and len(part)==3 and site(part[1]) and part[2] in (*actions.BROWSERS,"默认浏览器"):
            pass
        elif kind=="site" and len(part)==2 and site(part[1]):
            pass
        elif part==["write"] and previous==["app","记事本"]:
            args+=1
        elif part==["search"] and previous and previous[0]=="site":
            args+=1
            cost+=1
        else:
            raise invalid
        previous=part
    if args>1 or cost>5:
        raise invalid
    return parts


def parameter(recipe):
    return next((ARGUMENTS[part[0]] for part in unpack(recipe) if part[0] in ARGUMENTS),"")


def preview(recipe):
    labels=[]
    for part in unpack(recipe):
        kind=part[0]
        if kind=="app":
            labels.append("打开 "+part[1])
        elif kind=="site":
            labels.append("独立浏览器打开 "+part[1])
        elif kind=="web":
            labels.append(part[2]+"打开 "+part[1])
        elif kind=="search":
            labels.extend(["填写本次搜索词","提交站内搜索"])
        elif kind=="write":
            labels.append("在新记事本中写入本次正文")
    return " → ".join(labels)


def expand(recipe,value=""):
    field=parameter(recipe)
    if field and (not value.strip() or len(value)>300 or not value.isprintable() or SENSITIVE.search(value)):
        raise ValueError(f"请在技能名后加冒号和本次{field}，限一行、300 字以内，不含敏感信息。")
    if value and not field:
        raise ValueError("这个技能不需要额外参数。")
    steps=[]
    for part in unpack(recipe):
        kind=part[0]
        if kind=="app":
            steps.append(("app",dict(target=part[1])))
        elif kind=="web":
            steps.append(("web",dict(mode="url",value=part[1],browser=part[2])))
        elif kind=="site":
            steps.append(("browser",dict(operation="打开",target=part[1],text="")))
        elif kind=="search":
            steps.append(("browser",dict(operation="搜索",target="",text=value)))
        elif kind=="write":
            steps.append(("window",dict(operation="输入",window="记事本",control="",text=value)))
    return steps


def command(harness,raw):
    text=raw.rstrip("。！! ")
    store=harness.profile.skills
    if text in ("查看技能","查看我的技能","列出技能","我的技能"):
        return "\n".join(f"{s.name} · {preview(s.recipe)}" for s in store.saved()) or "还没有技能。完成多步操作后，可以说“保存技能 开工”。"
    if text=="查看技能建议":
        return "\n".join(f"{n} 次 · {preview(recipe)}" for recipe,n in store.suggestions().items()) or "暂无技能建议。"
    match=re.fullmatch(r"(?:请|帮我)?(?:保存技能|(?:把|将)?(?:刚才的|这个)?流程保存为技能)[：:，, ]*(.*)",text)
    if match:
        recipe=capture(harness.plan)
        if not recipe:
            return "最近的计划不能保存。请先完成一个支持的本地多步流程。"
        name=match[1].strip()
        store.save(name,recipe)
        suffix=f"，冒号后填写{parameter(recipe)}" if parameter(recipe) else ""
        return f"已保存「{name}」。说“执行技能 {name}”{suffix}即可复用。"
    match=re.fullmatch(r"(?:请|帮我)?(?:执行|运行|调用)技能[，, ]*([^：:，,]+?)(?:[：:，,]\s*(.*))?",text)
    if match:
        saved=store.get(match[1].strip())
        field=parameter(saved.recipe)
        if field and not match[2]:
            harness.skill_input=(saved,monotonic())
            return f"请在两分钟内直接说出本次{field}，或说“取消”。"
        # Preserve punctuation in dictated content, even at the end of the command.
        value=raw[match.start(2):] if match[2] else ""
        steps=expand(saved.recipe,value)
        return harness.offer(steps,("private",),skill=saved)
    if re.match(r"^(?:请|帮我)?(?:执行|运行|调用)技能",text):
        return "请指定技能名，例如“执行技能 开工”。"


def finished(profile,plan,visit):
    if plan.skill:
        profile.skills.outcome(plan.skill.id)
        return ""
    recipe=capture(plan)
    if recipe and profile.skills.enabled() and profile.skills.observe(recipe,visit):
        prefs=proactive.settings(profile)
        now=datetime.now()
        if prefs.paused_date!=now.date().isoformat() and not prefs.quiet(now.strftime("%H:%M")):
            return f"你多次使用了这个流程：{preview(recipe)}。想保留吗？说“保存技能”加上名字，或去管理里的技能页查看。"
    return ""

