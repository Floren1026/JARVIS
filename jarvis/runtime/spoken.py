"""Spoken versions of replies. Never edit the display text or tool arguments."""
import re

# Stop at Chinese prose so that explanations immediately following a URL survive.
_URL=re.compile(
    r"(?i)(?:(?:https?|ftp)://|(?:https?%3a%2f%2f)|www\.)"
    r"""[^\s<>"'「」【】《》。，、：；！？（）]+"""
    r"|(?<![a-z0-9_@])(?:[a-z0-9-]+\.)+[a-z]{2,24}(?::\d+)?(?:[/?#][^\s<>「」【】《》。，、：；！？（）]*)?"
)
_LINK=re.compile(r"\[([^\]\n]+)\]\(\s*<?(?:https?://|www\.)[^\s)]*\s*\)",re.I)


def speech_text(text):
    text=_LINK.sub(r"\1",text)
    text=_URL.sub("网页链接",text)
    text=re.sub(r"(?:网页链接[\s，、,；;]*){2,}","多个链接",text)
    text=re.sub(r"[\[【（(]网页链接[\]】）)]","",text)
    text=text.strip()
    return "链接已显示在对话中。" if text=="网页链接" else text


def outcome(plan):
    """Speak the result of this specific run, without reading navigation logs."""
    i=plan.index
    kind,args=plan.steps[i]
    status=plan.states[i]
    op=args.get("operation")
    if plan.resume_page:
        return "这一步暂时找不到目标。请检查页面，然后说继续执行。"
    if plan.goal and plan.goal.state=="待补充":
        return plan.goal.question+" 请说补充目标，再告诉我答案。"
    if status in ("未执行","未确认结果","已取消"):
        reason=plan.results[i]
        if status=="已取消":
            return "已停止。"
        if len(reason)>120 or not reason:
            reason="请查看执行记录。"
        prefix=""
        if i and plan.steps[0][1].get("mode")=="search" and plan.states[0]=="已请求":
            prefix="已发起搜索，但"
        if op=="选片播放" and "未核对到播放进度" in reason:
            return "视频页已打开，但还没确认是否在播放。"
        return prefix+(f"第 {i+1} 步没能完成。" if i else "")+reason
    if plan.goal and not plan.goal.state.startswith("规划已结束"):
        return plan.goal.state
    if kind=="web":
        if args.get("mode")=="search":
            return "已在浏览器中发起搜索。"
        return "已让浏览器打开网页。"
    if kind=="browser":
        if op=="选片播放":
            return "已让浏览器打开选中的视频。" if status=="已请求" else "视频已经开始播放了。"
        if op=="视频搜索" or op=="点击" and args.get("_search"):
            return "已提交站内搜索。"
        if op in ("打开","新建标签页"):
            return "已发起搜索，也打开了网页。" if i and plan.steps[0][1].get("mode")=="search" else "网页已打开。"
        if op=="点击":
            return "已发送点击请求。"
        if op in ("切换标签页","刷新","后退","前进"):
            return "浏览器已"+op+"。"
    if kind=="app":
        if i:
            return "已请求打开"+"和".join(plan.app_names.values())+"。" if len(plan.app_names)==i+1 else "已请求打开"+plan.app_names[i]+"。"
        return "已请求打开"+plan.app_names.get(i,args["target"])+"。"
    if kind=="window" and op=="输入":
        return "文字已写入并核对。"
    return plan.results[i]

