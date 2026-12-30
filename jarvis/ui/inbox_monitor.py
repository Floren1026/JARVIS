"""Opt-in desktop notifications. Nothing in this path calls Harness.turn."""
import sqlite3
import threading
import time
from datetime import datetime

from PySide6.QtCore import QObject, QTimer, Signal, Qt
from PySide6.QtWidgets import QApplication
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
        self.since = max(self.since, time.time() - 120)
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
        if (
            time.monotonic() - self.started < 3
            or p.busy
            or p.stream is not None
            or p.talk.heard
            or p.tts.active()
            or p.engine.pending
            or p.overlay is not None
            or p.entry.text().strip()
            or p.entry.composing
            or p.form.isVisible()
            or p.engine.identity.editing
            or p.center is not None
        ):
            return
        try:
            if self.quiet():
                self.pending.clear()
                return
        except (sqlite3.Error, ValueError):
            return
        summary = inbox.digest(self.pending)
        self.pending.clear()
        p.message("新消息\n" + summary)
        QApplication.alert(p)
        if self.options.speak:
            p.talk.pause()
            # Even in headset mode, never feed incoming message audio into the agent.
            p.talk.block_echo = True
            p.tts.say(summary, private=True)
        self.status("已提醒，等待新的通知。")
