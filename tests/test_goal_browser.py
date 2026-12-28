"""Real isolated Chromium and dynamic observation after search."""
from unittest.mock import patch

from jarvis.runtime.session import Harness
from jarvis.tools.browser import Browser

h=Harness("","fake","fake")
b=h.browser=Browser(headless=True)


def setup():
    page=b._start()
    page.context.route("**/*",lambda r:r.fulfill(status=200,content_type="text/html; charset=utf-8",
        body="""<title>私人测试页面</title><p>私人网页内容</p><input placeholder="关键词">
             <button onclick="document.title='私人结果-'+document.querySelector('input').value">查找</button>"""))


def decide(url,model,key,payload):
    assert "私人" not in str(payload)
    events=payload["events"]
    if not events:
        args=dict(operation="打开",target="B站",text="")
    elif len(events)==1:
        assert "有唯一搜索框" in events[-1]["signal"],events
        args=dict(operation="搜索",target="",text="物理实验")
    else:
        assert "发生变化" in events[-1]["signal"] and events[-1]["status"]=="已请求"
        return dict(state="done")
    return dict(state="next",tool="jarvis_browser",args=args)


try:
    b.run(setup)
    with patch("jarvis.engines.planning.decide",side_effect=decide) as model:
        assert h.turn("自主执行：在B站查物理实验").pending=="https://www.bilibili.com/"
        assert h.turn("/yes").pending=="关键词"
        assert h.turn("/yes").pending=="查找"
        assert model.call_count==2
        result=h.turn("/yes")
        assert "仍需核对" in result.text and model.call_count==3,result
        assert "物理实验" in b.run(lambda:b.page.title())
        assert not h.history and h.plan.states==["已核对","已核对","已请求"]
        assert h.turn("自主执行：在B站查物理实验").pending
        assert h.turn("/yes").pending=="关键词"
        b.run(lambda:b.page.evaluate("document.title='页面被替换'"))
        failed=h.turn("/yes")
        assert "网页已变化" in failed.text and not h.pending,failed
        assert b.run(lambda:b.page.locator("input").input_value())==""
        print("Headless browser feedback, separate approvals, search verification and privacy passed")
finally:
    b.close()

