"""Windows tools. Model calls only propose actions. The host resolves and confirms."""
from datetime import datetime, timedelta
from pathlib import Path
from functools import lru_cache
from urllib.parse import urlsplit, quote_plus
from . import MissingTarget
import json, os, re, subprocess, winreg
from jarvis.core.reminders import RULES, save_alert, validate
from jarvis.tools import reminder_text

BUILTINS = {"计算器":"calc.exe", "记事本":"notepad.exe", "画图":"mspaint.exe"}
BROWSERS = {"Chrome": ("chrome.exe",r"Google\Chrome\Application"),
            "Edge": ("msedge.exe",r"Microsoft\Edge\Application"),
            "Firefox": ("firefox.exe",r"Mozilla Firefox")}
ALIASES = {"谷歌浏览器":"Google Chrome","google浏览器":"Google Chrome","chrome":"Google Chrome",
           "edge":"Microsoft Edge","vscode":"Visual Studio Code","火狐":"Firefox"}
SITES = {"b站":"https://www.bilibili.com/", "哔哩哔哩":"https://www.bilibili.com/",
         "github":"https://github.com/", "百度":"https://www.baidu.com/", "知乎":"https://www.zhihu.com/"}
FOLDERS = {"桌面":"Desktop","下载":"Downloads","文档":"Documents","图片":"Pictures","音乐":"Music","视频":"Videos"}
SYSTEM = Path(os.environ["SystemRoot"]) / "System32"


def browser_exe(name):
    exe, rel = BROWSERS[name]
    paths = []
    for root in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root, "Software\\Microsoft\\Windows\\CurrentVersion\\App Paths\\"+exe) as k:
                paths.append(Path(winreg.QueryValueEx(k,None)[0].strip('"')))
        except OSError:
            pass
    paths.extend(Path(os.environ[v])/rel/exe for v in ("ProgramFiles","ProgramFiles(x86)","LOCALAPPDATA") if v in os.environ)
    for path in paths:
        if path.is_absolute() and path.name.lower()==exe and path.is_file():
            return path
    raise ValueError("未找到 "+name+"，可改用默认浏览器。")


@lru_cache(maxsize=1)
def apps():
    cmd = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"
    output = subprocess.check_output([str(SYSTEM/r"WindowsPowerShell\v1.0\powershell.exe"),
        "-NoProfile","-NonInteractive","-Command",cmd],creationflags=subprocess.CREATE_NO_WINDOW,timeout=15)
    result = {}
    for row in json.loads(output.decode("utf-8-sig")):
        name, ident = row["Name"], row["AppID"]
        if not ident or re.search(r"卸载|移除|安装程序|unins|uninstall|setup\.exe|remove |[\r\n]", name+" "+ident,re.I):
            continue
        result[name] = ident
    return result


def matches(query):
    q = ALIASES.get(query.casefold(),query).casefold().replace(" ","")
    return [name for name in apps() if q in name.casefold().replace(" ","")][:10] if q else []


def find_apps(args,**kw):
    try:
        return "、".join(matches(args["query"])) or "没有匹配的应用"
    except (OSError,ValueError,subprocess.SubprocessError):
        return "读取开始菜单失败"


def resolve_app(name):
    name=name.removesuffix("文件夹").removesuffix("目录").strip()
    if name in BUILTINS or name in FOLDERS or re.fullmatch("[A-Za-z]盘", name):
        return name
    name = ALIASES.get(name.casefold(),name)
    if name in ("Google Chrome","Microsoft Edge","Firefox"):
        return name
    options = matches(name)
    for option in options:
        if option.casefold()==name.casefold():
            return option
    if len(options)==1:
        return options[0]
    if not options:
        raise MissingTarget("开始菜单里没有找到这个应用。")
    raise ValueError("请指定要打开的应用："+"、".join(options)+"。")


def launch(name):
    if name in FOLDERS or re.fullmatch("[A-Za-z]盘",name):
        p = Path.home()/FOLDERS[name] if name in FOLDERS else Path(name[0]+":\\")
        if not p.is_dir():
            raise ValueError("没有找到这个目录。")
        os.startfile(str(p))
    elif name in BUILTINS:
        subprocess.Popen([str(SYSTEM/BUILTINS[name])])
    elif name in ("Google Chrome","Microsoft Edge","Firefox"):
        subprocess.Popen([str(browser_exe(name.split()[-1]))])
    else:
        os.startfile("shell:AppsFolder\\"+apps()[name])


def url_for(value):
    value = SITES.get(value.casefold(),value)
    if not value.startswith("https://"):
        value = "https://"+value
    parsed = urlsplit(value)
    if (len(value)>500 or not re.fullmatch(r"(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,24}",parsed.netloc)
            or re.search(r'[\s\\<>"\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]',value)):
        raise ValueError("仅支持标准 HTTPS 网站地址。")
    return value


def open_web(browser,url):
    url = url_for(url)
    if browser=="默认浏览器":
        os.startfile(url)
    else:
        subprocess.Popen([str(browser_exe(browser)),url])


def propose(kind):
    def handler(args,**kw):
        return json.dumps([kind,args],ensure_ascii=False)
    return handler


STRING={"type":"string"}
MEDIA={"调高音量":0xAF,"调低音量":0xAE,"切换静音":0xAD,"播放暂停":0xB3,"上一首":0xB1,"下一首":0xB0}
MEDIA_ALIASES={"音量调高一点":"调高音量","音量调低一点":"调低音量","声音大一点":"调高音量",
               "声音小一点":"调低音量","静音":"切换静音","暂停播放":"播放暂停","播放或暂停":"播放暂停"}


def media_key(action):
    from ctypes import windll
    code=MEDIA[action]
    windll.user32.keybd_event(code,0,0,0)
    windll.user32.keybd_event(code,0,2,0)
    return f"已向 Windows 发送「{action}」按键。"


EXTRA={
 "jarvis_media":("申请按一次系统媒体键，静音及播放暂停均为切换，无法读取当前状态",{"action":{"type":"string","enum":list(MEDIA)}},propose("media")),
 "jarvis_find_apps":("按名称查询 Windows 开始菜单，返回匹配项",{"query":STRING},find_apps),
 "jarvis_open":("申请打开已安装的应用、常用目录或盘符，传入名称，不传命令或路径",{"target":STRING},propose("app")),
 "jarvis_web":("仅用于用户明确要求操作浏览器或搜索时，访问 HTTPS 网站或搜索。不能用于回答知识问题或调研。搜索时传关键词",{"browser":{"type":"string","enum":["默认浏览器",*BROWSERS]},
     "mode":{"type":"string","enum":["url","search"]},"value":STRING},propose("web")),
 "jarvis_remind":("申请本地提醒。due 为首次时间 YYYY-MM-DD HH:MM:SS。once 一次，daily 每天，weekdays 周一到周五，weekly 每周同一天。时间不明确先询问",
                  {"due":STRING,"title":STRING,"rule":{"type":"string","enum":list(RULES)}},propose("alert"))
}


def local(text,now):
    q = re.sub(r"^(?:(?:请|麻烦|帮我|给我|呃|嗯|贾维斯|我想)[，, ]*)+","",text.strip()).rstrip("。！!?？ ")
    if re.search("不要|不想|不用|不要|取消|别提醒|假如|如果|举例|怎么|如何|能不能|为什么",q):
        return
    action=MEDIA_ALIASES.get(q,q)
    if action in MEDIA:
        return "media",{"action":action}
    if re.fullmatch(r"查看提醒|取消提醒\d+",q):
        return
    reminder = reminder_text.parse(q, now)
    if reminder:
        return reminder
    m=re.fullmatch(r"(?:定.{0,12}?[，,])?(?:(?:明早|明天早上)?(?:吧)?(?:帮我)?提醒(?:我)?(?:一下)?[，, ]*)?(?:我)?(明早|明天|后天|今天|今晚)(早上|上午|下午|晚上)?(\d{1,2})(?:点(?:(\d{1,2})分|(半))?|[:：](\d{2}))(?:提醒我)?(.+?)(?:吧)?",q)
    if m and "提醒" in q:
        day,period,h,minute,half,mm,title=m.groups()
        h=int(h)
        if (period in ("下午","晚上") or day=="今晚") and h<12:
            h+=12
        due=(now+timedelta(days={"明早":1,"明天":1,"后天":2}.get(day,0))).replace(hour=h,minute=int(mm or minute or (30 if half else 0)),second=0)
        return "alert",dict(due=due.strftime("%Y-%m-%d %H:%M:%S"),title=title)
    q=re.sub(r"\s*(?:[Bb]\s*站)", "B站", q) if "站" in q else q
    q=re.sub(r"^(用|打开|启动|访问|搜索)\s*","\\1",q)
    q=re.sub(r"(?i)^(用|打开|启动)(chrome|google浏览器|谷歌浏览器|edge|firefox)\s*(?:浏览器)?\s*(打开|访问|搜索|里面的|里的|里)\s*",r"\1\2\3",q)
    if q.startswith(("打开","启动")) and q[2:].casefold() in ALIASES:
        return "app",dict(target=q[2:])
    m=re.fullmatch(r"(?:用|打开|启动|访问|搜索)(?:我电脑上(?:的)?)?(?:(google浏览器|谷歌浏览器|chrome|edge|firefox)(?:里面的|里的|里|浏览器)?(?:打开|访问|搜索)?)?(.+)",q,re.I)
    if m:
        browser={"edge":"Edge","firefox":"Firefox"}.get((m[1] or "").lower(),"Chrome" if m[1] else "默认浏览器")
        value=m[2].strip()
        if "搜索" in q[:len(q)-len(m[2])] or value.casefold() in SITES or "." in value:
            return "web",dict(browser=browser,mode="search" if "搜索" in q[:len(q)-len(m[2])] else "url",value=value)
        if q.startswith(("打开","启动")) and not m[1] and len(value)<40 and not re.search("并|然后|之后|帮我|里面|里的|网站|网页|，|,|搜索|提醒",value):
            return "app",dict(target=value)


def prepare(kind,args):
    if kind=="media":
        action=args["action"]
        if action not in MEDIA:
            raise ValueError("不支持该媒体操作。")
        return action,f"按一次系统「{action}」键",lambda:media_key(action)
    if kind=="app":
        name=resolve_app(args["target"].strip())
        return name,"打开"+name,None
    if kind=="web":
        browser=args["browser"]
        if browser not in (*BROWSERS,"默认浏览器"):
            raise ValueError("请选择有效的浏览器。")
        term=args["value"]
        url=url_for("https://www.bing.com/search?q="+quote_plus(term) if args["mode"]=="search" else term)
        return url,"用"+browser+"打开 "+url,lambda:open_web(browser,url)
    if kind=="alert":
        title = args["title"].strip()
        rule = args.get("rule","once")
        when = validate(args["due"],title,rule)
        schedule = f"在 {when}" if rule == "once" else f"从 {when} 开始，{RULES[rule]}"
        return title, f"{schedule}提醒你「{title}」", lambda:save_alert(when,title,rule)
    raise ValueError("不支持的操作。")
