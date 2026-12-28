"""QT + OpenAI SDK + audio queue, with deterministic local fixtures only."""
import asyncio
import json
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch
import httpx
from openai import OpenAI
from jarvis.ui.desktop import Panel, QApplication, Qt
from jarvis.core import identity, reminders
from jarvis.engines.connection import complete
from jarvis.voice import local_tts as t
from jarvis.voice.sentence_divider import boundary
import sounddevice as sd

assert boundary("好的，现在开始。",True)==8
assert boundary("当然可以，我们",True)==5
assert not boundary("共计 1,234.56",True)
assert not boundary("参考 https://example.org/path?x=3",True)
app=QApplication([])
sent, writes = [], []
release = Event()

def wait(fn, seconds=10):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        app.processEvents()
        if fn():
            return
        time.sleep(.01)
    raise AssertionError((sent,writes,p.status.text(),p.busy,p.tts.waiting))

class Out:
    def __init__(self,**kw): pass
    def start(self): pass
    def abort(self): pass
    def stop(self): pass
    def close(self): pass
    def write(self,x): writes.append(round(float(x[0]),2))

class Input:
    def __init__(self,**kw): self.active=False
    def start(self): self.active=True
    def abort(self): self.active=False
    def close(self): self.active=False

def audio(text,sid,cancelled):
    sent.append(text)
    yield [.1]*240,24000

first="当然可以，"
second="让我来举个例子。"
last="你觉得怎么样"
class Body(httpx.SyncByteStream):
    def __iter__(self):
        def packet(delta,reason=None):
            return ("data: "+json.dumps(dict(choices=[dict(index=0,delta=delta,finish_reason=reason)]))+"\n\n").encode()
        yield packet(dict(reasoning_content="不能朗读。"))
        yield packet(dict(content=first[:2]))
        yield packet(dict(content=first[2:]))
        assert release.wait(15)
        yield packet(dict(content=second+last))
        yield packet({},"stop")
        yield b"data: [DONE]\n\n"

def server(req):
    assert json.loads(req.content)["stream"] is True
    return httpx.Response(200, headers={"content-type":"text/event-stream"},stream=Body())

def client(**kw):
    return OpenAI(**kw,http_client=httpx.Client(transport=httpx.MockTransport(server)))

async def edge(text):
    sent.append(text)
    await asyncio.sleep(.12 if text==first else .005)
    return ([.1 if text==first else .2]*240,24000)

with TemporaryDirectory() as d, patch.object(identity,"PROFILE",Path(d)/"identity.json"), \
     patch.object(reminders,"DB",Path(d)/"alerts"), patch.object(sd,"OutputStream",Out), \
     patch.object(sd,"InputStream",Input),patch.object(sd,"query_devices",return_value={"default_samplerate":24000}), \
     patch.object(t,"audio",audio),patch.object(t,"warm"),patch("openai.OpenAI",client), \
     patch("jarvis.voice.speech.synthesize",edge):
    identity.Identity().save("jarvis")
    p=Panel()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    p.form.hide()
    p.engine.key="test"
    p.voice.setChecked(True)
    p.output.setCurrentIndex(2)
    p.send("帮我介绍一下大模型")
    wait(lambda: writes)
    assert p.busy and not release.is_set() and sent==[first]
    release.set()
    wait(lambda:not p.busy and not p.tts.active())
    assert sent==[first,second,last] and writes==[.1]*3,(sent,writes)
    assert p.engine.history[-1]["content"]==first+second+last
    print("First audio before model completion; no repeat or reasoning leakage")

    class Hermes:
        stream_delta_callback=tool_gen_callback=None
        def run_conversation(self,*a,**kw):
            kw["stream_callback"](first)
            kw["stream_callback"](second)
            return dict(final_response=first+second,messages=[])
    agent=Hermes()
    with patch.object(p.engine,"_engine",return_value=agent):
        writes.clear()
        sent.clear()
        p.output.setCurrentIndex(1)
        p.send("我今天有一点累")
        wait(lambda:not p.busy and not p.tts.active())
        assert writes==[.1,.2], (writes,sent,p.status.text())
        assert agent.stream_delta_callback is None and p.engine.voice_delta is None
        print("Hermes scoped callback and ordered concurrent online synthesis passed")

    writes.clear()
    sent.clear()
    release.clear()
    p.output.setCurrentIndex(2)
    p.call.click()
    p.send("请讲讲机器学习")
    wait(lambda:writes)
    p.record()
    wait(lambda:p.talk.stream is not None)
    assert p.engine.interrupt.is_set()
    release.set()
    wait(lambda:not p.busy)
    assert p.call.isChecked() and not p.tts.active() and sent==[first]
    assert p.engine.history[-1]["content"]==first+second
    p.stop()
    p.close()
    print("Interrupted generation never resumed; microphone and turn history recovered")

    def server(req):
        return httpx.Response(200,json=dict(choices=[dict(message=dict(content="兼容接口"),finish_reason="stop")]))
    assert complete("https://example.invalid","model","test",[],max_tokens=60,timeout=3,delta=sent.append)=="兼容接口"
    print("Non-streaming JSON compatibility passed")

