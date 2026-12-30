"""Small controls shared by chat and settings. No assistant or storage dependencies."""
from PySide6.QtCore import QEasingCurve, Qt, QVariantAnimation, Signal
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QPushButton,
    QStyle,
    QStyleOptionButton,
    QStylePainter,
)


class PressButton(QPushButton):
    """Scale the painted face only, leaving layout and pointer hit area stable."""

    def __init__(self, text="", parent=None, **kwargs):
        super().__init__(text, parent, **kwargs)
        self.setAutoDefault(False)
        self._scale = 1.0
        self._motion = QVariantAnimation(self)
        self._motion.valueChanged.connect(self._frame)
        self.pressed.connect(lambda: self._animate(True))
        self.released.connect(lambda: self._animate(False))

    def _frame(self, value):
        self._scale = value
        self.update()

    def _animate(self, pressed):
        self._motion.stop()
        if not QApplication.isEffectEnabled(Qt.UI_AnimateCombo):
            self._frame(1.0)
            return
        self._motion.setDuration(75 if pressed else 185)
        self._motion.setStartValue(self._scale)
        self._motion.setEndValue(0.95 if pressed else 1.0)
        self._motion.setEasingCurve(QEasingCurve.OutCubic if pressed else QEasingCurve.OutBack)
        self._motion.start()

    def paintEvent(self, event):
        if self._scale == 1.0 or not self.isEnabled():
            return super().paintEvent(event)
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        painter = QStylePainter(self)
        painter.translate(self.rect().center())
        painter.scale(self._scale, self._scale)
        painter.translate(-self.rect().center())
        painter.drawControl(QStyle.CE_PushButton, opt)
        painter.end()


class Segments(QFrame):
    """A single-selection control with stable integer IDs and keyboard navigation."""

    currentIndexChanged = Signal(int)

    def __init__(self, choices, label):
        super().__init__(objectName="segments")
        self.setAccessibleName(label)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(2)
        self.group = QButtonGroup(self)
        for index, text in enumerate(choices):
            button = PressButton(text, objectName="segment")
            button.setAccessibleName(text)
            button.setCheckable(True)
            self.group.addButton(button, index)
            layout.addWidget(button, 1)
        self.setCurrentIndex(0)
        self.group.idToggled.connect(self._changed)

    def _changed(self, index, checked):
        if checked:
            self.currentIndexChanged.emit(index)

    def currentIndex(self):
        return self.group.checkedId()

    def setCurrentIndex(self, index):
        button = self.group.button(index)
        if button is None:
            raise IndexError(index)
        button.setChecked(True)
