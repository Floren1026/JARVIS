from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
import jarvis.core.identity as names
from jarvis.ui.desktop import QApplication, Panel, Qt, Harness
from PySide6.QtTest import QTest

def wait_reply(p):
    for _ in range(120):
        QTest.qWait(40)
        if not p.busy:
            return
    raise AssertionError((p.status.text(),p.engine.identity.name))

def launch():
    p=Panel()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    QTest.qWait(100)
    return p


if __name__=="__main__":
    app=QApplication([])
    with TemporaryDirectory() as folder,patch.object(names,"PROFILE",Path(folder)/"identity.json"),patch("jarvis.ui.desktop.Speaker.say"):
        p=launch()
        assert p.engine.identity.editing and "给我取名" in p.brand.text()
        p.grab().save(".runtime/naming.png")
        p.done("speech","你叫javis吧。")
        wait_reply(p)
        assert "javis" in p.brand.text(),(p.brand.text(),p.status.text(),p.engine.identity.name)
        import subprocess,sys
        subprocess.run([sys.executable,"-X","utf8","-c",
            "import jarvis.core.identity as n,sys; n.PROFILE=n.Path(sys.argv[1]); i=n.Identity(); assert i.name=='javis' and i.welcome() is None",
            str(names.PROFILE)],check=True)
        p.reset()
        p.done("connect",Harness("","",""))
        assert "javis" in p.engine.turn("你叫什么名字？").text
        p.close()
        p=launch()
        assert "javis" in p.brand.text() and not p.engine.identity.editing
        p.brand.click()
        p.entry.setText("小星")
        p.send()
        wait_reply(p)
        assert "小星" in p.brand.text()
        assert "点" in p.engine.turn("小星，现在几点了？").text
        p.engine.turn("以后你就叫星星吧。")
        assert names.Identity().name=="星星"
        p.engine.turn("你叫我明天去吗？")
        assert names.Identity().name=="星星"
        p.close()
        names.PROFILE.unlink()
        ident=names.Identity()
        assert ident.welcome() and ident.handle("跳过")
        assert names.Identity().welcome() is None
        assert ident.handle("你叫小白吧")
        assert names.Identity().name=="小白"
        print("Naming tests passed")
