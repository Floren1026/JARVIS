"""Offline integration test with real Hermes and a loopback chat endpoint."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading, json

class Mock(BaseHTTPRequestHandler):
    requests = 0
    def do_GET(self):
        self.send_response(404)
        self.end_headers()
    def log_message(self,*args):
        pass
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if not data.get("tools"):
            self.send_response(400)
            self.end_headers()
            return
        names = {t["function"]["name"] for t in data["tools"]}
        print(self.path, names, flush=True)
        assert names == {"jarvis_calculate","jarvis_clock","jarvis_open","jarvis_web","jarvis_find_apps","jarvis_remind","jarvis_window","jarvis_browser","jarvis_media"}
        last = data["messages"][-1]
        opening = any("把计算器打开" in str(m.get("content")) for m in data["messages"])
        if "刚才结果" in str(last.get("content")):
            assert "390507" in str(data["messages"][:-1])
            msg = dict(role="assistant", content="刚才是390507。")
            reason = "stop"
        elif last["role"] == "tool":
            assert ("计算器" if opening else "390507") in last["content"], last
            msg = dict(role="assistant", content="结果是390507。")
            reason = "stop"
        else:
            msg = dict(role="assistant", content=None, tool_calls=[dict(id="calc1", type="function",
                function=dict(name="jarvis_open", arguments=json.dumps(dict(target="计算器"))) if opening else dict(name="jarvis_calculate", arguments=json.dumps(dict(a=589,op="*",b=663))))])
            reason = "tool_calls"
        body = json.dumps(dict(id="test", object="chat.completion", created=123, model="deepseek-flash",
            choices=[dict(index=0, message=msg, finish_reason=reason)], usage=dict(prompt_tokens=10,completion_tokens=5,total_tokens=15))).encode()
        self.send_response(200)
        if data.get("stream"):
            if reason == "tool_calls":
                msg["tool_calls"][0]["index"] = 0
            chunk = dict(id="test", object="chat.completion.chunk", created=123, model="deepseek-flash",
                         choices=[dict(index=0,delta=msg,finish_reason=reason)])
            body = ("data: "+json.dumps(chunk)+"\n\ndata: [DONE]\n\n").encode()
            self.send_header("Content-Type","text/event-stream")
        else:
            self.send_header("Content-Type","application/json")
        self.end_headers()
        self.wfile.write(body)
        Mock.requests += 1

def test_harness():
    from jarvis.runtime.session import Harness, clock
    with ThreadingHTTPServer(("127.0.0.1",0),Mock) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            launched = []
            app = Harness(f"http://127.0.0.1:{server.server_port}/v1","deepseek-flash","fake",launched.append)
            first = app.turn("现在几点了？")
            print(first, flush=True)
            assert first.text == clock() and not Mock.requests
            answer = app.turn("在计算器里进行589乘上663的计算。")
            assert "390507" in answer.text and answer.tools == ("jarvis_calculate",)
            assert "390507" in app.turn("刚才结果是多少").text
            assert app.turn("请把计算器打开").pending == "计算器"
            app.turn("/no")
            app.turn("/yes")
            assert not launched
            assert app.turn("请把计算器打开").pending == "计算器"
            app.turn("/yes")
            app.turn("/yes")
            assert launched == ["计算器"]
            app.reset()
            assert not app.history and app.pending is None
            print("Standalone Hermes test passed")
        finally:
            server.shutdown()


if __name__ == "__main__":
    test_harness()
