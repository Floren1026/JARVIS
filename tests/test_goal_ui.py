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
    p.engine.key="fake"
    p.voice.setChecked(False)
    launched=[]
    p.engine.launcher=launched.append
    def wait():
        QTest.qWait(60)
        for _ in range(120):
            if not p.busy:
                break
            QTest.qWait(30)
        assert not p.busy
        QTest.qWait(120)
    p.entry.setText("准备开会，打开记事本并写入周会提纲")
    p.new_goal.trigger()
    wait()
    assert p.entry.text().startswith("自主执行：")
    window=dict(handle=1,pid=4,title="新建 - 记事本")
    steps=[dict(state="next",tool="jarvis_open",args=dict(target="记事本"),remaining=["写入周会提纲"]),
           dict(state="next",tool="jarvis_window",args=dict(window="记事本",operation="输入",control="",text="周会提纲"))]
    with patch("jarvis.engines.planning.decide",side_effect=steps),patch("jarvis.tools.windows.windows",return_value=[]),patch("jarvis.tools.windows.select",return_value=window),patch("jarvis.tools.windows.prepare",return_value=("记事本","在新记事本里写入「周会提纲」",lambda:None)):
        p.go.click()
        wait()
        assert p.goal_line.isVisible() and "写入" in p.outlook.text() and not launched
        p.approve.click()
        wait()
        assert launched==["记事本"] and p.progress.isVisible() and p.approve.text()=="确认第 2 步"
        p.grab().save(".runtime/goal-preview.png")
        p.goal_report.trigger()
        wait()
        assert p.confirm.isVisible() and p.engine.pending=="记事本"
        p.decline.click()
        wait()
        assert not p.confirm.isVisible() and not p.engine.plan.goal.active
    p.close()
    print("Goal menu, approval, progress query and cancellation passed")

