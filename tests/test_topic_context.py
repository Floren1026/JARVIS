"""Two real turns through the harness, local HTML in a headless browser, no external visits."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlsplit,parse_qs

from jarvis.core import identity
from jarvis.core.profile import Profile
from jarvis.runtime import topics
from jarvis.runtime.session import Harness
from jarvis.tools import actions,bilibili as bili
from jarvis.tools.browser import Browser

question="帮我调研一下多模态大模型的发展现状"
followup="打开 B 站找一个教程播放"
topic="多模态大模型"
tutorial=topic+" 教程"
def card(n,title,views):
    return f"""<div class="bili-video-card"><a href="https://www.bilibili.com/video/BV123456789{n}/">
        <h3 class="bili-video-card__info--tit">{title}</h3></a>
        <span class="bili-video-card__stats--item">{views}</span>
        <span class="bili-video-card__info--date">昨天</span></div>"""
cards=card(1,"别的主题教程","99万")+card(2,"多模态大模型实战教程","1200")+card(3,"Python 教程","5000")
visits=[]
def route(r):
    visits.append(parse_qs(urlsplit(r.request.url).query).get("keyword"))
    r.fulfill(status=200,content_type="text/html; charset=utf-8",body=cards)

with TemporaryDirectory() as d,patch.object(identity,"PROFILE",Path(d)/"identity.json"), \
     patch.object(actions,"open_web",return_value=None) as launch, \
     patch("jarvis.runtime.answers.complete",return_value="这里是综述正文。不应作为关键词。"), \
     patch.object(topics,"complete") as extract:
    identity.Identity().save("jarvis")
    profile=Profile(Path(d))
    profile.save("agent",[],True,False)
    profile.set_video_browser("Chrome")
    h=Harness("","","fake")
    h.attach(profile)
    h.desktop_web=True
    h.browser.lookup=Browser(headless=True)
    def send(text):
        return h.turn(text,automatic=True)
    try:
        h.browser.lookup.run(lambda:h.browser.lookup._start().context.route("**/*",route))
        result=send(question)
        assert "综述正文" in result.text and not visits
        result=send(followup)
        assert not result.pending and tutorial in result.text and visits==[[tutorial]],result
        launch.assert_called_once_with("Chrome","https://www.bilibili.com/video/BV1234567892/")
        assert h.plan.states==["已核对","已请求"] and h.video_subject==topic
        assert h.history==profile.history(h.session) and len(h.history)==2
        h.attach(Profile(Path(d)))
        assert not h.video_subject
        send("那它有哪些局限？")
        send("贾维斯，在b站找个视频播放。")
        assert visits[-1]==[topic] and launch.call_count==2
        send("在 B 站搜索这个主题")
        assert launch.call_args.args==("Chrome",bili.search_url(topic))
        send("在B站找一个Python教程播放")
        assert launch.call_args.args[1].endswith("BV1234567893/")
        send("那就在 B 站找个和这个相关的视频播放吧")
        assert visits[-1]==["Python"],visits
        send("什么是多模态大模型？")
        send("在 B 站找一个最近发布的、播放量比较高的相关教程，直接播放给我看。")
        assert visits[-1]==[tutorial] and h.plan.steps[0][1]["_video"]==bili.Request(tutorial,30,True,"Chrome")
        extract.assert_not_called()
        sent=len(visits)
        profile.save("agent",["click"],True,False)
        assert "关闭" in send(followup).text and len(visits)==sent
        profile.save("agent",[],True,False)
        h.reset()
        assert "主题" in send(followup).text and not h.pending and len(visits)==sent
        print("Research -> Bilibili lookup, handoff, restored context, follow-ups, override, policy and reset passed")
    finally:
        h.browser.close()
    def history(*questions):
        h.history=[dict(role=role,content=text) for q in questions for role,text in
                   (("user",q),("assistant","不要检索这个文本"))]
        return topics.recent(h)
    for q,want in [(question,topic),("那 RAG 呢？","RAG"),("详细讲一下 Agent Harness 的原理","Agent Harness"),
                   ("介绍一下今年无人机vln相关的研究","无人机vln"),("我想了解强化学习","强化学习")]:
        assert history(q,"那它还有什么局限？","现在几点了")==want,q
    for q in ("我的密码是 abc123","介绍一下我公司的内部研究","对比 Python 和 Java","密钥","换个话题"):
        assert not history(question,q),q
    assert not history(question,*(["那它呢？"]*6))
    extract.assert_not_called()
    extract.return_value="强化学习"
    assert history("我最近特别想学的是强化学习，能从头讲起吗？")=="强化学习"
    messages=extract.call_args.args[3]
    assert len(messages)==2 and "不要检索" not in str(messages)
    extract.return_value="另一个模型编造的话题"
    assert not history("我最近特别想学的是强化学习，能从头讲起吗？")
    assert bili.parse("在B站找个这方面的教程播放",resolve_topic=lambda:topic).query==tutorial
    assert not bili.parse("不要在B站找个教程播放",resolve_topic=lambda:topic)
    assert not bili.parse("帮我在B站搜索播放量高的相关视频",resolve_topic=lambda:topic)
    print("Local subjects, guarded model fallback, ambiguous and sensitive topics and six-turn horizon passed")

