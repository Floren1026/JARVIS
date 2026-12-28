"""Run manually with installed models. No microphone, output device or network."""
from jarvis.ui.desktop import Panel
from jarvis.voice import recognition, local_tts
import numpy as np
import soxr
from unittest.mock import patch
import sounddevice as sd

recognition.prepare()
local_tts.warm(0)
audio = []
class Capture:
    def __init__(self, **kw):
        self.rate = kw["samplerate"]
    def start(self): pass
    def write(self, chunk):
        audio.append(chunk)
    def stop(self): pass
    def close(self): pass

with patch.object(sd, "OutputStream", Capture), patch.object(sd,"query_devices",return_value={"default_samplerate":48000}):
    local_tts.play("今天下午三点的会议改到四点了。请记得带上周报。",0,lambda:False)
samples = soxr.resample(np.concatenate(audio),48000,16000)
text = recognition.transcribe(samples,16000)
print("TTS -> virtual device -> ASR",text)
assert "会议" in text and ("4点" in text or "四点" in text)
for sid in (3,59):
    samples,rate = next(local_tts.audio("你好，我在这里。",sid,lambda:False))
    assert max(samples)>.01 and len(samples)>rate/2
    print("Kokoro",sid,"passed")

