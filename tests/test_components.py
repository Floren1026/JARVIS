"""Exercise responsive layouts and render screenshots with disposable data only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from jarvis.core import identity, reminders
from jarvis.ui.desktop import QApplication, Center, Panel, Qt
from jarvis.ui.components.controls import Segments
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton


def snapshot(widget, name):
    QTest.qWait(100)
    assert widget.grab().save(f".runtime/ui-{name}.png")


app = QApplication([])
with TemporaryDirectory() as d, patch.object(
    identity, "PROFILE", Path(d) / "identity.json"
), patch.object(reminders, "DB", Path(d) / "reminders.sqlite3"):
    identity.Identity().save("JARVIS")
    p = Panel()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.resize(475, 600)
    p.show()
    snapshot(p, "chat")
    p.resize(390, 410)
    snapshot(p, "small")
    assert p.width() == 390, p.width()
    assert p.starters.actions.isVisible()
    quick = p.starters.actions.findChildren(QPushButton)
    assert len(quick) == 3
    with patch.object(p.engine, "turn", wraps=p.engine.turn):
        QTest.mouseClick(quick[1], Qt.LeftButton)
        QTest.qWait(400)
        assert not p.starters.isVisible()
    panel = Center(p)
    panel.setAttribute(Qt.WA_DontShowOnScreen)
    panel.resize(746, 610)
    panel.show()
    page = panel.reminder_page
    panel.tabs.setCurrentWidget(page)
    assert isinstance(page.filter, Segments)
    reminders.save_alert("2099-06-18 14:00:00", "准备设计评审材料", "weekly")
    page.refresh()
    page.due.setDateTime(page.due.dateTime().fromString("2099-06-18 14:00", "yyyy-MM-dd HH:mm"))
    snapshot(panel, "center")
    changes = []
    page.filter.currentIndexChanged.connect(changes.append)
    for i in (1, 1, 2, 0):
        QTest.mouseClick(page.filter.group.button(i), Qt.LeftButton)
        assert page.filter.currentIndex() == i
    assert changes == [1, 2, 0]
    assert "准备设计评审材料" in page.items.item(0).text()
    panel.close()
    p.close()
print("Responsive chat and reminder segments passed")
