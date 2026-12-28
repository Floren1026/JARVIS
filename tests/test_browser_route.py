"""Desktop Bilibili routing, with external launches intercepted and local pages only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from jarvis.core import identity
from jarvis.core.profile import Profile
from jarvis.runtime.session import Harness
from jarvis.tools.browser import Browser
from jarvis.tools import actions

with TemporaryDirectory() as d,patch.object(identity,"PROFILE",Path(d)/"identity.json"),patch.object(actions,"open_web") as launch:
    h=Harness("","","")
    p=Profile(Path(d))
    h.attach(p)
    h.desktop_web=True
    assert h.video_destination()=="默认浏览器"
    p.save_memory("Chrome","browser")
    assert h.video_destination()=="Chrome"
    p.set_video_browser("Edge")
    assert h.video_destination()=="Edge"
    p.set_video_browser("Chrome")
    assert Profile(Path(d)).video_browser()=="Chrome"
    r=h.turn("在 B 站搜索物理实验")
    assert "用Chrome打开" in r.text and r.pending.startswith("https://search.bilibili.com/video?")
    launch.assert_not_called()
    h.turn("/yes")
    launch.assert_called_once_with("Chrome",r.pending)
    launch.reset_mock()
    h.browser.lookup=Browser(headless=True)
    def setup():
        h.browser.lookup._start().context.route("**/*",lambda r:r.fulfill(status=200,content_type="text/html; charset=utf-8",
            body="""<div class="bili-video-card"><a href="https://www.bilibili.com/video/BV1234567894/?ref=test">
                <h3 class="bili-video-card__info--tit">Agent Harness 教程</h3></a>
                <span class="bili-video-card__stats--item">1万</span>
                <span class="bili-video-card__info--date">昨天</span></div>"""))
    try:
        h.browser.lookup.run(setup)
        command="打开 B 站，找一个最近发布的 Agent Harness 教程，直接播放给我看。"
        assert "后台" in h.turn(command).text
        r=h.turn("/yes")
        assert "Chrome" in r.text and h.browser.page is None and h.browser.lookup.headless
        launch.assert_not_called()
        p.save("agent",["web"],False,False)
        assert "关闭" in h.turn("/yes").text
        launch.assert_not_called()
        p.save("agent",[],False,False)
        h.turn(command)
        h.turn("/yes")
        result=h.turn("/yes")
        launch.assert_called_once_with("Chrome","https://www.bilibili.com/video/BV1234567894/")
        assert "已请求" in result.text and h.plan.states==["已核对","已请求"]
        launch.reset_mock()
        auto=h.turn(command,automatic=True)
        assert not auto.pending and auto.spoken=="已让浏览器打开选中的视频。",auto
        launch.assert_called_once_with("Chrome","https://www.bilibili.com/video/BV1234567894/")
        p.set_video_browser("独立浏览器")
        assert not h.video_destination()
        assert h.turn("在B站搜索物理实验").pending=="https://www.bilibili.com/"
        h.turn("/no")
        assert launch.call_count==1
        print("Public lookup, Chrome handoff, destination persistence, web revocation and isolated mode passed")
    finally:
        h.browser.close()
        assert h.browser.lookup.closed

