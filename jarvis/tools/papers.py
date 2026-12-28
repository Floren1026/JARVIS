"""Read-only, opt-in public abstract lookup. No browser, model credentials or cookies."""
from datetime import date
import re
import threading
import time
from xml.etree import ElementTree as ET

_gate=threading.Lock()
_after=0
_ATOM="{http://www.w3.org/2005/Atom}"


def query(keywords,year):
    """One to three concepts, with up to three alternative names per concept."""
    groups=keywords.strip().splitlines()
    if not 1<=len(groups)<=3:
        raise ValueError
    clauses=[]
    for group in groups:
        terms=[part.strip() for part in group.split("|")]
        if not 1<=len(terms)<=3 or any(not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9 -]{1,48}",t)
                                      or re.search(r"\d{5}",t) for t in terms):
            raise ValueError
        clauses.append("("+" OR ".join(f'all:"{term}"' for term in terms)+")")
    if year:
        clauses.append(f"submittedDate:[{year}01010000 TO {year}12312359]")
    return " AND ".join(clauses)


def parse(data,year,today):
    if len(data)>512000 or b"<!DOCTYPE" in data.upper():
        raise ValueError
    papers=[]
    seen=set()
    for node in ET.fromstring(data).findall(_ATOM+"entry"):
        def field(key):
            return " ".join(node.findtext(_ATOM+key,"").split())
        match=re.fullmatch(r"https?://arxiv\.org/abs/(\d{4}\.\d{4,5})(?:v\d+)?",field("id"))
        try:
            published=date.fromisoformat(field("published")[:10])
        except ValueError:
            continue
        if not match or match[1] in seen or published>today or year and published.year!=year:
            continue
        title,summary=field("title"),field("summary")
        if title and summary:
            seen.add(match[1])
            papers.append(dict(id=len(papers)+1,title=title[:240],date=published.isoformat(),
                               abstract=summary[:1800],url="https://arxiv.org/abs/"+match[1]))
        if len(papers)==5:
            break
    return papers


def lookup(keywords,year,today,interrupt):
    import httpx
    global _after
    params=dict(search_query=query(keywords,year),max_results=5,
                sortBy="relevance" if year else "submittedDate",sortOrder="descending")
    with _gate:
        if interrupt.wait(max(0,_after-time.monotonic())):
            return []
        try:
            with httpx.stream("GET","https://export.arxiv.org/api/query",params=params,
                              headers={"User-Agent":"JARVIS-Desktop/1.0"},timeout=8,
                              follow_redirects=False) as response:
                response.raise_for_status()
                data=bytearray()
                for chunk in response.iter_bytes():
                    if interrupt.is_set() or len(data)+len(chunk)>512000:
                        return []
                    data.extend(chunk)
            return parse(bytes(data),year,today)
        except (httpx.HTTPError,ET.ParseError,ValueError,LookupError):
            return []
        finally:
            _after=time.monotonic()+3

