from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QLineEdit,QDialogButtonBox
from PySide6.QtGui import QPixmap
from .geometry import WindowSize
def preview(parent,image,url):
    dlg=QDialog(parent)
    dlg.setWindowTitle("视觉问答 · 发送前核对")
    dlg.setSizeGripEnabled(True)
    dlg.sizing=WindowSize(dlg,parent,"preview",520,448)
    l=QVBoxLayout(dlg)
    label=QLabel()
    label.setPixmap(QPixmap.fromImage(image).scaled(460,260,Qt.KeepAspectRatio,Qt.SmoothTransformation))
    l.addWidget(label)
    desc=QLabel()
    desc.setTextFormat(Qt.PlainText)
    desc.setText("仅将上方选区和问题发给 "+url+"。请检查有无敏感内容。")
    desc.setWordWrap(True)
    l.addWidget(desc)
    query=QLineEdit("这块界面是什么？我应该怎么操作？")
    l.addWidget(query)
    buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    buttons.button(QDialogButtonBox.Ok).setText("发送选区")
    buttons.button(QDialogButtonBox.Cancel).setText("取消")
    buttons.accepted.connect(dlg.accept)
    buttons.rejected.connect(dlg.reject)
    l.addWidget(buttons)
    return query.text().strip() if dlg.exec() else ""
