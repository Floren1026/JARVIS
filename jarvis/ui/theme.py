"""Neutral desktop surfaces and scalable line icons."""
from pathlib import Path
from PySide6.QtWidgets import QComboBox
from PySide6.QtCore import Qt, QRectF, QSize
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

MENU = """
QMenu, QToolTip {background:#ffffff; color:#262626; border:1px solid #dedede;
    padding:6px; font:10pt 'Microsoft YaHei UI'}
QMenu::item {padding:8px 25px 8px 9px; border-radius:6px}
QMenu::item:selected {background:#f1f1f1}
QMenu::item:disabled {color:#a1a1a1}
QMenu::separator {height:1px; background:#ececec; margin:4px 8px}
"""

STYLE = MENU + """
QWidget {font:10pt 'Microsoft YaHei UI';color:#242424;selection-background-color:#d6e6fd;
    selection-color:#171717}
QDialog,#panel {background:#ffffff}
#panel {border:1px solid #dadada;border-radius:18px}
#connection {background:#f7f7f7;border:1px solid #ededed;border-radius:14px}
#hint {color:#696969;font-size:9pt}
#endpoint {color:#242424;font-weight:600}
#rule {background:#eeeeee; border:none}
QPushButton {background:#f3f3f3;border:1px solid transparent;padding:7px 12px;border-radius:9px}
QPushButton:hover {background:#e9e9e9}
QPushButton:focus {border-color:#bcbcbc}
QPushButton:pressed {background:#dfdfdf}
QPushButton#quick {background:white;border-color:#e4e4e4;color:#525252;padding:6px 11px;border-radius:14px;font-size:9pt}
QPushButton#quick:hover {background:#f4f4f4}
QPushButton#brand {background:transparent;color:#202020;font:bold 11pt 'Microsoft YaHei UI';padding:4px}
QPushButton#icon,QPushButton#modelButton,QPushButton#call,QPushButton#close {
    background:transparent;padding:4px 6px;border-radius:8px;color:#535353}
QPushButton#icon:hover,QPushButton#close:hover,QPushButton#modelButton:hover,QPushButton#call:hover,
QPushButton#brand:hover,QPushButton#icon:checked {background:#eeeeee}
QPushButton#close:hover {background:#ffe8e7}
QPushButton#call:checked {background:#dcf4ea;color:#086549}
QPushButton#go,QPushButton#send {background:#232323;color:white;font-weight:600}
QPushButton#send,QPushButton#halt {padding:0;border-radius:17px}
QPushButton#go:hover,QPushButton#send:hover {background:#424242}
QPushButton#go:pressed,QPushButton#send:pressed {background:#101010}
QPushButton#halt {background:#ba3333}
QPushButton#halt:hover {background:#a52b2b}
QPushButton:disabled,QPushButton#go:disabled,QPushButton#call:disabled,QPushButton#modelButton:disabled {color:#aaa}
QPushButton#send:disabled {background:#dedede}\nQPushButton#go:disabled {background:#ececec;color:#777}
QLineEdit,QComboBox,QListWidget,QPlainTextEdit,QDateTimeEdit,QTimeEdit {
    background:white;color:#202020;border:1px solid #dedede;padding:8px;border-radius:9px;
    placeholder-text-color:#898989}
QLineEdit:focus,QComboBox:focus,QPlainTextEdit:focus,QDateTimeEdit:focus,QTimeEdit:focus {border-color:#969696}
#composer {background:white;border:1px solid #dadada;border-radius:20px}
#composer[editing="true"] {border-color:#aaa}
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
QCheckBox::indicator:checked {background:#222;border:1px solid #222;image:url("TICK_PATH")}
QCheckBox::indicator:hover {border-color:#666}
QScrollArea,#log {background:transparent;border:none}
QScrollBar:vertical {width:6px;background:transparent}
QScrollBar::handle:vertical {background:#d9d9d9;border-radius:3px;min-height:20px}
QScrollBar::handle:vertical:hover {background:#bfbfbf}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent}
QTextEdit#outgoing {border:none;background:#f1f1f1;padding:9px 14px;border-radius:16px;font-size:11pt}
QTextEdit#incoming {border:none;background:transparent;padding:3px 0;font-size:11pt}
QListWidget::item {padding:6px;border-radius:7px}
QListWidget::item:selected {background:#eeeeee;color:#191919}
QListWidget#nav {background:#f7f7f7;border:none;border-right:1px solid #ededed;border-radius:0;
    padding:16px 10px;outline:none}
QListWidget#nav::item {padding:6px 9px;margin:2px 0;color:#515151}
QListWidget#nav::item:hover {background:#efefef}
QListWidget#nav::item:selected {background:#e8e8e8;color:#181818}
QLabel#greeting {font:bold 16pt 'Microsoft YaHei UI';color:#202020}
QLabel#pageTitle {font:bold 14pt 'Microsoft YaHei UI';color:#181818}
QStackedWidget QCheckBox {padding:4px 0}
"""

STYLE=STYLE.replace("TICK_PATH",Path(__file__).with_name("tick.svg").as_posix())

# Paths use a 20-unit grid. Render at triple density for fractional Windows scaling.
PATHS = {
    "框选读屏": [[6,3,3,3,3,6],[14,3,17,3,17,6],[3,14,3,17,6,17],[17,14,17,17,14,17],[4,10,16,10]],
    "看图": [[3,14,8,9,12,13,15,10,17,12]],
    "网页控件": [[3,7,17,7],[7,7,7,16]],
    "窗口": [[6,6,6,3,17,3,17,13,14,13],[3,7,13,7,13,17,3,17,3,7]],
    "连续对话": [[x,10-h,x,10+h] for x,h in zip((2,6,10,14,18),(2,5,8,4,2))],
    "说话": [[4,9,4,11,6,14,10,15,14,14,16,11,16,9],[10,15,10,18]],
    "发送": [[10,17,10,3],[4,9,10,3,16,9]],
    "工具": [[3,10,17,10],[10,3,10,17]],
    "新对话": [[10,3,5,3,3,5,3,15,5,17,15,17,17,15,17,10],[8,12,9,9,16,2,18,4,11,11,8,12]],
    "语音设置": [[2,6,5,6],[9,6,18,6],[2,14,11,14],[15,14,18,14]],
    "收起": [[4,7,10,13,16,7]],
    "展开": [[4,13,10,7,16,13]],
    "最小化": [[4,10,16,10]],
    "关闭": [[5,5,15,15],[15,5,5,15]],
    "停止": [],
    "管理": [[3,4,17,4,17,16,3,16,3,4],[8,4,8,16]],
    "权限": [[10,2,17,5,16,12,13,16,10,18,7,16,4,12,3,5,10,2],[7,10,9,12,13,8]],
    "记忆": [[4,3,16,3,16,18,10,14,4,18,4,3]],
    "历史": [[2,4,2,9,7,9],[10,6,10,10,13,12]],
    "任务": [[3,5,5,7,8,3],[11,5,18,5],[3,14,5,16,8,12],[11,14,18,14]],
    "视觉": [[1,10,5,5,10,4,15,5,19,10,15,15,10,16,5,15,1,10]],
    "维护": [[2,4,18,4,18,16,2,16,2,4],[3,10,7,10,9,7,12,13,14,10,17,10]],
    "消息": [[2,4,18,4,18,15,2,15,2,4],[2,5,10,11,18,5]],
    "提醒": [[3,15,5,12,5,8,6,5,10,3,14,5,15,8,15,12,17,15,3,15],[9,18,11,18],[10,2,10,3]],
    "主动服务": [[8,2,10,8,16,10,10,12,8,18,6,12,1,10,6,8,8,2],[16,1,16,6],[14,4,18,4]],
    "自主执行": [[2,5,4,7,7,3],[10,5,18,5],[2,11,4,13,7,9],[10,11,18,11],[10,17,18,17]],
    "执行进度": [[2,10,6,10,9,3,12,17,15,10,18,10]],
    "浏览器": [[2,3,18,3,18,17,2,17,2,3],[2,7,18,7],[5,5,6,5]],
    "技能": [[10,2,18,6,10,10,2,6,10,2],[2,10,10,14,18,10],[2,14,10,18,18,14]],
    "学习": [[1,7,10,3,19,7,10,11,1,7],[5,9,5,14,10,17,15,14,15,9],[18,8,18,14]],
}


def icon(title):
    pix=QPixmap(60,60)
    pix.fill(Qt.transparent)
    p=QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(3,3)
    color=QColor("#ffffff" if title in ("发送","停止") else "#414141")
    p.setPen(QPen(color,1.55,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    for path in PATHS[title]:
        for i in range(0,len(path)-2,2):
            p.drawLine(*path[i:i+4])
    if title in ("看图","网页控件"):
        p.drawRoundedRect(QRectF(2,3,16,14),2,2)
    if title=="看图":
        p.drawEllipse(QRectF(12,6,2,2))
    if title=="说话":
        p.drawRoundedRect(QRectF(7,2,6,10),3,3)
    if title=="停止":
        p.setBrush(color)
        p.drawRoundedRect(QRectF(5,5,10,10),1,1)
    if title=="语音设置":
        for x,y in ((7,6),(13,14)):
            p.drawEllipse(QRectF(x-2,y-2,4,4))
    if title=="历史":
        p.drawArc(QRectF(2,2,16,16),-155*16,325*16)
    if title=="视觉":
        p.drawEllipse(QRectF(7,7,6,6))
    p.end()
    return QIcon(pix)


def decorate(button,title):
    if title in PATHS:
        button.setIcon(icon(title))
        button.setIconSize(QSize(18,18))
    button.setAccessibleName(title)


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
