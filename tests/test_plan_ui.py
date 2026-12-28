from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from jarvis.ui.desktop import Panel, QApplication, Qt
from jarvis.core import identity,reminders
from PySide6.QtTest import QTest

app=QApplication([])
with TemporaryDirectory() as d, patch.object(identity,"PROFILE",Path(d)/"identity.json"), patch.object(reminders,"DB",Path(d)/"alerts"):
    identity.Identity().save("JARVIS")
    p=Panel()
    p.profile.save("agent",[],False,False,confirm_actions=True)
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    p.form.hide()
    launched=[]
    p.engine.launcher=launched.append
    def wait():
        for _ in range(120):
            QTest.qWait(30)
            if not p.busy:
                break
        assert not p.busy
        QTest.qWait(90)
    p.send("先打开计算器，然后打开记事本，最后打开画图")
    wait()
    assert p.progress.isVisible() and not launched
    p.approve.click()
    wait()
    assert launched==["计算器"] and "已请求" in p.step_rows[0].text()
    assert "待确认" in p.step_rows[1].text() and "未执行" not in p.step_rows[2].text()
    assert p.approve.text()=="确认第 2 步"
    p.grab().save(".runtime/plan-preview.png")
    p.stop()
    assert not p.confirm.isVisible() and not p.engine.pending
    assert p.engine.plan.states==["已请求","已取消","未执行"]
    p.form.show()
    p.send("然后".join(["打开画图"]*5))
    wait()
    assert p.step_rows[-1].isVisible() and p.area.height()>45,p.area.height()
    p.reset()
    assert not p.confirm.isVisible() and not p.engine.plan
    p.close()
    print("Approval progress panel passed")
