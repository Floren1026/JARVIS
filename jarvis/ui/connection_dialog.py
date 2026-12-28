"""Model connection editor. Credentials are only held for the active process."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QLabel, QPushButton
from .theme import STYLE, Selector
from .geometry import WindowSize, DragTitle, constrain
from PySide6.QtWidgets import QScrollArea, QWidget, QFrame
from jarvis.engines.connection import chat_settings

PROVIDERS={
    "DeepSeek":("https://api.deepseek.com",("deepseek-flash","deepseek-v4-pro")),
    "OpenAI":("https://api.openai.com/v1",("gpt-4.1-mini","gpt-4.1")),
    "本机服务":("http://localhost:11434/v1",()),
    "自定义 · OpenAI 兼容":("",()),
}


class ConnectionDialog(QDialog):
    def __init__(self,panel):
        super().__init__(panel)
        self.setWindowTitle("JARVIS · 模型连接")
        self.setWindowModality(Qt.NonModal)
        self.setSizeGripEnabled(True)
        self.setMinimumSize(370,320)
        self.setStyleSheet(STYLE+"""
            QComboBox QLineEdit {border:0; padding:0; background:transparent}
            QLineEdit:read-only {background:#f7f7f7; color:#545454}
            QLabel#error {color:#b33333;font-size:9pt}
        """)
        box=QVBoxLayout(self)
        box.setContentsMargins(24,20,24,20)
        box.setSpacing(9)
        box.addWidget(DragTitle("连接模型",objectName="pageTitle"))
        outer=box
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        fields=QWidget()
        box=QVBoxLayout(fields)
        box.setContentsMargins(0,0,4,0)
        box.setSpacing(9)
        scroll.setWidget(fields)
        fields.setAutoFillBackground(False)
        outer.addWidget(scroll,1)
        self.provider=Selector()
        self.provider.addItems(PROVIDERS.keys())
        self.url=QLineEdit(placeholderText="https://example.com/v1")
        self.model=Selector()
        self.model.setEditable(True)
        self.model.setInsertPolicy(Selector.NoInsert)
        self.model.lineEdit().setPlaceholderText("输入服务提供的模型 ID")
        self.key=QLineEdit(placeholderText="仅本次运行有效")
        self.key.setEchoMode(QLineEdit.Password)
        for label,widget in (("服务商",self.provider),("接口地址 · Base URL",self.url),
                             ("模型 · 可直接输入",self.model),("API Key",self.key)):
            box.addSpacing(3)
            box.addWidget(QLabel(label,objectName="endpoint"))
            widget.setAccessibleName(label)
            box.addWidget(widget)
        self.note=QLabel(objectName="hint")
        self.note.setWordWrap(True)
        box.addWidget(self.note)
        box.addStretch()
        box=outer
        self.feedback=QLabel(objectName="error")
        self.feedback.setTextFormat(Qt.PlainText)
        self.feedback.setWordWrap(True)
        self.feedback.hide()
        box.addWidget(self.feedback)
        buttons=QHBoxLayout()
        buttons.addStretch()
        self.cancel=QPushButton("取消")
        self.verify=QPushButton("验证并连接",objectName="go")
        self.verify.setDefault(True)
        self.cancel.setAutoDefault(False)
        self.cancel.clicked.connect(self.reject)
        self.verify.clicked.connect(panel.connect_api)
        buttons.addWidget(self.cancel)
        buttons.addWidget(self.verify)
        box.addSpacing(6)
        box.addLayout(buttons)
        self.verifying=False
        self.provider.currentTextChanged.connect(self.change)
        self.url.textChanged.connect(self.key.clear)
        self.finished.connect(lambda _: self.key.clear())
        self.change(self.provider.currentText())
        self.sizing=WindowSize(self,panel,"connection",448,504)

    def change(self,name):
        self.feedback.hide()
        url,models=PROVIDERS[name]
        self.key.clear()
        self.url.setReadOnly(bool(models))
        self.url.setText(url)
        self.model.clear()
        self.model.addItems(models)
        self.model.setEditText(models[0] if models else "")
        self.key.setPlaceholderText("本机免密服务可留空" if name=="本机服务" else "仅本次运行有效")
        self.note.setText("验证只发送测试消息。连接后会向该地址发送对话及启用的记忆和后台任务。请核对地址。")

    def show_for(self,engine):
        if engine.key and engine.url:
            name=next((k for k,(url,_) in PROVIDERS.items() if url==engine.url),"自定义 · OpenAI 兼容")
            self.provider.setCurrentText(name)
            self.url.setText(engine.url)
            self.model.setEditText(engine.model)
        self.feedback.hide()
        self.showNormal()
        constrain(self)
        self.raise_()
        self.activateWindow()
        self.key.setFocus()

    def values(self):
        return chat_settings(self.url.text(),self.model.currentText(),self.key.text())

    def checking(self,on):
        self.verifying=on
        for w in (self.verify,self.key,self.model,self.provider,self.url):
            w.setDisabled(on)
        self.verify.setText("正在验证…" if on else "验证并连接")
        self.feedback.hide()

    def error(self,text):
        self.feedback.setText(text)
        self.feedback.show()
        constrain(self)

    def reject(self):
        if self.verifying:
            self.parent().cancel_connection()
        super().reject()

