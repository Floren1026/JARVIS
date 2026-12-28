from jarvis.tools.browser import Browser
from jarvis.runtime.session import Harness

def test_browser():
    b=Browser(headless=True)
    try:
        def fixture():
            p=b._start()
            p.context.route("**/*",lambda route:route.fulfill(status=200,content_type="text/html; charset=utf-8",
              body="""<title>本地测试</title><input placeholder="关键词"><input type=password placeholder="密码">
                <button onclick="document.title=document.querySelector('input').value">查找</button>
                <button>重复</button><button>重复</button><div style="height:4000px">测试内容</div>"""))
        b.run(fixture)
        h=Harness("","","")
        h.browser=b
        assert h.turn("浏览器打开example.org").pending
        assert "本地测试" in h.turn("/yes").text
        controls=h.turn("查看网页控件").text
        print(controls)
        assert "关键词" in controls and "密码" not in controls and not h.history
        assert h.turn("点击第二个").pending=="查找"
        h.turn("/no")
        assert not h.turn("浏览器点击重复").pending
        assert h.turn("浏览器填写关键词：中文测试，然后浏览器点击查找").pending
        r=h.turn("/yes")
        print(r)
        assert r.pending and "核对" in r.text
        assert "中文测试" in h.turn("/yes").text
        assert not h.turn("浏览器填写关键词：覆盖").pending
        h.turn("查看网页控件")
        assert h.turn("点击第2个").pending
        b.run(lambda:b.page.locator("button").first.evaluate("e=>e.remove()"))
        assert "变化" in h.turn("/yes").text
        assert "变化" in h.turn("点击第二个").text
        assert h.turn("浏览器向下滚动").pending
        assert "已向下滚动" in h.turn("/yes").text
        assert h.turn("新建标签页 example.org").pending
        assert "已加载" in h.turn("/yes").text
        assert "2." in h.turn("查看标签页").text
        assert h.turn("切换标签页1").pending
        assert "中文测试" in h.turn("/yes").text
        assert h.turn("关闭标签页2").pending
        assert "当前页面" in h.turn("/yes").text
        def broken():
            b.page.context.route("**/failure",lambda route:route.fulfill(status=503,body="unavailable"))
            b.page.set_content('<a href="https://example.org/failure">失败链接</a>')
        b.run(broken)
        assert h.turn("浏览器点击失败链接，然后打开计算器").pending
        result=h.turn("/yes")
        assert "503" in result.text and not result.pending and h.plan.states[-1]=="未执行",result
        assert h.turn("先浏览器打开example.org，然后填写关键词：茶，最后点击查找").pending
        assert h.turn("/yes").pending=="关键词"
        assert h.turn("/yes").pending=="查找"
        assert "茶" in h.turn("/yes").text
        assert h.plan.states==["已核对","已核对","已请求"]
        assert h.turn("浏览器打开example.org，然后搜索人工智能").pending
        assert h.turn("/yes").pending=="关键词"
        assert h.turn("/yes").pending=="查找"
        assert "人工智能" in h.turn("/yes").text
        assert h.turn("浏览器打开example.org，然后搜索中文测试").pending
        h.turn("/yes")
        assert h.turn("/yes").pending=="查找"
        b.run(lambda:b.page.locator("input").first.fill("changed"))
        assert "未提交搜索" in h.turn("/yes").text
        assert b.run(lambda:b.page.title())=="本地测试"
        b.run(lambda:b.page.set_content('<input placeholder="Search"><input placeholder="搜索">'))
        assert "无法唯一" in h.turn("浏览器搜索猫").text
        h.policy.disabled.add("click")
        assert "关闭" in h.turn("浏览器搜索猫").text
        print("Isolated Chrome passed")
    finally:
        b.close()

if __name__=="__main__":
    test_browser()
