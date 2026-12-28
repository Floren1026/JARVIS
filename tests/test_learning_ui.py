from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from jarvis.ui.desktop import QApplication,Qt,Panel,Center
from jarvis.core import identity,reminders
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

app=QApplication([])
with TemporaryDirectory() as d,patch.object(identity,"PROFILE",Path(d)/"identity.json"),patch.object(reminders,"DB",Path(d)/"alerts"):
    identity.Identity().save("JARVIS")
    p=Panel()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    c=Center(p)
    c.setAttribute(Qt.WA_DontShowOnScreen)
    c.show()
    page=c.learning
    c.tabs.setCurrentWidget(page)
    assert not page.switch.isChecked() and not page.accept.isEnabled()
    page.switch.click()
    for category,value in (("style","先说结论"),("browser","Chrome")):
        for i in range(3):
            p.profile.learner.observe((category,value),str(i))
    p.profile.learner.observe(("language","中文"),"1")
    page.refresh()
    QTest.qWait(150)
    c.grab().save(".runtime/learning-preview.png")
    assert page.list.count()==2 and page.accept.isEnabled()
    page.accept.click()
    assert p.profile.preference("browser")=="Chrome" and c.notes.count()==1
    page.dismiss.click()
    assert not page.dismiss.isEnabled() and not p.profile.learner.review()[0]
    with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
        page.switch.click()
    assert not p.profile.learner.enabled()
    assert p.profile.preference("browser")=="Chrome"
    c.close()
    p.close()
    print("Learning page passed")

