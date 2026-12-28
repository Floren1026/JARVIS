"""Opt-in local reference to the last foreground application outside JARVIS."""
import re
from dataclasses import dataclass

from jarvis.tools import windows

_CURRENT=r"(?:当前窗口|这个窗口|前台窗口|当前应用|当前程序)"
_INFO=re.compile(rf"(?:查看|告诉我|显示)?{_CURRENT}(?:是什么|是什么应用|是哪个|叫什么)?[？?]?")
_CONTROLS=re.compile(rf"(?:查看|列出|显示)?{_CURRENT}(?:的|里|中)?(?:有哪些|有什么)?(?:按钮|控件)[？?]?")
_RESIZE=re.compile(rf"(?:(?:把|将)?{_CURRENT}(最大化|还原|最小化)|(切换到|还原|最大化|最小化){_CURRENT})(?:一下|吧)?")
_CLICK=re.compile(rf"(?:在)?{_CURRENT}(?:中|里|上)?点击(?:[「“](.+?)[」”](?:按钮)?|(.+))")
_WRITE=re.compile(rf"(?:在|往|向)?{_CURRENT}(?:中|里)?(?:的(.+?)输入框)?(?:输入|写入)[：:]?(.+)")


def parse(text):
    text=re.sub(r"^(?:请|帮我|麻烦你|给我|请你|再|然后|[，, ])+","",text)
    if _INFO.fullmatch(text):
        return "查看","",""
    if _CONTROLS.fullmatch(text):
        return "控件","",""
    match=_RESIZE.fullmatch(text)
    if match:
        return match[1] or match[2],"",""
    match=_CLICK.fullmatch(text)
    if match:
        return "点击",match[1] or match[2],""
    match=_WRITE.fullmatch(text)
    if match:
        return "输入",match[1] or "",match[2]


@dataclass
class Focus:
    enabled: bool=False
    target: dict | None=None

    def stop(self):
        self.enabled=False
        self.target=None

    def sample(self,policy):
        if not self.enabled or not policy.permits("observe"):
            self.stop()
            return
        current=windows.foreground()
        if current is not None:  # JARVIS itself should not displace the user's target.
            self.target=current or None

    def require(self,policy,expected=None):
        policy.require("observe")
        if not self.enabled:
            raise ValueError("请先在输入框的加号菜单中开启「跟随当前窗口」。")
        if expected is None:
            expected=self.target
        self.sample(policy)
        target=self.target
        if not target:
            raise ValueError("请先切换到要操作的应用，再回到这里。")
        if (expected is not None and target!=expected) or target not in windows.windows():
            self.target=None
            raise ValueError("目标窗口已切换或内容已变化，已停止操作。")
        return target

    def inspect(self,policy,operation):
        target=self.require(policy)
        if operation=="查看":
            return "当前窗口 · "+target["title"]
        rows=windows.automation(target)
        self.require(policy,target)
        lines=[("按钮" if row["kind"]=="click" else "输入框")+" · "+(row["name"] or "未命名") for row in rows[:35]]
        return target["title"]+"\n"+("\n".join(lines) or "未找到支持的可见控件。")

