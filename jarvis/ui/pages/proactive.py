"""User-controlled local notices."""
import sqlite3
from datetime import datetime
from PySide6.QtCore import QTime
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QLabel,QCheckBox,
                               QTimeEdit,QPushButton,QPlainTextEdit)
from jarvis.core import proactive
from jarvis.ui.theme import Selector


class ProactivePage(QWidget):
    def __init__(self,profile):
        super().__init__()
        self.db=profile
        prefs=proactive.settings(profile)
        layout=QVBoxLayout(self)
        layout.setSpacing(8)

        def line(label,widget):
            row=QHBoxLayout()
            row.addWidget(label)
            row.addStretch()
            row.addWidget(widget)
            layout.addLayout(row)

        def clock(value):
            w=QTimeEdit(QTime.fromString(value,"HH:mm"))
            w.setDisplayFormat("HH:mm")
            w.setButtonSymbols(QTimeEdit.NoButtons)
            w.setToolTip("点选小时或分钟，直接输入数字或按上下方向键调整")
            w.setFixedWidth(91)
            return w

        layout.setContentsMargins(0,8,0,0)
        self.daily=QCheckBox("每天推送今日简报")
        self.daily.setChecked(prefs.daily)
        self.at=clock(prefs.at)
        line(self.daily,self.at)
        self.lead=Selector()
        for n in (0,5,10,15,30,60):
            self.lead.addItem(f"提前 {n} 分钟" if n else "关闭",n)
        self.lead.setCurrentIndex(self.lead.findData(prefs.lead))
        line(QLabel("在原定提醒前再通知一次"),self.lead)
        self.start=clock(prefs.quiet_start)
        self.end=clock(prefs.quiet_end)
        quiet=QHBoxLayout()
        quiet.addWidget(QLabel("免打扰时段"))
        quiet.addStretch()
        quiet.addWidget(self.start)
        quiet.addWidget(QLabel("至"))
        quiet.addWidget(self.end)
        layout.addLayout(quiet)
        self.voice=QCheckBox("同时使用本机语音播报主动通知")
        self.voice.setChecked(prefs.speak)
        self.pause=QCheckBox("今天暂停主动通知")
        self.pause.setChecked(prefs.paused_date==datetime.now().date().isoformat())
        options=QHBoxLayout()
        self.voice.setText("使用本机语音播报")
        options.addWidget(self.voice)
        options.addWidget(self.pause)
        layout.addLayout(options)
        info=QLabel("免打扰仅限制主动服务，起止相同即全天允许。原定提醒仍会照常播报。简报最多延后两小时。",objectName="hint")
        info.setWordWrap(True)
        layout.addWidget(info)
        self.save=QPushButton("保存主动服务设置",objectName="go")
        self.save.setAutoDefault(False)
        self.save.clicked.connect(self.apply)
        layout.addWidget(self.save)
        self.status=QLabel("仅在桌面端运行时推送，无需连接模型。",objectName="hint")
        layout.addWidget(self.status)
        self.refresh=QPushButton("刷新预览")
        self.refresh.setAutoDefault(False)
        self.refresh.clicked.connect(self.preview)
        line(QLabel("今日简报预览",objectName="endpoint"),self.refresh)
        self.content=QPlainTextEdit(readOnly=True)
        layout.addWidget(self.content,1)

    def preview(self):
        try:
            self.db.reload()
            self.content.setPlainText(proactive.brief(self.db,datetime.now()))
        except sqlite3.Error:
            self.content.setPlainText("暂时无法读取日程。")

    def apply(self):
        try:
            prefs=proactive.Preferences(self.daily.isChecked(),self.at.text(),self.lead.currentData(),
                                        self.start.text(),self.end.text(),self.voice.isChecked(),
                                        datetime.now().date().isoformat() if self.pause.isChecked() else "")
            proactive.save(self.db,prefs)
            self.status.setText("已保存到本机。")
            self.preview()
        except ValueError as exc:
            self.status.setText(str(exc))
        except sqlite3.Error:
            self.status.setText("保存失败，请稍后重试。")
