from jarvis.ui.desktop import QApplication,Panel,Qt
from jarvis.ui.pet import Pet
from jarvis.core import identity,reminders
from PySide6.QtTest import QTest
from PySide6.QtCore import QPoint
from PySide6.QtGui import QImage,QPainter,QColor
from tempfile import TemporaryDirectory
from unittest.mock import patch
from pathlib import Path

app=QApplication([])
with TemporaryDirectory() as d, patch.object(identity,"PROFILE",Path(d)/"identity.json"),patch.object(reminders,"DB",Path(d)/"db.sqlite3"):
    p=Panel()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    pet=Pet(p)
    pet.setAttribute(Qt.WA_DontShowOnScreen)
    reminders.save_alert("2099-01-01 01:00:00","测试提醒")
    pet.refresh()
    pet.show()
    QTest.qWait(70)
    assert pet.count==1 and not p.isVisible()
    for point in [QPoint(88,76),QPoint(88,176),QPoint(138,176)]:
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtCore import QEvent,QPointF
        pet.mouseMoveEvent(QMouseEvent(QEvent.MouseMove,QPointF(point),QPointF(point),Qt.NoButton,Qt.NoButton,Qt.NoModifier))
        assert not pet.testAttribute(Qt.WA_SetCursor)
    pet.hover=-1
    image=QImage(240,256,QImage.Format_ARGB32)
    image.fill(QColor("#9bb7cc"))
    painter=QPainter(image)
    painter.drawPixmap(32,18,pet.grab())
    painter.end()
    image.save(".runtime/pet-preview.png")
    def click(x):
        QTest.mouseClick(pet,Qt.LeftButton,Qt.NoModifier,QPoint(x,176))
    click(38)
    assert p.isVisible()
    p.fold.click()
    assert not p.isVisible()
    with patch.object(p.talk,"start") as start,patch.object(pet,"bubble"):
        click(88)
        assert start.called and p.call.isChecked()
        click(88)
        assert not p.call.isChecked()
    from jarvis.ui.center import Center
    def inspect_bell(center):
        assert center.tabs.currentWidget() is center.reminder_page
        assert "测试提醒" in center.reminder_page.items.item(0).text()
    click(138)
    inspect_bell(p.center)
    assert p.isVisible() and not p.center.isModal()
    p.center.dismiss.click()
    assert p.center is None
    with patch("jarvis.ui.screen.Region") as region:
        p.select_region()
        assert not pet.isVisible()
        p.region_ready(None)
        assert pet.isVisible()
    p.hide()
    from jarvis.runtime.session import Reply
    with patch.object(pet,"bubble"):
        p.done("chat",Reply("确认？",pending="测试"))
    assert p.isVisible() and p.confirm.isVisible()
    p.close()
    assert not pet.isVisible()
    print("Desktop pet tests passed")

