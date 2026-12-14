"""Command line entry point.

  python -m tunnelmon run                 fetch, filter, translate, group, write docs/
  python -m tunnelmon run --fixture F     same pipeline on a saved JSON list of items (offline test)
  python -m tunnelmon render              rebuild docs/ from the database only
  python -m tunnelmon stats               counts in the database
"""
import argparse
import json
import os
import re
import sys
import urllib.parse
from datetime import datetime, timezone, timedelta

from . import classify, dedup, gazetteer, render, sources
from .lang import LANGS
from .store import Store
from .translate import Translator

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACKING = re.compile(r"^(utm_|fbclid|gclid|ocid|cmpid|ref$|taid)")


def clean_url(url: str) -> str:
    p = urllib.parse.urlsplit(url)
    q = [(k, v) for k, v in urllib.parse.parse_qsl(p.query) if not TRACKING.match(k)]
    return urllib.parse.urlunsplit((p.scheme, p.netloc, p.path, urllib.parse.urlencode(q), ""))


def load_config(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def enrich(item: dict, translate) -> dict:
    """Classify one raw item; translate only if it looks like (or might be) a tunnel incident."""
    lang = item.get("lang")
    verdict = classify.assess(item["title"], item.get("summary", ""), lang)
    title_en = None
    covered = lang in LANGS
    if lang and lang != "en" and (verdict["relevant"] or (not covered and verdict["reason"] != "excluded phrase")):
        title_en = translate(item["title"], lang)
        if title_en:
            verdict = classify.assess(item["title"], item.get("summary", ""), lang, title_en)
    item.update(relevant=int(verdict["relevant"]), reason=verdict["reason"], score=verdict["score"], title_en=title_en)
    if not verdict["relevant"]:
        return item
    texts = [item["title"], item.get("summary", ""), title_en or ""]
    full = " ".join(t for t in texts if t)
    item["types"] = classify.incident_types(*texts) or ["other"]
    item["tunnel"] = classify.tunnel_name(*[t for t in (title_en, item["title"], item.get("summary")) if t])
    item["dead"], item["hurt"] = classify.casualties(*texts)
    country, evidence = gazetteer.find_country(full)
    if not country and item.get("tunnel"):
        _n, country = gazetteer.known_tunnel(item["tunnel"])
        evidence = "tunnel" if country else None
    if not country:
        country = gazetteer.country_from_url(item["url"])
        evidence = "url" if country else None
    if not country:
        cc = item.get("edition_country")
        country = gazetteer.EDITION_COUNTRY.get(cc) if cc else item.get("gdelt_source_country")
        evidence = "feed" if country else None
    item["country"], item["country_evidence"] = country, evidence
    item["anchors"] = dedup.anchors(full, item.get("tunnel"))
    return item


def run(args, cfg):
    log = print if not args.quiet else (lambda *a, **k: None)
    now = datetime.fromisoformat(args.now.replace("Z", "+00:00")) if args.now else datetime.now(timezone.utc)
    store = Store(os.path.join(ROOT, cfg.get("database", "data/tunnelmon.db")))
    translate = Translator(cfg.get("translator", "mymemory"), store, log)

    if args.fixture:
        with open(args.fixture, encoding="utf-8") as f:
            raw = json.load(f)["items"]
        log(f"fixture: {len(raw)} items")
    else:
        log("fetching ...")
        raw = []
        if cfg.get("use_bing_news", True):
            raw += sources.fetch_bing_news(cfg, log)
        if cfg.get("use_google_news", False):
            raw += sources.fetch_google_news(cfg, log)
        if cfg.get("use_gdelt", True):
            raw += sources.fetch_gdelt(cfg, log)
        raw += sources.fetch_extra_feeds(cfg, log)
    log(f"fetched {len(raw)} items")

    window = int(cfg.get("lookback_days", 3)) if not args.fixture else int(args.window_days)
    new, kept, skipped_old, dupes = [], 0, 0, 0
    batch_seen = set()
    for it in raw:
        if not it.get("title") or not it.get("url"):
            continue
        it["url"] = clean_url(it["url"])
        key = (it["url"], it["title"].strip().lower())
        if key[0] in batch_seen or key[1] in batch_seen or store.seen(it["url"], it["title"]):
            dupes += 1
            continue
        batch_seen.update(key)
        if not sources.within_window(it, now, window):
            skipped_old += 1
            it.update(relevant=0, reason="older than window", score=0)
            store.add_article(it)
            continue
        it = enrich(it, translate)
        store.add_article(it)
        if it["relevant"]:
            kept += 1
            new.append(it)
    since = (now - timedelta(days=int(cfg.get("group_window_days", 7)))).strftime("%Y-%m-%dT%H:%M:%SZ")
    touched = dedup.assign(store, new, dedup.load_open(store, since))
    store.commit()
    log(f"new items {len(raw) - dupes}, kept {kept}, too old {skipped_old}, duplicates {dupes}, incidents touched {len(touched)}")
    show_since = (now - timedelta(days=int(cfg.get("display_days", 30)))).strftime("%Y-%m-%dT%H:%M:%SZ")
    recs = render.write_all(store, os.path.join(ROOT, cfg.get("output_dir", "docs")),
                            None if args.fixture else show_since, cfg.get("site_title", "Tunnel Incident Monitor"),
                            cfg.get("site_url", ""))
    log(f"wrote {len(recs)} incidents to {cfg.get('output_dir', 'docs')}/")
    return store


def reprocess(args, cfg):
    """Re-run the filter, extraction and grouping over every stored article (no fetching, cached
    translations only). Use after changing the word lists or gazetteer so old mistakes are corrected."""
    log = print if not args.quiet else (lambda *a, **k: None)
    store = Store(os.path.join(ROOT, cfg.get("database", "data/tunnelmon.db")))
    rows = [dict(r) for r in store.db.execute("SELECT * FROM articles WHERE reason <> 'older than window'")]
    kept = []
    for row in rows:
        known = row.get("title_en")
        item = {k: row.get(k) for k in ("url", "title", "summary", "published", "lang", "edition_country")}
        item = enrich(item, lambda text, lang: known or store.cached_translation(text))
        item["anchors"] = sorted(item.get("anchors") or [])
        store.db.execute(
            "UPDATE articles SET relevant=?, reason=?, score=?, title_en=COALESCE(?, title_en), types=?, tunnel=?,"
            " country=?, country_evidence=?, dead=?, hurt=?, anchors=?, incident_id=NULL WHERE url=?",
            (item["relevant"], item["reason"], item["score"], item.get("title_en"), json.dumps(item.get("types") or []),
             item.get("tunnel"), item.get("country"), item.get("country_evidence"), item.get("dead"), item.get("hurt"),
             json.dumps(item["anchors"]), item["url"]))
        if item["relevant"]:
            kept.append(store._art(store.db.execute("SELECT * FROM articles WHERE url=?", (item["url"],)).fetchone()))
    store.db.execute("DELETE FROM incidents")
    touched = dedup.assign(store, kept, [])
    store.commit()
    log(f"reprocessed {len(rows)} articles: kept {len(kept)}, incidents {len(touched)}")
    now = datetime.now(timezone.utc)
    show_since = (now - timedelta(days=int(cfg.get("display_days", 30)))).strftime("%Y-%m-%dT%H:%M:%SZ")
    recs = render.write_all(store, os.path.join(ROOT, cfg.get("output_dir", "docs")), show_since,
                            cfg.get("site_title", "Tunnel Incident Monitor"), cfg.get("site_url", ""))
    log(f"wrote {len(recs)} incidents to {cfg.get('output_dir', 'docs')}/")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="tunnelmon")
    ap.add_argument("command", choices=["run", "reprocess", "render", "stats"])
    ap.add_argument("--config", default=os.path.join(ROOT, "config.json"))
    ap.add_argument("--fixture", help="JSON file of items to process instead of fetching")
    ap.add_argument("--now", help="pretend the current time is this ISO time (testing)")
    ap.add_argument("--window-days", default="36500", help="age window when using --fixture")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    if args.command == "run":
        run(args, cfg)
    elif args.command == "reprocess":
        reprocess(args, cfg)
    elif args.command == "render":
        store = Store(os.path.join(ROOT, cfg.get("database", "data/tunnelmon.db")))
        render.write_all(store, os.path.join(ROOT, cfg.get("output_dir", "docs")), None,
                         cfg.get("site_title", "Tunnel Incident Monitor"), cfg.get("site_url", ""))
    else:
        print(json.dumps(Store(os.path.join(ROOT, cfg.get("database", "data/tunnelmon.db"))).stats()))


if __name__ == "__main__":
    sys.exit(main())
