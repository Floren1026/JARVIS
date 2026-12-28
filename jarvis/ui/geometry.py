"""Window sizes in Qt logical pixels, bounded by the monitor's work area."""
from PySide6.QtCore import QObject, QEvent, Qt, QSettings, QTimer, QSize, QPoint
from PySide6.QtWidgets import QWidget, QLabel, QSizeGrip, QApplication
from PySide6.QtGui import QPainter, QPen, QColor
from shiboken6 import isValid


def constrain(window, screen=None, anchor=None):
    """Keep the native frame including its title bar on the selected screen."""
    if window.isMaximized() or window.isMinimized() or window.isFullScreen():
        return
    work=(screen or window.screen() or QApplication.primaryScreen()).availableGeometry()
    margin=8
    bounds=work.adjusted(margin,margin,-margin,-margin)
    frame=window.frameGeometry()
    decoration=frame.size()-window.size()
    window.resize(window.size().boundedTo(bounds.size()-decoration))
    frame=window.frameGeometry()
    x,y=frame.x(),frame.y()
    if anchor is not None:
        owner=anchor.frameGeometry()
        x=owner.left()-frame.width()-12
        if x<bounds.left():
            x=owner.right()+12
        if x+frame.width()>bounds.right()+1:
            x=bounds.center().x()-frame.width()//2
        y=owner.center().y()-frame.height()//2
    x=max(bounds.left(),min(x,bounds.right()+1-frame.width()))
    y=max(bounds.top(),min(y,bounds.bottom()+1-frame.height()))
    if frame.topLeft()!=QPoint(x,y):
        window.move(x,y)


class DragTitle(QLabel):
    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton and self.window().windowHandle():
            if self.window().windowHandle().startSystemMove():
                event.accept()
                return
        super().mousePressEvent(event)


class WindowSize(QObject):
    """Restore dimensions only. Never restore stale coordinates from another display."""
    def __init__(self,window,panel,key,width,height):
        super().__init__(window)
        self.window=window
        self.panel=panel
        self.key=key
        self.default=QSize(width,height)
        self.store=QSettings(str(panel.profile.path.with_name("window-sizes.ini")),QSettings.IniFormat)
        size=self.store.value(key,self.default)
        self.normal=size if isinstance(size,QSize) and size.isValid() else self.default
        self.pending=QTimer(self,singleShot=True,interval=180)
        self.pending.timeout.connect(self.save)
        self.fit=QTimer(self,singleShot=True,interval=0)
        self.fit.timeout.connect(self.ensure_visible)
        self.first=True
        self.connected=False
        self.monitor=None
        window.resize(self.normal.boundedTo(panel.screen().availableGeometry().size()))
        window.installEventFilter(self)

    def save(self):
        if not isValid(self.store):
            return
        self.store.setValue(self.key,self.normal)
        self.store.sync()

    def changed(self,*_):
        self.fit.start()

    def ensure_visible(self):
        w=self.window
        if not w.isVisible():
            return
        screen=w.screen()
        if screen and screen!=self.monitor:
            if self.monitor and self.monitor in QApplication.screens():
                self.monitor.availableGeometryChanged.disconnect(self.changed)
            self.monitor=screen
            screen.availableGeometryChanged.connect(self.changed)
        constrain(w)

    def eventFilter(self,obj,event):
        kind=event.type()
        if kind==QEvent.Show:
            if not self.connected and obj.windowHandle():
                obj.windowHandle().screenChanged.connect(self.changed)
                self.connected=True
            if self.first and obj is not self.panel:
                constrain(obj,self.panel.screen(),self.panel)
            else:
                constrain(obj)
            self.first=False
            self.fit.start()
        elif kind==QEvent.Resize and not obj.isMaximized() and not obj.isMinimized():
            if obj is not self.panel or not obj.body.isHidden():
                self.normal=event.size()
                self.pending.start()
        elif kind==QEvent.Hide and self.pending.isActive():
            self.pending.stop()
            self.save()
        return False


class Grip(QSizeGrip):
    def paintEvent(self,event):
        painter=QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#aaaaaa"),1.4,Qt.SolidLine,Qt.RoundCap))
        for start in (4,9):
            painter.drawLine(start,14,14,start)


class Edge(QWidget):
    def __init__(self,panel,side,cursor):
        super().__init__(panel)
        self.side=side
        self.setCursor(cursor)

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:
            self.window().windowHandle().startSystemResize(self.side)


def resize_handles(panel):
    panel.grip=Grip(panel)
    panel.grip.setToolTip("拖动以调整聊天窗口大小")
    panel.edges=[Edge(panel,side,cursor) for side,cursor in (
        (Qt.LeftEdge,Qt.SizeHorCursor),(Qt.RightEdge,Qt.SizeHorCursor),
        (Qt.TopEdge,Qt.SizeVerCursor),(Qt.BottomEdge,Qt.SizeVerCursor))]


def place_handles(panel):
    w,h=panel.width(),panel.height()
    for handle,rect in zip(panel.edges,((0,18,6,h-36),(w-6,18,6,h-40),
                                         (18,0,w-36,6),(18,h-6,w-40,6))):
        handle.setGeometry(*rect)
    panel.grip.setGeometry(w-24,h-24,18,18)

