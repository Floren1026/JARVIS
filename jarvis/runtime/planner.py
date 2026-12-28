"""Bounded goal execution. Only typed proposals and allowlisted evidence cross the API boundary."""
from dataclasses import dataclass, field
from datetime import datetime
import sqlite3
import re

from jarvis.core.memory import SENSITIVE
from jarvis.core.policy import ACTIONS
from jarvis.engines import planning
from jarvis.engines.connection import ConnectionIssue
from jarvis.tools import browser, windows
from jarvis.tools.registry import TOOLS
from .plan import description

START=re.compile(r"^(?:(?:请|帮我|请帮我)[，, ]*)?(?:自主执行|自主规划并执行|自主完成|/goal\b)[：:，, ]*(.*)$",re.S)
MORE=re.compile(r"^(?:补充目标|/answer\b)[：:，, ]*(.*)$",re.S)
LIMIT=5
MAX_ROUNDS=8


def safe_text(value,size):
    return (isinstance(value,str) and 0<len(value.strip())<=size and value.isprintable()
            and not SENSITIVE.search(value))


def tools_for(policy):
    result={}
    for name in sorted(policy.tools() & ACTIONS.keys()):
        desc,props,_=TOOLS[name]
        props=props.copy()
        if "operation" in props:
            ops=props["operation"]["enum"]
            allowed=[op for op in ops if not (op=="点击" and not policy.permits("click")
                     or op in ("填写","输入") and not policy.permits("type")
                     or op=="搜索" and not (policy.permits("type") and policy.permits("click")))]
            props["operation"]={"type":"string","enum":allowed}
        result[name]=dict(description=desc,parameters=props)
    return result


def proposal(data,tools):
    name,args=data["tool"],data["args"]
    props=tools[name]["parameters"]
    if not isinstance(args,dict) or args.keys()!=props.keys():
        raise ValueError
    for key,schema in props.items():
        value=args[key]
        if value!="" and not safe_text(value,500):
            raise ValueError
        if "enum" in schema and value not in schema["enum"]:
            raise ValueError
    remaining=data.get("remaining",[])
    if not isinstance(remaining,list) or len(remaining)>5 or not all(safe_text(s,60) for s in remaining):
        raise ValueError
    return (ACTIONS[name],args),remaining


@dataclass
class Goal:
    text: str
    rounds: int=0
    state: str="规划中"
    question: str=""
    remaining: list=field(default_factory=list)
    answers: list=field(default_factory=list)
    events: list=field(default_factory=list)
    fresh: dict=field(default_factory=dict)
    page: object=None
    retry: bool=True
    context: dict=field(default_factory=dict)

    @property
    def active(self):
        return self.state in ("规划中","待确认","待补充")

    def report(self):
        lines=[f"目标 · {self.text}（{self.state}）"]
        if self.active and self.remaining:
            lines.append("后续设想 · "+" → ".join(self.remaining))
        if self.state=="待补充":
            lines.append(self.question)
        return "\n".join(lines)

    def stop(self,plan,reason):
        self.state=reason
        self.remaining=[]
        return reason+"\n"+(plan.details() or "尚未执行任何操作。")

    def observe(self,plan,existing,web):
        """Only fixed signals. Window handles and page tokens stay local."""
        i=plan.index
        kind,args=plan.steps[i]
        signal=""
        if kind=="app":
            name=args["target"].strip().casefold()
            self.fresh[name]=None
            if existing is not None:
                try:
                    window=windows.select(plan.app_names[i],wait=True,exclude=existing)
                except (ValueError,OSError):
                    signal="未能唯一核对新窗口"
                else:
                    self.fresh[name]=window
                    signal="已核对新窗口"
                    plan.states[i]="已核对"
            else:
                signal="未检查新窗口"
        elif kind=="browser":
            token,searchable=web.signals()
            if args["operation"]=="点击":
                signal="页面地址或标题发生变化" if self.page and token!=self.page else "未核实点击效果"
            self.page=token
            if args["operation"] in ("打开","新建标签页","切换标签页","刷新","后退","前进"):
                signal="有唯一搜索框和搜索按钮" if searchable else "未识别到唯一搜索框与按钮"
        if signal:
            plan.results[i]+=" "+signal+"。"
        self.events[-1]["status"]=plan.states[i]
        self.events[-1]["signal"]=signal

    @staticmethod
    def unchanged(host,policy):
        if host.profile:
            host.profile.reload()
            latest=host.profile.policy
            return (policy.mode,policy.disabled)==(latest.mode,latest.disabled)
        return True

    def next_step(self,host,plan):
        """Replan only on safe preparation errors. Never retry an attempted side effect."""
        self.state="规划中"
        if host.interrupt.is_set():
            return self.stop(plan,"已停止规划。")
        if len(plan.steps)>=LIMIT:
            return self.stop(plan,"已达到五步上限，请核对结果。")
        if self.rounds>=MAX_ROUNDS:
            return self.stop(plan,"已达到规划轮次上限。")
        if host.policy.mode!="agent":
            return self.stop(plan,"执行模式已关闭。")
        tools=tools_for(host.policy)
        payload=dict(goal=self.text,clarifications=self.answers,events=self.events,
                     remaining_budget=LIMIT-len(plan.steps),tools=tools,
                     local_time=datetime.now().isoformat(timespec="seconds"))
        if self.context:
            payload["context"]=self.context
        self.rounds+=1
        try:
            if not self.unchanged(host,host.policy):
                return self.stop(plan,"权限已变化，请重新发起目标。")
            data=planning.decide(host.url,host.model,host.key,payload)
            if not self.unchanged(host,host.policy):
                return self.stop(plan,"权限已变化，请重新发起目标。")
            if host.interrupt.is_set():
                return self.stop(plan,"已停止规划。")
            state=data["state"]
            if state=="done":
                if not plan.steps:
                    return self.stop(plan,"没有可核对的执行记录。")
                if "未执行" in plan.states:
                    return self.stop(plan,"部分步骤未执行，请核对是否达到目标。")
                if "已请求" in plan.states:
                    return self.stop(plan,"规划已结束，已请求的操作仍需核对实际效果。")
                return self.stop(plan,"规划已结束，以下步骤已核对或登记。")
            if state=="blocked":
                return self.stop(plan,"现有工具或核验结果不足，已停止。")
            if state=="ask" and safe_text(data["question"],120):
                self.state="待补充"
                self.question=data["question"]
                self.remaining=[]
                return self.question+"\n请说“补充目标”加上答案，或说“取消”。"
            if state!="next":
                raise ValueError
            step,self.remaining=proposal(data,tools)
            steps=browser.expand_searches([step])
            for kind,args in steps:
                host.policy.require(kind,args)
        except sqlite3.Error:
            return self.stop(plan,"无法核对当前权限，已停止。")
        except ConnectionIssue as exc:
            return self.stop(plan,"规划中断。"+str(exc))
        except (ValueError,KeyError,TypeError,IndexError,RecursionError):
            return self.stop(plan,"规划格式或工具参数无效，未继续执行。")
        if len(plan.steps)+len(steps)>LIMIT:
            return self.stop(plan,"剩余步数不足，未执行新操作。")
        if any(e["action"]==step for e in self.events):
            return self.stop(plan,"检测到重复操作，已停止。")
        self.events.append(dict(action=step,status="未执行"))
        plan.index=len(plan.steps)
        for kind,args in steps:
            plan.steps.append((kind,args))
            plan.labels.append(description(kind,args))
            plan.results.append("")
            plan.states.append("待执行")
        self.state="待确认"

