"""Neutral desktop surfaces and scalable line icons."""
from pathlib import Path
from PySide6.QtWidgets import QComboBox
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPen

MENU = """
QMenu, QToolTip {background:#ffffff; color:#172331; border:1px solid #dce1e6;
    padding:6px; font:10pt 'Microsoft YaHei UI'}
QMenu::item {padding:8px 25px 8px 9px; border-radius:6px}
QMenu::item:selected {background:#eaf4ff}
QMenu::item:disabled {color:#a1a1a1}
QMenu::separator {height:1px; background:#ececec; margin:4px 8px}
"""

STYLE = MENU + """
QWidget {font:10pt 'Microsoft YaHei UI';color:#172331;selection-background-color:#c9e7ff;
    selection-color:#171717}
QDialog,#panel {background:#ffffff}
#panel {border:1px solid #d7dde3;border-radius:22px;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #ffffff,stop:1 #f4f6f8)}
#connection {background:#f4f6f8;border:1px solid #ededed;border-radius:14px}
#hint {color:#586777;font-size:9pt}
#endpoint {color:#172331;font-weight:600}
#rule {background:#e3e7eb; border:none}
QPushButton {background:#f0f3f6;border:1px solid transparent;padding:7px 12px;border-radius:9px}
QPushButton:hover {background:#e5edf6}
QPushButton:focus {border-color:#bcbcbc}
QPushButton:pressed {background:#d4e2f3}
QPushButton#quick {background:white;border-color:#dce4eb;color:#26405b;padding:8px 9px;border-radius:16px;font-size:9pt}
QPushButton#quick:hover {background:#eef7ff;border-color:#9ac9ef}
QPushButton#brand {background:transparent;color:#202020;font:bold 11pt 'Microsoft YaHei UI';padding:4px}
QPushButton#icon,QPushButton#modelButton,QPushButton#call,QPushButton#close {
    background:transparent;padding:4px 6px;border-radius:8px;color:#535353}
QPushButton#icon:hover,QPushButton#close:hover,QPushButton#modelButton:hover,QPushButton#call:hover,
QPushButton#brand:hover,QPushButton#icon:checked {background:#eaf2fa}
QPushButton#close:hover {background:#ffe8e7}
QPushButton#call:checked {background:#dcf4ea;color:#086549}
QPushButton#go,QPushButton#send {background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #1c9aff,stop:1 #0075db);border:1px solid #1388ed;color:white;font-weight:600;border-radius:14px}
QPushButton#send,QPushButton#halt {padding:0;border-radius:17px}
QPushButton#go:hover,QPushButton#send:hover {background:#087cda}
QPushButton#go:pressed,QPushButton#send:pressed {background:#0064b7}
QPushButton#halt {background:#ba3333}
QPushButton#halt:hover {background:#a52b2b}
QPushButton:disabled,QPushButton#go:disabled,QPushButton#call:disabled,QPushButton#modelButton:disabled {color:#aaa}
QPushButton#send:disabled {background:#dce1e6}\nQPushButton#go:disabled {background:#ececec;color:#777}
QLineEdit,QComboBox,QListWidget,QPlainTextEdit,QDateTimeEdit,QTimeEdit {
    background:white;color:#202020;border:1px solid #dce1e6;padding:8px;border-radius:9px;
    placeholder-text-color:#74808a}
QLineEdit:focus,QComboBox:focus,QPlainTextEdit:focus,QDateTimeEdit:focus,QTimeEdit:focus {border-color:#359cea}
#composer {background:white;border:1px solid #d7dde3;border-radius:20px}
#composer[editing="true"] {border-color:#59aaff}
QPushButton#mode, QPushButton#modelButton {background:#ecf4fd;color:#155b96;padding:5px 8px;border-radius:12px}
QPushButton#mode:hover,QPushButton#modelButton:hover {background:#daeaff}
QPushButton#call {background:#f0f3f6;border-radius:13px}
QPushButton#call:checked {background:#d9f6e7;color:#09603f}
QLabel#status {font:9pt 'Microsoft YaHei UI';color:#556b7d;padding:1px}
QFrame#segments {background:#e9edf1;border-radius:14px}
QPushButton#segment {background:transparent;color:#516578;border-radius:11px;padding:6px 4px}
QPushButton#segment:hover {background:#f5f8fa}
QPushButton#segment:checked {background:#ffffff;color:#0669be;border-color:#dde4ed;font-weight:600}
QPushButton#segment:focus,QPushButton#quick:focus,QPushButton#modelButton:focus {border-color:#59aaff}
QPushButton#send:disabled {border-color:transparent}
QPushButton#go:disabled {border-color:#e4e8ec}

QPlainTextEdit#entry,QPlainTextEdit#entry:focus {background:transparent;border:none;padding:0;font-size:11pt}
QComboBox {padding-right:28px}
QComboBox::drop-down,QDateTimeEdit::drop-down {width:24px;border:none}
QComboBox::down-arrow {image:none}
QCalendarWidget QWidget {background:white;color:#202020}
QCalendarWidget QToolButton {color:#333}
QComboBox QAbstractItemView {background:white;color:#222;selection-background-color:#eeeeee;
    selection-color:#222;border:1px solid #ddd;outline:none}
QCheckBox {spacing:7px}
QCheckBox:disabled {color:#aaa}
QCheckBox::indicator {width:14px;height:14px;border-radius:5px;border:1px solid #bababa;background:white}
QCheckBox::indicator:checked {background:#0986ed;border:1px solid #0986ed;image:url("TICK_PATH")}
QCheckBox::indicator:hover {border-color:#666}
QScrollArea,#log {background:transparent;border:none}
QScrollBar:vertical {width:6px;background:transparent}
QScrollBar::handle:vertical {background:#d9d9d9;border-radius:3px;min-height:20px}
QScrollBar::handle:vertical:hover {background:#bfbfbf}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent}
QTextEdit#outgoing {border:none;background:#eaf4ff;padding:9px 14px;border-radius:16px;font-size:11pt}
QTextEdit#incoming {border:none;background:transparent;padding:3px 0;font-size:11pt}
QListWidget::item {padding:6px;border-radius:7px}
QListWidget::item:selected {background:#e4f2ff;color:#074d86}
QListWidget#nav {background:#f4f6f8;border:none;border-right:1px solid #ededed;border-radius:0;
    padding:16px 10px;outline:none}
QListWidget#nav::item {padding:5px 9px;margin:1px 0;color:#515151}
QListWidget#nav::item:hover {background:#efefef}
QListWidget#nav::item:selected {background:#ddebfb;color:#075ea4;font-weight:600}
QLabel#greeting {font:bold 17pt 'Microsoft YaHei UI';color:#172435}
QLabel#pageTitle {font:bold 14pt 'Microsoft YaHei UI';color:#181818}
QStackedWidget QCheckBox {padding:4px 0}
"""

STYLE=STYLE.replace("TICK_PATH",Path(__file__).with_name("tick.svg").as_posix())

class Selector(QComboBox):
    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#666" if self.isEnabled() else "#aaa"),1.5,Qt.SolidLine,Qt.RoundCap))
        x,y=self.width()-16,self.height()//2
        p.drawLine(x-4,y-2,x,y+2)
        p.drawLine(x,y+2,x+4,y-2)
        p.end()
