"""In-memory execution record for one user-approved sequence."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .planner import Goal
import re

from jarvis.core.reminders import RULES
from jarvis.core.skills import Skill
from jarvis.tools.actions import SITES


def description(kind, a):
    if kind == "app":
        return "打开 " + a["target"]
    if kind == "web":
        return a["browser"] + (" 搜索 " if a["mode"]=="search" else " 访问 ") + a["value"]
    if kind == "window":
        return " · ".join(filter(None,[a["window"],a["operation"],a.get("control"),a.get("text")]))
    if kind == "browser":
        return "浏览器" + " · ".join(filter(None,[a["operation"],a["target"],a.get("text")]))
    if kind == "alert":
        return f"提醒 · {RULES[a.get('rule','once')]} · {a['due']} · {a['title']}"
    if kind == "media":
        return "媒体键 · " + a["action"]
    if kind == "job":
        return "生成报告 · " + a["prompt"]
    raise ValueError("不支持的操作。")


@dataclass
class Plan:
    steps: list
    labels: list = field(init=False)
    states: list = field(init=False)
    results: list = field(init=False)
    index: int = 0
    selected_browser: str | None = None
    goal: Goal | None = None
    local: bool = False
    resume_page: tuple | None = None
    skill: Skill | None = None
    app_names: dict = field(default_factory=dict)

    def __post_init__(self):
        self.labels = [description(k,a) for k,a in self.steps]
        self.states = ["待执行"] * len(self.steps)
        self.results = [""] * len(self.steps)

    @property
    def position(self):
        if self.goal:
            return f"第 {self.index+1} 步"
        return f"第 {self.index+1}/{len(self.steps)} 步"

    def merge_search(self,request):
        """Replace an unexecuted input/click pair with one approved results-page visit."""
        i=self.index
        search=self.steps[i][1]["_search"]
        if (i+1>=len(self.steps) or self.steps[i+1][1].get("_search") is not search
                or self.steps[i+1][1]["operation"]!="点击"):
            raise ValueError("搜索计划不完整。")
        params=dict(operation="视频搜索",target="B站",text=search.query,_video=request,_search=search)
        self.steps[i:i+2]=[("browser",params)]
        self.labels[i:i+2]=[description("browser",params)]
        self.states[i:i+2]=["待执行"]
        self.results[i:i+2]=[""]
        return params

    def stop(self, reason="已取消", detail=""):
        self.states[self.index] = reason
        self.results[self.index] = detail
        for i in range(self.index+1,len(self.steps)):
            self.states[i] = "未执行"

    def record(self, result):
        kind, args = self.steps[self.index]
        # Dispatch is not evidence of a successful launch or of the effect of a click.
        request = kind in ("app","web","media") or args.get("operation")=="点击"
        if args.get("operation")=="选片播放" and getattr(args.get("_video"),"destination",""):
            request=True
        self.states[self.index] = "已请求" if request else "已核对"
        if kind in ("alert","job"):
            self.states[self.index] = "已登记"
        self.results[self.index] = result

    def report(self):
        return (self.goal.report()+"\n" if self.goal else "")+self.details()

    def details(self):
        return "\n".join(
            f"{i}. {state} · {label}" + (f"\n   {result}" if result else "")
            for i,(state,label,result) in enumerate(zip(self.states,self.labels,self.results),1)
        )


# Split only before an identifiable action. Keep quoted and dictated content intact.
NEXT = (r"打开|启动|访问|搜索|在|往|浏览器|独立浏览器|切换到|最小化|最大化|还原|"
        r"新建标签页|关闭标签页|切换标签页|点击|填写|输入|写入|向下滚动|向上滚动|"
        r"调高音量|调低音量|播放暂停|切换静音|下一首|上一首")
SEPARATOR = re.compile(rf"[，,。]?\s*(?:然后|接着|最后|再帮我|，再|,再|并且|并)\s*(?={NEXT})")


def commands(command):
    clean = re.sub(r"^(?:(?:请|帮我|麻烦你)[，, ]*)*先(?=打开|启动|浏览器|在|用|访问|搜索)", "", command)
    # Keep an explicit site search inside the isolated browser. Unknown names
    # and requests for a particular installed browser are left to normal routing.
    site = re.fullmatch(
        r"(?:请|帮我|麻烦你)?(?:在|打开|去)([^，,。]{1,18}?)(?:里|上|里面)?[，, ]*(?:然后|再|并)?(?:帮我)?搜索[：: ]*(.+)",
        clean)
    if site:
        name = "".join(site[1].split()).casefold()
        if name in SITES:
            clean = "浏览器打开"+name+"，然后浏览器搜索"+site[2]
    parts = []
    start = 0
    for match in SEPARATOR.finditer(clean):
        prefix = clean[:match.start()]
        if any(prefix.count(a)>prefix.count(b) for a,b in (("「","」"),("“","”"),("『","』"))) or prefix.count('"')%2:
            continue
        part = clean[start:match.start()].strip()
        if part:
            parts.append(part)
            start = match.end()
    parts.append(clean[start:].strip())
    note = re.fullmatch(r"(?:请|帮我)?打开记事本[，, ]*(?:再)?((?:输入|写入).+)",parts[0])
    if note:
        parts[:1] = ["打开记事本",note[1]]
    for i in range(1,len(parts)):
        previous = parts[i-1]
        if re.fullmatch(r"(?:请|帮我)?打开记事本",previous) and parts[i].startswith(("输入","写入")):
            parts[i] = "在记事本里"+parts[i]
        elif re.match(r"^(?:请|帮我)?(?:用|在)?(?:独立|自动化)?浏览器",previous) and parts[i].startswith(
                ("点击","填写","输入","向下滚动","向上滚动","搜索")):
            parts[i] = "浏览器"+parts[i]
    return parts
