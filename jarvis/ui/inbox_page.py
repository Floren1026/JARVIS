"""Opt-in desktop notifications. Nothing in this path calls Harness.turn."""
import sqlite3
import threading
import time
from datetime import datetime

from PySide6.QtCore import QObject, QTimer, Signal, Qt
from PySide6.QtWidgets import (QApplication, QCheckBox, QLabel, QPushButton,
                               QVBoxLayout, QWidget, QPlainTextEdit, QHBoxLayout)
from jarvis.core import inbox, proactive


class InboxMonitor(QObject):
    result = Signal(int, object, str)
    changed = Signal(str)

    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.generation = 0
        self.status_text = ""
        self.timer = QTimer(self, interval=2500)
        self.timer.timeout.connect(self.tick)
        self.result.connect(self.receive)
        self.start(inbox.load(panel.profile))

    def status(self, text):
        if self.status_text == text:
            return
        self.status_text = text
        self.changed.emit(text)

    def stop(self):
        self.timer.stop()
        self.generation += 1
        self.pending = []
        self.seen = set()
        self.running = False
        self.since = time.time()

    def start(self, options):
        self.stop()
        self.options = options
        if options.enabled:
            self.status("正在检查 Windows 通知权限…")
            self.timer.start(2500)
            self.tick()
        else:
            self.status("未开启消息提醒。")

    def quiet(self):
        now = datetime.now()
        prefs = proactive.settings(self.panel.profile)
        return prefs.quiet(now.strftime("%H:%M")) or prefs.paused_date == now.date().isoformat()

    def tick(self):
        if not self.timer.isActive():
            return
        try:
            if self.quiet():
                if self.running or self.pending:
                    self.stop()
                    self.timer.start()
                self.since = time.time()
                self.status("免打扰中，期间的通知不会补播。")
                return
        except (sqlite3.Error, ValueError):
            self.status("无法读取免打扰设置，已暂停。")
            return
        if self.running:
            return
        self.running = True
        version, names, seen = self.generation, self.options.names(), self.seen.copy()
        since = self.since
        def run():
            batch, error = None, ""
            try:
                batch = inbox.poll(names, since, seen, lambda: version != self.generation)
            except PermissionError:
                error = "没有 Windows 通知访问权限，请检查系统设置后重新开启。"
            except Exception:
                error = "暂时无法读取 Windows 通知，请检查权限和客户端依赖。"
            if version == self.generation:
                self.result.emit(version, batch, error)
        threading.Thread(target=run, daemon=True).start()

    def receive(self, version, batch, error):
        if version != self.generation:
            return
        self.running = False
        if error:
            self.status(error)
            self.pending.clear()
            self.since = time.time()
            if self.timer.interval() != 30000:
                self.panel.status.setText(error)
            self.timer.setInterval(30000)
            return
        if self.timer.interval() != 2500:
            self.timer.setInterval(2500)
        new, keys = batch
        self.since = max(self.since, time.time()-120)
        self.seen = {key for key in self.seen | keys if key[2] > self.since}
        if new:
            if not self.pending:
                self.started = time.monotonic()
            self.pending = (self.pending + new)[-50:]
        if not self.pending:
            self.status("已开启，等待所选应用的新通知。")
            return
        self.status(f"已收到 {len(self.pending)} 条通知，正在合并。")
        p = self.panel
        if (time.monotonic()-self.started < 3 or p.busy or p.stream is not None
                or p.talk.heard or p.tts.active() or p.engine.pending or p.overlay is not None
                or p.entry.text().strip() or p.entry.composing or p.form.isVisible()
                or p.engine.identity.editing or p.center is not None):
            return
        try:
            if self.quiet():
                self.pending.clear()
                return
        except (sqlite3.Error, ValueError):
            return
        summary = inbox.digest(self.pending)
        self.pending.clear()
        p.message("新消息\n"+summary)
        QApplication.alert(p)
        if self.options.speak:
            p.talk.pause()
            # Even in headset mode, never feed incoming message audio into the agent.
            p.talk.block_echo = True
            p.tts.say(summary, private=True)
        self.status("已提醒，等待新的通知。")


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
        self.permission = QTimer(self,interval=250)
        self.permission.timeout.connect(self.check_permission)

    def demo(self):
        self.preview.setText(inbox.digest([
            inbox.Preview("微信","项目组","大家好！"),
            inbox.Preview("微信","项目组","今天下午三点的例会改到四点，请带上周报。"),
            inbox.Preview("Outlook","小林","请在周五前确认合同。")]))

    def apply(self):
        self.permission.stop()
        cfg = inbox.Options(self.enabled.isChecked(), self.sources.toPlainText(), self.speak.isChecked())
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
            current = inbox.Options(self.enabled.isChecked(), self.sources.toPlainText(), self.speak.isChecked())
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
