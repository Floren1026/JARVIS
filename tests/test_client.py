from jarvis.ui.desktop import *
from PySide6.QtTest import QTest
from jarvis.engines.connection import diagnose
import wave, numpy as np
app=QApplication([])
import tempfile
from jarvis.core import identity as jarvis_identity, reminders
_profile_dir=tempfile.TemporaryDirectory()
jarvis_identity.PROFILE=Path(_profile_dir.name)/"identity.json"
reminders.DB=Path(_profile_dir.name)/"alerts.sqlite3"
p=Panel()
p.setAttribute(Qt.WA_DontShowOnScreen)
p.show()
QTest.qWait(200)
p.grab().save(".runtime/preview.png")
p.entry.setText("现在几点了？")
p.send()
for _ in range(100):
    QTest.qWait(50)
    if not p.busy:
        break
assert not p.busy, p.status.text()
assert "点" in p.feed.itemAt(3).widget().text()
p.collapse()
assert p.height()==206
p.expand()
p.key.setText("   ")
p.connect_api()
assert "Key" in p.status.text()
assert "余额" in diagnose("HTTP 402")
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
class API(BaseHTTPRequestHandler):
    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert data["messages"]==[{"role":"user","content":"Reply OK"}]
        if self.headers.get("Authorization")!="Bearer fake":
            self.send_response(401)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.end_headers()
        self.wfile.write(b'{"choices":[{"message":{"role":"assistant","content":"OK"}}]}')
with ThreadingHTTPServer(("127.0.0.1",0),API) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url=f"http://127.0.0.1:{server.server_port}"
    assert direct(url,"mock","fake")=="OK"
    try:
        direct(url,"mock","wrong")
        assert False
    except ConnectionIssue as exc:
        assert "401" in str(exc)
    server.shutdown()
print("SAPI", p.tts.voice is not None)
p.close()
if len(sys.argv)>1:
    with wave.open(sys.argv[1],"rb") as f:
        data=np.frombuffer(f.readframes(f.getnframes()),dtype="<i2").astype("float32")/32768
        text=transcribe(data,f.getframerate())
        print(text)
        assert text
print("UI test passed")

