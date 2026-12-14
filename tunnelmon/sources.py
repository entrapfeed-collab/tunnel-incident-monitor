"""News sources. Only public RSS feeds and open APIs are used; article pages are never scraped.

  * Google News RSS search (one query per language per edition)
  * GDELT DOC 2.0 API (worldwide, 65 languages)
  * any extra RSS/Atom feed listed in config.json (e.g. a tunnel operator or highway agency feed)
"""
import json
import re
import time
import html
import urllib.parse
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

from .lang import LANGS, GDELT_LANG

USER_AGENT = "TunnelIncidentMonitor/1.0 (news aggregation; RSS/API only)"
_robots = {}


def allowed_by_robots(url: str) -> bool:
    parts = urllib.parse.urlsplit(url)
    base = f"{parts.scheme}://{parts.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            req = urllib.request.Request(base + "/robots.txt", headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=15) as r:
                rp.parse(r.read().decode("utf-8", "replace").splitlines())
        except Exception:
            rp = None  # robots.txt unreachable: treat as allowed (standard behaviour)
        _robots[base] = rp
    rp = _robots[base]
    return True if rp is None else rp.can_fetch(USER_AGENT, url)


def http_get(url: str, timeout: int = 30) -> bytes:
    if not allowed_by_robots(url):
        raise PermissionError(f"robots.txt disallows {url}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _strip_html(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _domain(url: str) -> str:
    return urllib.parse.urlsplit(url).netloc.lower().removeprefix("www.")


# ---------------------------------------------------------------- RSS / Atom
def parse_rss(xml_bytes: bytes, *, lang: str | None, feed: str, edition_country: str | None = None):
    """Parse RSS 2.0 or Atom. Google News titles look like 'Headline - Outlet'; the outlet is split off."""
    root = ET.fromstring(xml_bytes)
    items = []
    atom = "{http://www.w3.org/2005/Atom}"
    nodes = root.findall(".//item") or root.findall(f".//{atom}entry")
    for it in nodes:
        def t(tag):
            el = it.find(tag)
            return (el.text or "").strip() if el is not None and el.text else ""
        title = t("title") or t(f"{atom}title")
        link = t("link")
        if not link:
            el = it.find(f"{atom}link")
            link = el.get("href") if el is not None else ""
        summary = _strip_html(t("description") or t(f"{atom}summary"))
        pub = t("pubDate") or t(f"{atom}updated") or t(f"{atom}published")
        published = None
        if pub:
            try:
                published = parsedate_to_datetime(pub)
            except (TypeError, ValueError):
                try:
                    published = datetime.fromisoformat(pub.replace("Z", "+00:00"))
                except ValueError:
                    published = None
        src_el = it.find("source")
        source_name = (src_el.text or "").strip() if src_el is not None and src_el.text else ""
        source_url = src_el.get("url") if src_el is not None else ""
        if source_name and title.endswith(" - " + source_name):
            title = title[: -len(" - " + source_name)].strip()
        if summary.startswith(title):          # Google News repeats the headline as the summary
            summary = ""
        items.append({
            "url": link, "title": html.unescape(title), "summary": summary, "published": _iso(published),
            "source_name": source_name or _domain(link), "source_domain": _domain(source_url or link),
            "lang": lang, "feed": feed, "edition_country": edition_country,
        })
    return items


def google_news_url(query: str, hl: str, gl: str, ceid: str, days: int) -> str:
    q = f"{query} when:{days}d"
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q, "hl": hl, "gl": gl, "ceid": ceid})


def fetch_google_news(cfg: dict, log=print):
    out = []
    langs = cfg.get("languages") or list(LANGS)
    days = int(cfg.get("lookback_days", 3))
    pause = float(cfg.get("google_news_pause_seconds", 1.5))
    for code in langs:
        spec = LANGS[code]
        for hl, gl, ceid in spec["editions"]:
            if cfg.get("editions") and gl not in cfg["editions"]:
                continue
            for q in spec["queries"]:
                url = google_news_url(q, hl, gl, ceid, days)
                try:
                    items = parse_rss(http_get(url), lang=code, feed=f"gnews:{gl}:{hl}", edition_country=gl)
                    out.extend(items)
                    log(f"  google news {gl}/{hl} '{q}': {len(items)}")
                except Exception as e:  # keep going; one dead edition must not stop the run
                    log(f"  google news {gl}/{hl} '{q}': ERROR {e}")
                time.sleep(pause)
    return out


# ---------------------------------------------------------------- GDELT
GDELT_API = "https://api.gdeltproject.org/api/v2/doc/doc"


def parse_gdelt(payload: bytes | str):
    data = json.loads(payload) if payload else {}
    items = []
    for a in data.get("articles", []):
        seen = a.get("seendate")
        published = None
        if seen:
            try:
                published = datetime.strptime(seen, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
            except ValueError:
                pass
        items.append({
            "url": a.get("url", ""), "title": html.unescape(a.get("title", "")).strip(), "summary": "",
            "published": _iso(published), "source_name": a.get("domain", ""), "source_domain": a.get("domain", ""),
            "lang": GDELT_LANG.get(a.get("language", ""), (a.get("language") or "")[:2].lower() or None),
            "feed": "gdelt", "edition_country": None, "gdelt_source_country": a.get("sourcecountry"),
        })
    return items


def fetch_gdelt(cfg: dict, log=print):
    out = []
    days = int(cfg.get("lookback_days", 3))
    for q in cfg.get("gdelt_queries", []):
        params = {"query": q, "mode": "ArtList", "format": "json", "maxrecords": "250",
                  "timespan": f"{days * 24}h", "sort": "DateDesc"}
        url = GDELT_API + "?" + urllib.parse.urlencode(params)
        try:
            items = parse_gdelt(http_get(url, timeout=60))
            out.extend(items)
            log(f"  gdelt '{q}': {len(items)}")
        except Exception as e:
            log(f"  gdelt '{q}': ERROR {e}")
        time.sleep(6)  # GDELT asks for no more than one request every 5 seconds
    return out


# ---------------------------------------------------------------- extra feeds
def fetch_extra_feeds(cfg: dict, log=print):
    out = []
    for f in cfg.get("extra_rss_feeds", []):
        try:
            items = parse_rss(http_get(f["url"]), lang=f.get("lang"), feed=f"rss:{f.get('name', _domain(f['url']))}",
                              edition_country=f.get("country_code"))
            out.extend(items)
            log(f"  feed {f.get('name')}: {len(items)}")
        except Exception as e:
            log(f"  feed {f.get('name')}: ERROR {e}")
    return out


def within_window(item: dict, now: datetime, days: int) -> bool:
    if not item.get("published"):
        return True
    dt = datetime.fromisoformat(item["published"].replace("Z", "+00:00"))
    return now - timedelta(days=days) <= dt <= now + timedelta(hours=6)
