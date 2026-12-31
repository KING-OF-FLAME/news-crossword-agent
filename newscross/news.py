"""One day's news from public archive pages: find that day's stories, pick the big ones, read them.

Sources list their stories by date, so past days work the same way as yesterday. A story is kept only if
the page itself says it was published on the day we asked for (Indian time). Full text stays in data/ on
your machine and is never committed; puzzles only carry the title, link and date."""
import html
import json
import re
import time
import unicodedata
import urllib.request
import urllib.robotparser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urljoin, urlsplit
from .config import ROOT

IST = timezone(timedelta(hours=5, minutes=30))
AGENT = "Mozilla/5.0 (compatible; newscross/1.0; student project, a few pages a day)"

TOPIC_WORDS = [
    ("sports", ("sport", "sports", "cricket", "football", "tennis", "badminton", "hockey", "chess", "kabaddi",
                "athletics", "ipl", "olympics", "formula-1", "motorsport")),
    ("entertainment", ("entertainment", "movies", "bollywood", "hollywood", "music", "television", "web-series",
                       "ott", "celebrities", "tamil", "telugu", "malayalam", "kannada", "movie-reviews", "film",
                       "regional", "tv", "etimes", "movie-review")),
    ("current_affairs", ("india", "national", "world", "international", "business", "economy", "technology",
                         "science", "politics", "political-pulse", "elections", "markets", "cities", "news",
                         "sci-tech", "tech", "industry", "gadgets", "tech-news", "city", "states")),
]
SKIP = re.compile(r"horoscope|live-?(updates?|blog|score|streaming)|lottery|photos?/|/videos?/|web-?stories|podcast|"
                  r"crossword|sudoku|wordle|connections-hint|quiz|rashifal|panchang|opinion|editorial|letters|"
                  r"when-and-where-to-watch|weather-today|gold-(rate|price)|petrol|school-holiday|answer-key|admit-card|"
                  r"\b(murder|rape|suicide|dead|dies|death|deaths|killed|kills|molest\w*|assault|funeral)\b", re.I)
STOP = set("the a an of to in on for and with at by from as is are was be has have his her its after over amid into "
           "new says said will how why what who top india indian first day 2026 2027 not out up it he she they vs".split())


def get(url, tries=3):
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "text/html,application/xml,*/*"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if n == tries - 1:
                raise
            time.sleep(1.5 * (n + 1))


def topic_of(url):
    parts = [p.lower() for p in urlsplit(url).path.split("/") if p][:-1]
    for topic, words in TOPIC_WORDS[:2]:
        if any(p in words for p in parts):
            return topic
    if any(p in TOPIC_WORDS[2][1] for p in parts):
        return "current_affairs"
    return "other"


# --- where each paper lists the stories of one day -------------------------------------------------

def indian_express(day):
    y, m, d = day.split("-")
    xml = get(f"https://indianexpress.com/sitemap.xml?yyyy={y}&mm={m}&dd={d}")
    return [u for u in re.findall(r"<loc>\s*(.*?)\s*</loc>", xml) if "/article/" in u]


def the_hindu(day):
    y, m, d = day.split("-")
    base = f"https://www.thehindu.com/archive/web/{y}/{m}/{d}/"
    page = get(base)
    return sorted({urljoin(base, u) for u in re.findall(r'href="([^"]+/article\d+\.ece)"', page)})


def times_of_india(day):
    y, m, d = map(int, day.split("-"))
    serial = (date(y, m, d) - date(1899, 12, 30)).days
    base = f"https://timesofindia.indiatimes.com/{y}/{m}/{d}/archivelist/year-{y},month-{m},starttime-{serial}.cms"
    page = get(base)
    return sorted({urljoin(base, u) for u in re.findall(r'href="([^"]+/articleshow/\d+\.cms)"', page)})


SOURCES = {"Indian Express": indian_express, "The Hindu": the_hindu, "Times of India": times_of_india}


# --- reading one story ------------------------------------------------------------------------------

def _json_ld(page):
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            data = json.loads(re.sub(r"[\x00-\x1f]+", " ", html.unescape(block) if "&quot;" in block else block))
        except ValueError:
            continue
        todo = [data]
        while todo:
            x = todo.pop()
            if isinstance(x, list):
                todo += x
            elif isinstance(x, dict):
                yield x
                todo += [v for v in x.values() if isinstance(v, (dict, list))]


def clean(text):
    text = html.unescape(html.unescape(re.sub(r"<[^>]+>", " ", text or "")))
    return re.sub(r"\s+", " ", text).strip()


def when_published(text):
    """A page's own date and time, in India. Papers write it as 2026-12-22T10:20:00+05:30 or Dec 22, 2026, 10:20 IST."""
    text = clean(text).replace("Z", "+00:00") if re.match(r"\d{4}-", clean(text)) else clean(text)
    try:
        t = datetime.fromisoformat(text)
    except ValueError:
        t = None
        short = re.sub(r"\s+", " ", re.sub(r"\(?\bIST\b\)?|,|\bat\b", " ", text)).strip()
        for shape in ("%b %d %Y %H:%M", "%b %d %Y %I:%M %p", "%B %d %Y %H:%M", "%B %d %Y %I:%M %p", "%d %b %Y %H:%M", "%d %B %Y %H:%M"):
            try:
                t = datetime.strptime(short, shape)
                break
            except ValueError:
                pass
        if t is None:
            return None
    return t.replace(tzinfo=IST) if t.tzinfo is None else t.astimezone(IST)


def parse_story(url, page):
    """(title, date in India, text) or None."""
    title = when = body = ""
    for x in _json_ld(page):
        kind = str(x.get("@type", ""))
        if "Article" in kind or "articleBody" in x:
            title = title or clean(str(x.get("headline", "")))
            when = when or str(x.get("datePublished", ""))
            body = max(body, clean(str(x.get("articleBody", ""))), key=len)
    if len(body) < 400:
        paras = [clean(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", page, re.S | re.I)]
        body = max(body, " ".join(p for p in paras if len(p) > 60), key=len)
    if not title:
        m = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"', page)
        title = clean(m.group(1)) if m else ""
    if not when:
        m = (re.search(r'<meta[^>]+(?:property|name|itemprop)="(?:article:published_time|datePublished|publish-date)"[^>]+content="([^"]+)"', page)
             or re.search(r'<meta[^>]+content="([^"]+)"[^>]+(?:property|name|itemprop)="(?:article:published_time|datePublished|publish-date)"', page))
        when = m.group(1) if m else ""
    t = when_published(when)
    if t is None:
        raise ValueError("no date on the page" if not when else "date not understood: " + clean(when)[:40])
    if not title or len(body) < 400:
        raise ValueError("no title" if not title else "too little text")
    return title, t.date().isoformat(), body


def _tokens(url):
    slug = max(urlsplit(url).path.split("/"), key=len)
    return {w for w in re.split(r"[^a-z]+", slug.lower()) if len(w) > 2 and w not in STOP}


def rank(urls):
    """Bigger stories first: a story matters more when other headlines that day share its rarer words."""
    toks = {u: _tokens(u) for u in urls}
    df = Counter(w for t in toks.values() for w in t)
    score = {u: sum(min(df[w] - 1, 6) for w in t if df[w] < 40) / (len(t) ** 0.5 or 1) for u, t in toks.items() if t}
    order, used = [], []
    for u in sorted(score, key=score.get, reverse=True):       # spread out: skip near copies of a chosen story
        if all(len(toks[u] & t) < 0.45 * min(len(toks[u]), len(t)) for t in used):
            order.append(u)
            used.append(toks[u])
    return order


def load_day(day, pool, log=print):
    """The day's reading pack: [{id, title, url, published_date, topic, text, paper}]. Cached on disk."""
    path = ROOT / "data" / "news" / f"{day}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    if day >= datetime.now(IST).date().isoformat():
        raise SystemExit(f"{day} is not over yet in India, so its news is not complete. Try again after midnight.")
    found, papers, robots, kept, lost = [], {}, {}, Counter(), Counter()
    for name, listing in SOURCES.items():
        try:
            urls = [u for u in listing(day) if not SKIP.search(u)]
        except Exception as e:
            log(f"  {name}: list not available ({type(e).__name__}: {e})")
            continue
        log(f"  {name}: {len(urls)} stories listed for {day}")
        for u in urls:
            papers[u] = name
        found += urls
    stories = []
    for topic, want in pool.items():
        ranked = rank([u for u in found if topic_of(u) == topic])
        got = []
        for i in range(0, len(ranked), 6):
            if len(got) >= want or i > want * 5:
                break
            with ThreadPoolExecutor(3) as ex:
                got += [s for s in ex.map(lambda u: _read(u, day, topic, papers[u], robots, lost), ranked[i:i + 6]) if s]
            time.sleep(0.5)
        stories += got[:want]
        kept.update(s["paper"] for s in got[:want])
        log(f"  {topic}: kept {min(len(got), want)} of {len(ranked)}")
    for name in dict.fromkeys(papers.values()):
        why = ", ".join(f"{n} {reason}" for (paper, reason), n in lost.most_common() if paper == name)
        log(f"  {name}: {kept[name]} stories used" + (f"; not used: {why}" if why else ""))
    if sum(s["topic"] in ("sports", "entertainment", "current_affairs") for s in stories) < 24:
        raise SystemExit(f"Only {len(stories)} readable stories for {day}. Check the messages above.")
    for i, s in enumerate(stories):
        s["id"] = f"n{i + 1}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(stories, ensure_ascii=False, indent=1), encoding="utf-8")
    return stories


def _allowed(url, robots):
    host = "{0.scheme}://{0.netloc}".format(urlsplit(url))
    if host not in robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            rp.parse(get(host + "/robots.txt").splitlines())
        except Exception:
            rp.allow_all = True
        robots[host] = rp
    return robots[host].can_fetch(AGENT, url)


def _read(url, day, topic, paper, robots, lost=None):
    try:
        if not _allowed(url, robots):
            raise ValueError("robots.txt says no")
        story = parse_story(url, get(url))
        if story[1] != day:
            raise ValueError("dated another day")
        if SKIP.search(story[0].replace(" ", "-")):
            raise ValueError("kind of story we skip")
    except Exception as e:
        if lost is not None:
            lost[paper, str(e) if isinstance(e, ValueError) else f"{type(e).__name__} {getattr(e, 'code', '')}".strip()] += 1
        return None
    return {"id": "", "title": story[0], "url": url, "published_date": day, "topic": topic,
            "paper": paper, "text": story[2][:9000]}


def plain(text):
    """Upper-case A-Z words of a text, accents removed. Used to prove an answer is really in the story."""
    text = re.sub(r"['\u2018\u2019`]s\b", "", text)
    text = re.sub(r"[\u2010-\u2015]", "-", text)
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().upper()


def words_in(text):
    return set(re.findall(r"[A-Z]+", plain(text)))
