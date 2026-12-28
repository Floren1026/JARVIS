"""Use a synthetic window and pixels. Never inspect the user's real desktop."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch,Mock
from jarvis.ui.desktop import Panel,QApplication,Qt,Speaker
from jarvis.core import identity,reminders
from jarvis.tools import windows
from PySide6.QtTest import QTest
from PySide6.QtGui import QImage

app=QApplication([])
a=dict(handle=10,pid=20,title="本地文档 A")
b=dict(handle=30,pid=40,title="本地文档 B")
rows=[dict(kind="click",name="测试按钮",id="17")]
with TemporaryDirectory() as d,patch.object(identity,"PROFILE",Path(d)/"identity.json"),patch.object(reminders,"DB",Path(d)/"alerts"), \
     patch.object(windows,"foreground",return_value=a) as foreground,patch.object(windows,"windows",return_value=[a,b]) as listing, \
     patch.object(windows,"automation",return_value=rows) as controls,patch.object(Speaker,"say"):
    identity.Identity().save("jarvis")
    p=Panel()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    p.form.hide()
    h=p.engine
    assert "跟随" in h.turn("查看当前窗口").text and not foreground.called
    p.follow_window.setChecked(True)
    QTest.qWait(120)
    assert p.focus_bar.isVisible() and "本地文档 A" in p.focus_title.text(),p.focus_title.text()
    foreground.return_value=None
    assert "本地文档 A" in h.turn("当前窗口是什么？").text
    assert "测试按钮" in h.turn("查看当前窗口的控件").text and not h.history
    assert h.turn("在当前窗口里点击测试按钮").pending==a["title"]
    foreground.return_value=b
    assert "切换" in h.turn("/yes").text
    assert all(len(call.args)==1 for call in controls.call_args_list)
    p.refresh_focus()
    assert "文档 B" in p.focus_title.text()
    foreground.return_value=None
    assert h.turn("当前窗口点击测试按钮",automatic=True).text=="已向按钮发送点击请求。"
    assert controls.call_args.args==(b,"click") and not h.history
    assert "文档" not in str(h.context.public(h,"刚才")) and not h.profile.sessions()
    print("Window follow, private inspection, guarded click, changed target and role filtering passed")
    image=QImage(160,80,QImage.Format_RGB32)
    image.fill(0xff444444)
    fake=Mock()
    fake.availableGeometry.return_value=p.screen().availableGeometry()
    fake.grabWindow.return_value.toImage.return_value=image
    p.visual=("http://localhost/test","fake","test")
    with patch.object(Panel,"screen",return_value=fake),patch("jarvis.ui.preview.preview",return_value="") as preview, \
            patch("jarvis.engines.vision.ask",return_value="模拟视觉结果") as ask,patch("jarvis.ui.screen.recognize",return_value="本地文字") as ocr:
        p.send("分析当前窗口")
        assert preview.called and not ask.called and fake.grabWindow.call_args.args==(30,)
        p.send("读取当前窗口文字")
        QTest.qWait(200)
        assert ocr.called and not ask.called
        preview.return_value="当前窗口有什么？"
        p.capture_focus(True)
        QTest.qWait(200)
        assert ask.call_count==1 and not h.history
        p.profile.save("agent",["screen"],False,False)
        p.policy_update()
        p.send("读取当前窗口文字")
        assert fake.grabWindow.call_count==3
    p.profile.save("agent",["observe"],False,False)
    p.policy_update()
    assert not h.context.focus.enabled and not p.focus_bar.isVisible() and not p.focus_timer.isActive()
    assert "关闭" in h.turn("查看当前窗口").text
    p.profile.save("agent",[],False,False)
    p.policy_update()
    p.follow_window.setChecked(True)
    p.reset()
    assert not p.follow_window.isChecked() and not h.context.focus.target
    p.close()
    print("On-demand local OCR, preview cancellation, screen permission, revocation and reset passed")

