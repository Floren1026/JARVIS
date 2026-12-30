"""User controls for opt-in Windows notification previews."""
import sqlite3

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QPlainTextEdit,
    QHBoxLayout,
)
from jarvis.core import inbox


class InboxPage(QWidget):
    def __init__(self, monitor):
        super().__init__()
        self.monitor = monitor
        cfg = monitor.options
        layout = QVBoxLayout(self)
        self.enabled = QCheckBox("汇总聊天和邮件通知")
        self.enabled.setChecked(cfg.enabled)
        layout.addWidget(self.enabled)

        def label(text):
            w = QLabel(text, objectName="hint")
            w.setWordWrap(True)
            w.setTextFormat(Qt.PlainText)
            layout.addWidget(w)
            return w

        label("仅处理开启后进入 Windows 通知中心的预览。系统授权涵盖所有应用，JARVIS 只提取下方应用的文字。请移除你不想监听的应用。")
        label("按通知中显示的应用名称匹配，用逗号分隔")
        self.sources = QPlainTextEdit(cfg.sources)
        self.sources.setMaximumHeight(84)
        layout.addWidget(self.sources)
        self.speak = QCheckBox("使用本地语音读出摘要（旁人也可能听到）")
        self.speak.setChecked(cfg.speak)
        layout.addWidget(self.speak)
        label("本地提取时间、变更和待办重点。仅在桌宠和当前聊天界面显示，不写入对话记录，不传给 AI。沿用「主动服务」免打扰时段。")
        actions = QHBoxLayout()
        layout.addLayout(actions)
        save = QPushButton("保存设置", objectName="go")
        save.clicked.connect(self.apply)
        actions.addWidget(save)
        example = QPushButton("预览示例")
        example.clicked.connect(self.demo)
        actions.addWidget(example)
        self.status = label(monitor.status_text)
        monitor.changed.connect(self.status.setText)
        self.preview = label("")
        layout.addStretch()
        self.permission = QTimer(self, interval=250)
        self.permission.timeout.connect(self.check_permission)

    def demo(self):
        self.preview.setText(
            inbox.digest(
                [
                    inbox.Preview("微信", "项目组", "大家好！"),
                    inbox.Preview("微信", "项目组", "今天下午三点的例会改到四点，请带上周报。"),
                    inbox.Preview("Outlook", "小林", "请在周五前确认合同。"),
                ]
            )
        )

    def apply(self):
        self.permission.stop()
        cfg = inbox.Options(
            self.enabled.isChecked(), self.sources.toPlainText(), self.speak.isChecked()
        )
        if cfg.enabled and not cfg.names():
            self.status.setText("请填写需要提醒的应用名称。")
            return
        if cfg.enabled:
            try:
                source = inbox.listener()
                access = source.get_access_status().name
                if access == "UNSPECIFIED":
                    self.request = source.request_access_async()
                    self.requested = cfg
                    self.permission.start()
                    self.status.setText("请在 Windows 弹窗中授权。")
                    return
                if access != "ALLOWED":
                    self.status.setText("Windows 拒绝了访问，请检查「隐私和安全性 → 通知」后重试。")
                    return
            except Exception:
                self.status.setText("无法访问 Windows 通知服务，请检查安装和权限。")
                return
        self.commit(cfg)

    def check_permission(self):
        try:
            if not self.request.status:
                return
            self.permission.stop()
            current = inbox.Options(
                self.enabled.isChecked(), self.sources.toPlainText(), self.speak.isChecked()
            )
            if current != self.requested:
                self.status.setText("选项已变动，请重新保存。")
                return
            if self.request.get_results().name == "ALLOWED":
                self.commit(self.requested)
                return
        except Exception:
            self.permission.stop()
        self.status.setText("未获得 Windows 通知权限，未更改设置。")

    def commit(self, cfg):
        try:
            inbox.save(self.monitor.panel.profile, cfg)
        except sqlite3.Error:
            self.status.setText("无法保存设置，请稍后重试。")
            return
        self.monitor.start(cfg)
