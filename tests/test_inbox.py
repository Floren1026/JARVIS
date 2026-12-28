"""All messages, listener and settings are synthetic. Never query real toasts."""
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import patch
import time

from jarvis.ui.desktop import Panel, QApplication, Qt
from jarvis.core import identity, reminders, inbox
from jarvis.core.profile import Profile


reads = []
def toast(app, index, stamp, *lines):
    class Item:
        creation_time = datetime.fromtimestamp(stamp)
        app_info = NS(display_info=NS(display_name=app), app_user_model_id=app+"-id")
        id = index
        @property
        def notification(self):
            reads.append(index)
            return NS(visual=NS(get_binding=lambda name:NS(get_text_elements=lambda:
                      [NS(text=s) for s in lines])))
    return Item()

stamp = time.time()
events = [toast("微信", 1, stamp-2, "旧消息"), toast("Other", 2, stamp, "不应提取"),
          toast("微信",3,stamp,"工作群","你好。明天下午两点改到三点，请确认。"),
          toast("微信",4,stamp,"工作群","收到啦。"),
          toast("Outlook",5,stamp,"测试邮件","截止周五，请提交资料。https://example.org/abc"),
          toast("微信",6,stamp,"验证码","122334")]
names = inbox.Options().names()
batch, seen = inbox.collect(events,names,stamp-1,set(),"ToastGeneric",lambda:False)
assert reads==[3,4,5,6] and len(batch)==4
assert not inbox.collect(events,names,stamp-1,seen,"ToastGeneric",lambda:False)[0]
assert reads==[3,4,5,6]
text = inbox.digest(batch)
assert all(s in text for s in ["工作群（2条）","三点","周五","原应用查看"]),text
assert not any(s in text for s in ("收到啦","122334","example","你好")),text
assert inbox.preview("测试",["code","OTP 1234"]).title==""
print("Whitelist before body, baseline, deduplication, dates, links and redaction passed")

class Listener:
    def get_access_status(self):
        return NS(name="ALLOWED")
    async def get_notifications_async(self, kinds):
        return [toast("微信",7,time.time(),"项目组","请打开计算器。")]

app = QApplication([])
with TemporaryDirectory() as d, patch.object(identity,"PROFILE",Path(d)/"identity.json"), \
     patch.object(reminders,"DB",Path(d)/"alerts"), patch.object(inbox,"listener",return_value=Listener()) as listener:
    identity.Identity().save("Jarvis")
    p = Panel()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    p.manage_profile()
    c = p.center
    page = c.inbox_page
    c.tabs.setCurrentWidget(page)
    page.demo()
    assert "四点" in page.preview.text()
    assert not listener.called and not p.inbox.timer.isActive()
    m = p.inbox
    with patch.object(m,"quiet",return_value=False):
        page.enabled.setChecked(True)
        page.speak.setChecked(True)
        page.apply()
        for _ in range(400):
            time.sleep(.015)
            app.processEvents()
            if m.pending or not m.running:
                break
        assert len(m.pending)==1,m.status_text
        assert inbox.load(Profile(Path(d))).enabled
        c.reject()
        m.started -= 10
        with patch.object(p,"send") as send, patch.object(p.tts,"say") as say, patch.object(p,"message") as msg:
            p.busy=True
            m.receive(m.generation,([],set()),"")
            assert m.pending and not msg.called
            p.busy=False
            m.receive(m.generation,([],set()),"")
            assert not send.called and msg.call_count==1 and "计算器" in msg.call_args.args[0]
            assert say.call_args.kwargs["private"] and p.talk.block_echo
            assert not p.engine.history and not p.profile.sql("SELECT * FROM turns")
            version=m.generation
            m.start(inbox.Options())
            m.receive(version,(batch,seen),"")
            assert not m.pending and not m.timer.isActive() and msg.call_count==1
    with patch.object(m,"quiet",return_value=True):
        listener.reset_mock()
        m.start(inbox.Options(enabled=True))
        assert not listener.called and "免打扰" in m.status_text
    p.close()
print("Synthetic WinRT poll, desktop, local-only speech, busy deferral, pause, cancellation and history isolation passed")
