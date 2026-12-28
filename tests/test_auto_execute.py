"""Direct execution never launches software or reaches the network in this test."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock,patch
from jarvis.core import identity
from jarvis.core.profile import Profile
from jarvis.runtime.session import Harness
from jarvis.runtime.spoken import speech_text
from jarvis.tools import actions,windows

with TemporaryDirectory() as d, patch.object(identity,"PROFILE",Path(d)/"identity.json"):
    root=Path(d)
    p=Profile(root)
    launched=[]
    h=Harness("","","",launched.append)
    h.attach(p)
    def send(text):
        return h.turn(text,automatic=True)
    command="先打开计算器，然后打开记事本"
    reply=send(command)
    assert launched==["计算器","记事本"] and not reply.pending and not h.execute,reply
    assert h.plan.states==["已请求","已请求"] and not h.history
    assert "已保存" in send("保存技能 开工").text
    assert not send("执行技能 开工").pending and len(launched)==4
    send("/plan")
    send("/yes")
    assert len(launched)==4
    for mode in ("chat","plan"):
        p.save(mode,[],False,False)
        assert "未执行" in send(command).text
    assert len(launched)==4
    p.save("agent",[],False,False,confirm_actions=True)
    assert Profile(root).confirm_actions and send(command).pending=="计算器"
    assert send("/yes").pending=="记事本"
    send("/no")
    assert len(launched)==5
    p.save("agent",[],False,False,confirm_actions=False)
    for change in (h.interrupt.set,lambda:p.save("agent",["app"],False,False),
                   lambda:p.save("agent",[],False,False,confirm_actions=True)):
        h.interrupt.clear()
        p.save("agent",[],False,False,confirm_actions=False)
        launched.clear()
        def first(name):
            launched.append(name)
            change()
        h.launcher=first
        reply=send(command)
        assert launched==["计算器"] and not h.pending and not h.execute,reply
        assert h.plan.states[1] in ("已取消","未执行","未确认结果")
    p.save("agent",[],False,False,confirm_actions=False)
    h.launcher=launched.append
    h.reset()
    h.key="fake"
    h.agent=Mock()
    query="vision and language navigation for UAV survey papers"
    h.agent.run_conversation.return_value=dict(messages=[
        dict(role="tool",name="jarvis_web",content=json.dumps(["web",dict(mode="search",browser="默认浏览器",value=query)])),
        dict(role="tool",name="jarvis_browser",content=json.dumps(["browser",dict(operation="打开",target="https://arxiv.org",text="")]))])
    reason="浏览器未响应或页面已变化，请检查当前页再试。"
    visit=Mock(side_effect=ValueError(reason))
    with patch.object(actions,"open_web",return_value=None) as search, patch.object(h.browser,"prepare",return_value=("https://arxiv.org","打开网页",visit)):
        reply=send("请把无人机视觉语言导航的搜索结果和 arXiv 分别用默认浏览器和独立浏览器打开。")
        assert search.call_count==visit.call_count==1,reply
        assert not h.pending and not h.execute and not h.history
        assert "https://www.bing.com/search?q=vision+and" in reply.text and reason in reply.text
        assert reply.spoken=="已发起搜索，但第 2 步没能完成。"+reason,reply
        visit.side_effect=None
        visit.return_value="已加载 arXiv · arxiv.org。"
        reply=send("请把无人机导航的搜索结果和 arXiv 分别用默认浏览器和独立浏览器打开。")
        assert reply.spoken=="已发起搜索，也打开了网页。" and not reply.pending,reply
    decisions=[dict(state="next",tool="jarvis_open",args=dict(target="计算器"),remaining=[]),
               dict(state="ask",question="请指定下一个应用。"),dict(state="done")]
    with patch("jarvis.engines.planning.decide",side_effect=decisions),patch.object(windows,"windows",return_value=[]),patch.object(windows,"select",return_value=dict(handle=2,pid=8)):
        reply=send("自主执行，打开计算器")
        assert not reply.pending and "请指定" in reply.spoken,reply
        reply=send("补充目标 不用了")
        assert "规划已结束" in reply.text and launched==["计算器","计算器"],reply
    print("Direct execution, optional approval, skills, stop, permissions, web and goal feedback passed")

assert speech_text("参考[论文](https://arxiv.org/abs/1234?foo=2)，或 https://www.bing.com/search?q=vision+and+UAV。")=="参考论文，或 网页链接。"
for address in ("www.bing.com/search?q=survey+papers","https://a.example/abc?q=%E6%A3%80","arxiv.org/abs/1234","https%3A%2F%2Fexample.com/a"):
    assert speech_text(address)=="链接已显示在对话中。"
assert speech_text("3.14 是一个近似值。")=="3.14 是一个近似值。"
print("Speech URL filtering passed")
