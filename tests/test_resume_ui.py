from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from jarvis.ui.desktop import Panel, QApplication, Qt
from jarvis.core import identity,reminders
from jarvis.tools import MissingTarget
from PySide6.QtTest import QTest

app=QApplication([])
with TemporaryDirectory() as d,patch.object(identity,"PROFILE",Path(d)/"identity.json"),patch.object(reminders,"DB",Path(d)/"alerts"):
    identity.Identity().save("JARVIS")
    p=Panel()
    p.profile.save("agent",[],False,False,confirm_actions=True)
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    p.voice.setChecked(False)
    visits=[]
    def wait():
        QTest.qWait(50)
        for _ in range(120):
            if not p.busy:
                break
            QTest.qWait(30)
        assert not p.busy
        QTest.qWait(120)
    steps=[("B站","在 B 站搜索「Agent Harness 教程」",lambda:visits.append("search") or "已打开搜索页。"),
           MissingTarget("未读到视频列表，请检查当前页面。"),
           ("test","播放《Agent Harness 实战教程》（昨天，约 21,000 次播放）",lambda:visits.append("play"))]
    with patch.object(p.engine.browser,"prepare",side_effect=steps),patch.object(p.engine.browser,"checkpoint",return_value=(1,"test")):
        p.send("jarvis，帮我打开 B 站，找一个最近发布的、播放量比较高的 Agent Harness 教程，直接播放给我看。")
        wait()
        assert p.approve.text()=="确认第 1 步"
        p.approve.click()
        wait()
        assert p.approve.text()=="继续执行" and p.confirm.isVisible() and not p.engine.pending
        p.grab().save(".runtime/resume-preview.png")
        p.approve.click()
        wait()
        assert p.approve.text()=="确认第 2 步" and p.engine.pending=="test"
        assert visits==["search"]
        p.decline.click()
        wait()
        assert not p.confirm.isVisible() and visits==["search"]
    p.close()
    print("Resume button rechecks the same step, asks again, and allows cancellation")

