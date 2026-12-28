"""Optional installed Hermes check against a local dummy model. No remote key."""
from pathlib import Path
import json
import threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import sys, subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch
from jarvis.engines import hermes
from jarvis.runtime.session import Harness
from jarvis.core import identity

arrived=threading.Event()
seen=[]
emitted=[]
first="你好，很高兴见到你。"
last="今天过得怎么样？"

class Model(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        payload=json.loads(self.rfile.read(int(self.headers["content-length"])))
        is_chat = any("嗨，今天过得好吗" in str(m.get("content")) for m in payload.get("messages",[]))
        seen.append(payload.get("stream",False))
        print(self.path,"chat" if is_chat else "auxiliary","stream",seen[-1],flush=True)
        self.send_response(200)
        if not seen[-1]:
            self.send_header("Content-Type","application/json")
            self.end_headers()
            self.wfile.write(json.dumps(dict(choices=[dict(index=0,message=dict(role="assistant",content=first+last),finish_reason="stop")])).encode())
            return
        self.send_header("Content-Type","text/event-stream")
        self.end_headers()
        def send(delta,end=None):
            chunk=dict(object="chat.completion.chunk",model="test",created=1,id="chatcmpl-test",choices=[dict(index=0,delta=delta,finish_reason=end)])
            self.wfile.write(("data: "+json.dumps(chunk)+"\n\n").encode())
            self.wfile.flush()
        send(dict(role="assistant",content=first))
        arrived.wait(1)
        send(dict(content=last))
        send({},"stop")
        self.wfile.write(b"data: [DONE]\n\n")

def delta(text):
    if text:
        emitted.append(text)
        arrived.set()

if len(sys.argv)==1:
    with TemporaryDirectory(dir=hermes.ROOT/".runtime") as folder:
        run = subprocess.run([sys.executable,"-X","utf8","-m","tests.check_hermes_stream",folder],capture_output=True,encoding="utf-8",errors="replace",creationflags=subprocess.CREATE_NO_WINDOW)
        print(run.stdout,flush=True)
        if run.returncode:
            raise AssertionError(run.stderr[-1000:])
    sys.exit(0)
d=sys.argv[1]
with patch.object(hermes,"ROOT",Path(d)),patch.object(identity,"PROFILE",Path(d)/"profile.json"), ThreadingHTTPServer(("127.0.0.1",0),Model) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    identity.Identity().save("Jarvis")
    h=Harness("http://127.0.0.1:%s/v1"%server.server_port,"test","fake")
    reply=h.turn("嗨，今天过得好吗？",voice_delta=delta)
    server.shutdown()
    print("Hermes streamed",seen,"parts",len(emitted),flush=True)
    print("final matches",reply.text==first+last,"deltas match","".join(emitted)==reply.text,flush=True)
    assert reply.text==first+last and "".join(emitted)==reply.text and seen[-1] is True
    assert h.voice_delta is None and h.agent.tool_gen_callback is None

