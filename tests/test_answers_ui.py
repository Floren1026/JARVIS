"""Desktop long answer positioning and voice, no external services."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from jarvis.ui.desktop import Panel,Qt,QApplication,Center,Speaker
from jarvis.core import identity,reminders
from jarvis.core.profile import Profile
from jarvis.tools import actions
from PySide6.QtTest import QTest

app=QApplication([])
with TemporaryDirectory() as d,patch.object(identity,"PROFILE",Path(d)/"identity.json"),patch.object(reminders,"DB",Path(d)/"alerts"),patch.object(Speaker,"say") as speak,patch.object(actions,"open_web") as launch:
    identity.Identity().save("jarvis")
    p=Panel()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    p.form.hide()
    p.voice.setChecked(True)
    p.engine.key="test"
    intro="这里是简短的回答摘要。"
    body=intro+"\n\n"+"\n\n".join(str(i)+"、任务定义与方法\n"+"这一段具体讨论方法间的差异和局限。"*6 for i in range(1,12))
    with patch("jarvis.runtime.answers.complete",return_value=body):
        p.send("帮我介绍一下今年无人机vln相关的研究")
        for _ in range(100):
            QTest.qWait(40)
            if not p.busy:
                break
        assert not p.busy
        label=p.feed.itemAt(p.feed.count()-1).widget()
        bar=p.area.verticalScrollBar()
        # Layout and the delayed reveal run on different event-loop ticks.
        for _ in range(80):
            QTest.qWait(25)
            if bar.maximum()>0 and label.height()>p.area.height() and abs(bar.value()-label.y())<16:
                break
        assert label.text().startswith(body) and label.height()>p.area.height()
        assert bar.value()<bar.maximum() and abs(bar.value()-label.y())<16,(bar.value(),bar.maximum(),label.y())
        assert intro in speak.call_args.args[0] and len(speak.call_args.args[0])<270
        assert not p.confirm.isVisible() and not launch.called
    c=Center(p)
    c.setAttribute(Qt.WA_DontShowOnScreen)
    assert not c.paper_lookup.isChecked()
    c.paper_lookup.setChecked(True)
    c.apply()
    assert Profile(Path(d)).paper_lookup
    c.reject()
    p.close()
print("Long answer starts at its opening, TTS preview and opt-in UI passed")
