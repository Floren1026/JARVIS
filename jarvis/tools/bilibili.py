"""Bilibili public search and playback. Keep page data local and pin the approved video."""
from dataclasses import dataclass
from datetime import date, timedelta
import re
import unicodedata
from urllib.parse import urlencode, urlsplit, parse_qs

from . import MissingTarget
from jarvis.core.memory import SENSITIVE


@dataclass(frozen=True)
class Request:
    query: str
    days: int | None = None
    popular: bool = False
    destination: str = ""
    exclude: tuple = ()


# Only omit a topic when the whole query is a reference or generic video type.
# "Python 教程" and other explicit requests must not consult the previous turn.
_REFERENCE=re.compile(
    r"(?:关于|有关于|和|跟|与)?(?:(?:刚才|刚刚|上面|前面|之前)(?:你|我们)?(?:说|聊|提到|介绍|讲|讨论|调研)?(?:过)?的?)?"
    r"(?:这方面|这个|那个|(?:这个|那个|该)(?:方向|主题|话题|领域|内容|技术)|这类|它|这个方面)?"
    r"(?:的)?(?:相关|有关|相应|类似)?(?:的)?"
    r"(?P<level>入门|基础|进阶)?(?:的)?(?P<format>视频教程|教学视频|教程视频|教程|课程|讲解视频|视频|讲解)?")


def subject(query):
    return re.sub(r"(?:的)?(?:教程|视频|课程|讲解)$","",query).strip()


def resolve_query(query,resolve_topic):
    match=_REFERENCE.fullmatch(re.sub(r"\s+","",query))
    if not match:
        return query
    topic=resolve_topic() if resolve_topic else ""
    if not topic or not safe_query(topic):
        raise ValueError("想看哪个主题的视频？可以说“在 B 站找一个 Python 教程并播放”。")
    kind=match["format"]
    suffix="教程" if kind in ("教程","视频教程","教程视频","教学视频","课程","讲解视频","讲解") else ""
    return (topic+" "+(match["level"] or "")+suffix).strip()


def parse(command, *, resolve_topic=None):
    """Route explicit video requests before general chat and ordinary site searches."""
    command=re.sub(r"(?i)^(?:jarvis|贾维斯)[，, ]+","",command)
    q=re.sub(r"(?i)b\s*站|哔哩哔哩","B站",command)
    if ("B站" not in q
            or re.search(r"不要|不想|不用|别|如何|怎么|为什么|如果|比如|举例|取消|能否|能不能|[？?]",q)):
        return
    # “播放量” alone describes a ranking, not permission to play.
    if not re.search(r"播放(?!量)|放给我看|放一个|放一下",q):
        return
    q=re.sub(r"^(?:自主执行|自主完成|自主规划并执行|/goal)[，,：: ]*","",q)
    m=re.fullmatch(r"(?:(?:请|帮我|给我|麻烦你|先|嗯|呃|那|然后|呢|接着|再|就|打开|去|到|在|上|用|从|直接|播放|[，, ])*)B站(?:上|里面|里)?(.+)",q)
    if not m:
        return
    tail=m[1]
    if len(tail)>300:
        return
    days=re.search(r"(?:近|过去)\s*(\d{1,3})\s*天",tail)
    recent=int(days[1]) if days else (30 if re.search("最近|近期|最新|近一个月",tail) else None)
    popular=bool(re.search("播放量|高播放|热门|最火|热度",tail))
    tail=re.sub(r"[，,。 ]*(?:然后|再|并|请|直接|给我|帮我|把它|就|来|，|,| )*(?:播放(?!量)|放给我看|放一下)(?:给我看|给我|一下|吧|看|。|！| )*$","",tail)
    tail=re.sub(r"^(?:(?:然后|再|请|帮我|给我|直接|搜索|搜一下|搜|找一下|找个|找|挑选|挑个|挑|选个|选|播放(?!量)|放|看|一个|一条|一部|部|关于|[，,、：: ]))+", "", tail)
    tail=re.sub(r"(?:(?:最近|近|过去)\s*\d{1,3}\s*天|最近|近期|最新|近一个月)(?:内)?(?:发布|上传|更新)?的?|播放量(?:比较|较|最|很|很高|更)?高的?|高播放量?的?|热门的?|最火的?","",tail)
    query=re.sub(r"[，,、 ]+"," ",tail).strip(" 《》「」“”\"。！")
    if recent==0:
        raise ValueError("请指定至少一天的时间范围。")
    query=resolve_query(query,resolve_topic)
    query=re.sub("的视频$","",query).strip()
    if not safe_query(query):
        raise ValueError("请说出要播放的主题，例如“在 B 站找一个 Python 教程并播放”。")
    return Request(query,recent,popular)


def safe_query(q):
    return isinstance(q,str) and 0<len(q.strip())<=160 and q.isprintable() and not SENSITIVE.search(q)


def search_url(query):
    if not safe_query(query):
        raise ValueError("请提供一行简短的非敏感搜索词。")
    return "https://search.bilibili.com/video?"+urlencode({"keyword":query})


def expected(url,request):
    parts=urlsplit(url)
    return (parts.scheme=="https" and parts.netloc=="search.bilibili.com" and parts.path.rstrip("/")=="/video"
            and parse_qs(parts.query).get("keyword")==[request.query])


def published(raw,today):
    s=raw.strip(" ·\n")
    if re.fullmatch(r"今天.*|刚刚|\d+\s*(?:秒|分钟|小时)前",s):
        return today
    if s.startswith("昨天"):
        return today-timedelta(days=1)
    ago=re.fullmatch(r"(\d{1,3})天前",s)
    if ago:
        return today-timedelta(days=int(ago[1]))
    parts=re.fullmatch(r"(?:(\d{4})[-年/.])?(\d{1,2})[-月/.](\d{1,2})日?",s)
    if not parts:
        return
    try:
        d=date(int(parts[1] or today.year),int(parts[2]),int(parts[3]))
        if d>today and not parts[1]:
            d=d.replace(year=today.year-1)
        return d if d<=today else None
    except ValueError:
        return


def views(raw):
    m=re.fullmatch(r"(\d+(?:\.\d+)?)\s*([万亿]?)",raw.replace(",","").strip())
    if m and len(m[1])<15:
        return int(float(m[1])*{"":1,"万":10000,"亿":100000000}[m[2]])


def video_id(url):
    m=re.fullmatch(r"https://www\.bilibili\.com/video/(BV[0-9a-zA-Z]{10})/?(?:[?#].*)?",url)
    return m[1] if m else None


CARDS="""() => [...document.querySelectorAll('.bili-video-card')].slice(0,80).flatMap(c=>{
    const a=c.querySelector('a[href*="/video/BV"]')
    if(!a || !a.getClientRects().length || c.closest('.ad-report,.bili-video-card.is-ad'))return []
    const read=s=>(c.querySelector(s)?.innerText||'').trim()
    return [{href:a.href,title:read('.bili-video-card__info--tit'),views:read('.bili-video-card__stats--item'),
             date:read('.bili-video-card__info--date')}]
})"""


def normalized(s):
    return re.sub(r"[\W_]+","",unicodedata.normalize("NFKC",s).casefold())


@dataclass(frozen=True)
class Candidate:
    id: str
    title: str
    plays: int
    day: date

    @property
    def url(self):
        return "https://www.bilibili.com/video/"+self.id+"/"


def choices(rows,request,today):
    topic=normalized(subject(request.query))
    for row in rows:
        vid=video_id(row["href"])
        title=" ".join(row["title"].split())
        day=published(row["date"],today)
        plays=views(row["views"])
        if not vid or vid in request.exclude or not day or plays is None or not topic or topic not in normalized(title):
            continue
        if request.query.endswith("教程") and not re.search("教程|教学|入门|实战|讲解|课程|手把手",title):
            continue
        if request.days and (today-day).days>=request.days:
            continue
        if title.isprintable() and len(title)<=180:
            yield Candidate(vid,title,plays,day)


def select(page,request):
    from playwright.sync_api import TimeoutError
    if not expected(page.url,request):
        raise ValueError("当前网页与本次 B 站搜索不符，未选择视频。")
    try:
        page.wait_for_function("""() => [...document.querySelectorAll('.bili-video-card')].some(c=>
            c.querySelector('a[href*="/video/BV"]') && c.querySelector('.bili-video-card__info--date') &&
            c.querySelector('.bili-video-card__stats--item'))""",timeout=6500)
    except TimeoutError:
        raise MissingTarget("未读到视频列表，请检查页面是否加载完成或需要验证。") from None
    if not expected(page.url,request):
        raise ValueError("搜索页面发生变化，未选择视频。")
    options=list(choices(page.evaluate(CARDS),request,date.today()))
    if not options:
        raise MissingTarget("当前页没有同时符合主题和筛选条件、且能核对日期和播放量的视频。")
    if request.popular:
        return max(options,key=lambda v:(v.plays,v.day))
    if request.days:
        return max(options,key=lambda v:v.day)
    return options[0]


def play(page,chosen):
    from playwright.sync_api import TimeoutError
    from .browser import verify_response
    verify_response(page.goto(chosen.url,wait_until="domcontentloaded"))
    if video_id(page.url)!=chosen.id:
        raise ValueError("未到达选定的视频页，无法确认播放。")
    try:
        player=page.locator("#bilibili-player video, .bpx-player-container video, .bpx-player-video-wrap video").first
        player.wait_for(state="visible",timeout=7000)
        if video_id(page.url)!=chosen.id:
            raise ValueError("视频地址已发生变化，已停止。")
        progress=player.evaluate("""async v => {
            if(v.paused) await Promise.race([v.play().catch(()=>{}),new Promise(r=>setTimeout(r,1800))])
            const start=v.currentTime
            for(let i=0;i<20;i++){
                await new Promise(r=>setTimeout(r,200))
                if(!v.paused && v.isConnected && v.currentTime>start+0.25) return true
            }
            return false
        }""")
        if progress and video_id(page.url)==chosen.id:
            return "已核对播放器进度正在前进。"
    except TimeoutError:
        pass
    raise ValueError("已打开视频页，但未核对到播放进度，请检查登录提示或手动点击播放。")


def prepare(browser,request,operation):
    from .browser import verify_response
    if operation=="视频搜索":
        url=search_url(request.query)
        def visit():
            browser.snapshot=None
            p=browser._start()
            verify_response(p.goto(url,wait_until="domcontentloaded"))
            if not expected(p.url,request):
                raise ValueError("没有进入对应的 B 站搜索页，请检查页面提示。")
            return "已在后台打开公开搜索页。" if request.destination else "已打开 B 站搜索页。"
        scope="在后台搜索 B 站公开视频" if request.destination else "在 B 站搜索"
        return url,scope+"「"+request.query+"」",lambda:browser.run(visit)

    try:
        page,chosen=browser.run(lambda:(browser.current(),select(browser.current(),request)))
    except MissingTarget as exc:
        if request.exclude:
            raise ValueError("没有找到符合条件的其他视频，未重复打开。请试试放宽筛选条件。") from exc
        if request.destination:
            raise ValueError("后台未找到符合条件的公开视频。可放宽筛选条件，或在管理里改用独立浏览器查看页面。") from exc
        raise
    rank="，当前页匹配结果中播放量最高" if request.popular else ""
    label=f"播放《{chosen.title}》（{chosen.day}，约 {chosen.plays:,} 次播放{rank}）"
    if request.destination:
        label=f"用{request.destination}打开《{chosen.title}》（{chosen.day}，约 {chosen.plays:,} 次播放{rank}）"
    def apply():
        if browser.current() is not page or not expected(page.url,request):
            raise ValueError("B 站搜索页已切换，未播放。")
        if not any(v.id==chosen.id and v.title==chosen.title
                   for v in choices(page.evaluate(CARDS),request,date.today())):
            raise ValueError("之前选定的视频已变化，未播放。")
        browser.snapshot=None
        if request.destination:
            from .actions import open_web
            open_web(request.destination,chosen.url)
            return f"已请求{request.destination}打开视频。若未自动播放，请在视频页点击播放。"
        return play(page,chosen)
    return chosen.url,label,lambda:browser.run(apply)


def steps(request):
    scope=f"近 {request.days} 天" if request.days else ""
    sort="匹配结果中播放量最高" if request.popular else "优先最新" if request.days else "按相关性选择"
    return [
        ("browser",dict(operation="视频搜索",target="B站",text=request.query,_video=request)),
        ("browser",dict(operation="选片播放",target=scope+sort,text=request.query,_video=request))
    ]

