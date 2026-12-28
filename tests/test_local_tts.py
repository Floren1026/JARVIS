"""Test without opening any audio devices or remote endpoints."""
from unittest.mock import patch
from jarvis.ui.desktop import QApplication, Speaker
from jarvis.voice import local_tts as t
from PySide6.QtTest import QTest
import sounddevice as sd

app = QApplication([])
speaker = Speaker()
assert list(t.phrases("你好，我在这里。明天三点开会。")) == ["你好，我在这里。","明天三点开会。"]
class Out:
    def __init__(self,**kw):
        self.calls=[]
    def start(self): pass
    def stop(self): self.calls.append("stop")
    def close(self): self.calls.append("close")
    def abort(self): self.calls.append("abort")
    def write(self,x): self.calls.append(len(x))

def wave(text,sid,stop):
    yield [0.2]*1600,16000
    yield [0.25]*1600,16000

with patch.object(sd,"query_devices",return_value={"default_samplerate":48000}),patch.object(t,"audio",wave):
    out=Out()
    with patch.object(sd,"OutputStream",return_value=out):
        t.play("测试",0,lambda:False)
    assert out.calls==[1200]*8+["stop","close"],out.calls
    out=Out()
    with patch.object(sd,"OutputStream",return_value=out):
        t.play("测试",0,lambda:len(out.calls)>0)
    assert out.calls==[1200,"abort","close"],out.calls

with patch.object(t,"play") as play, patch("jarvis.voice.speech.synthesize") as edge:
    for index,sid in ((1,0),(2,0),(3,59),(4,3)):
        speaker.select(index)
        speaker.say("明天见。",private=True)
        for _ in range(50):
            QTest.qWait(10)
            if not speaker.active():
                break
        assert not speaker.active() and play.call_args.args[1]==sid
    edge.assert_not_called()
    speaker.select(2)
    play.side_effect=RuntimeError
    with patch.object(speaker,"_sapi") as fallback:
        speaker.say("你好")
        for _ in range(50):
            QTest.qWait(10)
            if fallback.called:
                break
        fallback.assert_called_once_with("你好")
print("Chunk playback, interruption, offline-only routing, selected voice and SAPI fallback passed")
