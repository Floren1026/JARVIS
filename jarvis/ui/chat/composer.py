"""Auto-growing plain-text input for chat and voice transcripts."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit
from PySide6.QtGui import QTextCursor


class ComposerInput(QPlainTextEdit):
    returnPressed = Signal()

    def __init__(self, parent):
        super().__init__(parent, objectName="entry")
        self.composing = False
        self.setTabChangesFocus(True)
        self.setAccessibleName("输入消息")
        self.setPlaceholderText("输入消息或操作指令")
        self.setToolTip("Enter 发送，Shift+Enter 换行，Ctrl+M 说话")
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.document().setDocumentMargin(3)
        self.document().documentLayout().documentSizeChanged.connect(self.fit)
        self.fit()

    def fit(self, *_):
        rows = max(1, min(5, self.document().lineCount()))
        self.setFixedHeight(self.fontMetrics().lineSpacing() * rows + 12)

    def text(self):
        return self.toPlainText()

    def setText(self, value):
        self.setPlainText(value)
        self.moveCursor(QTextCursor.End)

    def setPlaceholderText(self, text):
        self._hint = text
        super().setPlaceholderText("" if self.composing else text)

    def inputMethodEvent(self, event):
        # Preedit text is drawn by Windows before it exists in the document.
        self.composing = bool(event.preeditString())
        super().setPlaceholderText("" if self.composing else self._hint)
        super().inputMethodEvent(event)
        self.viewport().update()

    def keyPressEvent(self, event):
        if self.composing:
            return super().keyPressEvent(event)
        if (
            event.key() in (Qt.Key_Return, Qt.Key_Enter)
            and not event.modifiers() & Qt.ShiftModifier
        ):
            if not self.isReadOnly():
                self.returnPressed.emit()
            return
        super().keyPressEvent(event)

    def highlight(self, active):
        frame = self.parentWidget()
        frame.setProperty("editing", active)
        frame.style().unpolish(frame)
        frame.style().polish(frame)
        frame.update()

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.highlight(True)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.composing = False
        super().setPlaceholderText(self._hint)
        self.highlight(False)


class MessageText(QTextEdit):
    """Read-only plain text with a document-sized viewport, including long URLs."""

    def __init__(self, parent, text, user):
        super().__init__(parent)
        self.setObjectName("outgoing" if user else "incoming")
        self.setReadOnly(True)
        self.setFocusPolicy(Qt.ClickFocus)
        self.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.document().setDocumentMargin(0)
        self.ensurePolished()
        self.user = user
        self.natural = (
            max(
                (self.fontMetrics().horizontalAdvance(line) for line in text.splitlines()),
                default=0,
            )
            + 32
            if user
            else 0
        )
        self.setPlainText(text)
        self.document().documentLayout().documentSizeChanged.connect(self.fit)
        self.reflow(parent.window().width())

    def reflow(self, panel_width):
        width = max(100, panel_width - 64)
        if self.user:
            width = min(int(width * 0.86), max(48, self.natural))
        self.setFixedWidth(width)
        self.document().setTextWidth(width - (28 if self.user else 0))
        self.fit()

    def fit(self, *_):
        padding = 18 if self.objectName() == "outgoing" else 6
        self.setFixedHeight(int(self.document().size().height() + 0.99) + padding + 2)

    def text(self):
        return self.toPlainText()

    def wheelEvent(self, event):
        event.ignore()
