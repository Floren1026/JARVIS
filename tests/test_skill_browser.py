"""Run a parameterized skill twice against a local Playwright fixture."""
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from jarvis.core import identity
from jarvis.core.profile import Profile
from jarvis.runtime.session import Harness
from jarvis.tools.browser import Browser

with TemporaryDirectory() as d,patch.object(identity,"PROFILE",Path(d)/"identity.json"):
    h=Harness("","","")
    h.attach(Profile(Path(d)))
    h.browser=Browser(headless=True)
    b=h.browser
    def setup():
        p=b._start()
        p.context.route("**/*",lambda r:r.fulfill(status=200,content_type="text/html; charset=utf-8",
            body="""<title>本地测试</title><input placeholder="关键词"><button
            onclick="document.title=document.querySelector('input').value">查找</button>"""))
    try:
        b.run(setup)
        for cmd,value in [("在 B 站搜索机器学习","机器学习"),("执行技能 视频搜索：天文科普","天文科普"),(None,"物理实验")]:
            if cmd is None:
                assert "本次搜索词" in h.turn("执行技能 视频搜索").text
                cmd=value
            assert h.turn(cmd).pending=="https://www.bilibili.com/"
            assert h.turn("/yes").pending=="关键词"
            assert h.turn("/yes").pending=="查找"
            assert value in h.turn("/yes").text
            assert b.run(lambda:b.page.title())==value
            if value=="机器学习":
                assert "已保存" in h.turn("保存技能 视频搜索").text
                h.reset()
        assert h.profile.skills.get("视频搜索").runs==2
        assert "机器学习" not in str(h.profile.skills.saved())
        assert not h.history
        print("Local browser skill replay passed with new search terms and fresh controls")
    finally:
        b.close()
