from jarvis.ui.desktop import QApplication, Panel, Center, Qt
from jarvis.ui.pet import Pet
from jarvis.core import identity, reminders
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PySide6.QtWidgets import QMessageBox
from PySide6.QtTest import QTest
from datetime import datetime,timedelta

app=QApplication([])
with TemporaryDirectory() as folder, patch.object(identity,"PROFILE",Path(folder)/"identity.json"),patch.object(reminders,"DB",Path(folder)/"alerts"):
    identity.Identity().save("JARVIS")
    p=Panel()
    pet=Pet(p)
    c=Center(p)
    p.center=c
    c.setAttribute(Qt.WA_DontShowOnScreen)
    c.show()
    page=c.reminder_page
    c.tabs.setCurrentWidget(page)
    page.title.setText("喝水，站起来活动一下")
    page.rule.setCurrentIndex(1)
    page.add.click()
    assert pet.count==1 and reminders.entries()[0][3]=="daily"
    due=datetime.fromisoformat(reminders.entries()[0][1])
    reminders.save_alert((due+timedelta(hours=2)).strftime(reminders.STAMP),"整理本周进展","weekly")
    reminders.save_alert((due+timedelta(hours=1)).strftime(reminders.STAMP),"和团队确认会议议程")
    page.refresh()
    QTest.qWait(100)
    c.grab().save(".runtime/reminders-preview.png")
    with patch.object(QMessageBox,"question",return_value=QMessageBox.No):
        page.action.click()
    assert len(reminders.entries())==3
    with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
        page.action.click()
    assert pet.count==2
    page.filter.setCurrentIndex(2)
    page.action.click()
    assert pet.count==3 and page.filter.currentIndex()==0
    with patch("datetime.datetime",wraps=datetime) as clock,patch.object(p.tts,"active",return_value=False),patch.object(p.tts,"say"),patch.object(p,"message") as msg:
        clock.now.return_value=due+timedelta(minutes=1)
        p.check_alert()
        assert msg.called and p.engine.recent_alert[0]=="喝水，站起来活动一下"
        assert p.engine.turn("十分钟后再提醒我").pending=="喝水，站起来活动一下"
        p.engine.turn("/no")
    page.filter.setCurrentIndex(1)
    assert "喝水" in page.items.item(0).text()
    c.checks["alert"].setChecked(False)
    c.apply()
    assert not page.add.isEnabled() and not page.action.isEnabled()
    c.close()
    p.center=None
    p.close()
    print("Reminder panel and badge passed")
