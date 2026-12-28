"""Run the voice chat UI without microphone, playback, network or Windows actions."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from jarvis.ui.desktop import Panel,Qt,QApplication,Center,Speaker
from jarvis.runtime.session import Reply
from jarvis.core import identity,reminders
from jarvis.core.profile import Profile
from jarvis.tools import actions
from PySide6.QtTest import QTest
import sounddevice as sd

class Input:
    def __init__(self,**kwargs):
        self.active=False
    def start(self):
        self.active=True
    def abort(self):
        self.active=False
    def close(self):
        self.active=False

def wait(test):
    for _ in range(150):
        QTest.qWait(40)
        if test():
            return
    raise AssertionError(p.status.text())

app=QApplication([])
with TemporaryDirectory() as d, patch.object(identity,"PROFILE",Path(d)/"identity.json"), patch.object(reminders,"DB",Path(d)/"alerts"), patch.object(sd,"InputStream",Input), patch.object(sd,"query_devices",return_value={"default_samplerate":48000}), patch.object(actions,"open_web",return_value=None) as web, patch.object(Speaker,"say") as speak:
    identity.Identity().save("JARVIS")
    p=Panel()
    p.engine.launcher=lambda name: None
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    p.form.hide()
    p.voice.setChecked(True)
    p.call.click()
    wait(lambda:p.talk.stream is not None)
    first=p.talk.stream
    p.talk.pause()
    p.done("conversation","搜索无人机视觉导航。")
    wait(lambda:not p.busy and p.talk.stream is not None and p.talk.stream is not first)
    assert not p.engine.pending and not p.confirm.isVisible()
    assert web.call_count==1 and "https://www.bing.com/search?q=" in web.call_args.args[1]
    assert speak.call_args.args[0]=="已在浏览器中发起搜索。",speak.call_args
    p.engine.key="test"
    def prepared(args):
        return "local fixture",args["text"],lambda: "已处理测试步骤。"
    with patch("jarvis.runtime.answers.complete",return_value="这是一段多模态综述。"), \
         patch.object(p.engine.browser,"prepare",side_effect=prepared) as prepare:
        for phrase in ("帮我调研一下多模态大模型的发展现状。",
                       "嗯，然后呢，帮我在 B 站找个这个方向的视频来播放吧。"):
            p.talk.pause()
            p.done("conversation",phrase)
            wait(lambda:not p.busy and p.talk.stream is not None)
        assert [call.args[0]["operation"] for call in prepare.call_args_list]==["视频搜索","选片播放"]
        assert all(call.args[0]["text"]=="多模态大模型" for call in prepare.call_args_list)
        assert not p.confirm.isVisible() and p.call.isChecked()
        assert speak.call_args.args[0]=="已让浏览器打开选中的视频。"
        print("Two-turn spoken research -> video handoff and automatic listening resume passed")
    p.engine.key=None
    p.stop()
    p.done("chat",Reply("见[论文](https://arxiv.org/abs/1234)，或 https://example.com/path?key=abc。"))
    assert speak.call_args.args[0]=="见论文，或 网页链接。",speak.call_args
    c=Center(p)
    c.setAttribute(Qt.WA_DontShowOnScreen)
    assert not c.confirm_actions.isChecked()
    c.confirm_actions.setChecked(True)
    c.apply()
    assert Profile(Path(d)).confirm_actions
    c.reject()
    p.send("搜索无人机视觉导航")
    wait(lambda:not p.busy and p.confirm.isVisible())
    assert web.call_count==1 and p.engine.pending
    assert speak.call_args.args[0]=="要在浏览器中搜索吗？"
    p.decline.click()
    wait(lambda:not p.busy and not p.confirm.isVisible())
    assert web.call_count==1
    p.close()
    print("Voice search, listening resume, dialogue links, settings persistence and optional approval passed")

speaker=Speaker()
speaker.online=False
with patch.object(speaker,"_sapi") as local:
    speaker.say("报告见 https://example.com/123?a=b。",private=True)
    local.assert_called_once_with("报告见 网页链接。")
print("Speaker-level URL filtering passed")
