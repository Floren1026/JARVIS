"""Compose the chat view. Session logic and device ownership stay with Panel."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import (
    QGraphicsDropShadowEffect,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)
from jarvis.core.policy import MODES
from jarvis.ui.components.controls import PressButton
from jarvis.ui.components.icons import decorate, icon
from jarvis.ui.connection_dialog import ConnectionDialog
from jarvis.ui.orb import sprite
from jarvis.ui.theme import STYLE, Selector
from .composer import ComposerInput
from .welcome import WelcomeView


class CoreBadge(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(31, 30)
        self.phase = 0
        self.timer = QTimer(self, interval=70)
        self.timer.timeout.connect(self.tick)

    def tick(self):
        self.phase += 2
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawImage(self.rect(), sprite(self.phase, "busy" if self.timer.isActive() else "idle"))
        p.end()


def row(parent):
    r = QHBoxLayout()
    r.setSpacing(7)
    parent.addLayout(r)
    return r


def button(layout, title, fn, primary=False):
    b = PressButton(title)
    decorate(b, title)
    if primary:
        b.setObjectName("go")
    b.clicked.connect(lambda: fn())
    layout.addWidget(b)
    return b


def symbol(layout, name, fn, style="icon"):
    b = button(layout, "", fn)
    b.setObjectName(style)
    b.setFixedSize(34, 34)
    decorate(b, name)
    b.setToolTip(name)
    return b


def build_tools(panel, main):
    panel.tools_menu = QMenu(panel)

    def tool(name, fn, art=None):
        action = panel.tools_menu.addAction(icon(art or name), name)
        action.triggered.connect(lambda: QTimer.singleShot(0, fn))
        return action

    panel.scan = tool("框选读屏", panel.select_region)
    panel.see = tool("看图", lambda: panel.select_region(True))
    panel.tools_menu.addSeparator()
    panel.web = tool("网页控件", lambda: panel.send("查看网页控件"))
    panel.window_list = tool("窗口", lambda: panel.send("查看窗口"))
    panel.follow_window = panel.tools_menu.addAction("跟随当前窗口")
    panel.follow_window.setCheckable(True)
    panel.read_current = tool("读取当前窗口文字", lambda: panel.capture_focus(False), "框选读屏")
    panel.see_current = tool("分析当前窗口", lambda: panel.capture_focus(True), "看图")
    panel.see_current.setVisible(False)
    panel.read_current.setVisible(False)
    panel.follow_window.toggled.connect(panel.toggle_follow)
    panel.focus_timer = QTimer(panel, interval=500)
    panel.focus_timer.timeout.connect(panel.refresh_focus)
    panel.focus_bar = QWidget()
    focus_row = QHBoxLayout(panel.focus_bar)
    focus_row.setContentsMargins(4, 0, 4, 0)
    panel.focus_title = QLabel()
    panel.focus_title.setTextFormat(Qt.PlainText)
    panel.focus_title.setMinimumWidth(0)
    focus_row.addWidget(panel.focus_title, 1)
    panel.focus_controls = button(focus_row, "查看控件", lambda: panel.send("查看当前窗口的控件"))
    panel.focus_close = button(focus_row, "停止跟随", lambda: panel.follow_window.setChecked(False))
    panel.focus_bar.hide()
    main.addWidget(panel.focus_bar)
    panel.tools_menu.addSeparator()
    panel.new_goal = tool("自主执行", panel.compose_goal)
    panel.goal_report = tool("执行进度", lambda: panel.send("查看执行进度"))
    panel.context_report = panel.tools_menu.addAction("当前上下文")
    panel.context_report.triggered.connect(lambda: panel.send("查看当前上下文"))
    panel.open_skills = tool("技能", lambda: panel.manage_profile(show_skills=True))
    tool("管理", panel.manage_profile)
    panel.tools_menu.addAction("停止语音和操作", panel.stop)


def build_approval(panel, main):
    panel.confirm = QWidget()
    approvals = QVBoxLayout(panel.confirm)
    approvals.setContentsMargins(0, 0, 0, 0)
    panel.progress = QFrame(objectName="connection")
    progress_rows = QVBoxLayout(panel.progress)
    progress_rows.setContentsMargins(12, 8, 12, 8)
    progress_rows.setSpacing(4)
    panel.goal_line = QLabel()
    panel.goal_line.setTextFormat(Qt.PlainText)
    panel.goal_line.setStyleSheet("font-weight:600")
    progress_rows.addWidget(panel.goal_line)
    panel.step_rows = []
    for _ in range(5):
        line = QLabel()
        line.setTextFormat(Qt.PlainText)
        progress_rows.addWidget(line)
        panel.step_rows.append(line)
    panel.outlook = QLabel(objectName="hint")
    panel.outlook.setTextFormat(Qt.PlainText)
    progress_rows.addWidget(panel.outlook)
    approvals.addWidget(panel.progress)
    cr = row(approvals)
    panel.decline = button(cr, "取消", lambda: panel.send("/no"))
    panel.approve = button(
        cr,
        "确认执行",
        lambda: panel.send(
            "继续执行" if panel.engine.plan and panel.engine.plan.resume_page else "/yes"
        ),
        True,
    )
    main.addWidget(panel.confirm)
    panel.confirm.hide()


def build_voice(panel, main):
    panel.sound = QFrame(objectName="connection")
    main.addWidget(panel.sound)
    options = QVBoxLayout(panel.sound)
    options.setContentsMargins(14, 10, 14, 12)
    r = row(options)
    r.addWidget(QLabel("语音设置", objectName="endpoint"))
    r.addStretch()
    panel.output = Selector()
    from jarvis.voice.local_tts import available

    panel.output.addItems(
        ["Windows 朗读", "晓晓 · VTuber 在线", "Melo · 快速", "Kokoro · 男声", "Kokoro · 女声"]
    )
    selected = panel.profile.voice_index(2 if available() else 0)
    panel.output.setCurrentIndex(selected)
    panel.tts.select(selected)
    panel.output.setToolTip("Melo 和 Kokoro 在本机合成。晓晓使用与 VTuber 相同的在线语音，普通回复分句发给微软，私密提醒仍在本地朗读。")
    panel.output.currentIndexChanged.connect(panel.switch_voice)
    r.addWidget(panel.output)
    symbol(r, "关闭", lambda: panel.sound_button.setChecked(False))
    r = row(options)
    panel.voice = QCheckBox("朗读")
    panel.voice.setEnabled(panel.tts.can_speak())
    panel.voice.toggled.connect(lambda on: None if on else panel.tts.stop())
    panel.handsfree = QCheckBox("说完发送")
    panel.handsfree.setToolTip("结束录音后直接发送识别文字。执行模式按权限设置操作。")
    panel.barge = QCheckBox("耳机打断")
    panel.barge.setToolTip("仅戴耳机时开启。朗读时保持监听，说话即打断。外放可能误触发。")
    for w in (panel.voice, panel.handsfree, panel.barge):
        r.addWidget(w)
    preview = PressButton("试听")
    preview.clicked.connect(panel.preview_voice)
    r.addWidget(preview)
    panel.sound.hide()


def build_chat(panel):
    panel.setStyleSheet(STYLE)
    outer = QVBoxLayout(panel)
    outer.setContentsMargins(0, 0, 0, 0)
    surface = QFrame(objectName="panel")
    outer.addWidget(surface)
    box = QVBoxLayout(surface)
    box.setContentsMargins(14, 12, 14, 10)
    box.setSpacing(8)
    header = row(box)
    header.setSpacing(2)
    panel.wave = CoreBadge()
    header.addWidget(panel.wave)
    panel.brand = button(header, "给我取名", panel.rename)
    panel.brand.setObjectName("brand")
    panel.brand.setMaximumWidth(148)
    header.addStretch()
    panel.clear = symbol(header, "新对话", panel.reset)
    panel.manage = button(header, "管理", panel.manage_profile)
    panel.manage.setObjectName("mode")
    panel.manage.setToolTip("控制中心 · 权限、记忆、提醒与学习")
    panel.manage.setText(MODES[panel.profile.policy.mode] + " · 管理")
    panel.fold = symbol(header, "收起", panel.collapse)
    symbol(header, "最小化", panel.showMinimized)
    symbol(header, "关闭", panel.close, "close")
    panel.body = QWidget()
    box.addWidget(panel.body, 1)
    main = QVBoxLayout(panel.body)
    main.setContentsMargins(0, 0, 0, 0)
    main.setSpacing(10)
    panel.connect_id = 0
    panel.reconnected.connect(panel.finish_restore)
    panel.form = ConnectionDialog(panel)
    panel.model = panel.form.model
    panel.key = panel.form.key
    panel.verify = panel.form.verify
    panel.form.finished.connect(lambda _: panel.entry.setFocus())

    build_tools(panel, main)
    panel.area = QScrollArea()
    panel.area.setWidgetResizable(True)
    log = QWidget(objectName="log")
    panel.feed = QVBoxLayout(log)
    panel.feed.setContentsMargins(8, 8, 8, 8)
    panel.feed.setSpacing(18)
    panel.feed.addStretch()
    panel.area.setWidget(log)
    main.addWidget(panel.area, 1)
    panel.starters = WelcomeView(panel.send)
    panel.greeting = panel.starters.title
    panel.intro_hint = panel.starters.hint
    main.addWidget(panel.starters, 1)
    build_approval(panel, main)
    build_voice(panel, main)
    panel.composer = QFrame(objectName="composer")
    shadow = QGraphicsDropShadowEffect(panel.composer)
    shadow.setOffset(0, 3)
    shadow.setBlurRadius(14)
    shadow.setColor(QColor(27, 53, 82, 23))
    panel.composer.setGraphicsEffect(shadow)
    box.addWidget(panel.composer)
    compose = QVBoxLayout(panel.composer)
    compose.setContentsMargins(10, 8, 9, 9)
    compose.setSpacing(6)
    panel.entry = ComposerInput(panel.composer)
    panel.entry.returnPressed.connect(panel.send)
    compose.addWidget(panel.entry)
    controls = row(compose)
    controls.setSpacing(3)
    panel.tools = symbol(controls, "工具", panel.show_tools)
    panel.setup = button(controls, "连接模型  ▾", panel.settings)
    panel.setup.setObjectName("modelButton")
    panel.setup.setMinimumWidth(68)
    panel.setup.setToolTip("选择模型并连接 API")
    controls.addStretch()
    panel.sound_button = symbol(controls, "语音设置", lambda: None)
    panel.sound_button.setCheckable(True)
    panel.sound_button.toggled.connect(panel.show_sound)
    panel.call = button(controls, "连续对话", panel.toggle_call)
    panel.call.setObjectName("call")
    panel.call.setAccessibleName("连续对话")
    panel.call.setCheckable(True)
    panel.call.setToolTip("持续监听，自动识别并发送。再次点击结束。")
    panel.mic = symbol(controls, "说话", panel.record)
    panel.go = symbol(controls, "发送", panel.send, "send")
    panel.halt = symbol(controls, "停止", panel.stop, "halt")
    panel.entry.textChanged.connect(panel.update_send)
    panel.status = QLabel("本地模式  ·  Ctrl+M 说话", objectName="status")
    panel.status.setTextFormat(Qt.PlainText)
    panel.status.setWordWrap(True)
    panel.status.setAlignment(Qt.AlignCenter)
    box.addWidget(panel.status)
