"""Explicit Mandarin reminder requests from ASR or the text field."""
import re
from datetime import timedelta
from jarvis.core.reminders import STAMP, next_due

DIGITS = "零一二三四五六七八九"
NUM = r"[\d零〇一二两三四五六七八九十]{1,3}"
CLOCK = rf"(?P<period>早上|上午|中午|下午|晚上|凌晨)?(?P<h>{NUM})(?:点钟?(?:(?P<m>{NUM})分?|(?P<half>半))?|[:：](?P<mm>\d{{2}}))"
DAY = r"每天|每日|工作日|每个工作日|周一到周五|每周[一二三四五六日天]|明早|明天|后天|今天|今晚"
TASK = re.compile(rf"(?P<day>{DAY}){CLOCK}[，,]?提醒(?:我)?(?:一下)?[，, ]*(?P<title>.+?)(?:吧)?$")
RELATIVE = re.compile(rf"(\d{{1,5}}|{NUM})分钟(?:以|之)?后[，,]?提醒(?:我)?(?:一下)?[，, ]*(.+?)(?:吧)?$")


def number(token):
    token = token.replace("两","二").replace("〇","零")
    if token.isdecimal():
        return int(token)
    if "十" in token:
        left, right = token.split("十")
        if len(left)>1 or len(right)>1:
            raise ValueError("请检查时间。")
        return 10*DIGITS.index(left or "一")+DIGITS.index(right or "零")
    return int("".join(str(DIGITS.index(c)) for c in token))


def snooze_minutes(text):
    match = re.fullmatch(rf"(?:请|帮我)?(?:再过|过)?(\d{{1,5}}|{NUM})分钟(?:后|之后|以后)?[，, ]*再提醒我(?:一次|一下)?(?:吧)?",text)
    return number(match[1]) if match else None


def parse(q, now):
    match = RELATIVE.fullmatch(q)
    if match:
        due = now + timedelta(minutes=number(match[1]))
        return "alert", dict(due=due.strftime(STAMP), title=match[2])
    m = TASK.fullmatch(q)
    if not m:
        return
    hour = number(m["h"])
    minute = number(m["m"] or m["mm"] or ("30" if m["half"] else "0"))
    day, period = m["day"], m["period"]
    if (period in ("下午","晚上") or day=="今晚" or (period=="中午" and 1<=hour<=3)) and hour<12:
        hour += 12
    if period=="凌晨" and hour==12:
        hour = 0
    due = now.replace(hour=hour,minute=minute,second=0,microsecond=0)
    offset = {"明早":1,"明天":1,"后天":2,"今天":0,"今晚":0}.get(day)
    if offset is not None:
        return "alert", dict(due=(due+timedelta(days=offset)).strftime(STAMP), title=m["title"])
    if day.startswith("每周"):
        rule = "weekly"
        weekday = "一二三四五六日".index(day[-1].replace("天","日"))
        due += timedelta(days=(weekday-now.weekday())%7)
    else:
        rule = "daily" if day in ("每天","每日") else "weekdays"
    due = next_due(due, rule, now)
    return "alert", dict(due=due.strftime(STAMP), title=m["title"],rule=rule)
