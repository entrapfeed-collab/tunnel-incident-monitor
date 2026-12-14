"""Group articles about the same event (across outlets and languages) into one incident."""
import re
from collections import Counter
from datetime import datetime, timedelta

from . import gazetteer

TYPE_PRIORITY = ["fire", "explosion", "hazmat", "crash", "rail", "collapse", "flood", "drill"]
STOP = set("""a an the and or of in on at to for with from by into after before over as is are was were be been
de la le les des du un une et en dans au aux sur par pour der die das den dem ein eine und im am zum zur mit von auf
il lo gli i e di da del della nel nella sul per con el los las y en un una por para con o em no na do da os as um uma
tunnel tunnels túnel tunel galleria traforo""".split())

ROAD_RX = re.compile(r"\b(?:(?:freeway|autopista|highway|route|ruta|interstate|state highway|sh|sr|rn)\s*-?\s*(\d{1,3})"
                     r"|(\d{1,3})\s*(?:freeway|autopista)|\b([AMIEN])\s?-?(\d{1,3})\b)", re.I)


def _norm_name(name: str | None):
    if not name:
        return None
    n = re.sub(r"\b(tunnels?|galleria|traforo|túnel|tunel|road|rail)\b", "", name.lower())
    n = re.sub(r"tunnel(en|s)?$", "", n)
    return re.sub(r"[^\w]+", "", n) or None


def anchors(text: str, tunnel: str | None) -> set:
    """Concrete place markers shared by reports of the same event."""
    out = set()
    if tunnel:
        nn = _norm_name(tunnel)
        if nn:
            out.add("t:" + nn)
    for country, rx in gazetteer._PLACE_RE:
        for m in rx.finditer(text):
            out.add("p:" + m.group(0).strip().lower())
    for m in ROAD_RX.finditer(text):
        if m.group(1) or m.group(2):
            out.add("r:" + (m.group(1) or m.group(2)))
        else:
            out.add("r:" + m.group(3).upper() + m.group(4))
    return out


def tokens(text: str) -> set:
    return {w for w in re.findall(r"[\w']{3,}", (text or "").lower()) if w not in STOP}


def _dt(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def _close_in_time(a_pub, inc, hours=72):
    if not a_pub or not inc.get("first_published"):
        return True
    a = _dt(a_pub)
    return _dt(inc["first_published"]) - timedelta(hours=hours) <= a <= _dt(inc["last_published"]) + timedelta(hours=hours)


def matches(art: dict, inc: dict) -> bool:
    if not _close_in_time(art.get("published"), inc):
        return False
    a_t = [x for x in art["anchors"] if x.startswith("t:")]
    i_t = {x for x in inc["anchors"] if x.startswith("t:")}
    if a_t and i_t and not (set(a_t) & i_t):
        return False                         # two different named tunnels
    a_c, i_c = art.get("country"), inc.get("country")
    if a_c and i_c and a_c != i_c and art.get("country_evidence") not in ("feed", "url") and inc.get("country_evidence") not in ("feed", "url"):
        return False
    shared_types = set(art["types"]) & set(inc["types"])
    if art["anchors"] & inc["anchors"]:
        return True
    if (a_c and a_c == i_c and (inc.get("dead") or 0) >= 5 and not a_t and not art["anchors"]
            and _close_in_time(art.get("published"), inc, hours=48)):
        return True                          # major event: vague same-country follow-ups join it
    if a_c and a_c == i_c and shared_types:
        if art.get("dead") and art["dead"] >= 2 and art["dead"] in inc["dead_values"]:
            return True
        if (inc.get("dead") or 0) >= 5 and not (a_t and i_t):
            return True                      # major event: vaguely worded follow-ups belong to it
    toks = tokens(art.get("title_en") or art["title"])
    best = max((len(toks & t) / max(1, len(toks | t)) for t in inc["token_sets"]), default=0)
    return best >= 0.4 and (not a_c or not i_c or a_c == i_c)


def summarize(inc_id: int, arts: list[dict]) -> dict:
    pubs = sorted(a["published"] for a in arts if a.get("published"))
    ev_rank = {"tunnel": 0, "place": 1, "country": 2, "url": 3, "feed": 4, None: 5}
    best_country = min(arts, key=lambda a: (ev_rank.get(a.get("country_evidence"), 5), a.get("published") or ""))
    countries = Counter(a["country"] for a in arts if a.get("country")
                        and ev_rank.get(a.get("country_evidence"), 5) == ev_rank.get(best_country.get("country_evidence"), 5))
    tunnels = Counter(a["tunnel"] for a in arts if a.get("tunnel"))
    types = Counter(t for a in arts for t in a["types"])
    ordered = sorted(types, key=lambda t: (TYPE_PRIORITY.index(t) if t in TYPE_PRIORITY else 99))
    en = [a for a in arts if a.get("lang") == "en"] or [a for a in arts if a.get("title_en")] or arts
    lead = max(en, key=lambda a: (a.get("score") or 0, -len(a.get("title") or "")))
    deads = [a["dead"] for a in arts if a.get("dead")]
    return {
        "id": inc_id, "first_published": pubs[0] if pubs else None, "last_published": pubs[-1] if pubs else None,
        "country": countries.most_common(1)[0][0] if countries else None,
        "country_evidence": best_country.get("country_evidence"),
        "tunnel": tunnels.most_common(1)[0][0] if tunnels else None, "types": ordered,
        "dead": max(deads) if deads else None,
        "hurt": max([a["hurt"] for a in arts if a.get("hurt")], default=None),
        "headline": lead["title"],
        "headline_en": lead["title"] if lead.get("lang") == "en" else lead.get("title_en"),
        "n_sources": len({a["source_domain"] or a["url"] for a in arts}),
        "langs": sorted({a["lang"] for a in arts if a.get("lang")}),
        # matching helpers (not stored)
        "anchors": set().union(*(a["anchors"] for a in arts)),
        "token_sets": [tokens(a.get("title_en") or a["title"]) for a in arts],
        "dead_values": set(deads),
    }


def assign(store, new_articles: list[dict], open_incidents: list[dict]):
    """Attach each new relevant article to an existing or new incident. Returns touched incident ids."""
    touched = set()
    pool = {inc["id"]: inc for inc in open_incidents}
    # biggest, most specific stories first so vaguer follow-ups can join them
    for art in sorted(new_articles, key=lambda a: (-(a.get("dead") or 0), -len(a["anchors"]), a.get("published") or "")):
        target = next((inc for inc in pool.values() if matches(art, inc)), None)
        inc_id = target["id"] if target else store.new_incident()
        store.set_incident(art["url"], inc_id)
        pool[inc_id] = summarize(inc_id, store.articles_for(inc_id))
        touched.add(inc_id)
    for inc_id in touched:
        store.save_incident(pool[inc_id])
    return touched


def load_open(store, since_iso):
    return [summarize(i["id"], store.articles_for(i["id"])) for i in store.recent_incidents(since_iso)]
