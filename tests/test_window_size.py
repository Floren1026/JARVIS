"""Window work-area, resize, reopen and nonmodal UI regression tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from jarvis.ui.desktop import Panel,QApplication
from PySide6.QtCore import Qt,QPoint,QSize,QSettings
from PySide6.QtTest import QTest
from jarvis.ui.pet import Pet
from jarvis.ui.geometry import constrain
from jarvis.core import identity,reminders

app=QApplication([])
app.setQuitOnLastWindowClosed(False)
with TemporaryDirectory() as d,patch.object(identity,"PROFILE",Path(d)/"identity.json"),patch.object(reminders,"DB",Path(d)/"alerts"),patch("jarvis.ui.pet.QSettings",return_value=QSettings(d+"/position.ini",QSettings.IniFormat)):
    identity.Identity().save("JARVIS")
    def panel():
        p=Panel()
        p.setAttribute(Qt.WA_DontShowOnScreen)
        p.form.setAttribute(Qt.WA_DontShowOnScreen)
        p.show()
        QTest.qWait(80)
        return p
    p=panel()
    area=p.screen().availableGeometry()
    print("work",area,"initial",p.size(),flush=True)
    assert area.contains(p.frameGeometry()),p.frameGeometry()
    p.manage_profile(show_reminders=True)
    c=p.center
    QTest.qWait(100)
    assert c is not None and c.isVisible() and not c.isModal() and app.activeModalWidget() is None
    print("center",c.frameGeometry(),c.minimumSize(),c.reminder_page.size(),flush=True)
    assert area.contains(c.frameGeometry()),c.frameGeometry()
    c.move(area.left()-150,area.top()-350)
    p.manage_profile()
    assert p.center is c and area.contains(c.frameGeometry())
    c.resize(565,376)
    QTest.qWait(60)
    for i in range(c.tabs.count()):
        c.nav.setCurrentRow(i)
        QTest.qWait(20)
        assert c.rect().contains(c.dismiss.mapTo(c,c.dismiss.rect().center()))
        assert c.rect().contains(c.close_button.mapTo(c,c.close_button.rect().center()))
    c.tabs.setCurrentWidget(c.reminder_page)
    c.grab().save(".runtime/compact-center-preview.png")
    saved=c.size()
    assert saved.height()<=390,saved
    p.entry.setText("现在几点了？")
    p.go.click()
    for _ in range(100):
        QTest.qWait(20)
        if not p.busy:
            break
    assert c.isVisible() and not p.busy and not p.entry.text()
    QTest.mouseClick(c.dismiss,Qt.LeftButton)
    assert p.center is None
    p.manage_profile()
    QTest.qWait(60)
    assert p.center.size()==saved,(saved,p.center.size())
    QTest.keyClick(p.center,Qt.Key_Escape)
    assert p.center is None
    p.manage_profile()
    p.center.close_button.click()
    assert p.center is None
    p.settings()
    assert not p.form.isModal()
    p.form.resize(412,352)
    QTest.qWait(50)
    connection_size=p.form.size()
    assert p.form.cancel.isVisible() and area.contains(p.form.frameGeometry()),p.form.frameGeometry()
    p.form.reject()
    p.settings()
    assert p.form.size()==connection_size
    p.form.reject()
    import threading
    ready=threading.Event()
    finish=threading.Event()
    def wait_for_probe(*args):
        ready.set()
        finish.wait(3)
    with patch("jarvis.ui.desktop.direct",side_effect=wait_for_probe):
        p.settings()
        old=p.engine
        p.key.setText("fake")
        p.form.verify.click()
        assert ready.wait(2) and p.busy
        p.form.close()
        assert not p.busy and not p.form.isVisible() and p.entry.isEnabled()
        finish.set()
        QTest.qWait(180)
        assert p.engine is old and not p.busy

    p.move(area.left()+15,area.top()+10)
    p.resize(584,490)
    p.message("长消息需要跟随窗口宽度换行。"*35)
    p.message("https://example.org/"+"a"*160,True)
    QTest.qWait(90)
    msg=p.feed.itemAt(p.feed.count()-2).widget()
    old_width,old_height=msg.width(),msg.height()
    p.resize(408,465)
    QTest.qWait(130)
    assert msg.width()<old_width and msg.height()>old_height
    assert p.area.horizontalScrollBar().maximum()==0
    assert p.grip.isVisible()
    size=p.size()
    p.collapse()
    p.expand()
    assert p.size()==size,(size,p.size())
    p.send("现在几点了？")
    QTest.qWait(150)
    assert p.size()==size
    p.grab().save(".runtime/compact-chat-preview.png")
    pet=Pet(p)
    pet.setAttribute(Qt.WA_DontShowOnScreen)
    pet.show()
    for scale in (60,75,100,150,200):
        pet.set_scale(scale)
        assert pet.width()==round(176*scale/100)
        assert any(s.availableGeometry().contains(pet.frameGeometry()) for s in app.screens()),pet.frameGeometry()
        for n,x in enumerate([38,88,138]):
            assert pet.hit(QPoint(round(x*scale/100),round(176*scale/100)))==n
    pet.set_scale(150)
    pet.grab().save(".runtime/large-pet-preview.png")
    QTest.qWait(240)
    pet.hide()
    p.hide()
    p2=panel()
    pet2=Pet(p2)
    pet2.setAttribute(Qt.WA_DontShowOnScreen)
    assert p2.size()==size,(p2.size(),size)
    assert pet2.scale_percent==150
    p2.manage_profile()
    assert p2.center.size()==saved
    p2.settings()
    assert p2.form.size()==connection_size
    p2.restore_sizes()
    assert p2.width()==464 and pet2.scale_percent==100
    p2.form.close()
    p2.center.close()
    p2.close()
    p.close()
    print("Work area, offscreen recovery, nonmodal chat, close controls, resize, scaled pet targets and size persistence passed")

