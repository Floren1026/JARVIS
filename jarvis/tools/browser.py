"""One isolated browser per harness. All Playwright objects stay on one thread."""
import re
import sys
from pathlib import Path
from jarvis.paths import RUNTIME
from . import MissingTarget, bilibili
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from jarvis.tools.actions import browser_exe, url_for

LIB = str(RUNTIME/"automation")
if LIB not in sys.path:
    sys.path.insert(0, LIB)

SELECTOR = 'button,a[href],[role=button],input,textarea'
DETAIL = r"""el => {
 const tag=el.tagName.toLowerCase(), type=el.type||'';
 const edit=tag==='textarea'||(tag==='input'&&['text','search'].includes(type));
 if(tag==='input'&&!edit&&!['button','submit'].includes(type)) return null;
 if(el.disabled||el.readOnly||el.closest('[inert],[aria-disabled=true]')) return null;
 if(edit && /password|username|credit|cc-|one-time-code/i.test(el.autocomplete)) return null;
 const name=(el.getAttribute('aria-label')||el.labels?.[0]?.innerText||el.placeholder||
             el.innerText||el.title||(!edit&&el.value)||'').trim().replace(/\s+/g,' ');
 if(!name || name.length>100) return null;
 return {name, edit, href:tag==='a'?el.href:'',empty:!edit||!el.value};
}"""


def local(text):
    tab=re.fullmatch(r"(?:浏览器)?(新建标签页|切换标签页|关闭标签页)\s*(.*)",text)
    if tab:
        return "browser",dict(operation=tab[1],target=tab[2],text="")
    m = re.fullmatch(r"(?:请|帮我)?(?:用|在)?(?:自动化浏览器|独立浏览器|浏览器)(?:中|里)?(访问|打开|搜索|点击|填写|输入|向下滚动|向上滚动|后退|前进|刷新)(.*)",text)
    if not m:
        return
    op, value = m[1],m[2].strip()
    target, content = value,""
    if op=="搜索":
        target,content="",value.lstrip("：: ")
    if op in ("输入","填写"):
        pair = re.split("[：:]",value,maxsplit=1)
        target,content = pair if len(pair)==2 else ("",value)
        op="填写"
    return "browser",dict(operation="打开" if op=="访问" else op,target=target,text=content)


class AmbiguousTarget(ValueError):
    """No action issued. Only an explicit request may retry the lookup."""


class Search:
    """One site search. Element handles are only accessed on the browser thread."""
    def __init__(self, query):
        self.query = query
        self.field = None

    def check(self, page):
        if (self.field is None or page != self.page or page.url != self.url
                or not self.field.is_visible() or self.field.evaluate(DETAIL) != self.detail
                or self.field.input_value() != self.query):
            raise ValueError("搜索框或关键词已变化，未提交搜索。")

    def remember(self, page, field):
        self.field, self.page, self.url = field, page, page.url
        self.detail = field.evaluate(DETAIL)

    @staticmethod
    def matches(info):
        if info["edit"]:
            return bool(re.search(r"搜索|查找|关键[字词]|搜一搜|\bsearch\b",info["name"],re.I))
        return not info["href"] and bool(re.fullmatch(r"搜索|查询|查找|搜一搜|站内搜索|search|go search",info["name"],re.I))


def expand_searches(steps):
    expanded = []
    for kind,args in steps:
        if kind!="browser" or args.get("operation")!="搜索":
            expanded.append((kind,args))
            continue
        query = args["text"].strip()
        if not query or len(query)>300 or not query.isprintable():
            raise ValueError("请提供一行简短的站内搜索关键词。")
        search = Search(query)
        expanded.extend([
            ("browser",dict(operation="填写",target="搜索框",text=query,_search=search)),
            ("browser",dict(operation="点击",target="搜索按钮",text="",_search=search))
        ])
    return expanded


def verify_response(response):
    if not response:
        raise ValueError("没有收到页面加载结果，已停止。")
    if not response.ok:
        raise ValueError(f"页面返回 HTTP {response.status}，已停止。")


class Browser:
    def __init__(self,headless=False):
        self.headless=headless
        self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix="JARVIS-web")
        self.driver=self.browser=self.page=None
        self.closed=False
        self.lookup=None
        self.snapshot=None

    def run(self,fn,*args):
        return self.pool.submit(self._call,fn,*args).result()

    def _call(self,fn,*args):
        from playwright.sync_api import Error
        try:
            return fn(*args)
        except Error:
            raise ValueError("浏览器未响应或页面已变化，请检查当前页再试。") from None

    def _start(self):
        if self.driver is None:
            from playwright.sync_api import sync_playwright
            self.driver=sync_playwright().start()
        if not self.browser or not self.browser.is_connected():
            try:
                path=browser_exe("Chrome")
            except ValueError:
                path=browser_exe("Edge")
            self.browser=self.driver.chromium.launch(executable_path=str(path),headless=self.headless,
                chromium_sandbox=True,timeout=15000)
            self.context=self.browser.new_context(accept_downloads=False,no_viewport=True)
            self.page=None
        if not self.page or self.page.is_closed():
            if self.context.pages:
                self.page=self.context.pages[-1]
                return self.page
            self.page=self.context.new_page()
            self.page.set_default_timeout(4500)
            self.page.set_default_navigation_timeout(15000)
            self.page.on("popup",lambda tab:tab.close())
            self.page.on("dialog",lambda dialog:dialog.dismiss())
        return self.page

    def _close(self):
        if self.driver:
            try:
                self.driver.stop()
            finally:
                self.driver=self.browser=self.page=None

    def close(self):
        if self.lookup:
            self.lookup.close()
        if not self.closed:
            self.closed=True
            self.pool.submit(self._close)
            self.pool.shutdown(wait=False)

    def current(self):
        if self.page and self.page.is_closed() and self.browser.is_connected() and self.context.pages:
            self.page=self.context.pages[-1]
            self.snapshot=None
        if not self.page or self.page.is_closed():
            raise ValueError("请先说“浏览器打开 B站”，使用独立浏览器。")
        return self.page

    def _summary(self):
        p=self.current()
        return (p.title() or "无标题")[:100]+" · "+(urlsplit(p.url).hostname or "本地页")

    def _controls(self):
        p=self.current()
        return p.eval_on_selector_all(SELECTOR, """els=>els.filter(el=>el.getClientRects().length &&
            getComputedStyle(el).visibility==='visible').map("""+DETAIL+""").filter(Boolean).slice(0,35)""")

    def checkpoint(self):
        def read():
            p=self.current()
            return p,p.url
        return self.run(read)

    def prefer_results(self):
        if self.page is None:
            return False
        def check():
            p=self.current()
            if urlsplit(p.url).netloc not in ("www.bilibili.com","search.bilibili.com","bilibili.com"):
                return False
            # The site's search prompt is dynamic, and the icon may not be a button.
            if p.locator(".nav-search-input,.search-input-el").count():
                return True
            return not self._search_ready()
        return self.run(check)

    def _search_ready(self):
        rows=[r for r in self._controls() if Search.matches(r)]
        return (len(rows)==2 and sum(r["edit"] for r in rows)==1
                and all(r["empty"] for r in rows))

    def require_page(self,expected):
        def verify():
            page=self.current()
            if (page,page.url,page.title())!=expected:
                raise ValueError("规划期间网页已变化，未继续操作。")
        self.run(verify)

    def signals(self):
        def read():
            page=self.current()
            return (page,page.url,page.title()),self._search_ready()
        return self.run(read)

    def tabs(self):
        return [tab for tab in self.current().context.pages if not tab.is_closed()]

    def inspect(self,text):
        if text=="查看标签页":
            return self.run(lambda:"\\n".join(f"{i}. {tab.title()[:65]}"+(" · 当前" if tab==self.page else "")
                                             for i,tab in enumerate(self.tabs(),1)))
        if text not in ("查看网页","查看网页控件","查看浏览器控件","读取网页","查看当前网页"):
            return
        def read():
            p=self.current()
            if text=="读取网页":
                body=p.locator("body").inner_text().strip()[:1200]
            else:
                controls=self._controls()
                self.snapshot=(p.url,controls)
                body="\n".join(f"{i}. "+("输入框" if d["edit"] else "链接" if d["href"] else "按钮")+
                               " · "+d["name"] for i,d in enumerate(controls,1))
            return self._summary()+"\n"+(body or "未检测到可用内容。")
        return self.run(read)

    def numbered(self,text):
        m=re.fullmatch(r"(?:帮我)?(?:网页|浏览器)?(点击|点|填写)第?\s*(\d{1,2}|[一二三四五六七八九十])\s*(?:个|项)?(?:按钮|链接|输入框)?[：:,， ]*(.*)",text)
        if not m or (not self.snapshot and not text.startswith(("网页","浏览器"))):
            return
        idx=(int(m[2]) if m[2].isdigit() else "〇一二三四五六七八九十".index(m[2]))-1
        if not self.snapshot or not 0<=idx<len(self.snapshot[1]):
            raise ValueError("请先查看网页控件，选择有效编号。")
        url,controls=self.snapshot
        if not self.run(lambda:self.current().url==url and self._controls()==controls):
            self.snapshot=None
            raise ValueError("网页控件已变化，请重新查看。")
        row=controls[idx]
        if (m[1]=="填写")!=row["edit"] or (m[1]!="填写" and m[3]):
            raise ValueError("操作与控件不匹配，请重新指定。")
        return "browser",dict(operation="填写" if row["edit"] else "点击",target=row["name"],
                              text=m[3],expected=(url,row))

    def prepare(self,args):
        op,target,text=(args[k] for k in ("operation","target","text"))
        if op in ("视频搜索","选片播放"):
            if not isinstance(args.get("_video"),bilibili.Request):
                raise ValueError("无效的视频请求。")
            request=args["_video"]
            if request.destination:
                if self.lookup is None:
                    self.lookup=Browser(headless=True)
                return bilibili.prepare(self.lookup,request,op)
            return bilibili.prepare(self,request,op)
        if op in ("切换标签页","关闭标签页"):
            def pick_tab():
                tabs=self.tabs()
                if not target.isdigit() or not 1<=int(target)<=len(tabs):
                    raise ValueError("请查看标签页，再指定编号。")
                tab=tabs[int(target)-1]
                return tab,tab.url,tab.title()
            tab,address,title=self.run(pick_tab)
            def change():
                tabs=self.tabs()
                if tab not in tabs or tab.url!=address or tab.title()!=title:
                    raise ValueError("标签页已变化，已停止。")
                if op=="关闭标签页":
                    if len(tabs)==1:
                        raise ValueError("请在浏览器内手动关闭最后一个标签页。")
                    tab.close()
                    if self.page==tab:
                        self.page=next(t for t in tabs if t!=tab)
                else:
                    self.page=tab
                self.page.bring_to_front()
                self.snapshot=None
                return "当前页面 "+self._summary()+"。"
            return target,op+" "+target+" · "+title[:80]+" · "+urlsplit(address).netloc,lambda:self.run(change)
        if op in ("打开","新建标签页"):
            new_tab=op=="新建标签页"
            url=url_for(re.sub(r"^[bB]\s+站$","B站",target))
            def visit():
                if new_tab and self.page and not self.page.is_closed():
                    self.page=self.page.context.new_page()
                    self.page.set_default_timeout(4500)
                    self.page.set_default_navigation_timeout(15000)
                    self.page.on("popup",lambda tab:tab.close())
                    self.page.on("dialog",lambda dialog:dialog.dismiss())
                self.snapshot=None
                response=self._start().goto(url,wait_until="domcontentloaded")
                verify_response(response)
                return "已加载 "+self._summary()+"。"
            return url,("新建标签页打开 " if new_tab else "在独立浏览器打开 ")+url,lambda:self.run(visit)
        search=args.get("_search")
        if search is not None and not isinstance(search,Search):
            raise ValueError("搜索步骤无效。")
        def pick():
            nonlocal target
            p=self.current()
            if search and op=="点击":
                search.check(p)
            page_url=p.url
            origin=urlsplit(page_url).netloc or "本地页"
            if op in ("向下滚动","向上滚动","后退","前进","刷新"):
                return page_url,origin+" "+op,None,None
            if op not in ("点击","填写") or not target or not target.isprintable():
                raise ValueError("请指定网页控件名称，例如“浏览器填写搜索框：猫”。")
            if op=="填写" and (not text or len(text)>300 or not text.isprintable()):
                raise ValueError("请输入一行普通文字。")
            candidates=[]
            for el in p.query_selector_all(SELECTOR):
                info=el.evaluate(DETAIL)
                if not info or info["edit"]!=(op=="填写"):
                    continue
                if (search.matches(info) if search else info["name"]==target) and el.is_visible():
                    candidates.append((el,info))
            if len(candidates)!=1:
                if not candidates and (not search or op=="填写"):
                    if search:
                        raise MissingTarget("无法唯一识别"+target+"，请查看网页控件并指定名称。")
                    raise MissingTarget("无法唯一定位目标，请先查看网页控件。")
                if search:
                    raise AmbiguousTarget("无法唯一识别"+target+"，请查看网页控件并指定名称。")
                raise AmbiguousTarget("无法唯一定位目标，请先查看网页控件。")
            el,info=candidates[0]
            target=info["name"]
            if args.get("expected",(page_url,info))!=(page_url,info):
                raise ValueError("网页目标已变化，请重新查看。")
            if not info["empty"]:
                raise ValueError("输入框已有内容，未覆盖。")
            label=f"在 {origin} {op}「{target}」"
            if search and op=="点击":
                label+="，提交搜索「"+search.query+"」"
            if info["href"]:
                if not info["href"].startswith("https://"):
                    raise ValueError("仅支持 HTTPS 链接。")
                label+=" → "+url_for(info["href"])
            if op=="填写":
                label+=" 为「"+text+"」"
            el.scroll_into_view_if_needed()
            el.evaluate("""el=>{const a=el.animate([{outline:'4px solid #635bff'},{outline:'4px solid #34becc'}],
                         {duration:700,iterations:8,direction:'alternate'})}""")
            return page_url,label,el,info
        url,label,el,info=self.run(pick)

        def apply():
            p=self.current()
            if p.url!=url or (el and (not el.is_visible() or el.evaluate(DETAIL)!=info)):
                raise ValueError("网页目标已变化，已停止。")
            self.snapshot=None
            if op=="填写":
                el.fill(text)
                if el.input_value()!=text:
                    raise ValueError("未能核对输入结果。")
                if search:
                    search.remember(p,el)
                return "已核对输入内容，未按回车。"
            if op=="点击":
                if search:
                    search.check(p)
                if info["href"]:
                    verify_response(p.goto(info["href"],wait_until="domcontentloaded"))
                else:
                    navigations = []
                    def observe(response):
                        if response.request.is_navigation_request() and response.frame == p.main_frame:
                            navigations.append(response)
                    p.on("response",observe)
                    try:
                        el.click()
                    finally:
                        p.remove_listener("response",observe)
                    if navigations:
                        verify_response(navigations[-1])
                return "已请求点击「"+target+"」，当前页面 "+self._summary()+"。"
            if op in ("后退","前进","刷新"):
                response={"后退":p.go_back,"前进":p.go_forward,"刷新":p.reload}[op](wait_until="domcontentloaded")
                verify_response(response)
            else:
                before=p.evaluate("window.scrollY")
                p.evaluate("n=>window.scrollBy({top:n*innerHeight*.8,behavior:'instant'})",1 if op=="向下滚动" else -1)
                if p.evaluate("window.scrollY")==before:
                    raise ValueError("页面未滚动，可能已到边界。")
            return "已"+op+"，当前页面 "+self._summary()+"。"
        return target or op,label,lambda:self.run(apply)
