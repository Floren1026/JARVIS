"""Local, explicit region selection. The client separately handles opt-in vision requests."""
import asyncio, re
from PySide6.QtCore import Qt, QRect, QTimer
from PySide6.QtGui import QPainter, QColor, QImage, QPen
from PySide6.QtWidgets import QWidget


def recognize(image):
    from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat, BitmapAlphaMode
    from winrt.windows.storage.streams import DataWriter
    from winrt.windows.media.ocr import OcrEngine
    async def run():
        engine=OcrEngine.try_create_from_user_profile_languages()
        if not engine:
            raise RuntimeError("Windows 未安装 OCR 语言包")
        limit=OcrEngine.max_image_dimension
        img=image.convertToFormat(QImage.Format_ARGB32)
        if max(img.width(),img.height())>limit:
            img=img.scaled(limit,limit,Qt.KeepAspectRatio,Qt.SmoothTransformation)
        writer=DataWriter()
        writer.write_bytes(bytes(img.constBits()))
        bitmap=SoftwareBitmap(BitmapPixelFormat.BGRA8,img.width(),img.height(),BitmapAlphaMode.IGNORE)
        bitmap.copy_from_buffer(writer.detach_buffer())
        result=await engine.recognize_async(bitmap)
        return "\n".join(line.text for line in result.lines)
    return re.sub(r"(?<=[\u3400-\u9fff]) +(?=[\u3400-\u9fff])","",asyncio.run(run()))


class Region(QWidget):
    def __init__(self,screen,finish):
        super().__init__(None,Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.source=screen
        self.finish=finish
        self.setGeometry(screen.geometry())
        self.setCursor(Qt.CrossCursor)
        self.start=None
        self.rect_selected=QRect()

    def paintEvent(self,event):
        p=QPainter(self)
        p.fillRect(self.rect(),QColor(15,25,54,80))
        p.setPen(Qt.white)
        p.drawText(25,38,"拖动选择区域    ·    Esc 取消")
        if self.rect_selected.isValid():
            p.setCompositionMode(QPainter.CompositionMode_Source)
            p.fillRect(self.rect_selected,QColor(0,0,0,1))
            p.setPen(QPen(QColor("#ffce80"),3))
            p.drawRect(self.rect_selected)

    def keyPressEvent(self,event):
        if event.key()==Qt.Key_Escape:
            self.hide()
            self.finish(None)

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:
            self.start=event.position().toPoint()

    def mouseMoveEvent(self,event):
        if self.start is not None:
            self.rect_selected=QRect(self.start,event.position().toPoint()).normalized().intersected(self.rect())
            self.update()

    def mouseReleaseEvent(self,event):
        self.mouseMoveEvent(event)
        self.hide()
        QTimer.singleShot(120,self.capture)

    def capture(self):
        r=self.rect_selected
        if r.width()<8 or r.height()<8:
            self.finish(None)
            return
        self.finish(self.source.grabWindow(0,r.x(),r.y(),r.width(),r.height()).toImage())
