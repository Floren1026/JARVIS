"""Optional integration check: real speech models, a virtual output and a gated response."""
import sys
import time
from unittest.mock import patch
from jarvis.ui.desktop import QApplication, Speaker
from jarvis.voice.live import LiveSpeech
from jarvis.voice import local_tts
import sounddevice as sd
import soundfile as sf
import numpy as np
from jarvis.paths import RUNTIME

app=QApplication([])
speaker=Speaker()
remote="--edge" in sys.argv
speaker.select(1 if remote else 2)
if not remote:
    local_tts.model(0)
samples=[]
class Capture:
    def __init__(self,**kw): pass
    def start(self): pass
    def stop(self): pass
    def close(self): pass
    def abort(self): pass
    def write(self,data):
        if not samples:
            print("first audio", round(time.monotonic()-start,2),flush=True)
        samples.append(data.copy())

def wait(fn):
    while not fn():
        app.processEvents()
        assert time.monotonic()-start<35
        time.sleep(.01)

with patch.object(sd,"OutputStream",Capture),patch.object(sd,"query_devices",return_value={"default_samplerate":24000}),patch.object(speaker,"_sapi") as fallback:
    live=LiveSpeech(speaker)
    start=time.monotonic()
    lead="今天下午的会议，"
    tail="已经从三点改到四点了。出发前记得带上周报。"
    live.push(lead)
    wait(lambda:len(samples)>0)
    assert not live.closed
    live.push(tail)
    assert live.finish(lead+tail)
    wait(lambda:not speaker.active())
    assert not fallback.called
    data=np.concatenate(samples)
    assert len(data)>24000*3
    sf.write(str(RUNTIME/("stream-edge.wav" if remote else "stream-melo.wav")),data,24000)
    print("duration",round(len(data)/24000,2))

