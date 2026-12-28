"""Desktop IME and provider selection, without credentials or any remote traffic."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
import threading,time
import json
from jarvis.ui.desktop import QApplication,Panel,Qt,Center
from jarvis.core import identity,reminders
from jarvis.engines.connection import chat_settings,ConnectionIssue
from PySide6.QtTest import QTest
from PySide6.QtGui import QInputMethodEvent

for url in ("http://example.com/v1","https://user:pass@server/v1","http://localhost.example.com/v1",
            "https://localhost:99999/v1","https://localhost/v1?key=redacted","https://bad host","https://bad\\path"):
    try:
        chat_settings(url,"test","test")
        raise AssertionError(url)
    except ConnectionIssue:
        pass
assert chat_settings("http://localhost:1240/v1/chat/completions/","test","")==("http://localhost:1240/v1","test","local")

seen=[]
class API(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        seen.append((self.path,data["model"],data["messages"]))
        if self.headers.get("Authorization")!="Bearer fake":
            self.send_response(401)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.end_headers()
        self.wfile.write(b'{"choices":[{"message":{"role":"assistant","content":"OK"}}]}')

app=QApplication([])
with TemporaryDirectory() as d,patch.object(identity,"PROFILE",Path(d)/"identity.json"),patch.object(reminders,"DB",Path(d)/"alerts"),ThreadingHTTPServer(("127.0.0.1",0),API) as api:
    threading.Thread(target=api.serve_forever,daemon=True).start()
    identity.Identity().save("JARVIS")
    p=Panel()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    f=p.form
    f.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    p.entry.setFocus()
    QTest.qWait(100)
    hint=p.entry.placeholderText()
    assert hint
    app.sendEvent(p.entry,QInputMethodEvent("di da",[]))
    assert not p.entry.text() and not p.entry.placeholderText() and p.entry.composing
    p.grab().save(".runtime/ime-preview.png")
    app.sendEvent(p.entry,QInputMethodEvent("",[]))
    assert p.entry.placeholderText()==hint and not p.entry.composing
    app.sendEvent(p.entry,QInputMethodEvent("zhong",[]))
    event=QInputMethodEvent()
    event.setCommitString("中")
    app.sendEvent(p.entry,event)
    assert p.entry.text()=="中" and not p.entry.composing
    original=p.starters.geometry()
    def wait():
        for i in range(1200):
            time.sleep(.020)
            QTest.qWait(10)
            if not p.busy:
                return
        import faulthandler
        faulthandler.dump_traceback()
        raise AssertionError(("model probe timeout",seen))
    p.setup.click()
    wait()
    assert f.isVisible() and f.isWindow() and original==p.starters.geometry()
    assert f.model.currentText()=="deepseek-flash"
    f.grab().save(".runtime/connect-preview.png")
    f.key.setText("old")
    f.provider.setCurrentText("OpenAI")
    assert not f.key.text() and f.url.text()=="https://api.openai.com/v1"
    f.provider.setCurrentIndex(3)
    f.key.setText("old")
    url=f"http://127.0.0.1:{api.server_port}/v1"
    f.url.setText(url+"/chat/completions")
    assert not f.key.text()
    f.model.setEditText("my/custom-model")
    f.key.setText("fake")
    f.verify.click()
    wait()
    assert p.engine.url==url and p.engine.key=="fake" and p.engine.model=="my/custom-model",p.status.text()
    assert seen==[("/v1/chat/completions","my/custom-model",[{"role":"user","content":"Reply OK"}])]
    assert f.isHidden() and not p.key.text() and p.entry.text()=="中" and p.engine.desktop_web
    with patch.object(p.engine,"_engine") as agent:
        agent.return_value.run_conversation.return_value=dict(failed=True,error="HTTP 422")
        reply=p.engine.turn("你好，今天心情好吗")
        assert "单轮文字" in reply.text and "OK" in reply.text
        assert seen[-1][0]=="/v1/chat/completions" and len(seen[-1][-1])==2
    old=p.engine
    p.setup.click()
    f.key.setText("bad")
    f.verify.click()
    wait()
    assert p.engine is old and "401" in f.feedback.text() and f.isVisible()
    f.reject()
    assert not f.key.text()
    c=Center(p)
    c.setAttribute(Qt.WA_DontShowOnScreen)
    c.show()
    c.nav.setCurrentRow(c.nav.count()-1)
    c.browser_choice.setCurrentText("Chrome")
    c.save_browser()
    assert p.engine.video_destination()=="Chrome"
    c.grab().save(".runtime/browser-settings-preview.png")
    c.close()
    p.close()
    api.shutdown()
    print("Chinese IME, stand-alone dialog, endpoint validation, loopback API switch, errors and browser preference passed")

