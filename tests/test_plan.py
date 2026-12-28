from unittest.mock import patch, Mock
from tempfile import TemporaryDirectory
from pathlib import Path
from jarvis.runtime.session import Harness
from jarvis.runtime.plan import commands
from jarvis.core import identity
from jarvis.core.profile import Profile
from jarvis.tools import windows
import json

with TemporaryDirectory() as temp, patch.object(identity,"PROFILE",Path(temp)/"identity.json"):
    opened=[]
    h=Harness("","","",opened.append)
    h.attach(Profile(Path(temp)))
    assert commands("打开记事本并输入「明天先开会，然后打开画图」")==["打开记事本","在记事本里输入「明天先开会，然后打开画图」"]
    assert commands("浏览器打开example.org，然后填写关键词：猫，最后点击查找")==["浏览器打开example.org","浏览器填写关键词：猫","浏览器点击查找"]
    for phrase in ("在B站搜索中文教程","打开 B 站，然后搜索中文教程","请在哔哩哔哩上搜索中文教程"):
        assert h.turn(phrase).pending=="https://www.bilibili.com/"
        assert [a["operation"] for k,a in h.plan.steps]==["打开","填写","点击"]
        assert h.plan.steps[1][1]["text"]=="中文教程"
        h.turn("/no")
    assert commands("打开 B 站搜索中文教程，然后打开计算器")==["浏览器打开b站","浏览器搜索中文教程","打开计算器"]
    assert not h.turn("不要在B站搜索中文教程").pending
    h.reset()
    req="帮我先打开计算器，然后打开记事本，最后打开画图"
    assert h.turn(req).pending=="计算器"
    assert "打开 画图" in h.turn("/plan").text and not opened
    assert h.turn("/yes").pending=="记事本"
    assert "已请求" in h.turn("查看执行进度").text
    assert h.turn("/no").pending is None
    assert h.plan.states==["已请求","已取消","未执行"]
    h.turn("/yes")
    assert opened==["计算器"] and not h.history
    assert h.turn(req).pending=="计算器"
    h.profile.save("agent",["app"],False,False)
    assert "关闭" in h.turn("/yes").text and opened==["计算器"]
    assert not h.pending and not h.execute
    h.profile.save("agent",[],False,False)
    assert not h.turn("然后".join(["打开计算器"]*6)).pending
    assert not h.turn("不要打开计算器，然后打开画图").pending

    old = dict(handle=1,pid=7,title="旧文档 - 记事本")
    new = dict(handle=2,pid=7,title="新文档 - 记事本")
    req="打开记事本并输入早上好，然后打开计算器"
    with patch.object(windows,"windows",return_value=[old]),patch.object(windows.time,"monotonic",side_effect=[0,10]),patch.object(windows,"automation") as auto:
        assert h.turn(req).pending=="记事本"
        result=h.turn("/yes")
        assert "未操作已有窗口" in result.text and not result.pending,result
        assert h.plan.states==["已请求","未执行","未执行"]
        auto.assert_not_called()
    rows=[dict(id="1",kind="fill",name="")]
    with patch.object(windows,"windows",side_effect=[[old],[old,new],[old,new]]),patch.object(windows,"automation",side_effect=[rows,True]) as auto:
        assert h.turn(req).pending=="记事本"
        assert h.turn("/yes").pending==new["title"]
        assert h.turn("/yes").pending=="计算器"
        assert auto.call_args.args[0]==new and auto.call_args.kwargs["text"]=="早上好"
        assert h.plan.states==["已核对","已核对","待确认"]
        h.turn("/no")
    h.reset()
    assert "还没有" in h.turn("/plan").text
    h.key="fake"
    h.agent=Mock()
    h.agent.run_conversation.return_value={"messages":[
        dict(role="tool",name="jarvis_open",content=json.dumps(["app",dict(target=name)]))
        for name in ("画图","计算器")]}
    assert h.turn("准备绘图和计算工具").pending=="画图"
    assert h.turn("/yes").pending=="计算器"
    assert "2 步" in h.turn("/yes").text
    assert opened[-2:]==["画图","计算器"]
    print("Local and model plans, permission checks and fresh window verification passed")
