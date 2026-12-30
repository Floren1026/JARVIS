"""Qt controls for the independent assistant services."""
from datetime import datetime
from PySide6.QtCore import Qt,QDateTime
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QStackedWidget,QListWidgetItem,QWidget,QCheckBox,
    QPushButton,QLabel,QLineEdit,QPlainTextEdit,QDateTimeEdit,QListWidget,QMessageBox,QGridLayout)
from PySide6.QtWidgets import QScrollArea, QFrame
from jarvis.ui.geometry import WindowSize, DragTitle, constrain
from jarvis.ui.pages.reminder import ReminderPage
from jarvis.ui.theme import Selector, STYLE
from jarvis.ui.components.icons import icon
from jarvis.ui.components.controls import PressButton
from jarvis.core.policy import MODES,CAPS
from jarvis.core.memory import FIELDS
from jarvis.ui.pages.proactive import ProactivePage
from jarvis.ui.pages.learning import LearningPage
from jarvis.ui.pages.skill import SkillPage


def button(layout,label,fn):
    b=PressButton(label)
    b.setAutoDefault(False)
    b.clicked.connect(lambda: fn())
    layout.addWidget(b)
    return b


def row(layout):
    r=QHBoxLayout()
    layout.addLayout(r)
    return r


def hint(layout,text):
    label=QLabel(text)
    label.setWordWrap(True)
    label.setStyleSheet("color:#666666;padding:6px 0")
    layout.addWidget(label)
    return label


class PageStack(QStackedWidget):
    """Each page scrolls independently of taller or wider siblings."""
    def add_page(self,page):
        scroll=QScrollArea()
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        page.setAutoFillBackground(False)
        self.addWidget(scroll)

    def widget(self,index):
        return super().widget(index).widget()

    def currentWidget(self):
        return self.widget(self.currentIndex())

    def setCurrentWidget(self,page):
        self.setCurrentIndex(next(i for i in range(self.count()) if self.widget(i) is page))


class Center(QDialog):
    def __init__(self,panel):
        super().__init__(panel)
        self.panel=panel
        self.db=panel.profile
        self.setWindowTitle("JARVIS · 控制中心")
        self.setWindowModality(Qt.NonModal)
        self.setMinimumSize(480,330)
        self.setSizeGripEnabled(True)
        self.setStyleSheet(STYLE)
        root=QHBoxLayout(self)
        root.setContentsMargins(0,0,0,0)
        root.setSpacing(0)
        self.nav=QListWidget(objectName="nav")
        self.nav.setFixedWidth(148)
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.nav.setAccessibleName("设置分类")
        root.addWidget(self.nav)
        box=QVBoxLayout()
        box.setContentsMargins(22,20,22,12)
        root.addLayout(box,1)
        header=row(box)
        self.page_title=DragTitle("权限",objectName="pageTitle")
        self.page_title.setToolTip("拖动标题移动控制中心")
        header.addWidget(self.page_title,1)
        self.dismiss=button(header,"",self.reject)
        self.dismiss.setObjectName("close")
        self.dismiss.setIcon(icon("关闭"))
        self.dismiss.setFixedSize(32,32)
        self.dismiss.setAccessibleName("关闭控制中心")
        self.dismiss.setToolTip("关闭 · Esc")
        self.tabs=PageStack()
        box.addWidget(self.tabs,1)
        l=self.tab("权限")
        hint(l,"聊天只交流，计划只给步骤。执行模式按下方权限操作，可选择逐步确认。")
        self.mode=Selector()
        for key,name in MODES.items():
            self.mode.addItem(name,key)
        self.mode.setCurrentIndex(self.mode.findData(self.db.policy.mode))
        l.addWidget(self.mode)
        grid=QGridLayout()
        l.addLayout(grid)
        self.checks={}
        for n,(key,label) in enumerate(CAPS.items()):
            c=QCheckBox(label)
            c.setChecked(key not in self.db.policy.disabled)
            grid.addWidget(c,n//2,n%2)
            self.checks[key]=c
        self.confirm_actions=QCheckBox("执行前逐步确认")
        self.confirm_actions.setChecked(self.db.confirm_actions)
        l.addWidget(self.confirm_actions)
        self.paper_lookup=QCheckBox("学术问答时检索 arXiv 摘要")
        self.paper_lookup.setChecked(self.db.paper_lookup)
        l.addWidget(self.paper_lookup)
        hint(l,"开启后，模型会从本轮问题提取英文关键词发送给 arXiv，摘要交给当前模型整理。需启用网页搜索，可能增加 API 用量。")
        self.archive=QCheckBox("本地存档普通对话，重连后恢复最近六轮")
        self.recall=QCheckBox("允许模型接收个人资料和最多四条匹配的普通记忆")
        self.archive.setChecked(self.db.archive)
        self.recall.setChecked(self.db.recall)
        l.addWidget(self.archive)
        l.addWidget(self.recall)
        hint(l,"关闭存档不会删除旧记录。读屏、窗口列表和待确认内容不进入存档。")
        button(l,"应用设置",self.apply).setObjectName("go")
        l=self.tab("记忆")
        hint(l,"普通记忆可保存多条，其他偏好各保留一个值。常用浏览器只在 JARVIS 内生效。")
        self.search_note=QLineEdit(placeholderText="搜索已有记忆")
        l.addWidget(self.search_note)
        self.notes=QListWidget()
        self.notes.setWordWrap(True)
        l.addWidget(self.notes,1)
        self.search_note.textChanged.connect(self.refresh_notes)
        self.notes.currentRowChanged.connect(self.select_note)
        r=row(l)
        self.category=Selector()
        for key,label in FIELDS.items():
            self.category.addItem(label,key)
        self.category.setCurrentIndex(self.category.findData("note"))
        r.addWidget(self.category)
        self.note=QLineEdit(placeholderText="输入内容，或选中上方记忆修改")
        self.note.setMaxLength(240)
        r.addWidget(self.note,1)
        r=row(l)
        self.new_note=button(r,"新建",self.clear_note)
        self.remove_note=button(r,"删除所选",self.delete_note)
        self.save_note=button(r,"保存偏好",self.add_note)
        self.save_note.setObjectName("go")
        hint(l,"记忆保存在本机。可在「权限」中允许模型使用个人资料与相关记忆。请勿填写账号密钥等敏感信息。")
        self.refresh_notes()

        l=self.tab("历史")
        self.sessions=QListWidget()
        l.addWidget(self.sessions)
        self.transcript=QPlainTextEdit(readOnly=True)
        l.addWidget(self.transcript)
        self.sessions.currentRowChanged.connect(self.show_history)
        r=row(l)
        button(r,"继续这段对话",self.resume)
        button(r,"删除会话",self.remove)
        self.refresh_history()
        l=self.tab("任务")
        hint(l,"到时使用当前模型生成文字报告，不读取文件或执行电脑操作。需保持客户端已连接，离线期间到期的任务将在重连后执行。")
        self.prompt=QLineEdit(placeholderText="例如：整理一份明天的论文写作计划")
        l.addWidget(self.prompt)
        r=row(l)
        self.due=QDateTimeEdit(QDateTime.currentDateTime())
        self.due.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.due.setCalendarPopup(True)
        r.addWidget(self.due)
        button(r,"安排报告",self.create)
        self.jobs=QListWidget()
        self.jobs.currentRowChanged.connect(self.show_job)
        l.addWidget(self.jobs)
        self.report=QPlainTextEdit(readOnly=True)
        l.addWidget(self.report)
        r=row(l)
        button(r,"刷新",self.refresh_jobs)
        button(r,"取消任务",self.cancel)
        self.refresh_jobs()
        l=self.tab("视觉")
        hint(l,"框选读屏始终只用本机 OCR。视觉问答需单独配置支持图片的 OpenAI 兼容模型，连接参数只在本次运行保留。")
        url,model,key=panel.visual or ("","","")
        self.url=QLineEdit(url,placeholderText="接口地址，例如 http://localhost:1234/v1")
        self.model=QLineEdit(model,placeholderText="视觉模型 ID")
        self.secret=QLineEdit(key,placeholderText="独立 API Key，本地免密服务可填 local")
        self.secret.setEchoMode(QLineEdit.Password)
        for w in (self.url,self.model,self.secret):
            l.addWidget(w)
        button(l,"保存本次配置",self.configure_vision)
        button(l,"清除视觉配置",self.clear_vision)
        hint(l,"配置后点击主窗口的「看图」。每次发送前都可以预览和取消。")
        l.addStretch()
        self.reminder_page = ReminderPage(panel)
        self.add_page(self.reminder_page,"提醒")
        self.service=ProactivePage(self.db)
        self.add_page(self.service,"主动服务")
        self.learning=LearningPage(self.db)
        self.add_page(self.learning,"学习")
        self.learning.changed.connect(self.refresh_notes)
        self.skills=SkillPage(panel)
        self.add_page(self.skills,"技能")
        l=self.tab("浏览器")
        l.addWidget(QLabel("B 站搜索与视频播放",objectName="endpoint"))
        self.browser_choice=Selector()
        self.browser_choice.addItems(["跟随常用浏览器","默认浏览器","Chrome","Edge","Firefox","独立浏览器"])
        self.browser_choice.setCurrentText(self.db.video_browser())
        l.addWidget(self.browser_choice)
        hint(l,"跟随「记忆」中的常用浏览器。没有设置时，使用 Windows 默认浏览器。若你已在 Chrome 中登录 B 站，可以直接选择 Chrome。")
        hint(l,"选片时在后台筛选公开结果。把视频链接交给所选浏览器，账号和自动播放由浏览器管理。")
        hint(l,"选择独立浏览器可检查播放进度。需要识别、点击或填写控件的自动化任务仍使用单独的临时窗口。")
        button(l,"保存浏览器设置",self.save_browser).setObjectName("go")
        l.addStretch()
        from jarvis.ui.pages.inbox import InboxPage
        self.inbox_page = InboxPage(panel.inbox)
        self.add_page(self.inbox_page,"消息")
        from jarvis.ui.pages.data import DataPage
        self.data_page=DataPage(panel)
        self.add_page(self.data_page,"维护")
        footer=row(box)
        self.notice=hint(footer,"设置仅保存在本机。")
        footer.setStretch(0,1)
        self.close_button=button(footer,"关闭",self.reject)
        footer.addSpacing(8)
        self.nav.currentRowChanged.connect(self.tabs.setCurrentIndex)
        self.tabs.currentChanged.connect(self.tab_changed)
        self.nav.setCurrentRow(0)
        self.sizing=WindowSize(self,panel,"control",730,604)

    def bring_forward(self):
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        constrain(self)
        self.raise_()
        self.activateWindow()

    def add_page(self,page,label):
        self.tabs.add_page(page)
        self.nav.addItem(QListWidgetItem(icon(label),label))

    def tab_changed(self,index):
        self.nav.setCurrentRow(index)
        self.page_title.setText(self.nav.item(index).text())
        self.notice.setText("设置仅保存在本机。")
        if self.tabs.widget(index)==self.skills:
            self.skills.refresh()
        if self.tabs.widget(index)==self.learning:
            self.learning.refresh()
        if self.tabs.widget(index)==self.service:
            self.service.preview()

    def save_browser(self):
        self.db.set_video_browser(self.browser_choice.currentText())
        self.panel.policy_update()
        self.notice.setText("已保存。新的搜索和播放请求会使用该设置。")

    def configure_vision(self):
        from jarvis.engines.vision import endpoint,clean_key,ConnectionIssue
        try:
            settings=endpoint(self.url.text().strip()),self.model.text().strip(),clean_key(self.secret.text())
            if not settings[1]:
                raise ConnectionIssue("请填写视觉模型 ID。")
            self.panel.visual=settings
            self.notice.setText("本次配置已保存。首次请求时验证接口。")
        except (ValueError,ConnectionIssue):
            self.notice.setText("请检查地址、模型 ID 和独立密钥。")

    def clear_vision(self):
        self.panel.visual=None
        for w in (self.url,self.model,self.secret):
            w.clear()
        self.notice.setText("视觉配置已清除。")

    def tab(self,label):
        w=QWidget()
        self.add_page(w,label)
        layout=QVBoxLayout(w)
        layout.setContentsMargins(0,6,0,0)
        layout.setSpacing(10)
        return layout

    def apply(self):
        self.db.save(self.mode.currentData(),[k for k,c in self.checks.items() if not c.isChecked()],
                     self.archive.isChecked(),self.recall.isChecked(),self.confirm_actions.isChecked(),
                     paper_lookup=self.paper_lookup.isChecked())
        self.panel.policy_update()
        self.reminder_page.refresh()
        self.notice.setText("已保存。之前的待确认操作已失效。")

    def refresh_notes(self):
        self.notes.clear()
        self.items=self.db.memories(self.search_note.text().strip())
        self.notes.addItems([f"{FIELDS[key]}  ·  #{i}\n{value}" for i,value,key in self.items])
        self.clear_note()

    def select_note(self,index):
        self.category.setEnabled(index<0)
        self.remove_note.setEnabled(index>=0)
        self.save_note.setText("保存修改" if index>=0 else "保存偏好")
        if index>=0:
            _,value,key=self.items[index]
            self.category.setCurrentIndex(self.category.findData(key))
            self.note.setText(value)

    def clear_note(self):
        self.notes.setCurrentRow(-1)
        self.select_note(-1)
        self.category.setCurrentIndex(self.category.findData("note"))
        self.note.clear()

    def add_note(self):
        index=self.notes.currentRow()
        number=self.items[index][0] if index>=0 else None
        try:
            self.notice.setText(self.db.save_memory(self.note.text(),self.category.currentData(),number))
        except ValueError as exc:
            self.notice.setText(str(exc))
            return
        self.search_note.clear()
        self.refresh_notes()

    def delete_note(self):
        idx=self.notes.currentRow()
        if idx>=0 and QMessageBox.question(self,"删除记忆","确定删除这条本机记忆？")==QMessageBox.Yes:
            self.notice.setText(self.db.memory("忘记记忆"+str(self.items[idx][0])))
            self.refresh_notes()


    def refresh_history(self):
        self.sessions.clear()
        self.chats=self.db.sessions()
        self.sessions.addItems([text[:60] for _,text in self.chats])
        self.sessions.setCurrentRow(0)

    def show_history(self,idx):
        self.transcript.clear()
        if idx>=0:
            entries=self.db.transcript(self.chats[idx][0])
            self.transcript.setPlainText("\n\n".join("你 · "+a+"\n助手 · "+b for a,b in entries))

    def resume(self):
        idx=self.sessions.currentRow()
        if idx>=0 and self.panel.engine.key and self.db.archive:
            self.panel.restore(self.chats[idx][0])
            self.accept()
        else:
            self.notice.setText("请连接模型并开启对话存档。")

    def remove(self):
        idx=self.sessions.currentRow()
        if idx>=0 and QMessageBox.question(self,"删除会话","确认永久删除选中的会话？")==QMessageBox.Yes:
            session=self.chats[idx][0]
            self.db.delete_session(session)
            if self.panel.engine.session==session:
                self.panel.reset()
            self.refresh_history()

    def create(self):
        try:
            self.db.schedule(self.prompt.text(),self.due.dateTime().toSecsSinceEpoch())
        except ValueError as exc:
            self.notice.setText(str(exc))
            return
        self.prompt.clear()
        self.refresh_jobs()
        self.notice.setText("已加入后台队列。")

    def refresh_jobs(self):
        self.jobs.clear()
        self.tasks=self.db.jobs()
        states=dict(queued="待执行",running="生成中",done="已完成",cancelled="已取消",failed="失败")
        self.jobs.addItems([f"{states[state]} · {datetime.fromtimestamp(due):%m-%d %H:%M} · {prompt[:32]}"
                            for i,due,prompt,state,report in self.tasks])
        self.jobs.setCurrentRow(0)

    def show_job(self,idx):
        self.report.clear()
        if idx>=0:
            task=self.tasks[idx]
            self.report.setPlainText(task[2]+"\n\n"+task[4])

    def cancel(self):
        idx=self.jobs.currentRow()
        if idx>=0:
            self.db.cancel(self.tasks[idx][0])
            self.refresh_jobs()
            self.notice.setText("已取消未完成的任务。已发出的模型请求可能仍会计费。")
