from jarvis.ui.desktop import *
from PySide6.QtTest import QTest
from unittest.mock import patch
import tempfile
from jarvis.core import identity as jarvis_identity, reminders
from jarvis.runtime.reports import report

with tempfile.TemporaryDirectory() as folder,patch.object(reminders,"DB",Path(folder)/"alerts"),patch.object(jarvis_identity,"PROFILE",Path(folder)/"identity.json"),patch.object(Conversation,"start"),patch.object(Speaker,"say"):
    app=QApplication([])
    p=Panel()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    p.done("connect",Harness("","","fake"))
    p.stop()
    c=Center(p)
    c.setAttribute(Qt.WA_DontShowOnScreen)
    c.show()
    p.center=c
    QTest.qWait(150)
    c.grab().save(".runtime/center.png")
    p.grab().save(".runtime/shell.png")
    c.archive.setChecked(True)
    c.checks["screen"].setChecked(False)
    c.apply()
    assert not p.scan.isEnabled()
    c.note.setText("喜欢音乐")
    c.add_note()
    assert c.notes.count()==1
    p.engine.turn("现在几点了？")
    c.refresh_history()
    assert c.sessions.count()==1
    c.prompt.setText("写报告")
    c.create()
    job=p.profile.claim(time.time())
    assert job
    c.cancel()
    assert not report(p.profile,job,lambda prompt:"discard")
    c.prompt.setText("摘要")
    c.create()
    class Stub:
        def run_conversation(self,*a,**kw):
            return {"final_response":"模拟报告"}
    with patch.object(Harness,"_engine",lambda h:Stub()):
        p.tick_jobs()
        for i in range(100):
            QTest.qWait(30)
            if not p.job_running:
                break
    assert p.profile.jobs()[0][-1]=="模拟报告"
    p.done("connect",Harness("","","fake"))
    assert p.engine.history and not p.scan.isEnabled()
    c.close()
    p.close()
    print("Control center passed")
