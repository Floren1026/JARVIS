"""Private desktop briefings and advance notices. No model requests."""
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
import json
from jarvis.core import reminders


@dataclass(frozen=True)
class Preferences:
    daily: bool = False
    at: str = "08:30"
    lead: int = 0
    quiet_start: str = "22:00"
    quiet_end: str = "08:00"
    speak: bool = False
    paused_date: str = ''

    def __post_init__(self):
        for value in (self.at,self.quiet_start,self.quiet_end):
            if datetime.strptime(value,"%H:%M").strftime("%H:%M")!=value:
                raise ValueError("时间需为 24 小时制。")
        if self.lead not in (0,5,10,15,30,60):
            raise ValueError("不支持的提前时间。")
        if self.daily and self.quiet(self.at):
            raise ValueError("简报时间在免打扰时段内，请调整。")

    def quiet(self, clock):
        start,end=self.quiet_start,self.quiet_end
        if start>end:
            return clock>=start or clock<end
        return start<=clock<end


def settings(profile):
    rows=profile.sql("SELECT data FROM settings WHERE id=2")
    return Preferences(**json.loads(rows[0][0])) if rows else Preferences()


def save(profile,prefs):
    profile.sql("INSERT OR REPLACE INTO settings(id,data) VALUES(2,?)",json.dumps(asdict(prefs)))


def pause_today(profile,now,paused):
    from dataclasses import replace
    prefs=settings(profile)
    save(profile,replace(prefs,paused_date=now.date().isoformat() if paused else ""))
    if paused:
        return "今天的主动通知已暂停，明天自动恢复。原定提醒仍然有效。"
    if prefs.daily or prefs.lead:
        return "已解除今天的暂停，继续按原设置推送。"
    return "已解除暂停。每日简报和提前通知目前都未开启。"


def agenda(profile,now):
    if not profile.policy.permits("alert") or not reminders.DB.exists():
        return []
    return [(i,datetime.fromisoformat(due),title) for i,due,title,_ in reminders.entries()
            if due>now.strftime(reminders.STAMP)]


def brief(profile,now,events=None):
    if events is None:
        events=agenda(profile,now)
    name=profile.preference("name")
    lines=[(name+"，" if name else "")+f"今天是{now.month}月{now.day}日，星期{'一二三四五六日'[now.weekday()]}。"]
    today=[(due,title) for _,due,title in events if due.date()==now.date()]
    if profile.policy.permits("alert"):
        if today:
            lines.append(f"今天还有 {len(today)} 项提醒。")
            lines.extend(f"{d:%H:%M} {title[:36]}" for d,title in today[:3])
            if len(today)>3:
                lines.append("其余事项可点铃铛查看。")
        else:
            lines.append("今天没有待提醒的事项。")
    if profile.policy.permits("job"):
        end=datetime.combine(now.date()+timedelta(days=1),datetime.min.time())
        count=profile.sql("SELECT count(*) FROM jobs WHERE state='queued' AND due>=? AND due<?",
                          now.timestamp(),end.timestamp())[0][0]
        if count:
            lines.append(f"今天还有 {count} 份后台报告待生成。")
    focus=profile.preference("focus")
    if focus:
        lines.append("当前重点是"+focus[:60]+"。")
    return "\n".join(lines)


def next_notice(profile,now):
    prefs=settings(profile)
    clock=now.strftime("%H:%M")
    if not (prefs.daily or prefs.lead) or prefs.quiet(clock) or prefs.paused_date==now.date().isoformat():
        return
    profile.reload()
    events=agenda(profile,now)
    candidates=[]
    if prefs.lead:
        for i,due,title in events:
            seconds=(due-now).total_seconds()
            if seconds>prefs.lead*60:
                break
            if seconds>=60:
                candidates.append((f"early:{i}:{due.isoformat()}",f"{due:%H:%M} 要{title}，还有约 {round(seconds/60)} 分钟。"))
    start=datetime.fromisoformat(f"{now.date()}T{prefs.at}")
    if prefs.daily and start<=now<start+timedelta(hours=2):
        candidates.append((f"daily:{now.date()}",None))
    if not candidates:
        return
    # Unique claims survive restarts, including two clients checking simultaneously.
    recent=profile.sql("SELECT key,created FROM notices WHERE created>=?",now.timestamp()-3*86400)
    if any(0<=now.timestamp()-stamp<90 for _,stamp in recent):
        return
    sent={key for key,_ in recent}
    for key,text in candidates:
        if key in sent:
            continue
        text=text or brief(profile,now,events)
        if profile.sql("INSERT OR IGNORE INTO notices(key,created) VALUES(?,?) RETURNING key",key,now.timestamp()):
            profile.sql("DELETE FROM notices WHERE created<?",now.timestamp()-7*86400)
            return text,prefs.speak
