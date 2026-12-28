from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest.mock import patch
from jarvis.core import reminders as r, identity
from jarvis.runtime.session import Harness
from jarvis.tools.reminder_text import parse

friday = datetime(2030,1,4,9,30)
assert friday.weekday()==4
for text,stamp,rule in [
    ("每个工作日早上九点半提醒我开会","2030-01-07 09:30:00","weekdays"),
    ("每周五下午三点一刻提醒我开会",None,None),
    ("每天早上八点零五分提醒我开会","2030-01-05 08:05:00","daily"),
    ("每周五下午三点半提醒我开会","2030-01-04 15:30:00","weekly"),
    ("每周五09:30提醒我开会","2030-01-11 09:30:00","weekly"),
    ("每周日晚上八点提醒我开会","2030-01-06 20:00:00","weekly"),
    ("十分钟后提醒我开会","2030-01-04 09:40:00",None),
    ("每天早上八点起床",None,None)]:
    result=parse(text,friday)
    if stamp:
        assert result[1]["due"]==stamp and result[1].get("rule")==rule,result
    else:
        assert not result,result

with TemporaryDirectory() as folder, patch.object(r,"DB",Path(folder)/"db"),patch.object(identity,"PROFILE",Path(folder)/"identity.json"):
    with closing(sqlite3.connect(r.DB)) as c, c:
        c.execute("CREATE TABLE alerts(id INTEGER PRIMARY KEY AUTOINCREMENT,due TEXT,title TEXT,done INTEGER DEFAULT 0)")
        c.execute("CREATE UNIQUE INDEX pending ON alerts(due,title) WHERE done=0")
        c.execute("INSERT INTO alerts(due,title) VALUES('2020-01-01 10:00:00','原有提醒')")
    assert r.entries()==[(1,"2020-01-01 10:00:00","原有提醒","once")]
    seen=[]
    r.deliver(datetime.now(),seen.append)
    assert seen==["时间到了，该原有提醒了。"]
    agent=Harness("","","")
    for text in ["我每天早上八点喝水","不要每天八点提醒我喝水","如果每天八点提醒我喝水会怎么样"]:
        assert not agent.turn(text).pending
    assert agent.turn("每天早上八点提醒我喝水").pending=="喝水"
    assert not r.entries()
    agent.turn("/no")
    assert not r.entries()
    assert agent.turn("每天早上八点提醒我喝水").pending=="喝水"
    agent.turn("/yes")
    alert_id,stamp,title,rule=r.entries()[0]
    assert rule=="daily"
    later=datetime.fromisoformat(stamp)+timedelta(days=19,hours=1)
    assert "已有" in r.save_alert(stamp,title,rule)
    with patch("builtins.print",side_effect=RuntimeError):
        try:
            r.deliver(later,print)
        except RuntimeError:
            pass
    assert r.entries()[0][1]==stamp
    r.deliver(later,seen.append)
    r.deliver(later,seen.append)
    assert len(seen)==2 and len(r.entries(1))==2
    assert r.entries()[0][:2]==(alert_id,(later+timedelta(days=1,hours=-1)).strftime(r.STAMP))
    original = r.entries()[0]
    agent.heard_alert(title)
    assert agent.turn("五分钟后再提醒我").pending==title
    agent.turn("/yes")
    assert original in r.entries() and len(r.entries())==2
    extra = next(row for row in r.entries() if row[3]=="once")
    assert extra[2]==title
    agent.turn(f"取消提醒{extra[0]}")
    agent.reset()
    assert "已取消" in agent.turn(f"取消提醒{alert_id}").text
    assert not r.entries()
    assert not agent.turn("十分钟后再提醒我").pending
    agent.heard_alert("喝水")
    assert agent.turn("十分钟后再提醒我").pending=="喝水"
    assert not r.entries()
    assert agent.turn("/yes").tools==("private",)
    assert r.entries()[0][3]=="once"
    with patch("jarvis.runtime.session.monotonic",return_value=agent.recent_alert[1]+601):
        assert not agent.turn("再过五分钟再提醒我一次").pending
    agent.reset()
    assert not agent.turn("十分钟后再提醒我").pending
    print("Reminder migration, confirmation, recurrence, missed slots and cancellation passed")
