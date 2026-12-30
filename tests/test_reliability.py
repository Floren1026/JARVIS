"""Delivery ledger, restart recovery, replay and opt-in connection isolation."""
from datetime import datetime,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from threading import Event
import time
from jarvis.ui.desktop import Panel, QApplication, Qt
from jarvis.ui.pages.reminder import ReminderPage
from jarvis.core import identity, reminders as r
from jarvis.voice.speech import Speaker
from jarvis.engines.connection import ConnectionIssue

app=QApplication([])
def wait(predicate):
    for _ in range(400):
        app.processEvents()
        if predicate():
            return
        time.sleep(.01)
    raise AssertionError("timeout")

with TemporaryDirectory() as tmp,patch.object(identity,"PROFILE",Path(tmp)/"identity.json"),patch.object(r,"DB",Path(tmp)/"reminders.sqlite3"):
    identity.Identity().save("小星")
    due=(datetime.now()+timedelta(minutes=2)).replace(microsecond=0)
    r.save_alert(due.strftime(r.STAMP),"周会","weekly")
    series=r.entries()[0][0]
    shown=[]
    r.deliver(due,shown.append,queue_audio=True)
    event=r.entries(1)[0][0]
    assert event!=series and r.entries()[0][0]==series and len(shown)==1
    assert r.claim_audio(10)==(event,"周会")
    assert not r.claim_audio(11)
    r.recover_audio()
    assert r.claim_audio(12)==(event,"周会")
    r.finish_audio(event,"failed",12)
    assert not r.claim_audio(1000) and r.receipts()[event]==("语音失败",False)
    r.replay(event)
    r.claim_audio(20)
    r.finish_audio(event,"failed",20)
    assert not r.claim_audio(49) and r.claim_audio(50)
    r.finish_audio(event,"stopped",51)
    assert not r.claim_audio(500)
    p=Panel()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    page=ReminderPage(p)
    page.filter.setCurrentIndex(1)
    assert "播报中断" in page.items.item(0).text()
    page.ack.click()
    assert r.receipts()[event]==("播报中断",True)
    page.replay.click()
    p.tts.select(2)
    with patch("jarvis.voice.local_tts.play") as playback:
        p.check_alert()
        wait(lambda: not p.tts.active())
        assert playback.call_count==1 and r.receipts()[event]==("已播报",False)
    p.check_alert()
    assert not r.claim_audio(10000)
    print("Recurring IDs, resume, retry limit, interruption, replay and confirmation passed")

    with patch.object(r,'DB',Path(tmp)/'busy.sqlite3'):
        r.save_alert(due.strftime(r.STAMP),"喝水")
        with patch("datetime.datetime",wraps=datetime) as clock,patch.object(p,"message") as message:
            clock.now.return_value=due+timedelta(minutes=5)
            p.busy=True
            p.check_alert()
            assert message.call_count==1 and list(r.receipts().values())==[("等待播报",False)]
            p.busy=False
            with patch("jarvis.voice.local_tts.play",side_effect=RuntimeError),patch.object(p.tts,"voice",None):
                p.check_alert()
                wait(lambda: not p.tts.active())
            assert list(r.receipts().values())==[("稍后重试",False)]
        print("Visual deadline during busy operation and actual fallback failure passed")

    url="https://example.invalid"
    saved=p.form.saved
    saved.save(url,"test","placeholder")
    with patch("jarvis.ui.desktop.direct") as service:
        p.restore_connection()
        assert not service.called
        p.settings()
        assert p.form.remember.isChecked() and not p.form.auto.isChecked()
        p.form.auto.setChecked(True)
        p.form.verify.click()
        wait(lambda:not p.busy)
        assert saved.automatic()==(url,"test","placeholder")
    p.close()
    q=Panel()
    q.setAttribute(Qt.WA_DontShowOnScreen)
    with patch("jarvis.ui.desktop.direct",side_effect=ConnectionIssue("模拟断网")):
        q.restore_connection()
        wait(lambda:"自动连接失败" in q.status.text())
        assert not q.engine.key and "点" in q.engine.turn("现在几点了").text
    barrier=Event()
    def slow(*args):
        barrier.wait(4)
    with patch("jarvis.ui.desktop.direct",side_effect=slow):
        q.restore_connection()
        q.settings()
        q.form.reject()
        barrier.set()
        time.sleep(.1)
        app.processEvents()
        assert not q.engine.key
    with patch("jarvis.ui.desktop.direct") as service:
        q.restore_connection()
        wait(lambda:q.engine.key)
        assert q.engine.url==url and q.engine.model=="test"
    q.close()
    print("Opt-in, offline fallback, stale reply suppression and reconnect passed")
