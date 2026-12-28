"""Replay the reported phrase and browser interruptions in isolated Chromium."""
from datetime import date
from jarvis.tools import bilibili as bili
from jarvis.tools.browser import Browser
from jarvis.runtime.session import Harness

phrase="jarvis，帮我打开 B 站，找一个最近发布的、播放量比较高的 Agent Harness 教程，直接播放给我看。"
req=bili.Request("Agent Harness 教程",30,True)
assert bili.parse(phrase)==req, bili.parse(phrase)
assert bili.parse("请在哔哩哔哩搜索 Python 教程并播放")==bili.Request("Python 教程")
assert not bili.parse("不要在B站播放 Python 教程")
assert not bili.parse("在B站搜索播放量高的视频")
assert bili.views("1.3亿")==130000000 and bili.views("3.6万")==36000
assert bili.published("· 12月31日",date(2026,1,2))==date(2025,12,31)
assert not bili.video_id("https://www.bilibili.com.invalid/video/BV1234567890/")

def card(key,title,views,day):
    return f"""<div class="bili-video-card"><a href="https://www.bilibili.com/video/BV123456789{key}/?abc=1">
      <h3 class="bili-video-card__info--tit">{title}</h3></a>
      <span class="bili-video-card__stats--item">{views}</span>
      <span class="bili-video-card__info--date">· {day}</span></div>"""

cards=(card(1,"Agent Harness 实战教程","12万","50天前")+
       card(2,"无关教程","990万","今天")+
       card(3,"Agent Harness 教程 A","999","昨天")+
       card(4,"Agent Harness 教程 B","2.1万","3天前")+
       card(5,"Agent Harness 教程 C","5万","未知"))
home='<input class="nav-search-input" placeholder="热门推荐"><div>图标</div>'
# Silent stream from a blank test canvas exercises Chromium's actual media clock.
video="""<div id="bilibili-player"><video muted></video></div><script>
let v=document.querySelector('video'), c=document.createElement('canvas');
const ctx=c.getContext('2d');
setInterval(()=>ctx.fillRect(0,0,1,1),50);
v.srcObject=c.captureStream(15);
</script>"""
h=Harness("","","")
b=h.browser=Browser(headless=True)
state={"results":cards,"video":video}
visits=[]
def route(r):
    url=r.request.url
    visits.append(url)
    body=state["results"] if "search.bilibili" in url else state["video"] if "/video/BV" in url else home
    r.fulfill(status=200,content_type="text/html; charset=utf-8",body=body)

try:
    b.run(lambda:b._start().context.route("**/*",route))
    assert h.turn(phrase).pending==bili.search_url(req.query) and not visits
    prompt=h.turn("/yes")
    assert prompt.pending.endswith("BV1234567894/") and "21,000" in prompt.text,prompt
    assert not any("/video/BV" in u for u in visits)
    assert h.turn("继续执行").pending==prompt.pending
    result=h.turn("/yes")
    assert "进度正在前进" in result.text and not result.pending,result
    assert not h.history and h.plan.states==["已核对","已核对"]
    assert "没有可安全" in h.turn("继续执行").text
    print("Exact phrase, relevance/date/views, explicit approvals and Chromium playback clock passed")

    state["results"]=card(1,"Agent Harness 教程","1万","31天前")
    h.turn(phrase)
    paused=h.turn("/yes")
    assert "已暂停" in paused.text and h.plan.resume_page,paused
    n=len(visits)
    b.run(lambda:b.page.set_content(cards))
    assert h.turn("继续执行。").pending.endswith("BV1234567894/")
    assert len(visits)==n and h.plan.states==["已核对","待确认"]
    b.run(lambda:b.page.set_content(card(4,"被替换的主题","100","今天")))
    assert "已变化" in h.turn("/yes").text and len(visits)==n
    assert not h.turn("继续执行").pending
    h.turn(phrase)
    h.turn("/yes")
    assert "已取消" in h.turn("取消").text and not h.turn("继续执行").pending
    h.turn(phrase)
    h.turn("/yes")
    b.run(lambda:b.page.evaluate("history.pushState({},'', '/different')"))
    assert "切换页面" in h.turn("继续执行").text
    state["results"]=cards
    h.turn(phrase)
    h.turn("/yes")
    h.policy.disabled.add("click")
    assert "关闭" in h.turn("/yes").text
    h.policy.disabled.clear()
    print("No silent broadening, resume, stale page, replacement, cancellation and permission checks passed")

    assert h.turn("在 B 站搜索中文教程").pending
    r=h.turn("/yes")
    assert r.pending==bili.search_url("中文教程") and len(h.plan.steps)==2,r
    assert "已打开 B 站搜索页" in h.turn("/yes").text
    b.run(lambda:b.page.goto("https://example.org/"))
    assert "已暂停" in h.turn("浏览器搜索物理实验").text
    b.run(lambda:b.page.set_content('<input placeholder="关键词"><button>搜索</button>'))
    assert "关键词" in h.turn("查看网页控件").text
    assert h.turn("继续执行").pending=="关键词"
    assert h.turn("/yes").pending=="搜索"
    h.turn("/no")
    assert not h.turn("继续执行").pending
    state["video"]='<div id="bilibili-player"><video></video></div>'
    h.turn(phrase)
    h.turn("/yes")
    r=h.turn("/yes")
    assert "未核对到播放进度" in r.text and "未确认结果" in h.plan.states,r
    assert not h.turn("继续执行").pending
    print("Bilibili dynamic prompt fallback, generic control retry and stalled media detection passed")
finally:
    b.close()

