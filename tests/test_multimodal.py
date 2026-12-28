from jarvis.ui.desktop import QApplication
from jarvis.engines.vision import ask, endpoint, ConnectionIssue
from PySide6.QtGui import QImage
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import threading,json


class Local(BaseHTTPRequestHandler):
    def do_POST(self):
        req=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert self.path=="/v1/chat/completions"
        assert len(req["messages"])==2 and "tools" not in req
        query,image=req["messages"][-1]["content"]
        assert query["text"]=="识别颜色" and image["image_url"]["url"].startswith("data:image/png;base64,iVBOR")
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.end_headers()
        self.wfile.write(b'{"choices":[{"message":{"content":"blue"}}]}')

if __name__=="__main__":
    app=QApplication([])
    pic=QImage(32,32,QImage.Format_RGB32)
    pic.fill(0xff0000ff)
    with ThreadingHTTPServer(("127.0.0.1",0),Local) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        assert ask((f"http://127.0.0.1:{server.server_port}/v1","test","fake"),"识别颜色",pic)=="blue"
        server.shutdown()
    try:
        endpoint("http://example.org")
        assert False
    except ConnectionIssue:
        pass
    print("Image transport passed")
