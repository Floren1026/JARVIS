"""Local reminder management, shared by the pet bell and control center."""
import sqlite3
from datetime import datetime, timedelta
from PySide6.QtCore import QDateTime, Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
                               QDateTimeEdit, QPushButton, QListWidget, QListWidgetItem,
                               QMessageBox)
from jarvis.core import reminders
from jarvis.ui.theme import Selector


class ReminderPage(QWidget):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(0,8,0,0)
        self.title = QLineEdit(placeholderText="提醒我做什么？例如，准备组会材料")
        self.title.setMaxLength(150)
        layout.addWidget(self.title)
        row = QHBoxLayout()
        self.due = QDateTimeEdit(QDateTime.currentDateTime().addSecs(600))
        self.due.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.due.setCalendarPopup(True)
        layout.addWidget(self.due)
        self.rule = Selector()
        for key, label in reminders.RULES.items():
            self.rule.addItem(label,key)
        row.addWidget(self.rule,1)
        self.add = QPushButton("添加提醒", objectName="go")
        row.addWidget(self.add)
        layout.addLayout(row)
        self.notice = QLabel("选择首次提醒时间。到点播报需保持客户端运行。",objectName="hint")
        self.notice.setWordWrap(True)
        self.notice.setTextFormat(Qt.PlainText)
        layout.addWidget(self.notice)
        self.filter = Selector()
        self.filter.addItems(["待提醒","已提醒","已取消"])
        layout.addWidget(self.filter)
        self.items = QListWidget()
        self.items.setWordWrap(True)
        self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        layout.addWidget(self.items,1)
        self.action = QPushButton()
        layout.addWidget(self.action)
        for button in (self.add,self.action):
            button.setAutoDefault(False)
        self.add.clicked.connect(self.create)
        self.action.clicked.connect(self.change)
        self.filter.currentIndexChanged.connect(self.refresh)
        self.items.currentRowChanged.connect(self.selection)
        self.refresh()

    def allowed(self):
        self.panel.profile.reload()
        self.panel.profile.policy.require("alert")

    def refresh(self):
        state = self.filter.currentIndex()
        self.items.clear()
        self.action.setEnabled(False)
        self.action.setText("取消所选提醒" if state==0 else "10 分钟后再提醒一次")
        self.add.setEnabled(False)
        try:
            self.allowed()
            rows = reminders.entries(state)
            self.add.setEnabled(True)
        except ValueError:
            self.items.addItem("请在权限页选择执行模式并启用「管理提醒」。")
            return
        except sqlite3.Error:
            self.items.addItem("暂时无法读取提醒，请稍后重试。")
            return
        if not rows:
            self.items.addItem("这里还没有记录。")
        for alert_id, due, title, rule in rows:
            item = QListWidgetItem(f"{due}   ·   {reminders.RULES[rule]}   ·   #{alert_id}\n{title}")
            item.setData(Qt.UserRole,(alert_id,title,rule))
            self.items.addItem(item)
        if rows:
            self.items.setCurrentRow(0)

    def selection(self, index):
        item = self.items.item(index)
        self.action.setEnabled(bool(item and item.data(Qt.UserRole)))

    def update_result(self, result):
        self.notice.setText(result)
        self.refresh()
        if self.panel.pet:
            self.panel.pet.refresh()

    def create(self):
        try:
            self.allowed()
            due = self.due.dateTime().toString("yyyy-MM-dd HH:mm:00")
            result = reminders.save_alert(due,self.title.text(),self.rule.currentData())
            self.title.clear()
            self.filter.setCurrentIndex(0)
            self.update_result(result)
        except ValueError as exc:
            self.notice.setText(str(exc))
        except sqlite3.Error:
            self.notice.setText("暂时无法保存提醒，请稍后重试。")

    def change(self):
        item = self.items.currentItem()
        if not item or not item.data(Qt.UserRole):
            return
        alert_id,title,rule = item.data(Qt.UserRole)
        try:
            if self.filter.currentIndex()==0:
                scope = "以及之后所有重复提醒" if rule!="once" else ""
                if QMessageBox.question(self,"取消提醒",f"确定取消提醒 #{alert_id}{scope}吗？")!=QMessageBox.Yes:
                    return
                self.allowed()
                result = reminders.reminders(f"取消提醒{alert_id}")
            else:
                self.allowed()
                due = (datetime.now()+timedelta(minutes=10)).strftime(reminders.STAMP)
                result = reminders.save_alert(due,title)
                self.filter.setCurrentIndex(0)
            self.update_result(result)
        except ValueError as exc:
            self.notice.setText(str(exc))
        except sqlite3.Error:
            self.notice.setText("暂时无法更新提醒，请稍后重试。")
