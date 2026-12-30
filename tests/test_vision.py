from jarvis.ui.desktop import *
from jarvis.ui.screen import recognize
from PySide6.QtGui import QImage,QFont,QPainter
import concurrent.futures
app=QApplication([])
img=QImage(640,110,QImage.Format_ARGB32)
img.fill(Qt.white)
p=QPainter(img)
p.setPen(Qt.black)
p.setFont(QFont("Microsoft YaHei UI",30))
p.drawText(18,72,"今日任务 589 663")
p.end()
with concurrent.futures.ThreadPoolExecutor(1) as pool:
    result=pool.submit(recognize,img).result()
print(result)
assert "589" in result.replace(" ","")
