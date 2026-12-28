"""Real JSON client, local model fixture and fake Windows controls."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from threading import Thread
import json

from jarvis.core import identity
from jarvis.core.profile import Profile
from jarvis.runtime.session import Harness
from jarvis.tools import windows
from jarvis.engines import planning


def open_app(target):
    return dict(state="next",tool="jarvis_open",args=dict(target=target),remaining=["写入文字"])


write=dict(state="next",tool="jarvis_window",args=dict(window="记事本",operation="输入",control="",text="周会提纲"))
done=dict(state="done")
ask=dict(state="ask",question="要准备哪个应用？")
requests=[]


class Endpoint(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert body["response_format"]=={"type":"json_object"} and len(body["messages"])==2
        data=json.loads(body["messages"][-1]["content"])
        assert "私人" not in str(data)
        requests.append(data)
        if not data["clarifications"]:
            reply=ask
        elif not data["events"]:
            reply=open_app("记事本")
        elif len(data["events"])==1:
            reply=write if data["events"][0]["signal"]=="已核对新窗口" else dict(state="blocked")
        else:
            assert data["events"][-1]["status"]=="已核对"
            reply=done
        response=dict(id="loop",created=1,model="test",object="chat.completion",
                      choices=[dict(index=0,finish_reason="stop",
                          message=dict(role="assistant",content=json.dumps(reply)))])
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.end_headers()
        self.wfile.write(json.dumps(response).encode())


with TemporaryDirectory() as temp,patch.object(identity,"PROFILE",Path(temp)/"identity.json"),ThreadingHTTPServer(("127.0.0.1",0),Endpoint) as server:
    Thread(target=server.serve_forever,daemon=True).start()
    p=Profile(Path(temp))
    launched=[]
    h=Harness(f"http://127.0.0.1:{server.server_port}/v1","test","fake",launched.append)
    h.attach(p)
    old=dict(handle=1,pid=4,title="私人笔记 - 记事本")
    new=dict(handle=2,pid=4,title="私人新窗口 - 记事本")
    start="自主执行：准备记录周会提纲"
    assert "补充目标" in h.turn(start).text
    assert "待补充" in h.turn("/plan").text
    assert "敏感" in h.turn("补充目标：密码").text and len(requests)==1
    assert h.turn("补充目标：记事本").pending=="记事本"
    assert "后续设想" in h.turn("/plan").text and not launched and len(requests)==2
    rows=[dict(id="1",kind="fill",name="")]
    with patch.object(windows,"windows",side_effect=[[old],[old,new],[old,new],[old,new]]),patch.object(windows,"automation",side_effect=[rows,True]) as auto:
        assert h.turn("/yes").pending==new["title"]
        assert len(requests)==3 and launched==["记事本"]
        last=h.turn("/yes")
        assert not last.pending and "规划已结束" in last.text,last
        assert auto.call_args.args[0]==new and auto.call_args.kwargs["text"]=="周会提纲"
    assert h.plan.states==["已核对","已核对"] and not h.history and not p.sessions()
    assert len(requests)==4
    assert "补充目标" in h.turn(start).text
    assert h.turn("/answer 记事本").pending
    with patch.object(windows,"windows",return_value=[old]),patch.object(windows,"select",side_effect=ValueError):
        assert "不足" in h.turn("/yes").text
    assert h.plan.states==["已请求"] and not h.pending
    server.shutdown()
    print("Loopback planner, clarification, fresh window binding, evidence-driven branching and privacy passed")

    with patch.object(planning,"decide") as decide,patch.object(windows,"windows",return_value=[]),patch.object(windows,"select",side_effect=ValueError):
        decide.side_effect=[ask]
        h.turn(start)
        assert "取消" in h.turn("取消").text and not h.turn("补充目标：计算器").pending
        assert decide.call_count==1
        p.save("plan",[],False,False)
        assert "执行模式" in h.turn(start).text and decide.call_count==1
        p.save("agent",[],False,False)
        launched.clear()
        decide.side_effect=[open_app("记事本")]
        assert h.turn(start).pending
        p.save("agent",["app"],False,False)
        assert "关闭" in h.turn("/yes").text and not launched
        p.save("agent",[],False,False)
        decide.side_effect=[open_app("记事本"),write]
        assert h.turn(start).pending
        assert "未操作已有窗口" in h.turn("/yes").text and not h.pending
        decide.side_effect=[open_app("记事本"),open_app("记事本")]
        assert h.turn(start).pending
        assert "重复" in h.turn("/yes").text and not h.pending
        decide.side_effect=[open_app("画图"),planning.ConnectionIssue("HTTP 429")]
        assert h.turn(start).pending
        result=h.turn("/yes")
        assert "429" in result.text and "已请求" in result.text and not h.pending
        assert launched.count("画图")==1
        decide.side_effect=[dict(state="next",tool="jarvis_open",args=dict(target="画图",hidden=True)),
                            {"state":"next","tool":"shell","args":{}},None,done]
        for _ in range(4):
            assert not h.turn(start).pending and not h.execute
        decide.side_effect=[open_app("不存在的应用"),open_app("计算器"),done]
        with patch("jarvis.tools.actions.matches",return_value=[]):
            reply=h.turn(start)
            assert "重新规划" in reply.text and reply.pending=="计算器",reply
            assert h.plan.states==["未执行","待确认"]
            h.turn("/no")
            assert not h.turn("/yes").pending
        assert "计算器" not in launched
        decide.side_effect=[open_app("记事本")]
        assert h.turn(start).pending
        h.interrupt.set()
        assert not h.turn("/yes").pending and launched.count("记事本")==2
        decide.side_effect=[open_app(n) for n in ("计算器","画图","记事本","下载","文档")]
        assert h.turn(start).pending
        for _ in range(4):
            assert h.turn("/yes").pending
        assert "五步上限" in h.turn("/yes").text and not h.pending
        decide.side_effect=[ask]*8
        h.turn(start)
        for _ in range(7):
            assert "补充目标" in h.turn("补充目标 计算器").text
        assert "轮次上限" in h.turn("补充目标 计算器").text and not h.pending
        def revoke(*args):
            p.save("agent",["app"],False,False)
            return open_app("记事本")
        decide.side_effect=revoke
        assert "权限已变化" in h.turn(start).text and not h.pending
        h.reset()
        assert not h.plan and not h.history
        print("Policy, cancellation, malformed plans, retry limits, no blind replay and bounded loops passed")

