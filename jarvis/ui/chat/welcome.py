"""Chat empty state with the same local command path as typed requests."""
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from jarvis.ui.components.controls import PressButton
from jarvis.ui.components.icons import icon
from jarvis.ui.orb import sprite


class WelcomeView(QWidget):
    def __init__(self, send):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 0, 4, 0)
        layout.setSpacing(8)
        layout.addStretch(4)
        self.logo = QLabel()
        self.logo.setPixmap(
            QPixmap.fromImage(sprite(0, "idle")).scaled(
                88, 84, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        )
        layout.addWidget(self.logo, 0, Qt.AlignCenter)
        self.title = QLabel(objectName="greeting")
        self.hint = QLabel(objectName="hint")
        for label in (self.title, self.hint):
            label.setAlignment(Qt.AlignCenter)
            label.setTextFormat(Qt.PlainText)
            label.setWordWrap(True)
            layout.addWidget(label)
        self.actions = QWidget()
        actions = QHBoxLayout(self.actions)
        actions.setContentsMargins(0, 10, 0, 0)
        actions.setSpacing(7)
        actions.addStretch()
        for command, glyph in (("今日简报", "主动服务"), ("查看提醒", "提醒"), ("查看记忆", "记忆")):
            button = PressButton(command, objectName="quick")
            button.setAccessibleName(command)
            button.setIcon(icon(glyph, "#0876d7"))
            button.setIconSize(QSize(16, 16))
            button.clicked.connect(lambda checked=False, text=command: send(text))
            actions.addWidget(button)
        actions.addStretch()
        layout.addWidget(self.actions)
        layout.addStretch(5)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.logo.setVisible(self.height() >= 244)
