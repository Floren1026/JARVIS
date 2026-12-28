"""Windows desktop companion, with a live orbital display."""
import math
from contextlib import closing
import sqlite3
from PySide6.QtCore import Qt, QTimer, QPoint, QRectF, QRect, QSettings
from PySide6.QtGui import (QColor, QPainter, QPen, 
                           QPainterPath, QFont, QPixmap, QIcon)
from PySide6.QtWidgets import QApplication,QWidget,QMenu,QLabel
from jarvis.core import reminders

from jarvis.ui.orb import sprite
from jarvis.ui.theme import MENU


class Pet(QWidget):
    def __init__(self,panel):
        super().__init__(None,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint)
        self.panel=panel
        panel.pet=self
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.scale_percent=100
        self.setMouseTracking(True)
        self.setWindowTitle("JARVIS Desktop Pet")
        self.frame=0
        self.hover=-1
        self.press=None
        self.drag=False
        self.count=0
        self.settings=QSettings("JARVIS","DesktopPet")
        self.sizes=panel.sizing.store
        self.set_scale(self.sizes.value("pet",100,type=int),remember=False)
        screen=QApplication.primaryScreen().availableGeometry()
        point=self.settings.value("position",QPoint(screen.right()-212,screen.bottom()-250))
        self.place(point if isinstance(point,QPoint) else screen.center())
        self.hint=QLabel(None,Qt.ToolTip|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint)
        self.hint.setAttribute(Qt.WA_ShowWithoutActivating)
        self.hint.setTextFormat(Qt.PlainText)
        self.hint.setWordWrap(True)
        self.hint.setFixedWidth(246)
        self.hint.setStyleSheet("background:#ffffff;color:#232323;padding:12px;border:1px solid #dddddd;font:10pt 'Microsoft YaHei UI'")
        self.hide_hint=QTimer(self,singleShot=True,interval=6500)
        self.hide_hint.timeout.connect(self.hint.hide)
        self.timer=QTimer(self,interval=85)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.last_status=panel.status.text()
        self.refresh()
        self.icon=QIcon(QPixmap.fromImage(sprite(0,"idle")))
        panel.setWindowIcon(self.icon)
        self.setWindowIcon(self.icon)

        panel.call.toggled.connect(self.refresh)
        if panel.engine.identity.editing:
            QTimer.singleShot(350,lambda:self.bubble("你好，想给我取个名字吗？点我聊天，或点中间的声波说话。"))

    def set_scale(self,percent,remember=True):
        center=self.geometry().center()
        self.scale_percent=max(60,min(200,percent))
        self.setFixedSize(round(176*self.scale_percent/100),round(210*self.scale_percent/100))
        if remember:
            self.hint.hide()
            self.place(center-self.rect().center())
            self.sizes.setValue("pet",self.scale_percent)
            self.settings.setValue("position",self.pos())
            self.sizes.sync()
        self.update()

    def wheelEvent(self,event):
        if event.modifiers() & Qt.ControlModifier and event.angleDelta().y():
            self.set_scale(self.scale_percent+(10 if event.angleDelta().y()>0 else -10))
            event.accept()
        else:
            event.ignore()

    def place(self,point):
        s=QApplication.screenAt(point+self.rect().center()) or QApplication.primaryScreen()
        b=s.availableGeometry()
        self.move(max(b.left(),min(point.x(),b.right()+1-self.width())),max(b.top(),min(point.y(),b.bottom()+1-self.height())))

    def beside(self,w):
        b=self.screen().availableGeometry()
        x=self.x()-w.width()-8
        if x<b.left():
            x=self.x()+self.width()+8
        w.move(max(b.left(),min(x,b.right()-w.width())),max(b.top(),min(self.y()+self.height()-10-w.height(),b.bottom()-w.height())))

    def bubble(self,text):
        if self.panel.isVisible() or not self.isVisible():
            return
        self.hint.setText(text[:98]+("…" if len(text)>98 else ""))
        self.hint.adjustSize()
        self.beside(self.hint)
        self.hint.show()
        self.hide_hint.start()

    def reveal(self):
        self.hint.hide()
        self.panel.expand()
        self.beside(self.panel)
        self.panel.showNormal()
        self.panel.raise_()
        self.panel.activateWindow()
        if self.panel.engine.identity.editing or self.panel.engine.key:
            self.panel.entry.setFocus()
        elif self.panel.form.isVisible():
            self.panel.key.setFocus()
        else:
            self.panel.entry.setFocus()

    def refresh(self,*_):
        self.count=0
        if reminders.DB.exists():
            try:
                with closing(reminders.db()) as con:
                    self.count=con.execute("SELECT count(*) FROM alerts WHERE done=0").fetchone()[0]
            except sqlite3.Error:
                pass
        self.update()

    def notice(self,text):
        if "失败" in text or "请先" in text or "无法" in text:
            self.bubble(text)

    def tick(self):
        if self.last_status!=self.panel.status.text():
            self.last_status=self.panel.status.text()
            self.notice(self.last_status)
        self.frame=(self.frame+1)%1480
        if self.frame%60==0:
            self.refresh()
        self.update()

    def paintEvent(self,event):
        p=QPainter(self)
        p.scale(self.width()/176,self.height()/210)
        f=self.frame
        panel=self.panel
        listening=panel.call.isChecked() or panel.stream is not None
        state="alert" if panel.engine.pending else "listen" if panel.stream is not None else "busy" if panel.busy else "listen" if listening else "idle"
        if state!="alert" and panel.tts.active():
            state="speak"
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawImage(QRect(8,0,160,152),sprite(f,state))
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        for i in range(6,0,-1):
            p.setBrush(QColor(13,35,74,6))
            p.drawRoundedRect(QRectF(13-i,154-i*.6,150+2*i,49+1.3*i),26,26)
        p.setPen(QPen(QColor("#dadada"),1.25))
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(QRectF(13,152,150,49),24,24)
        for i,x in enumerate((38,88,138)):
            active=i==1 and listening
            if self.hover==i or active:
                p.setBrush(QColor("#232323" if active else "#eeeeee"))
                p.drawEllipse(QPoint(x,176),19,19)
            p.setPen(QPen(QColor("#ffffff" if active else "#303030"),1.8,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            if i==0:
                path=QPainterPath()
                path.moveTo(39,168);path.lineTo(33,168);path.quadTo(29,168,29,172)
                path.lineTo(29,181);path.quadTo(29,185,33,185);path.lineTo(42,185)
                path.quadTo(46,185,46,181);path.lineTo(46,177)
                p.drawPath(path)
                p.drawLine(36,178,46,168)
                p.drawLine(36,178,37,175)
            elif i==1:
                for j,h in enumerate((5,13,9,16,5)):
                    v=round(4+12*abs(math.sin(f*.42+j))) if active else h
                    p.drawLine(x-8+4*j,176-v//2,x-8+4*j,176+v//2)
            else:
                path=QPainterPath()
                path.moveTo(130,181);path.cubicTo(135,174,129,169,138,168)
                path.cubicTo(147,169,141,174,146,181);path.closeSubpath()
                p.drawPath(path)
                p.drawLine(138,166,138,167)
                p.drawArc(135,181,6,5,180*16,180*16)
            p.setPen(Qt.NoPen)
        p.setBrush(QColor("#e6e6e6"))
        for x in (63,113):
            p.drawRect(x,166,1,21)
        if self.count:
            p.setBrush(QColor("#2764cb"))
            p.setPen(QPen(Qt.white,1))
            p.drawEllipse(QPoint(149,166),9,9)
            p.setFont(QFont("Segoe UI",8,QFont.Bold))
            p.drawText(QRect(139,156,20,20),Qt.AlignCenter,str(self.count) if self.count<100 else "99+")

    def hit(self,pos):
        x,y=pos.x()*176/self.width(),pos.y()*210/self.height()
        if 152<=y<=201 and 13<=x<163:
            return int((x-13)//50)
        return -1

    def mouseMoveEvent(self,e):
        if self.press is not None:
            delta=e.globalPosition().toPoint()-self.press
            if delta.manhattanLength()>5 or self.drag:
                self.drag=True
                self.hint.hide()
                self.place(self.origin+delta)
            return
        self.hover=self.hit(e.position().toPoint())
        self.setToolTip(["聊天","开关连续对话","待提醒事项",self.panel.engine.identity.display+" · 拖动移动，Ctrl + 滚轮调整大小"][self.hover])
        self.update()

    def leaveEvent(self,event):
        self.hover=-1
        self.update()

    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:
            self.press=e.globalPosition().toPoint()
            self.origin=self.pos()
            self.drag=False

    def mouseReleaseEvent(self,e):
        if e.button()!=Qt.LeftButton or self.press is None:
            return
        self.press=None
        if self.drag:
            self.settings.setValue("position",self.pos())
            return
        index=self.hit(e.position().toPoint())
        p=self.panel
        if index==1:
            if p.call.isEnabled():
                p.key.clearFocus()
                p.call.click()
                self.bubble(("连续对话已开启，点击声波结束。" if p.call.isChecked() else p.status.text()))
            else:
                self.reveal()
        elif index==2:
            self.refresh()
            self.reveal()
            if p.busy:
                p.status.setText("当前操作结束后，请再打开提醒页。")
            else:
                p.manage_profile(show_reminders=True)
        elif p.isVisible() and not p.isMinimized():
            p.hide()
        else:
            self.reveal()

    def contextMenuEvent(self,e):
        m=QMenu(self)
        m.setStyleSheet(MENU)
        p=self.panel
        m.addAction("打开聊天",self.reveal)
        m.addAction("停止语音和操作",p.stop)
        m.addAction("控制中心",lambda:(self.reveal(),p.manage_profile()))
        m.addSeparator()
        sizes=m.addMenu(f"桌宠大小  ·  {self.scale_percent}%")
        for percent in (60,75,90,100,110,125,150,175,200):
            action=sizes.addAction(f"{percent}%")
            action.setCheckable(True)
            action.setChecked(self.scale_percent==percent)
            action.triggered.connect(lambda checked=False,n=percent:self.set_scale(n))
        m.addAction("恢复默认大小",p.restore_sizes)
        m.addSeparator()
        m.addAction("退出 JARVIS",p.close)
        m.exec(e.globalPos())

    def shutdown(self):
        self.timer.stop()
        self.hint.close()
        self.close()
        QApplication.quit()

