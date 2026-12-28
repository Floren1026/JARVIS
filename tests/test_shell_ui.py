"""Minimal shell interactions on a disposable profile, without a live API."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from jarvis.ui.desktop import Panel, QApplication, Qt, Center
from jarvis.core import reminders, identity
from PySide6.QtTest import QTest

app=QApplication([])
with TemporaryDirectory() as d,patch.object(identity,"PROFILE",Path(d)/"identity.json"),patch.object(reminders,"DB",Path(d)/"alerts"):
    identity.Identity().save("JARVIS")
    p=Panel()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    QTest.qWait(80)
    assert p.starters.isVisible() and p.form.isHidden()
    p.setup.click()
    assert p.form.isVisible()
    p.sound_button.click()
    assert p.form.isHidden() and p.sound.isVisible()
    p.output.setCurrentIndex(1)
    assert p.tts.online
    p.output.setCurrentIndex(0)
    p.voice.setChecked(False)
    p.sound_button.click()
    p.entry.setFocus()
    QTest.qWait(60)
    height=p.entry.height()
    p.entry.setText("明天上午")
    QTest.keyClick(p.entry,Qt.Key_Return,Qt.ShiftModifier)
    p.entry.insertPlainText("下午")
    QTest.qWait(80)
    assert p.entry.text()=="明天上午\n下午" and p.entry.height()>height,(p.entry.text(),height,p.entry.height())
    assert not p.busy
    p.entry.setText("现在几点了？")
    QTest.keyClick(p.entry,Qt.Key_Return)
    for _ in range(80):
        QTest.qWait(30)
        if not p.busy:
            break
    assert "点" in p.feed.itemAt(3).widget().text()
    assert not p.starters.isVisible() and not p.entry.text()
    with patch.object(p,"send") as send:
        p.window_list.trigger()
        QTest.qWait(50)
        send.assert_called_once_with("查看窗口")
    p.message("会议提纲要点"*20+"\n"+"https://example.org/"+"sample"*20,True)
    QTest.qWait(120)
    msg=p.feed.itemAt(p.feed.count()-1).widget()
    assert msg.verticalScrollBar().maximum()==0 and msg.horizontalScrollBar().maximum()==0
    assert msg.viewport().height()>=int(msg.document().size().height())
    p.lock(True)
    assert p.halt.isVisible() and not p.go.isVisible() and not p.tools.isEnabled()
    p.lock(False)
    p.reset()
    assert p.starters.isVisible()
    c=Center(p)
    c.setAttribute(Qt.WA_DontShowOnScreen)
    c.show()
    for i in range(c.nav.count()):
        c.nav.setCurrentRow(i)
        assert c.tabs.currentIndex()==i
    c.tabs.setCurrentWidget(c.reminder_page)
    assert c.page_title.text()=="提醒" and c.nav.currentItem().text()=="提醒"
    c.close()
    p.close()
    print("Composer, shortcuts, voice options and navigation passed")
