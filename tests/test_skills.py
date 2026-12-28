"""Skills use real approval logic and isolated Windows/browser doubles."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from datetime import date,timedelta
from jarvis.runtime.session import Harness
from jarvis.runtime.skills import capture,expand
from jarvis.core import identity,proactive
from jarvis.core.profile import Profile
from jarvis.tools import windows

with TemporaryDirectory() as d,patch.object(identity,"PROFILE",Path(d)/"identity.json"):
    root=Path(d)
    p=Profile(root)
    store=p.skills
    launched=[]
    h=Harness("","","",launched.append)
    h.attach(p)
    start="先打开计算器，然后打开记事本"
    def run():
        assert h.turn(start).pending=="计算器"
        assert h.turn("/yes").pending=="记事本"
        return h.turn("/yes")
    run()
    assert not store.enabled() and not p.sql("SELECT * FROM workflow_hits")
    store.configure(True)
    proactive.save(p,proactive.Preferences(quiet_start="00:00",quiet_end="00:00"))
    assert h.turn(start).pending
    h.turn("/no")
    assert not capture(h.plan) and not store.suggestions()
    for _ in range(3):
        assert not run().suggestion
    h.reset()
    reply=run()
    assert "保存技能" in reply.suggestion and "计算器" in h.turn("查看技能建议").text
    assert "已保存" in h.turn("保存技能 开工").text
    assert "已存在" in h.turn("保存技能 开工").text
    assert not store.suggestions()
    h.attach(Profile(root))
    assert "开工" in h.turn("查看技能").text
    launched.clear()
    assert h.turn("执行技能开工").pending=="计算器" and not launched
    h.turn("/yes")
    assert launched==["计算器"]
    p.save("agent",["app"],False,False)
    assert "关闭" in h.turn("/yes").text and launched==["计算器"]
    assert store.get("开工").failed_step==2
    p.save("plan",[],False,False)
    assert "未执行" in h.turn("执行技能 开工").text and not h.pending
    p.save("agent",[],False,False)
    assert "上次在第 2 步" in h.turn("运行技能 开工").text
    h.turn("/yes")
    h.turn("/yes")
    assert store.get("开工").runs==1 and not store.get("开工").failed_step
    h.turn("执行技能 开工")
    store.delete(store.get("开工").id)
    assert "未找到" in h.turn("/yes").text and len(launched)==3
    assert not h.pending
    assert not h.history and not p.sessions()
    new=dict(handle=1,pid=2,title="新建 - 记事本")
    rows=[dict(id="1",kind="fill",name="")]
    for text,cmd in [("原文不应保存","打开记事本并输入原文不应保存"),("新的正文！","执行技能 随手记：新的正文！")]:
        with patch.object(windows,"windows",side_effect=[[],[new],[new]]),patch.object(windows,"automation",side_effect=[rows,True]) as auto:
            assert h.turn(cmd).pending=="记事本"
            assert h.turn("/yes").pending==new["title"]
            h.turn("/yes")
            assert auto.call_args.kwargs["text"]==text
        if text=="原文不应保存":
            assert "已保存" in h.turn("把刚才的流程保存为技能 随手记").text
            assert "本次记事本正文" in h.turn("执行技能 随手记").text
            assert "已取消" in h.turn("取消").text and not h.skill_input
            h.turn("执行技能随手记")
            assert h.awaiting_skill_input
            with patch("jarvis.runtime.session.monotonic",return_value=h.skill_input[1]+121):
                assert not h.awaiting_skill_input
                assert "超时" in h.turn("不应该发给模型的文本").text
            h.turn("运行技能随手记")
            assert h.turn("记住我喜欢海边").pending=="记事本"
            assert not p.notes()
            h.turn("/no")
            h.turn("执行技能随手记")
            h.reset()
            assert not h.skill_input
    assert "原文不应保存" not in str(store.saved()) and "新的正文" not in str(store.saved())
    assert "原文不应保存" not in str(p.sql("SELECT * FROM workflow_hits"))
    assert h.turn("打开计算器，然后打开记事本").pending
    h.turn("/yes")
    h.turn("/yes")
    recipe=capture(h.plan)
    assert recipe
    store.observe(recipe,"a")
    store.observe(recipe,"b")
    assert store.suggestions()
    store.dismiss(recipe)
    assert not store.observe(recipe,"c") and not store.suggestions()
    store.configure(False)
    assert not p.sql("SELECT * FROM workflow_hits") and not p.sql("SELECT * FROM workflow_ignored")
    assert store.get("随手记")
    store.configure(True)
    for i in range(3):
        store.observe(recipe,str(i))
    assert not store.suggestions(date.today()+timedelta(days=30))
    for raw in ('[["site","B站"],["shell","command"]]','[["app","计算器"],["write"]]'):
        try:
            expand(raw,"值")
            assert False
        except ValueError:
            pass
    print("Skills persistence, suggestions, replay approval, revocation, outcomes and privacy passed")
