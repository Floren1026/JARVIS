from pathlib import Path
from datetime import datetime,timedelta
from tempfile import TemporaryDirectory
from contextlib import closing
from unittest.mock import patch
import sqlite3
from jarvis.core import proactive as service, reminders, identity
from jarvis.core.profile import Profile
from jarvis.runtime.session import Harness

with TemporaryDirectory() as root, patch.object(reminders,"DB",Path(root)/"test.db"),patch.object(identity,"PROFILE",Path(root)/"identity.json"):
    root=Path(root)
    with closing(sqlite3.connect(root/"assistant.sqlite3")) as db, db:
        db.execute("CREATE TABLE memory(id INTEGER PRIMARY KEY AUTOINCREMENT,note TEXT UNIQUE)")
        db.execute("INSERT INTO memory(note) VALUES('我喜欢跑步')")
    p=Profile(root)
    h=Harness("","","")
    h.attach(p)
    assert p.notes()==[(1,"我喜欢跑步")]
    assert "小杨" in h.turn("以后叫我小杨吧。").text
    assert "小杨" in h.turn("你还记得我叫什么吗？").text
    h.turn("以后叫我阿杨")
    h.turn("以后用中文回答")
    h.turn("以后回答简洁一点")
    h.turn("记住我最近在做毕业设计")
    assert not h.history and len(p.notes())==5 and not p.context("跑步")
    assert "非敏感" in h.turn("记住我的密码是xxxxx").text
    assert p.memory("我今天想喝水") is None
    assert p.memory("以后叫我起床") is None
    h.reset()
    p=Profile(root)
    h.attach(p)
    assert "阿杨" in h.turn("我叫什么名字").text
    assert "毕业设计" in h.turn("我最近在做什么").text
    p.save("agent",[],True,True)
    assert all(value in p.context("下午跑步") for value in ("阿杨","跑步","中文","简洁","毕业设计"))
    assert "跑步" not in p.context("你好吗")
    assert "已更新" in h.turn("把记忆1改为我喜欢游泳").text
    assert "游泳" in p.context("游泳") and "跑步" not in p.context("跑步")
    assert "已删除" in h.turn("忘记我的称呼").text
    assert "阿杨" not in p.context("跑步")
    now=datetime.now().replace(hour=8,minute=30,second=0,microsecond=0)+timedelta(days=2)
    assert not service.next_notice(p,now)
    reminders.save_alert((now+timedelta(minutes=20)).strftime(reminders.STAMP),"准备例会","daily")
    reminders.save_alert((now+timedelta(days=1)).strftime(reminders.STAMP),"明天的事项")
    p.schedule("测试",(now+timedelta(hours=1)).timestamp())
    prefs=service.Preferences(daily=True,lead=10,speak=True)
    service.save(p,prefs)
    assert not service.next_notice(p,now-timedelta(minutes=1))
    text,voice=service.next_notice(p,now)
    assert voice and "准备例会" in text and "明天的事项" not in text and "报告" in text
    assert not service.next_notice(Profile(root),now+timedelta(minutes=3))
    text,voice=service.next_notice(p,now+timedelta(minutes=10))
    assert "准备例会" in text and voice
    assert not service.next_notice(Profile(root),now+timedelta(minutes=13))
    assert not service.next_notice(p,now+timedelta(days=1,hours=3))
    assert not service.next_notice(p,now.replace(hour=23))
    assert prefs.quiet("00:00") and prefs.quiet("22:00") and not prefs.quiet("08:00")
    try:
        service.Preferences(daily=True,at="23:00")
        assert False
    except ValueError:
        pass
    p.save("agent",["alert","job"],True,False)
    assert service.settings(Profile(root))==prefs
    assert "准备例会" not in service.brief(p,now)
    assert "毕业设计" in h.turn("今日简报").text and not h.history and not p.sessions()
    assert "已暂停" in h.turn("今天先别打扰我").text
    paused=service.settings(Profile(root))
    assert paused.paused_date==datetime.now().date().isoformat()
    assert not service.next_notice(p,datetime.now().replace(hour=8,minute=30))
    assert "已解除" in h.turn("恢复主动通知").text and service.settings(p)==prefs
    from unittest.mock import Mock
    p.save("agent",[],False,True)
    engine=Mock()
    engine.run_conversation.return_value={"final_response":"模拟回复"}
    h.key="fake"
    with patch.object(h,"_engine",return_value=engine):
        h.turn("帮我梳理一下思路")
        assert "毕业设计" in engine.run_conversation.call_args.kwargs["system_message"]
        h.turn("忘记当前重点")
        h.turn("帮我梳理一下思路")
        assert "毕业设计" not in engine.run_conversation.call_args.kwargs["system_message"]
        p.save("agent",[],False,False)
        h.turn("聊聊游泳")
        assert "我喜欢游泳" not in engine.run_conversation.call_args.kwargs["system_message"]
    print("Local memory, migration, recall controls, briefing, advance alerts and dedup passed")
