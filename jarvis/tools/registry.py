from datetime import datetime
from decimal import Decimal
import operator
import re
from . import actions

OPS = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv}
CLOCK = re.compile(r"(?:贾维斯|jarvis|请问|嗯|呃|帮我|告诉我|报一下|看一下)*"
                   r"(?:现在|当前)?(?:是)?(?:几点(?:钟)?(?:几分)?|什么时间|时间(?:是多少|是几点)?)"
                   r"(?:了|啦|啊|呢|吗|呀|吧)*", re.I)


def clock(args=None, **kwargs):
    now = datetime.now()
    return f"现在是{now.hour}点{now.minute:02d}分。"


def calculate(args, **kwargs):
    a, b = (Decimal(str(args[k])) for k in ("a", "b"))
    if not all(v.is_finite() and abs(v.adjusted()) <= 30 for v in (a, b)):
        return "数字超出范围"
    if not b and args["op"] == "/":
        return "不能除以零"
    return str(OPS[args["op"]](a, b))


TOOLS = {
    "jarvis_clock": ("读取电脑本地时间", {}, clock),
    "jarvis_calculate": ("进行四则运算", {
        "a": {"type": "number"}, "op": {"type": "string", "enum": list(OPS)},
        "b": {"type": "number"}}, calculate),
    **actions.EXTRA,
    "jarvis_browser":("控制独立浏览器。打开时 target 是网址，站内搜索用搜索操作且 text 为关键词。点击或填写时 target 是精确控件名称，text 是输入内容。无用字段留空。",
        {"operation":{"type":"string","enum":["打开","新建标签页","切换标签页","关闭标签页","搜索","点击","填写","前进","后退","刷新","向上滚动","向下滚动"]},
         "target":actions.STRING,"text":actions.STRING},actions.propose("browser")),
    "jarvis_window":("申请按窗口标题切换或调整窗口、按精确名称点击按钮或填写空输入框。未用字段传空字符串。",
        {"window":actions.STRING,"operation":{"type":"string","enum":["切换到","最小化","最大化","还原","点击","输入"]},
         "control":actions.STRING,"text":actions.STRING},actions.propose("window")),
}
