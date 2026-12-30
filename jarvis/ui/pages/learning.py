"""Review learning evidence and explicitly approve local preferences."""
import sqlite3
from PySide6.QtCore import Qt,Signal
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QCheckBox,QLabel,
                               QPushButton,QListWidget,QListWidgetItem,QMessageBox)
from jarvis.core.memory import FIELDS


class LearningPage(QWidget):
    changed=Signal()

    def __init__(self,profile):
        super().__init__()
        self.learner=profile.learner
        box=QVBoxLayout(self)
        box.setContentsMargins(0,8,0,0)
        box.setSpacing(9)
        self.switch=QCheckBox("在本机学习我的使用习惯")
        self.switch.clicked.connect(self.toggle)
        box.addWidget(self.switch)
        intro=QLabel("仅统计明确的语言、风格要求和确认过的浏览器选择。最近 30 天至少 3 次，跨会话或日期且占同类选择的 75% 才建议。",objectName="hint")
        intro.setWordWrap(True)
        box.addWidget(intro)
        self.title=QLabel(objectName="endpoint")
        box.addWidget(self.title)
        self.list=QListWidget()
        self.list.currentRowChanged.connect(self.select)
        box.addWidget(self.list,2)
        controls=QHBoxLayout()
        self.dismiss=QPushButton("不再建议此项")
        self.accept=QPushButton("采纳并保存",objectName="go")
        for b,yes in ((self.dismiss,False),(self.accept,True)):
            b.setAutoDefault(False)
            b.clicked.connect(lambda checked=False,yes=yes:self.choose(yes))
            controls.addWidget(b)
        box.addLayout(controls)
        row=QHBoxLayout()
        row.addWidget(QLabel("近 30 天 · 本机统计",objectName="endpoint"))
        row.addStretch()
        self.clear=QPushButton("清除学习记录")
        self.clear.setAutoDefault(False)
        self.clear.clicked.connect(self.erase)
        row.addWidget(self.clear)
        box.addLayout(row)
        self.stats=QListWidget()
        self.stats.setMinimumHeight(110)
        box.addWidget(self.stats,1)
        self.info=QLabel("采纳后可在「记忆」修改。语言与风格需另开模型召回，浏览器偏好仅在本机使用。",objectName="hint")
        self.info.setWordWrap(True)
        box.addWidget(self.info)
        self.refresh()

    def refresh(self):
        try:
            active=self.learner.enabled()
            pending,stats=self.learner.review()
        except sqlite3.Error:
            self.info.setText("暂时无法读取本机学习记录。")
            return
        self.switch.setChecked(active)
        self.list.clear()
        self.title.setText(f"待确认建议  ·  {len(pending)}")
        for p in pending:
            item=QListWidgetItem(f"#{p.number}    {p.label}\n最近 {p.total} 次同类选择中有 {p.count} 次一致")
            item.setData(Qt.UserRole,p.number)
            self.list.addItem(item)
        if not pending:
            self.list.addItem("暂时没有新建议。" if active else "自主学习已关闭。开启后从新的交互开始统计。")
        self.list.setCurrentRow(0)
        self.stats.clear()
        self.stats.addItems([f"{FIELDS[key]}   ·   {value}     {n} 次" for key,value,n in stats] or ["暂无统计记录"])
        self.clear.setEnabled(active)

    def select(self,index):
        item=self.list.item(index)
        for button in (self.accept,self.dismiss):
            button.setEnabled(bool(item and item.data(Qt.UserRole)))

    def choose(self,yes):
        item=self.list.currentItem()
        if not item or not item.data(Qt.UserRole):
            return
        try:
            self.info.setText(self.learner.decide(item.data(Qt.UserRole),yes))
            if yes:
                self.changed.emit()
        except sqlite3.Error:
            self.info.setText("处理失败，请稍后重试。")
        self.refresh()

    def toggle(self,on):
        if not on and QMessageBox.question(self,"关闭自主学习","同时清除学习统计、待确认建议和忽略记录？已保存的记忆会保留。")!=QMessageBox.Yes:
            self.refresh()
            return
        try:
            self.learner.configure(on)
            self.info.setText("已开启。学习统计不保存原话、网址和搜索词。" if on else "已关闭，已保存的记忆仍然保留。")
        except sqlite3.Error:
            self.info.setText("未能保存设置。")
        self.refresh()

    def erase(self):
        if QMessageBox.question(self,"清除学习记录","清除统计、待确认建议和忽略记录？已保存的记忆会保留。")!=QMessageBox.Yes:
            return
        try:
            self.learner.clear()
            self.info.setText("已清除学习记录，将从下一次交互重新统计。")
        except sqlite3.Error:
            self.info.setText("清除失败，请稍后重试。")
        self.refresh()
