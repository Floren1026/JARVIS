from jarvis.ui.desktop import Panel, Center, Qt, QApplication
from jarvis.core import identity,reminders,proactive
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from datetime import datetime,timedelta
from PySide6.QtTest import QTest

app=QApplication([])
with TemporaryDirectory() as folder,patch.object(reminders,"DB",Path(folder)/"alerts"),patch.object(identity,"PROFILE",Path(folder)/"identity.json"):
    identity.Identity().save("JARVIS")
    p=Panel()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    p.engine.turn("以后叫我小杨")
    p.engine.turn("以后用中文回答")
    p.engine.turn("以后回答简洁一点")
    p.engine.turn("记住我最近在做个人智能助手")
    p.engine.turn("记住我喜欢周末骑行")
    c=Center(p)
    c.setAttribute(Qt.WA_DontShowOnScreen)
    c.show()
    c.tabs.setCurrentIndex(1)
    assert c.notes.count()==5
    c.notes.setCurrentRow(0)
    c.note.setText("个人智能助手的语音交互")
    c.save_note.click()
    assert "语音交互" in p.profile.preference("focus")
    def shot(name):
        QTest.qWait(100)
        c.grab().save(".runtime/"+name+"-preview.png")
    shot("memory")
    c.tabs.setCurrentWidget(c.service)
    page=c.service
    page.daily.setChecked(True)
    page.lead.setCurrentIndex(page.lead.findData(15))
    page.voice.setChecked(True)
    page.save.click()
    assert proactive.settings(p.profile).lead==15
    now=datetime.now().replace(hour=8,minute=30,second=0,microsecond=0)+timedelta(days=1)
    reminders.save_alert((now+timedelta(minutes=30)).strftime(reminders.STAMP),"参加项目例会")
    reminders.save_alert((now+timedelta(hours=5)).strftime(reminders.STAMP),"检查语音识别效果")
    with patch("jarvis.ui.pages.proactive.datetime") as clock:
        clock.now.return_value=now
        page.preview()
    shot("service")
    c.close()
    p.key.clearFocus()
    with patch("datetime.datetime",wraps=datetime) as clock, patch.object(p.tts,"active",return_value=False),patch.object(p.tts,"voice",object()),patch.object(p.tts,"say") as say:
        clock.now.return_value=now
        p.entry.setText("正在输入")
        p.check_service()
        say.assert_not_called()
        p.entry.clear()
        p.check_service()
        assert say.call_count==1 and say.call_args.kwargs["private"]
        p.check_service()
        assert say.call_count==1
    p.close()
    print("Memory editor and proactive panel passed")
