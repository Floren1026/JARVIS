"""Export the desktop's existing amber orb to the native launcher's icon."""
import sys
from jarvis.paths import RUNTIME


def main():
    sys.path.insert(0,str(RUNTIME/"client-libs"))
    from PySide6.QtCore import Qt
    from PySide6.QtCore import QCoreApplication
    app=QCoreApplication(sys.argv)
    from jarvis.ui.orb import sprite
    image=sprite(0,"idle").copy(22,14,276,276)
    icon=image.scaled(128,128,Qt.KeepAspectRatio,Qt.SmoothTransformation)
    if not icon.save(str(RUNTIME/"jarvis.ico"),"ICO"):
        raise RuntimeError("Failed to export desktop icon")


if __name__=="__main__":
    main()

