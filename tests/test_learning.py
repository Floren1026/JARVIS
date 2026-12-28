from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import date, timedelta
from unittest.mock import Mock,patch
from jarvis.core import learning,identity,proactive
from jarvis.core.profile import Profile
from jarvis.runtime.session import Harness

for text in ("今天只用英文回答","不要用中文回答","这次简单一点","我喜欢蓝色","密码是abc","如果用中文回答","他说“简短点”","请用中文回答：密码"):
    assert not learning.preference(text),text

with TemporaryDirectory() as temp,patch.object(identity,"PROFILE",Path(temp)/"identity.json"):
    root=Path(temp)
    profile=Profile(root)
    learner=profile.learner
    h=Harness("","","")
    h.attach(profile)
    def ask3():
        h.turn("简短一点。")
        h.turn("请回答精简一些")
        h.reset()
        return h.turn("简洁点")
    ask3()
    assert not learner.enabled() and not learner.review()[1]
    learner.configure(True)
    proactive.save(profile,proactive.Preferences(quiet_start="00:00",quiet_end="00:00"))
    for _ in range(6):
        h.turn("简洁点")
    assert learner.review()==([],[("style","简洁",2)])
    h.reset()
    result=h.turn("回答简短一点。")
    assert result.suggestion and not profile.notes() and not profile.sessions()
    assert not any("采纳建议" in turn["content"] for turn in h.history)
    assert len(Profile(root).learner.review()[0])==1
    assert not h.turn("简洁点").suggestion
    assert "建议1" in h.turn("查看学习建议").text
    assert "已记住" in h.turn("采纳建议一").text
    assert profile.preference("style")=="简洁" and not learner.review()[1]
    assert "失效" in h.turn("采纳建议1").text
    assert not profile.context("测试")
    profile.save("agent",[],False,True)
    assert "简洁" in profile.context("测试")
    h.turn("以后回答详细一点")
    ask3()
    assert not learner.review()[0] and profile.preference("style")=="详细"
    h.turn("忘记回答风格")
    ask3()
    assert learner.review()[0][0].number==2
    assert "已忽略" in h.turn("忽略建议2").text
    ask3()
    assert not learner.review()[0]
    learner.clear()
    today=date.today()
    for i in range(3):
        learner.observe(("language","中文"),str(i),today)
    assert not learner.review(today+timedelta(days=30))[0]
    for value in ("英文","英文","中文","中文","英文"):
        learner.observe(("language",value),value+str(len(learner.review()[1])))
    assert not learner.review()[0]
    learner.clear()
    for i in range(3):
        learner.observe(("language","中文"),str(i))
    stale=learner.review()[0][0].number
    h.turn("以后用英文回答")
    assert "失效" in learner.decide(stale,True) and profile.preference("language")=="英文"
    with patch("jarvis.tools.actions.open_web") as launch:
        assert h.turn("用 Chrome 打开 B 站").pending
        h.turn("/no")
        assert not learner.review()[1]
        launch.side_effect=OSError
        h.turn("用 Chrome 打开 B 站")
        h.turn("/yes")
        assert not learner.review()[1]
        launch.side_effect=None
        launch.return_value=None
        for i in range(3):
            if i==2:
                h.reset()
            assert h.turn("用 Chrome 打开 B 站").pending
            result=h.turn("/yes")
        assert result.suggestion
        suggestion=learner.review()[0][0]
        assert "Chrome" in suggestion.prompt()
        h.turn("打开B站")
        h.turn("/yes")
        assert launch.call_args.args[0]=="默认浏览器"
        assert "已记住" in learner.decide(suggestion.number,True)
        assert "Chrome" not in profile.context("浏览器")
        assert "Chrome" in h.turn("打开B站").text
        h.turn("/yes")
        assert launch.call_args.args[0]=="Chrome"
        assert "Edge" in h.turn("用 Edge 打开 B站").text
        h.turn("/no")
        assert h.turn("浏览器打开B站").pending and h.plan.steps[0][0]=="browser"
        h.turn("/no")
        assert not learner.review()[1]
    learner.configure(False)
    assert profile.preference("browser")=="Chrome"
    assert not profile.sql("SELECT * FROM learning_hits") and not profile.sql("SELECT * FROM learning_proposals")
    assert not Profile(root).learner.enabled()
    learner.configure(True)
    profile.save("agent",[],True,True)
    proactive.save(profile,proactive.Preferences(paused_date=today.isoformat()))
    h.key="fake"
    stub=Mock()
    stub.run_conversation.return_value={"final_response":"好的"}
    with patch.object(h,"_engine",return_value=stub):
        assert not ask3().suggestion
        assert len(learner.review()[0])==1
        assert "已记住" in h.turn("采纳这条建议").text
        assert "简洁" in profile.context("聊聊")
        assert not any("采纳这条建议" in str(profile.transcript(s)) for s,_ in profile.sessions())
        h.turn("说个故事")
        assert "简洁" in stub.run_conversation.call_args.kwargs["system_message"]
    learner.clear()
    h.turn("忘记回答风格")
    h.turn("忘记回复语言")
    for cat,val in [("style","简洁"),("language","日语")]:
        for i in range(3):
            learner.observe((cat,val),str(i))
    assert "多条建议" in h.turn("采纳这条建议").text and not profile.preference("style")
    assert "已忽略" in h.turn("忽略建议"+str(learner.review()[0][0].number)).text
    assert "已记住" in h.turn("采纳这条建议").text
    print("Learning opt-in, thresholds, expiry, approval, overrides and browser routing passed")
