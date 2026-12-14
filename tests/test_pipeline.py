"""Offline tests: run with  python -m unittest discover -s tests -v"""
import json
import os
import sqlite3
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tunnelmon import classify, cli, sources  # noqa: E402

FIX = os.path.join(ROOT, "tests", "fixtures")


def run_fixture(window_days="36500"):
    tmp = tempfile.mkdtemp()
    cfg = os.path.join(tmp, "cfg.json")
    with open(cfg, "w") as f:
        json.dump({"database": os.path.join(tmp, "t.db"), "output_dir": os.path.join(tmp, "out"), "translator": "none"}, f)
    cli.main(["run", "--config", cfg, "--fixture", os.path.join(FIX, "sample_items.json"),
              "--now", "2026-12-14T03:00:00Z", "--window-days", window_days, "--quiet"])
    db = sqlite3.connect(os.path.join(tmp, "t.db"))
    db.row_factory = sqlite3.Row
    return tmp, db


class Parsers(unittest.TestCase):
    def test_google_news_rss(self):
        items = sources.parse_rss(open(os.path.join(FIX, "google_news_sample.xml"), "rb").read(),
                                  lang="en", feed="gnews:US:en", edition_country="US")
        self.assertEqual(items[0]["title"], "Fire breaks out in Chinese traffic tunnel, killing 26")
        self.assertEqual(items[0]["source_name"], "NPR Illinois")
        self.assertEqual(items[0]["published"], "2026-12-06T09:12:00Z")
        self.assertTrue(classify.assess(items[0]["title"], items[0]["summary"], "en")["relevant"])
        self.assertFalse(classify.assess(items[1]["title"], items[1]["summary"], "en")["relevant"])

    def test_bing_news_rss(self):
        items = sources.parse_rss(open(os.path.join(FIX, "bing_news_sample.xml"), "rb").read(),
                                  lang="de", feed="bing:de-CH", edition_country="CH")
        self.assertEqual(items[0]["url"], "https://www.example.ch/gotthard-lkw-brand")
        self.assertEqual(items[0]["source_name"], "Beispiel Zeitung")
        self.assertEqual(items[0]["source_domain"], "example.ch")
        self.assertEqual(items[0]["published"], "2026-12-13T18:05:00Z")
        self.assertTrue(classify.assess(items[0]["title"], items[0]["summary"], "de")["relevant"])
        self.assertFalse(classify.assess(items[1]["title"], items[1]["summary"], "de")["relevant"])
        url = sources.bing_news_url("Tunnel Brand", "de-CH", "de")
        self.assertTrue(url.startswith("https://www.bing.com/news/search?") and "format=rss" in url)

    def test_gdelt_retries_when_busy(self):
        calls, waits = [], []
        real = sources.http_get
        answers = [b"Please limit requests to one every 5 seconds",
                   open(os.path.join(FIX, "gdelt_sample.json"), "rb").read()]
        sources.http_get = lambda url, timeout=30: (calls.append(url), answers[len(calls) - 1])[1]
        try:
            items = sources.fetch_gdelt({"gdelt_queries": ["tunnel fire"]}, log=lambda *a: None, sleep=waits.append)
        finally:
            sources.http_get = real
        self.assertEqual(len(calls), 2)
        self.assertEqual(waits, [20])
        self.assertTrue(items)

    def test_gdelt(self):
        items = sources.parse_gdelt(open(os.path.join(FIX, "gdelt_sample.json"), encoding="utf-8").read())
        self.assertEqual(items[0]["lang"], "es")
        self.assertEqual(items[0]["published"], "2026-12-05T08:15:00Z")
        self.assertTrue(classify.assess(items[0]["title"], "", "es")["relevant"])
        self.assertFalse(classify.assess(items[1]["title"], "", "en")["relevant"])


class Extraction(unittest.TestCase):
    def test_casualties(self):
        self.assertEqual(classify.casualties("22 dead, 4 injured after truck catches fire"), (22, 4))
        self.assertEqual(classify.casualties("Tragedia: incendio en túnel deja 26 muertos y 10 heridos"), (26, 10))
        self.assertEqual(classify.casualties("Highway Tunnel Blaze in China Claims 26 Lives")[0], 26)

    def test_names(self):
        self.assertEqual(classify.tunnel_name("Truck Fire in Jikeng Tunnel Kills 26"), "Jikeng Tunnel")
        self.assertEqual(classify.tunnel_name("Wieder ein Brand im Engelbergtunnel"), "Engelberg Tunnel")
        self.assertEqual(classify.tunnel_name("Incendio dentro de túnel Lo Prado"), "Lo Prado Tunnel")
        self.assertIsNone(classify.tunnel_name("Fire breaks out in Chinese traffic tunnel"))


class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.db = run_fixture()
        fx = json.load(open(os.path.join(FIX, "sample_items.json"), encoding="utf-8"))["items"]
        cls.expect = {i["url"]: i["expect_relevant"] for i in fx}

    def test_filter_matches_labels(self):
        wrong = [r["title"] for r in self.db.execute("SELECT * FROM articles")
                 if bool(r["relevant"]) != self.expect[r["url"]]]
        self.assertEqual(wrong, [])

    def test_fujian_grouped_into_one_incident(self):
        ids = {r[0] for r in self.db.execute("SELECT incident_id FROM articles WHERE title LIKE '%26%' AND relevant=1")}
        self.assertEqual(len(ids), 1)
        inc = self.db.execute("SELECT * FROM incidents WHERE id=?", (ids.pop(),)).fetchone()
        self.assertEqual(inc["country"], "China")
        self.assertEqual(inc["dead"], 26)
        self.assertGreaterEqual(len(json.loads(inc["langs"])), 5)

    def test_cross_language_merge_and_separation(self):
        sp = {r[0] for r in self.db.execute("SELECT incident_id FROM articles WHERE title LIKE '%San Pedro%'")}
        self.assertEqual(len(sp), 1)
        lt = self.db.execute("SELECT incident_id FROM articles WHERE title LIKE 'Lincoln Tunnel%'").fetchone()[0]
        self.assertNotIn(lt, sp)

    def test_outputs_written(self):
        out = os.path.join(self.tmp, "out")
        for f in ("index.html", "incidents.json", "incidents.csv", "feed.xml"):
            self.assertTrue(os.path.getsize(os.path.join(out, f)) > 100, f)


class Window(unittest.TestCase):
    def test_old_items_dropped(self):
        _tmp, db = run_fixture(window_days="14")
        old = {r["title"]: r["reason"] for r in db.execute("SELECT title, reason FROM articles WHERE reason='older than window'")}
        self.assertIn("Blackwall Tunnel northbound to remain closed until Wednesday", old)
        self.assertTrue(any("La Línea" in t for t in old))


if __name__ == "__main__":
    unittest.main()
