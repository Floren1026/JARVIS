"""Floating Windows client for the independent JARVIS harness."""
import os, sys, threading, ctypes, time
from ctypes import wintypes
from pathlib import Path
from jarvis.paths import ROOT, DATA, INSTALLED, PROFILE_ROOT
sys.path.insert(0, str(ROOT / ".runtime/client-libs"))
if sys.stdout is None:
    sys.stdout = sys.stderr = open(os.devnull, "w")
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QPainter, QShortcut, QKeySequence, QPixmap
from PySide6.QtWidgets import (QApplication,QWidget,QLabel,QPushButton,QLineEdit,QVBoxLayout,
    QHBoxLayout,QFrame,QScrollArea,QCheckBox,QMenu)
from jarvis.voice import Speaker, Conversation, transcribe
from jarvis.runtime.session import Harness
from jarvis.runtime.spoken import speech_text
from jarvis.core.profile import Profile
from jarvis.core.policy import MODES
from jarvis.runtime.reports import run_report
from jarvis.ui.center import Center
from jarvis.ui.geometry import WindowSize, constrain, resize_handles, place_handles
from jarvis.ui.theme import Selector, STYLE, decorate, icon
from jarvis.ui.composer import ComposerInput, MessageText
from jarvis.ui.connection_dialog import ConnectionDialog
from jarvis.ui.orb import sprite
from jarvis.engines.connection import direct, ConnectionIssue

URL = "https://api.deepseek.com"
class CoreBadge(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(31,30)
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


class Panel(QWidget):
    finished = Signal(str,object)
    report_ready=Signal(int,bool)
    voice_piece=Signal(object,object)
    reconnected=Signal(int,object)
    def __init__(self):
        super().__init__()
        self.pet=None
        self.setWindowTitle("JARVIS")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMinimumSize(390,410)
        self.engine = Harness(URL,"deepseek-flash",None)
        self.engine.desktop_web=True
        self.profile=Profile(self.engine.identity.path.parent)
        self.engine.attach(self.profile)
        self.job_running=False
        self.report_ready.connect(self.report_done)
        self.job_timer=QTimer(self,interval=5000)
        self.job_timer.timeout.connect(self.tick_jobs)
        self.job_timer.start()
        self.visual=None
        self.vision_request=False
        self.center=None
        self.busy = False
        self.overlay = None
        self.stopping = False
        self.stream = None
        self.tts = Speaker()
        self.live = None
        self.voice_piece.connect(self.receive_voice)
        self.talk = Conversation(self)
        self.setStyleSheet(STYLE)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        panel = QFrame(objectName="panel")
        outer.addWidget(panel)
        box = QVBoxLayout(panel)
        box.setContentsMargins(15,12,15,10)
        box.setSpacing(8)
        def row(parent):
            r = QHBoxLayout()
            r.setSpacing(7)
            parent.addLayout(r)
            return r
        def button(layout,title,fn,primary=False):
            b = QPushButton(title)
            decorate(b,title)
            if primary:
                b.setObjectName("go")
            b.clicked.connect(lambda: fn())
            layout.addWidget(b)
            return b
        def symbol(layout,name,fn,style="icon"):
            b=button(layout,"",fn)
            b.setObjectName(style)
            b.setFixedSize(34,34)
            decorate(b,name)
            b.setToolTip(name)
            return b

        header = row(box)
        header.setSpacing(2)
        self.wave = CoreBadge()
        header.addWidget(self.wave)
        self.brand=button(header,"给我取名",self.rename)
        self.brand.setObjectName("brand")
        self.brand.setMaximumWidth(148)
        header.addStretch()
        self.clear=symbol(header,"新对话",self.reset)
        self.manage=button(header,"管理",self.manage_profile)
        self.manage.setObjectName("icon")
        self.manage.setToolTip("控制中心 · 权限、记忆、提醒与学习")
        self.manage.setText(MODES[self.profile.policy.mode]+" · 管理")
        self.fold=symbol(header,"收起",self.collapse)
        symbol(header,"最小化",self.showMinimized)
        symbol(header,"关闭",self.close,"close")
        self.body = QWidget()
        box.addWidget(self.body,1)
        main = QVBoxLayout(self.body)
        main.setContentsMargins(0,0,0,0)
        main.setSpacing(10)
        self.connect_id=0
        self.reconnected.connect(self.finish_restore)
        self.form=ConnectionDialog(self)
        self.model=self.form.model
        self.key=self.form.key
        self.verify=self.form.verify
        self.form.finished.connect(lambda _:self.entry.setFocus())

        self.tools_menu=QMenu(self)
        def tool(name,fn,art=None):
            action=self.tools_menu.addAction(icon(art or name),name)
            action.triggered.connect(lambda: QTimer.singleShot(0,fn))
            return action
        self.scan=tool("框选读屏",self.select_region)
        self.see=tool("看图",lambda:self.select_region(True))
        self.tools_menu.addSeparator()
        self.web=tool("网页控件",lambda:self.send("查看网页控件"))
        self.window_list=tool("窗口",lambda:self.send("查看窗口"))
        self.follow_window=self.tools_menu.addAction("跟随当前窗口")
        self.follow_window.setCheckable(True)
        self.read_current=tool("读取当前窗口文字",lambda:self.capture_focus(False),"框选读屏")
        self.see_current=tool("分析当前窗口",lambda:self.capture_focus(True),"看图")
        self.see_current.setVisible(False)
        self.read_current.setVisible(False)
        self.follow_window.toggled.connect(self.toggle_follow)
        self.focus_timer=QTimer(self,interval=500)
        self.focus_timer.timeout.connect(self.refresh_focus)
        self.focus_bar=QWidget()
        focus_row=QHBoxLayout(self.focus_bar)
        focus_row.setContentsMargins(4,0,4,0)
        self.focus_title=QLabel()
        self.focus_title.setTextFormat(Qt.PlainText)
        self.focus_title.setMinimumWidth(0)
        focus_row.addWidget(self.focus_title,1)
        self.focus_controls=button(focus_row,"查看控件",lambda:self.send("查看当前窗口的控件"))
        self.focus_close=button(focus_row,"停止跟随",lambda:self.follow_window.setChecked(False))
        self.focus_bar.hide()
        main.addWidget(self.focus_bar)
        self.tools_menu.addSeparator()
        self.new_goal=tool("自主执行",self.compose_goal)
        self.goal_report=tool("执行进度",lambda:self.send("查看执行进度"))
        self.context_report=self.tools_menu.addAction("当前上下文")
        self.context_report.triggered.connect(lambda:self.send("查看当前上下文"))
        self.open_skills=tool("技能",lambda:self.manage_profile(show_skills=True))
        tool("管理",self.manage_profile)
        self.tools_menu.addAction("停止语音和操作",self.stop)


        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        log = QWidget(objectName="log")
        self.feed = QVBoxLayout(log)
        self.feed.setContentsMargins(8,8,8,8)
        self.feed.setSpacing(14)
        self.feed.addStretch()
        self.area.setWidget(log)
        main.addWidget(self.area,1)
        self.starters=QWidget()
        welcome_box=QVBoxLayout(self.starters)
        welcome_box.setContentsMargins(8,0,8,0)
        welcome_box.setSpacing(12)
        welcome_box.addStretch(4)
        logo=QLabel()
        logo.setPixmap(QPixmap.fromImage(sprite(0,"idle")).scaled(68,65,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        welcome_box.addWidget(logo,0,Qt.AlignCenter)
        self.greeting=QLabel(objectName="greeting")
        self.greeting.setAlignment(Qt.AlignCenter)
        self.greeting.setTextFormat(Qt.PlainText)
        self.greeting.setWordWrap(True)
        welcome_box.addWidget(self.greeting)
        self.intro_hint=QLabel(objectName="hint")
        self.intro_hint.setAlignment(Qt.AlignCenter)
        self.intro_hint.setWordWrap(True)
        welcome_box.addWidget(self.intro_hint)
        shortcuts=row(welcome_box)
        shortcuts.addStretch()
        for title in ("今日简报","查看提醒","查看记忆"):
            button(shortcuts,title,lambda title=title:self.send(title)).setObjectName("quick")
        shortcuts.addStretch()
        welcome_box.addStretch(5)
        main.addWidget(self.starters,1)
        self.confirm = QWidget()
        approvals = QVBoxLayout(self.confirm)
        approvals.setContentsMargins(0,0,0,0)
        self.progress = QFrame(objectName="connection")
        progress_rows = QVBoxLayout(self.progress)
        progress_rows.setContentsMargins(12,8,12,8)
        progress_rows.setSpacing(4)
        self.goal_line=QLabel()
        self.goal_line.setTextFormat(Qt.PlainText)
        self.goal_line.setStyleSheet("font-weight:600")
        progress_rows.addWidget(self.goal_line)
        self.step_rows = []
        for _ in range(5):
            line = QLabel()
            line.setTextFormat(Qt.PlainText)
            progress_rows.addWidget(line)
            self.step_rows.append(line)
        self.outlook=QLabel(objectName="hint")
        self.outlook.setTextFormat(Qt.PlainText)
        progress_rows.addWidget(self.outlook)
        approvals.addWidget(self.progress)
        cr = row(approvals)
        self.decline = button(cr,"取消",lambda:self.send("/no"))
        self.approve = button(cr,"确认执行",lambda:self.send(
            "继续执行" if self.engine.plan and self.engine.plan.resume_page else "/yes"),True)
        main.addWidget(self.confirm)
        self.confirm.hide()
        self.sound=QFrame(objectName="connection")
        main.addWidget(self.sound)
        options=QVBoxLayout(self.sound)
        options.setContentsMargins(14,10,14,12)
        r=row(options)
        r.addWidget(QLabel("语音设置",objectName="endpoint"))
        r.addStretch()
        self.output=Selector()
        from jarvis.voice.local_tts import available
        self.output.addItems(["Windows 朗读","晓晓 · VTuber 在线","Melo · 快速","Kokoro · 男声","Kokoro · 女声"])
        selected = self.profile.voice_index(2 if available() else 0)
        self.output.setCurrentIndex(selected)
        self.tts.select(selected)
        self.output.setToolTip("Melo 和 Kokoro 在本机合成。晓晓使用与 VTuber 相同的在线语音，普通回复分句发给微软，私密提醒仍在本地朗读。")
        self.output.currentIndexChanged.connect(self.switch_voice)
        r.addWidget(self.output)
        symbol(r,"关闭",lambda:self.sound_button.setChecked(False))
        r=row(options)
        self.voice=QCheckBox("朗读")
        self.voice.setEnabled(self.tts.can_speak())
        self.voice.toggled.connect(lambda on:None if on else self.tts.stop())
        self.handsfree=QCheckBox("说完发送")
        self.handsfree.setToolTip("结束录音后直接发送识别文字。执行模式按权限设置操作。")
        self.barge=QCheckBox("耳机打断")
        self.barge.setToolTip("仅戴耳机时开启。朗读时保持监听，说话即打断。外放可能误触发。")
        for w in (self.voice,self.handsfree,self.barge):
            r.addWidget(w)
        preview = QPushButton("试听")
        preview.clicked.connect(self.preview_voice)
        r.addWidget(preview)
        self.sound.hide()

        self.composer=QFrame(objectName="composer")
        box.addWidget(self.composer)
        compose=QVBoxLayout(self.composer)
        compose.setContentsMargins(10,8,9,9)
        compose.setSpacing(6)
        self.entry=ComposerInput(self.composer)
        self.entry.returnPressed.connect(self.send)
        compose.addWidget(self.entry)
        controls=row(compose)
        controls.setSpacing(3)
        self.tools=symbol(controls,"工具",self.show_tools)
        self.setup=button(controls,"连接模型  ▾",self.settings)
        self.setup.setObjectName("modelButton")
        self.setup.setToolTip("选择模型并连接 API")
        controls.addStretch()
        self.sound_button=symbol(controls,"语音设置",lambda:None)
        self.sound_button.setCheckable(True)
        self.sound_button.toggled.connect(self.show_sound)
        self.call=button(controls,"连续对话",self.toggle_call)
        self.call.setObjectName("call")
        self.call.setCheckable(True)
        self.call.setToolTip("持续监听，自动识别并发送。再次点击结束。")
        self.mic=symbol(controls,"说话",self.record)
        self.go=symbol(controls,"发送",self.send,"send")
        self.halt=symbol(controls,"停止",self.stop,"halt")
        self.entry.textChanged.connect(self.update_send)
        self.status=QLabel("本地模式  ·  Ctrl+M 说话",objectName="hint")
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        self.status.setAlignment(Qt.AlignCenter)
        box.addWidget(self.status)

        self.tts.fallback.connect(self.status.setText)
        self.tts.receipt.connect(self.audio_receipt)
        self.alert_recovered=False
        self.finished.connect(self.done)
        self.alert_timer = QTimer(self,interval=3000)
        self.alert_timer.timeout.connect(self.check_alert)
        self.alert_timer.start()
        self.service_timer=QTimer(self,interval=15000)
        self.service_timer.timeout.connect(self.check_service)
        self.service_timer.start()
        from jarvis.ui.inbox_page import InboxMonitor
        self.inbox = InboxMonitor(self)
        self.cutoff = QTimer(self, singleShot=True, interval=30000)
        self.cutoff.timeout.connect(self.record)
        self.silence=QTimer(self,interval=100)
        self.silence.timeout.connect(self.check_silence)
        QShortcut(QKeySequence("Ctrl+M"),self,activated=self.record)
        QShortcut(QKeySequence("Escape"),self,activated=self.stop)
        self.hotkeys=[]
        if not self.testAttribute(Qt.WA_DontShowOnScreen):
            register=ctypes.windll.user32.RegisterHotKey
            register.argtypes=[wintypes.HWND,ctypes.c_int,wintypes.UINT,wintypes.UINT]
            for code,key in [(121,0x20),(122,0x1B)]:
                if register(int(self.winId()),code,0x4003,key):
                    self.hotkeys.append(code)
        self.mic.setToolTip("Ctrl+Alt+空格 全局录音" if 121 in self.hotkeys else "窗口内 Ctrl+M 录音")
        self.halt.setToolTip("Ctrl+Alt+Esc 停止" if 122 in self.hotkeys else "窗口内 Esc 停止")
        resize_handles(self)
        self.sizing=WindowSize(self,self,"chat",464,670)
        self.lock(False)
        self.first_run=INSTALLED and not self.engine.identity.asked
        welcome=None if self.first_run else self.engine.identity.welcome()
        self.show_name()
        self.message(welcome or f"你好，我是{self.engine.identity.display}。今天想做些什么？")
        if welcome:
            QTimer.singleShot(600,lambda:self.greet(welcome))
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.right()-self.width()-35,screen.bottom()-self.height()-35)

    def manage_profile(self, show_reminders=False, show_skills=False):
        if self.busy:
            return
        self.talk.pause()
        self.tts.stop()
        if self.center is None:
            self.center=Center(self)
            if self.testAttribute(Qt.WA_DontShowOnScreen):
                self.center.setAttribute(Qt.WA_DontShowOnScreen)
            self.center.finished.connect(self.center_finished)
        if not isinstance(self.center,Center):
            return
        if show_reminders:
            self.center.reminder_page.refresh()
            self.center.tabs.setCurrentWidget(self.center.reminder_page)
        if show_skills:
            self.center.skills.refresh()
            self.center.tabs.setCurrentWidget(self.center.skills)
        self.center.bring_forward()

    def center_finished(self,result):
        dialog=self.sender()
        if dialog is not self.center:
            return
        self.center=None
        request=dialog.skills.request
        dialog.deleteLater()
        if request and not self.busy:
            self.send(request)

    def restore_sizes(self):
        if self.pet:
            self.pet.set_scale(100)
        for window in (self,self.form,self.center):
            if isinstance(window,QWidget):
                size=window.sizing
                size.normal=size.default
                window.resize(size.default)
                constrain(window)
                size.save()
        if not isinstance(self.center,Center):
            self.sizing.store.remove("control")
        self.sizing.store.sync()

    def toggle_follow(self,enable):
        focus=self.engine.context.focus
        for action in (self.read_current,self.see_current):
            action.setVisible(enable and self.engine.policy.permits("screen"))
        if not enable or not self.engine.policy.permits("observe"):
            self.focus_timer.stop()
            focus.stop()
            self.focus_title.clear()
            self.focus_bar.hide()
            self.follow_window.setChecked(False)
            return
        focus.enabled=True
        self.focus_bar.show()
        self.status.setText("本次会话跟随前台窗口，仅本机读取标题，未开启截图。")
        self.refresh_focus()
        self.focus_timer.start()

    def refresh_focus(self):
        if self.busy or self.center is True or not self.follow_window.isChecked():
            return
        focus=self.engine.context.focus
        focus.sample(self.engine.policy)
        if not focus.enabled:
            self.follow_window.setChecked(False)
            return
        title=focus.target["title"] if focus.target else "请切换到目标应用"
        width=max(60,self.width()-255)
        self.focus_title.setText(self.focus_title.fontMetrics().elidedText("本机 · "+title,Qt.ElideRight,width))

    def policy_update(self):
        self.engine.reconfigure()
        self.confirm.hide()
        self.manage.setText(MODES[self.profile.policy.mode]+" · 管理")
        self.lock(False)

    def restore(self,session):
        self.reset()
        self.engine.session=session
        self.engine.history=self.profile.history(session)
        if self.engine.history:
            self.feed.takeAt(1).widget().deleteLater()
            for item in self.engine.history:
                self.message(item["content"],item["role"]=="user")

    def tick_jobs(self):
        if self.job_running or not self.engine.key:
            return
        job=self.profile.claim(time.time())
        if not job:
            return
        self.job_running=True
        engine=self.engine
        def run():
            try:
                saved=run_report(self.profile,job,engine)
            except Exception:
                saved=False
            self.report_ready.emit(job[0],saved)
        threading.Thread(target=run,daemon=True).start()

    def report_done(self,i,saved):
        self.job_running=False
        if isinstance(self.center,Center):
            self.center.refresh_jobs()
        if saved:
            self.message(f"后台任务 {i} 已结束，请在管理 → 任务中查看结果。")
            QApplication.alert(self)

    def greet(self,welcome):
        if ((self.isVisible() or self.pet is not None) and not self.testAttribute(Qt.WA_DontShowOnScreen)
                and self.engine.identity.editing and not self.busy and not self.call.isChecked()):
            self.tts.say(welcome,private=True)

    def show_name(self):
        identity=self.engine.identity
        title=identity.name or "给我取名"
        self.brand.setText(self.brand.fontMetrics().elidedText(title,Qt.ElideRight,116)+" ›")
        self.brand.setToolTip(title+" · 点击修改名字")
        self.setWindowTitle(f"{identity.name} · JARVIS" if identity.name else "JARVIS")
        self.entry.setPlaceholderText("说出或输入名字，也可以跳过" if identity.editing else "输入消息或操作指令")

    def rename(self):
        self.expand()
        self.engine.cancel_pending()
        self.confirm.hide()
        prompt=self.engine.identity.prompt()
        self.show_name()
        self.message(prompt)
        self.entry.setFocus()
        if self.voice.isChecked():
            self.tts.say(prompt,private=True)

    def nativeEvent(self,kind,message):
        msg=wintypes.MSG.from_address(int(message))
        if msg.message==0x312 and msg.wParam in (121,122):
            QTimer.singleShot(0,self.toggle_voice if msg.wParam==121 else self.stop)
            return True,0
        return super().nativeEvent(kind,message)

    def toggle_voice(self):
        if self.overlay is None and self.center is not True and not self.form.isVisible():
            self.showNormal()
            self.raise_()
            self.record()

    def preview_voice(self):
        if self.busy or self.stream is not None:
            return
        self.talk.pause()
        self.tts.say("你好，我在这里。今天有什么安排，我们一起看看吧。")

    def switch_voice(self,index):
        self.tts.select(index)
        self.profile.set_voice(index)
        self.voice.setEnabled(self.tts.can_speak())
        self.voice.setChecked(True)
        if index == 1:
            self.status.setText("VTuber 晓晓 · 普通回复将发给微软合成")
        else:
            self.status.setText("本地语音 · "+self.output.currentText())

    def toggle_call(self):
        if self.call.isChecked() and (self.busy or self.entry.text().strip() or self.engine.pending):
            self.call.setChecked(False)
            self.status.setText("请先完成当前操作或清空输入框。")
            return
        if self.call.isChecked():
            self.call.setText("结束对话")
            self.voice.setChecked(True)
            self.handsfree.setEnabled(False)
            self.mic.setToolTip("打断朗读 · Ctrl+M")
            self.tts.warm()
            self.talk.start()
        else:
            self.stop()

    def end_call(self):
        self.talk.end()
        self.call.setChecked(False)
        self.call.setText("连续对话")
        self.handsfree.setEnabled(not self.busy)
        self.mic.setToolTip("说话 · Ctrl+M")

    def stop(self):
        self.end_call()
        self.tts.stop()
        if self.overlay is not None:
            self.overlay.hide()
            self.region_ready(None)
        if self.stream is not None:
            self.cutoff.stop()
            self.silence.stop()
            self.stream.abort()
            self.stream.close()
            self.stream=None
            self.frames=[]
            self.mic.setToolTip("说话 · Ctrl+M")
            self.lock(False)
        if self.form.verifying:
            self.form.reject()
            return
        if self.busy:
            self.interrupt_voice()
            self.engine.interrupt.set()
            self.stopping=True
            self.status.setText("已请求停止，正在执行的单步可能已生效。")
        else:
            self.engine.cancel_pending()
            self.status.setText("已停止。")
        self.confirm.hide()

    def capture_focus(self,vision):
        if self.busy or self.overlay is not None or self.center is not None:
            return
        if vision and not self.visual:
            self.status.setText("请先在管理 → 视觉配置图片模型。")
            return
        self.talk.pause()
        self.tts.stop()
        try:
            policy=self.engine.policy
            policy.require("screen")
            focus=self.engine.context.focus
            target=focus.require(policy,focus.target)
            image=self.screen().grabWindow(target["handle"]).toImage()
            focus.require(policy,target)
            if image.isNull():
                raise ValueError("当前窗口无法截取，请改用框选读屏。")
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.showNormal()
        self.expand()
        self.analyze_image(image,vision)

    def select_region(self,vision=False):
        if vision and not self.visual:
            self.status.setText("请先在管理 → 视觉配置图片模型。")
            return
        self.vision_request=vision
        if self.busy or self.overlay is not None or not self.engine.policy.permits("screen"):
            return
        if isinstance(self.center,Center):
            self.center.reject()
        self.talk.pause()
        from jarvis.ui.screen import Region
        self.tts.stop()
        if self.pet:
            self.pet.hint.hide()
            self.pet.hide()
        self.overlay=Region(self.screen(),self.region_ready)
        self.hide()
        self.overlay.show()
        self.overlay.activateWindow()

    def region_ready(self,image):
        if self.overlay is None:
            return
        if self.pet:
            self.pet.show()
        self.overlay.deleteLater()
        self.overlay=None
        self.showNormal()
        self.expand()
        if image is None or image.isNull():
            self.status.setText("未选择有效区域。")
            return
        self.analyze_image(image,self.vision_request)

    def analyze_image(self,image,vision):
        if vision:
            from jarvis.engines.vision import ask
            from jarvis.ui.preview import preview
            self.center=True
            try:
                question=preview(self,image,self.visual[0])
            finally:
                self.center=None
            if question and self.engine.policy.permits("screen"):
                self.status.setText("正在分析已确认的选区…")
                self.work("vision",lambda:ask(self.visual,question,image))
            return
        from jarvis.ui.screen import recognize
        self.status.setText("正在本地识别选区…")
        self.work("ocr",lambda:recognize(image))

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if not hasattr(self,"grip"):
            return
        place_handles(self)
        if event.oldSize().width()!=self.width():
            for i in range(1,self.feed.count()):
                widget=self.feed.itemAt(i).widget()
                if isinstance(widget,MessageText):
                    widget.reflow(self.width())
            for line in [*self.step_rows,self.goal_line,self.outlook]:
                if line.toolTip():
                    line.setText(line.fontMetrics().elidedText(line.toolTip(),Qt.ElideRight,self.width()-72))

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton and event.position().y()<58:
            self.windowHandle().startSystemMove()

    def expand(self):
        if self.body.isHidden():
            size=self.sizing.normal
            self.setMaximumHeight(16777215)
            self.setMinimumHeight(410)
            self.body.show()
            self.resize(size)
            self.grip.show()
        decorate(self.fold,"收起")
        self.fold.setToolTip("收起")
        constrain(self)

    def collapse(self):
        if self.pet:
            self.hide()
            return
        if self.body.isHidden():
            self.expand()
        else:
            self.sound_button.setChecked(False)
            self.grip.hide()
            self.body.hide()
            decorate(self.fold,"展开")
            self.fold.setToolTip("展开")
            self.setFixedHeight(206)

    def show_tools(self):
        menu=self.tools_menu
        pos=self.tools.mapToGlobal(self.tools.rect().topLeft())
        pos.setY(pos.y()-menu.sizeHint().height()-8)
        menu.popup(pos)

    def show_sound(self,opened):
        if opened:
            self.expand()
            self.form.hide()
        self.sound.setVisible(opened)

    def update_send(self):
        self.go.setEnabled(not self.busy and bool(self.entry.text().strip()))

    def settings(self):
        if self.busy:
            return
        self.talk.pause()
        self.tts.stop()
        self.expand()
        self.sound_button.setChecked(False)
        self.connect_id+=1
        self.form.show_for(self.engine)

    def message(self,text,user=False):
        if self.pet and not user:
            self.pet.bubble(text)
        first=self.feed.count()==1 and not user
        self.starters.setVisible(first)
        self.wave.setVisible(not first)
        self.area.setVisible(not first)
        if first:
            naming=self.engine.identity.editing
            self.greeting.setText("想给我取个名字吗？" if naming else "今天想做些什么？")
            self.intro_hint.setText("输入或说出名字，也可以说“跳过”。" if naming else
                "输入问题，或按 Ctrl+M 说话。" if self.engine.key else "可先使用本地工具，连接模型后即可聊天。")
        label=MessageText(self.area.widget(),text,user)
        self.feed.addWidget(label,0,Qt.AlignRight if user else Qt.AlignLeft)
        def reveal():
            if self.feed.count()<2 or self.feed.itemAt(self.feed.count()-1).widget() is not label:
                return
            bar=self.area.verticalScrollBar()
            # Start long answers at their opening paragraph, not their footnotes.
            bar.setValue(min(bar.maximum(),max(0,label.y()-8)) if not user else bar.maximum())
        QTimer.singleShot(50,reveal)

    def reset(self):
        self.follow_window.setChecked(False)
        self.engine.reset()
        self.tts.stop()
        self.confirm.hide()
        while self.feed.count()>1:
            self.feed.takeAt(1).widget().deleteLater()
        self.show_name()
        self.message("新对话已开始。")

    def lock(self,on):
        self.busy = on
        self.tools.setDisabled(on)
        self.starters.setDisabled(on)
        self.halt.setVisible(on)
        self.go.setVisible(not on)
        for w in [self.brand,self.go,self.verify,self.key,self.model,self.setup,self.clear,self.confirm,self.handsfree,self.scan,self.see,self.web,self.window_list]:
            w.setDisabled(on)
        self.manage.setDisabled(on)
        self.focus_controls.setDisabled(on)
        self.focus_close.setDisabled(on)
        self.form.provider.setDisabled(on)
        self.form.url.setDisabled(on)
        if isinstance(self.center,Center):
            self.center.tabs.setDisabled(on)
        self.update_send()
        if not on:
            policy=self.engine.policy
            self.see.setEnabled(policy.permits("screen"))
            self.scan.setEnabled(policy.permits("screen"))
            for action in (self.read_current,self.see_current):
                action.setVisible(policy.permits("screen") and self.follow_window.isChecked())
            self.web.setEnabled(policy.permits("observe") and "browser" not in policy.disabled)
            self.window_list.setEnabled(policy.permits("observe"))
            self.follow_window.setEnabled(policy.permits("observe"))
            if not self.follow_window.isEnabled():
                self.follow_window.setChecked(False)
        self.call.setEnabled(self.call.isChecked() or not on)
        self.handsfree.setDisabled(on or self.call.isChecked())
        self.entry.setReadOnly(on)
        self.mic.setToolTip("结束录音 · Ctrl+M" if self.stream is not None else "打断朗读 · Ctrl+M" if self.call.isChecked() else "说话 · Ctrl+M")
        self.mic.setDisabled(on and self.stream is None)
        if on:
            self.wave.timer.start()
        else:
            self.wave.timer.stop()
            self.wave.update()

    def work(self,kind,func):
        self.talk.pause()
        self.lock(True)
        def task():
            try:
                result = func()
            except Exception as exc:
                result = exc
            self.finished.emit(kind,result)
        threading.Thread(target=task,daemon=True).start()

    def restore_connection(self):
        """An explicit opt-in is required. Restore once, never lock out local commands."""
        if self.engine.key or self.form.isVisible() or self.busy:
            return
        try:
            credentials=self.form.saved.automatic()
            if not credentials:
                return
            from jarvis.engines.connection import chat_settings
            url,model,key=chat_settings(*credentials)
        except (ValueError,ConnectionIssue):
            self.status.setText("无法恢复模型连接，请打开模型设置。")
            return
        self.connect_id+=1
        token=self.connect_id
        self.status.setText("正在恢复模型连接 · 可继续使用本地功能")
        def verify():
            try:
                direct(url,model,key)
                response=(url,model,key)
            except Exception:
                response=None
            self.reconnected.emit(token,response)
        threading.Thread(target=verify,daemon=True).start()

    def finish_restore(self,token,response):
        if token!=self.connect_id or self.form.isVisible() or self.engine.key:
            return
        if self.busy:
            QTimer.singleShot(300,lambda:self.finish_restore(token,response))
            return
        if not response:
            self.status.setText("自动连接失败 · 本地功能仍可用，点击模型名重试")
            if self.pet:
                self.pet.bubble("模型未连接，请检查网络或打开模型设置。")
            return
        try:
            if self.form.saved.automatic()!=response:
                return
        except ValueError:
            return
        self.engine.url,self.engine.model,self.engine.key=response
        self.engine.agent=None
        self.show_model(self.engine)
        self.status.setText("已自动连接 · "+self.engine.model)

    def show_model(self,engine):
        name=self.setup.fontMetrics().elidedText(engine.model,Qt.ElideRight,119)
        self.setup.setText(name+"  ▾")
        self.setup.setToolTip(engine.model+" · "+engine.url)

    def connect_api(self):
        if self.busy:
            return
        try:
            url,model,key=self.form.values()
        except ConnectionIssue as exc:
            self.status.setText(str(exc))
            self.form.error(str(exc))
            return
        self.form.checking(True)
        self.status.setText("正在验证模型连接…")
        def check():
            direct(url,model,key)
            return Harness(url,model,key)
        self.connect_id+=1
        self.work(f"connect/{self.connect_id}",check)

    def cancel_connection(self):
        # Discard a late response without leaving the rest of the desktop locked.
        self.connect_id+=1
        self.form.checking(False)
        self.stopping=False
        self.lock(False)
        self.status.setText("已取消连接，原设置不变。")

    def compose_goal(self):
        self.expand()
        if not self.engine.key:
            self.settings()
            self.status.setText("请先连接模型，再选择自主执行。")
            return
        if self.engine.pending or self.engine.skill_input:
            self.status.setText("请先完成或取消当前操作。")
            return
        text=self.entry.text().strip()
        if not text.startswith("自主执行"):
            self.entry.setText("自主执行："+text)
        self.entry.setFocus()
        self.status.setText("目标和步骤状态将多次发送给模型，按 Esc 可停止。")

    def receive_voice(self, live, delta):
        if live is not self.live or self.stopping or not self.voice.isChecked():
            return
        live.push(delta)
        if live.started and not live.closed and not live.cancelled():
            self.status.setText("正在边生成边朗读 · Ctrl+M 打断" if self.call.isChecked() else "正在边生成边朗读 · Esc 停止")
            if self.call.isChecked():
                self.mic.setEnabled(True)

    def interrupt_voice(self):
        self.tts.stop()
        live = self.live
        if self.busy and live and live.started and not live.closed:
            live.cancel()
            self.engine.interrupt.set()
            agent = self.engine.agent
            if agent and hasattr(agent,"interrupt"):
                agent.interrupt()

    def send(self,text=None):
        if self.busy:
            return
        if text is None:
            text = self.entry.text().strip()
            if text in ("/yes","/no"):
                self.status.setText("请使用确认或取消按钮。")
                return
            if not text:
                return
            self.entry.clear()
        capture=text.strip().rstrip("。！？!? ")
        if capture in ("分析当前窗口","看一下当前窗口","读取当前窗口文字","读一下当前窗口的文字"):
            self.capture_focus(capture.startswith(("分析","看")))
            return
        self.tts.stop()
        self.expand()
        self.message({"/yes":"确认执行","/no":"取消"}.get(text,text),True)
        self.sound_button.setChecked(False)
        planning=text.startswith("自主执行") or (text=="/yes" and self.engine.plan and self.engine.plan.goal)
        self.status.setText("正在核对结果并规划下一步…" if planning else "正在处理…")
        self.engine.interrupt.clear()
        delta = None
        if self.voice.isChecked() and (self.tts.sid is not None or self.tts.online) and not planning:
            from jarvis.voice.live import LiveSpeech
            live = self.live = LiveSpeech(self.tts, any(w in text for w in ("全文朗读","完整读","全部读","全部朗读")))
            delta = lambda part: self.voice_piece.emit(live,part)
        self.work("chat",lambda:self.engine.turn(text,automatic=True,voice_delta=delta))

    def display_approval(self, pending):
        plan = self.engine.plan
        goal=plan.goal if plan and pending else None
        paused=bool(plan and plan.resume_page)
        multiple = paused or bool(pending and plan and (len(plan.steps)>1 or goal))
        self.goal_line.setVisible(bool(goal))
        self.outlook.setVisible(bool(goal))
        if goal:
            for row,value in ((self.goal_line,"目标  ·  "+goal.text),
                              (self.outlook,"后续设想  ·  "+" → ".join(goal.remaining)
                               if goal.remaining else "确认后根据结果决定是否继续")):
                row.setText(row.fontMetrics().elidedText(value,Qt.ElideRight,self.width()-72))
                row.setToolTip(value)
        self.progress.setVisible(multiple)
        self.approve.setText("继续执行" if paused else f"确认第 {plan.index+1} 步" if multiple else "确认执行")
        if multiple:
            for i,line in enumerate(self.step_rows):
                line.setVisible(i<len(plan.steps))
                if i>=len(plan.steps):
                    continue
                color = "#171717" if i==plan.index else "#147652" if i<plan.index else "#777777"
                if plan.states[i]=="未执行":
                    color="#995012"
                line.setStyleSheet(f"color:{color};font-size:9pt;font-weight:{600 if i==plan.index else 400}")
                detail = " ".join(plan.labels[i].split())
                text = f"{i+1}   {plan.states[i]}    {detail}"
                line.setToolTip(text)
                line.setText(line.fontMetrics().elidedText(text,Qt.ElideRight,self.width()-72))
        if pending:
            self.form.hide()
            self.sound_button.setChecked(False)
        self.confirm.setVisible(bool(pending) or paused)

    def done(self,kind,result):
        live = None
        if kind=="chat":
            live, self.live = self.live, None
            if live and (self.stopping or isinstance(result,Exception) or not self.voice.isChecked()
                         or result.pending or result.tools):
                live.cancel()
            if live and self.engine.interrupt.is_set() and not self.stopping and self.call.isChecked():
                live.cancel()
                self.lock(False)
                self.talk.resume_after_interrupt()
                return
        if kind.startswith("connect/"):
            if kind!=f"connect/{self.connect_id}":
                if isinstance(result,Harness):
                    result.browser.close()
                return
            kind="connect"
        self.lock(False)
        if kind=="connect":
            self.form.checking(False)
            if isinstance(result,Exception):
                self.form.error(str(result) if isinstance(result,ConnectionIssue) else "连接失败，请核对接口。")
        if self.stopping:
            self.stopping=False
            if kind=="connect":
                if isinstance(result,Harness):
                    result.browser.close()
                self.status.setText("已取消连接，原设置不变。")
                return
            self.engine.cancel_pending()
            self.status.setText("剩余步骤已取消，已发出的操作不会撤销。")
            return
        if kind=="ocr":
            if isinstance(result,Exception):
                self.status.setText("识别失败，请检查 Windows OCR 语言包。")
            else:
                self.message("本地识别 · 仅供查看和复制\n"+(result[:1500] or "没有识别到文字。"))
                self.status.setText("未上传截图和文字。")
            return
        if isinstance(result,Exception):
            self.status.setText(str(result) if isinstance(result,ConnectionIssue) else "操作失败 · "+type(result).__name__)
            if self.pet:
                self.pet.bubble(self.status.text())
            if kind=="chat":
                self.confirm.hide()
            return
        if kind=="vision":
            self.message(result)
            self.status.setText("视觉回答 · 未加入历史或执行工具")
            return
        if kind=="connect":
            switched=self.engine.url.rstrip("/")!=result.url.rstrip("/")
            self.engine.browser.close()
            result.identity=self.engine.identity
            self.engine=result
            self.engine.desktop_web=True
            self.engine.attach(self.profile)
            try:
                self.form.persist(result)
            except Exception:
                from PySide6.QtWidgets import QMessageBox
                QMessageBox.warning(self.form,"已连接","保存设置失败。请检查用户目录权限，之前保存的连接可能仍然存在。")
            self.key.clear()
            self.form.accept()
            self.show_model(result)
            if switched and result.url:
                self.reset()
            else:
                self.restore(self.engine.session)
        elif kind=="conversation":
            if not self.call.isChecked():
                return
            if not result or result.startswith("/"):
                self.status.setText("没有听清，可以再说一次。")
                return
            if result.rstrip("。！？!?") in ("停止","结束对话","退出语音","停止对话","取消操作"):
                self.stop()
                return
            self.send(result)
            return
        elif kind=="speech":
            if result.rstrip("。！？!?") in ("停","停止","取消","停一下","取消操作"):
                self.stop()
                return
            naming=self.engine.identity.parse(result) if result else None
            if naming and (self.engine.identity.editing or naming[0] in ("set","edit","query")):
                self.send(result)
                return
            self.entry.setText(result)
            if result and self.handsfree.isChecked() and not result.startswith("/"):
                self.send()
                return
            self.status.setText("请核对后发送" if result else "没有听清，请重新录音")
            return
        else:
            self.show_name()
            text=result.text.replace("输入 /yes 确认，/no 取消。","").replace("输入 /connect 配置本次会话。","点击下方「连接模型」。")
            self.message(text)
            if self.pet:
                if result.pending:
                    self.pet.reveal()
                self.pet.refresh()
            if result.suggestion:
                self.message(result.suggestion)
            self.display_approval(result.pending)
            if self.voice.isChecked() or result.tools==("identity",):
                spoken = result.spoken or text
                if result.suggestion and not self.tts.online:
                    spoken += " "+result.suggestion
                if not live or not live.finish(spoken):
                    self.tts.say(speech_text(spoken),private=bool(result.pending) or result.tools in (("private",),("identity",)))
            if self.engine.plan and self.engine.plan.goal and self.engine.plan.goal.state=="待补充":
                self.status.setText("请说“补充目标”加上答案，或说“取消”。")
                return
            if self.call.isChecked() and result.pending:
                self.status.setText("已暂停监听 · 请点击确认或取消，之后继续听")
                return
        model_name=self.status.fontMetrics().elidedText(self.engine.model,Qt.ElideRight,self.width()-110)
        self.status.setText("已连接  ·  "+model_name if self.engine.key else "本地模式  ·  可直接查询时间")
        self.entry.setFocus()

    def audio_frame(self,data,*args):
        self.frames.append(data.copy())
        if float((data*data).mean())>0.000144:
            self.last_word=time.monotonic()

    def check_silence(self):
        if self.stream is not None and self.last_word and time.monotonic()-self.last_word>.75:
            self.record()

    def record(self):
        if self.call.isChecked():
            self.interrupt_voice()
            self.talk.after=0
            self.status.setText("连续对话 · 请继续说")
            return
        if self.stream is not None:
            import numpy as np
            self.cutoff.stop()
            self.silence.stop()
            self.stream.close()
            self.stream=None
            self.mic.setToolTip("说话 · Ctrl+M")
            audio=np.concatenate(self.frames).ravel() if self.frames else np.array([])
            self.status.setText("正在本地识别…")
            self.work("speech",lambda:transcribe(audio,self.rate) if audio.size else "")
        elif not self.busy:
            self.tts.stop()
            if self.entry.composing or self.entry.text().strip():
                self.status.setText("请先发送或清空输入框，保留现有草稿。")
                return
            try:
                import sounddevice as sd
                self.frames=[]
                self.last_word=None
                self.rate=int(sd.query_devices(kind="input")["default_samplerate"])
                self.stream=sd.InputStream(samplerate=self.rate,channels=1,dtype="float32",
                    callback=self.audio_frame)
                self.stream.start()
            except Exception:
                self.stream=None
                self.status.setText("无法打开麦克风，请检查 Windows 输入设备和权限。")
                return
            self.lock(True)
            self.mic.setToolTip("结束录音 · Ctrl+M")
            self.status.setText("正在录音  ·  再点一次结束，最长 30 秒")
            self.cutoff.start()
            if self.handsfree.isChecked():
                self.silence.start()
                self.status.setText("正在听 · 停顿约 0.8 秒自动发送，Esc 放弃")

    def check_service(self):
        if (self.busy or self.center is not None or self.overlay is not None or self.stream is not None
                or self.engine.pending or self.engine.awaiting_skill_input
                or (self.engine.plan and self.engine.plan.resume_page)
                or (self.engine.plan and self.engine.plan.goal and self.engine.plan.goal.active)
                or self.engine.identity.editing or self.talk.heard or self.tts.active()
                or self.entry.text().strip() or self.form.isVisible() or self.stopping):
            return
        from datetime import datetime
        import sqlite3
        from jarvis.core.proactive import next_notice
        try:
            notice=next_notice(self.profile,datetime.now())
        except (ValueError,sqlite3.Error):
            self.status.setText("主动服务暂时不可用，请检查设置。")
            return
        if notice:
            text,speak=notice
            self.message(text)
            if speak and self.tts.can_speak():
                self.talk.pause()
                self.tts.say(text,private=True)

    def refresh_alerts(self):
        if isinstance(self.center,Center):
            self.center.reminder_page.refresh()
        if self.pet:
            self.pet.refresh()

    def audio_receipt(self,alert_id,outcome):
        from jarvis.core import reminders
        import sqlite3
        try:
            reminders.finish_audio(alert_id,outcome,time.time())
            self.refresh_alerts()
        except sqlite3.Error:
            self.status.setText("未能保存播报结果，请检查数据目录。")

    def check_alert(self):
        from jarvis.core import reminders
        from datetime import datetime
        import sqlite3
        def notify(text):
            if not self.pet:
                self.showNormal()
                self.expand()
            self.message(text)
            QApplication.alert(self)
        if self.overlay is not None or (self.center is not None and not isinstance(self.center,Center)):
            return
        try:
            if not self.alert_recovered:
                reminders.recover_audio()
                self.alert_recovered=True
            title=reminders.deliver(datetime.now(),notify,queue_audio=True)
            if title:
                self.engine.heard_alert(title)
                self.refresh_alerts()
            # Poll SAPI completion even when there is no new reminder.
            if (self.tts.active() or self.busy or self.talk.heard or self.stream is not None
                    or self.engine.pending or self.form.isVisible()):
                return
            pending=reminders.claim_audio(time.time())
            if pending:
                i,title=pending
                self.talk.pause()
                self.talk.block_echo=True
                self.engine.heard_alert(title)
                if not self.tts.can_speak():
                    QApplication.beep()
                    self.audio_receipt(i,"failed")
                    self.status.setText("语音暂不可用，请查看提醒。")
                    return
                self.tts.say("时间到了，该"+title+"了。",private=True,alert_id=i)
                self.refresh_alerts()
        except sqlite3.Error:
            self.status.setText("暂时无法读取提醒，稍后重试。")

    def closeEvent(self,event):
        self.connect_id+=1
        self.inbox.stop()
        self.follow_window.setChecked(False)
        if isinstance(self.center,Center):
            self.center.reject()
        if self.pet:
            self.pet.shutdown()
        self.talk.end()
        if self.stream is not None:
            self.stream.close()
        self.tts.stop()
        for code in self.hotkeys:
            ctypes.windll.user32.UnregisterHotKey(wintypes.HWND(int(self.winId())),code)
        self.engine.interrupt.set()
        self.engine.browser.close()
        event.accept()


if __name__=="__main__":
    app=QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    from jarvis.ui.startup import Instance, Welcome
    from PySide6.QtWidgets import QMessageBox
    try:
        instance=Instance(PROFILE_ROOT)
        if not instance.claim():
            sys.exit(0)
        panel=Panel()
    except Exception as exc:
        QMessageBox.critical(None,"JARVIS",f"无法启动客户端，请检查数据目录 {DATA}。\n{type(exc).__name__}")
        sys.exit(0)
    connect_now=False
    if panel.first_run:
        intro=Welcome(panel)
        if not intro.exec():
            panel.close()
            sys.exit(0)
        connect_now=intro.connect_now
        panel.show_name()
        panel.reset()
    from jarvis.ui.pet import Pet
    pet=Pet(panel)
    pet.show()
    instance.activate(pet.reveal)
    if panel.first_run:
        pet.reveal()
        if connect_now:
            QTimer.singleShot(0,panel.settings)
    else:
        QTimer.singleShot(0,panel.restore_connection)
    from jarvis.voice.recognition import prepare
    QTimer.singleShot(100, panel.tts.warm)
    QTimer.singleShot(800, prepare)
    sys.exit(app.exec())

