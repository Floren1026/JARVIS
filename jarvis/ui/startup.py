"""Per-profile desktop lifetime and first-run choices."""
from hashlib import sha256
from PySide6.QtCore import QLockFile, Qt
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QCheckBox, QLineEdit, QScrollArea, QWidget)
from jarvis.ui.theme import STYLE
from jarvis.paths import MODELS


class Instance:
    def __init__(self, directory):
        directory.mkdir(parents=True, exist_ok=True)
        self.name = "JarvisDesktop-" + sha256(str(directory.resolve()).lower().encode()).hexdigest()[:20]
        self.lock = QLockFile(str(directory/"desktop.lock"))
        self.lock.setStaleLockTime(0)
        self.server = QLocalServer()
        self.server.setSocketOptions(QLocalServer.UserAccessOption)

    def claim(self):
        if self.lock.tryLock(0):
            if not self.server.listen(self.name):
                self.lock.unlock()
                raise OSError("无法启动本地窗口服务。")
            return True
        client = QLocalSocket()
        client.connectToServer(self.name)
        if not client.waitForConnected(1500):
            raise OSError("无法激活已有窗口，请检查用户目录的写入权限或稍后重试。")
        client.disconnectFromServer()
        return False

    def activate(self, callback):
        def accept():
            while self.server.hasPendingConnections():
                self.server.nextPendingConnection().deleteLater()
                callback()
        self.server.newConnection.connect(accept)
        accept()


class Welcome(QDialog):
    def __init__(self, panel):
        super().__init__(panel)
        self.setWindowTitle("欢迎使用 JARVIS")
        self.setStyleSheet(STYLE)
        self.resize(474,510)
        self.setMinimumSize(350,330)
        self.connect_now = False
        outer=QVBoxLayout(self)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        content=QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        box=QVBoxLayout(content)
        box.setSpacing(12)
        def label(text):
            w=QLabel(text)
            w.setWordWrap(True)
            w.setTextFormat(Qt.PlainText)
            box.addWidget(w)
            return w
        label("你好，我是你的桌面助手").setStyleSheet("font-size:21px;font-weight:600")
        label("给我取个名字吧。以后也可以在聊天时说「改名为小星」。")
        self.name=QLineEdit()
        self.name.setPlaceholderText("JARVIS")
        self.name.setMaxLength(20)
        box.addWidget(self.name)
        label("本地即可设置提醒和查询时间。自由对话需要连接模型，消息和上下文会发给你选择的服务商。")
        self.confirm=QCheckBox("执行电脑操作前先向我确认")
        self.confirm.setChecked(True)
        box.addWidget(self.confirm)
        label("麦克风与消息监听默认关闭。点「连续对话」才会开始听，语音指令也能触发操作。右键桌宠可打开控制中心或退出。")
        controls=QHBoxLayout()
        box.addLayout(controls)
        local=all((MODELS/name).is_file() for name in ("tokens.txt","model.int8.onnx","silero_vad_v5.onnx"))
        controls.addWidget(QLabel("本地语音识别已安装" if local else "缺少识别组件，请修复安装"))
        preview=QPushButton("试听本地语音")
        preview.clicked.connect(lambda: panel.tts.say("你好，很高兴认识你。",private=True))
        controls.addWidget(preview)
        self.feedback=label("")
        box.addStretch()
        buttons=QHBoxLayout()
        outer.addLayout(buttons)
        for title, connect in (("先用本地功能",False),("连接 AI 模型",True)):
            b=QPushButton(title)
            if connect:
                b.setObjectName("go")
            b.clicked.connect(lambda _, online=connect:self.complete(online))
            buttons.addWidget(b)
        self.finished.connect(lambda _:panel.tts.stop())

    def complete(self, online):
        from jarvis.core.identity import VALID, RESERVED
        import sqlite3
        name=self.name.text().strip() or "JARVIS"
        if not VALID.fullmatch(name) or RESERVED.match(name):
            self.feedback.setText("请使用简短的名字，避免操作指令和特殊符号。")
            return
        panel=self.parent()
        db=panel.profile
        try:
            db.save(db.policy.mode,db.policy.disabled,db.archive,db.recall,self.confirm.isChecked())
            panel.engine.identity.save(name)
        except (OSError,sqlite3.Error):
            self.feedback.setText("设置保存失败，请检查磁盘空间和用户目录权限。")
            return
        self.connect_now=online
        self.accept()

