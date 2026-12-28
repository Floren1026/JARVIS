from jarvis.ui.desktop import *
from unittest.mock import patch
from PySide6.QtTest import QTest
import numpy as np
import soundfile as sf
import soxr
import sounddevice as sd
from jarvis.voice import Speaker

class Input:
    def __init__(self,callback,**kwargs):
        self.callback=callback
        self.active=False
    def start(self):
        self.active=True
    def abort(self):
        self.active=False
    def close(self):
        self.active=False

def wait_until(fn):
    for i in range(200):
        if fn():
            return
        QTest.qWait(50)
    raise AssertionError("voice state timeout")

app=QApplication([])
import tempfile
from jarvis.core import identity as jarvis_identity,reminders
_profile_dir=tempfile.TemporaryDirectory()
jarvis_identity.PROFILE=Path(_profile_dir.name)/"identity.json"
reminders.DB=Path(_profile_dir.name)/"alerts.sqlite3"
p=Panel()
p.profile.save("agent",[],False,False,confirm_actions=True)
p.setAttribute(Qt.WA_DontShowOnScreen)
p.show()
p.form.hide()
p.entry.setFocus()
QTest.qWait(100)
with patch.object(sd,"InputStream",Input), patch.object(sd,"query_devices",return_value={"default_samplerate":48000}), patch.object(p.tts,"say") as speak:
    p.call.click()
    wait_until(lambda:p.talk.stream is not None)
    p.grab().save(".runtime/voice-preview.png")
    data,rate=sf.read(sys.argv[1],dtype="float32")
    audio=soxr.resample(data,rate,48000)
    silence=np.zeros(96000,dtype="float32")
    wave=np.concatenate((silence,audio,silence))
    first=p.talk.stream
    for i in range(0,len(wave),1920):
        first.callback(wave[i:i+1920,None])
    wait_until(lambda:speak.called and p.talk.stream is not None and p.talk.stream is not first)
    assert p.engine.history and not first.active
    print("auto-resumed",p.engine.history[0]["content"])
    p.talk.pause()
    p.done("conversation","打开记事本")
    wait_until(lambda:p.engine.pending and not p.busy and p.confirm.isVisible())
    assert not p.talk.stream
    p.decline.click()
    wait_until(lambda:p.talk.stream is not None)
    # Feed the same offline recording into the skill argument prompt. The
    # transcript must become literal text, even if it sounds like a preference.
    p.profile.skills.save("随手记",'[["app","记事本"],["write"]]')
    expected=p.engine.history[0]["content"]
    p.talk.pause()
    p.done("conversation","执行技能随手记。")
    wait_until(lambda:p.engine.awaiting_skill_input and not p.busy and p.talk.stream is not None)
    current=p.talk.stream
    for i in range(0,len(wave),1920):
        current.callback(wave[i:i+1920,None])
    wait_until(lambda:p.engine.pending and not p.busy and p.confirm.isVisible())
    assert p.engine.pending=="记事本" and not p.talk.stream
    assert p.engine.plan.steps[1][1]["text"]==expected
    p.decline.click()
    wait_until(lambda:p.talk.stream is not None)
    assert not p.engine.skill_input and not p.engine.pending
    print("Skill dictation, approval, cancellation and voice resume passed")
    p.tts.waiting=True
    wait_until(lambda:p.talk.stream is None)
    p.barge.setChecked(True)
    wait_until(lambda:p.talk.stream is not None)
    for i in range(0,len(wave),1920):
        p.talk.stream.callback(wave[i:i+1920,None])
    wait_until(lambda:p.talk.heard and not p.tts.waiting)
    print("interrupt passed")
    p.stop()
    assert not p.call.isChecked() and not p.talk.stream
    p.call.click()
    p.done("conversation","结束对话。")
    assert not p.call.isChecked()
    print("pause, cancel and stop passed")
p.close()
