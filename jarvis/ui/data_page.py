"""Diagnostics contain no message bodies, account names or secrets."""
from datetime import datetime
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QLabel,QPushButton,QFileDialog,
                               QMessageBox,QHBoxLayout)
from jarvis.core import backup
from jarvis.paths import PROFILE_ROOT, MODELS
from jarvis.voice.local_tts import available


def report(panel):
    import shutil
    import sqlite3
    lines=["JARVIS 0.2.0 · Windows"]
    for name,files in (("语音识别",("model.int8.onnx","tokens.txt")),("停顿检测",("silero_vad_v5.onnx",))):
        ok=all((MODELS/item).is_file() for item in files)
        lines.append(name+" · "+("文件齐全" if ok else "缺少文件"))
    for title,sid in (("Melo",0),("Kokoro",59)):
        lines.append(title+" · "+("文件齐全" if available(sid) else "缺少文件"))
    for label,kind in (("麦克风","input"),("音频输出","output")):
        try:
            import sounddevice
            sounddevice.query_devices(kind=kind)
            status="已检测到默认设备"
        except Exception:
            status="请检查默认设备"
        lines.append(label+" · "+status)
    try:
        ok=panel.profile.healthy()
        free=shutil.disk_usage(panel.profile.path.parent).free/1024**3
        lines.append("用户数据 · "+("通过检查" if ok else "检查失败")+f"  ·  剩余 {free:.1f} GB")
    except (sqlite3.Error,OSError):
        lines.append("用户数据 · 请检查存储位置")
    lines.append("模型服务 · "+("已连接" if panel.engine.key else "未连接"))
    lines.append("消息监听 · "+("已启用" if panel.inbox.options.enabled else "未启用"))
    return "\n".join(lines)


class DataPage(QWidget):
    def __init__(self,panel):
        super().__init__()
        self.panel=panel
        box=QVBoxLayout(self)
        def label(text):
            w=QLabel(text)
            w.setTextFormat(Qt.PlainText)
            w.setWordWrap(True)
            box.addWidget(w)
            return w
        def pair(a,b):
            row=QHBoxLayout()
            box.addLayout(row)
            for text,action in (a,b):
                button=QPushButton(text)
                button.setAutoDefault(False)
                button.clicked.connect(action)
                row.addWidget(button)
        label("运行检查").setObjectName("endpoint")
        self.detail=label("仅检查本机组件，不采集音频或读取通知内容。")
        pair(("检查状态",self.refresh),("复制诊断摘要",self.copy))
        box.addSpacing(10)
        label("备份与恢复").setObjectName("endpoint")
        label("备份包含设置、记忆、已归档对话、技能、报告和提醒。不含模型、密钥或运行日志。文件经 Windows 加密，仅限本机原账户恢复。")
        pair(("创建备份",self.export),("从备份恢复",self.restore))
        self.notice=label("")
        box.addStretch()

    def refresh(self):
        self.detail.setText(report(self.panel))

    def copy(self):
        self.refresh()
        QApplication.clipboard().setText(self.detail.text())
        self.notice.setText("已复制诊断摘要，不含密钥、文件路径或聊天记录。")

    def export(self):
        name=datetime.now().strftime("JARVIS-%Y%m%d-%H%M%S.jbak")
        path,_=QFileDialog.getSaveFileName(self,"创建备份",name,"JARVIS 备份 (*.jbak)")
        if path:
            try:
                backup.export(self.panel.profile.path.parent,Path(path))
                self.notice.setText("加密备份已保存。")
            except Exception as error:
                self.notice.setText(str(error) if type(error)==ValueError else "无法备份，请检查磁盘空间及目录权限。")

    def restore(self):
        path,_=QFileDialog.getOpenFileName(self,"选择备份","","JARVIS 备份 (*.jbak)")
        if not path:
            return
        if QMessageBox.question(self,"恢复后退出 JARVIS",
                "下次启动将使用备份中的数据，原数据仍保留。旧后台请求将取消，未到期的提醒仍有效。需要重新连接模型和开启消息监听。确认恢复并退出？",
                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        if self.panel.busy or self.panel.job_running:
            self.notice.setText("请等当前操作结束后重试。")
            return
        try:
            backup.prepare_restore(PROFILE_ROOT,Path(path))
        except Exception as error:
            self.notice.setText(str(error) if type(error)==ValueError else "恢复失败，当前数据保持不变。")
            return
        self.panel.close()
