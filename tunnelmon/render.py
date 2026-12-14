"""Write the outputs: a self-contained HTML feed page, JSON, CSV and an RSS feed of incidents."""
import csv
import html
import json
import os
from datetime import datetime, timezone
from email.utils import format_datetime

TYPE_LABEL = {"fire": "Fire", "crash": "Crash / collision", "hazmat": "Hazmat", "explosion": "Explosion",
              "rail": "Rail", "flood": "Flooding", "collapse": "Collapse", "drill": "Drill / exercise"}


def build_records(store, since_iso):
    recs = []
    for inc in store.recent_incidents(since_iso):
        arts = store.articles_for(inc["id"])
        recs.append({
            "id": inc["id"], "date": inc["first_published"], "last_update": inc["last_published"],
            "country": inc["country"], "tunnel": inc["tunnel"], "types": inc["types"],
            "dead": inc["dead"], "injured": inc["hurt"],
            "headline": inc["headline_en"] or inc["headline"], "headline_original": inc["headline"],
            "translated": bool(inc["headline_en"] and inc["headline_en"] != inc["headline"]),
            "source_count": inc["n_sources"], "languages": inc["langs"],
            "sources": [{"title": a["title"], "title_en": a["title_en"], "url": a["url"], "outlet": a["source_name"],
                         "lang": a["lang"], "published": a["published"]} for a in arts],
        })
    return recs


def write_all(store, out_dir, since_iso, site_title="Tunnel Incident Monitor", site_url=""):
    os.makedirs(out_dir, exist_ok=True)
    recs = build_records(store, since_iso)
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(os.path.join(out_dir, "incidents.json"), "w", encoding="utf-8") as f:
        json.dump({"generated": generated, "incidents": recs}, f, ensure_ascii=False, indent=1)
    with open(os.path.join(out_dir, "incidents.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "date", "country", "tunnel", "types", "dead", "injured", "headline_en",
                    "headline_original", "source_count", "languages", "first_source_url"])
        for r in recs:
            w.writerow([r["id"], r["date"], r["country"], r["tunnel"], "|".join(r["types"]), r["dead"], r["injured"],
                        r["headline"], r["headline_original"], r["source_count"], "|".join(r["languages"]),
                        r["sources"][0]["url"] if r["sources"] else ""])
    _write_rss(recs, os.path.join(out_dir, "feed.xml"), site_title, site_url)
    _write_html(recs, os.path.join(out_dir, "index.html"), site_title, generated, store.stats())
    return recs


def _write_rss(recs, path, title, site_url):
    items = []
    for r in recs[:200]:
        when = r["date"] or r["last_update"]
        pub = format_datetime(datetime.fromisoformat(when.replace("Z", "+00:00"))) if when else ""
        bits = [", ".join(TYPE_LABEL.get(t, t) for t in r["types"])]
        if r["tunnel"]:
            bits.append(r["tunnel"])
        if r["country"]:
            bits.append(r["country"])
        if r["dead"]:
            bits.append(f"{r['dead']} dead")
        if r["injured"]:
            bits.append(f"{r['injured']} injured")
        desc = " | ".join(bits) + f" | {r['source_count']} source(s)"
        link = r["sources"][0]["url"] if r["sources"] else site_url
        items.append(f"<item><title>{html.escape(r['headline'] or '')}</title><link>{html.escape(link)}</link>"
                     f"<guid isPermaLink=\"false\">tunnel-incident-{r['id']}</guid><pubDate>{pub}</pubDate>"
                     f"<description>{html.escape(desc)}</description></item>")
    with open(path, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
                f"<title>{html.escape(title)}</title><link>{html.escape(site_url or '')}</link>"
                "<description>Tunnel fires and crashes worldwide, grouped by incident</description>"
                + "".join(items) + "</channel></rss>")


def _write_html(recs, path, title, generated, stats):
    data = json.dumps(recs, ensure_ascii=False).replace("</", "<\\/")
    page = HTML_TEMPLATE.replace("__TITLE__", html.escape(title)).replace("__DATA__", data) \
        .replace("__GENERATED__", generated).replace("__STATS__", json.dumps(stats))
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#16181d;--mute:#5d6470;--line:#e3e6eb;--fire:#c8361e;--crash:#b26a00;
--hazmat:#7a3db8;--rail:#1f5fbf;--other:#4d5562;--accent:#c8361e}
@media (prefers-color-scheme:dark){:root{--bg:#121418;--card:#1b1e24;--ink:#e9ebef;--mute:#9aa2ae;--line:#2c3038}}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{padding:22px 20px 10px;max-width:1000px;margin:auto}h1{margin:0;font-size:22px}
.sub{color:var(--mute);font-size:13px;margin-top:4px}
.bar{max-width:1000px;margin:8px auto;padding:0 20px;display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.bar input,.bar select{padding:7px 10px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink);font:inherit}
.bar input{flex:1;min-width:180px}.chip{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:999px;padding:5px 11px;cursor:pointer;font-size:13px}
.chip.on{background:var(--ink);color:var(--bg);border-color:var(--ink)}
main{max-width:1000px;margin:auto;padding:6px 20px 40px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:10px 0}
.meta{display:flex;flex-wrap:wrap;gap:6px 12px;font-size:13px;color:var(--mute);align-items:center}
.t{font-size:12px;font-weight:600;padding:2px 8px;border-radius:999px;color:#fff;background:var(--other)}
.t.fire{background:var(--fire)}.t.crash{background:var(--crash)}.t.hazmat,.t.explosion{background:var(--hazmat)}.t.rail{background:var(--rail)}
.cas{font-weight:600;color:var(--accent)}
h2{font-size:17px;margin:8px 0 4px;line-height:1.3}h2 a{color:inherit;text-decoration:none}h2 a:hover{text-decoration:underline}
.orig{color:var(--mute);font-size:13px;font-style:italic}
details{margin-top:8px;font-size:13px}summary{cursor:pointer;color:var(--mute)}
details ul{margin:6px 0 0;padding-left:18px}details li{margin:3px 0}details a{color:inherit}
.lang{font-size:11px;text-transform:uppercase;border:1px solid var(--line);border-radius:4px;padding:0 4px;margin-right:4px;color:var(--mute)}
.empty{color:var(--mute);text-align:center;padding:40px}
footer{max-width:1000px;margin:auto;padding:0 20px 30px;color:var(--mute);font-size:12px}
</style></head><body>
<header><h1>__TITLE__</h1>
<div class="sub">Road and rail tunnel fires, crashes and other emergencies worldwide, grouped by incident and translated to English. Updated <span id="gen"></span>. <span id="count"></span></div></header>
<div class="bar"><input id="q" placeholder="Search headline, tunnel, country"><select id="country"><option value="">All countries</option></select>
<span id="chips"></span><label class="sub"><input type="checkbox" id="drills"> show drills</label></div>
<main id="list"></main>
<footer>Sources: Google News RSS and the GDELT Project. Headlines link to the original publishers. Automated classification can be wrong; verify before acting.
Downloads: <a href="incidents.json">JSON</a> · <a href="incidents.csv">CSV</a> · <a href="feed.xml">RSS</a></footer>
<script>
const DATA=__DATA__, STATS=__STATS__, GEN="__GENERATED__";
const LABEL={fire:"Fire",crash:"Crash",hazmat:"Hazmat",explosion:"Explosion",rail:"Rail",flood:"Flooding",collapse:"Collapse",drill:"Drill"};
const esc=s=>(s||"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fmt=d=>d?new Date(d).toLocaleString(undefined,{year:"numeric",month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"}):"date unknown";
document.getElementById("gen").textContent=fmt(GEN);
const countries=[...new Set(DATA.map(r=>r.country).filter(Boolean))].sort();
const sel=document.getElementById("country");countries.forEach(c=>sel.add(new Option(c,c)));
const types=["fire","crash","hazmat","explosion","rail","flood","collapse"];let on=new Set();
const chips=document.getElementById("chips");
types.forEach(t=>{const b=document.createElement("button");b.className="chip";b.textContent=LABEL[t];b.onclick=()=>{on.has(t)?on.delete(t):on.add(t);b.classList.toggle("on");draw()};chips.appendChild(b)});
["q","country","drills"].forEach(id=>document.getElementById(id).addEventListener("input",draw));
function draw(){
 const q=document.getElementById("q").value.toLowerCase(),c=sel.value,dr=document.getElementById("drills").checked;
 const rows=DATA.filter(r=>(dr||!r.types.includes("drill")||r.types.length>1)&&(!c||r.country===c)&&(!on.size||r.types.some(t=>on.has(t)))
  &&(!q||[r.headline,r.headline_original,r.tunnel,r.country].join(" ").toLowerCase().includes(q)));
 document.getElementById("count").textContent=rows.length+" incidents shown ("+STATS.articles_kept+" of "+STATS.articles_seen+" articles kept).";
 document.getElementById("list").innerHTML=rows.length?rows.map(r=>{
  const cas=[r.dead?r.dead+" dead":"",r.injured?r.injured+" injured":""].filter(Boolean).join(", ");
  const first=r.sources[0]||{};
  return `<div class="card"><div class="meta">${r.types.map(t=>`<span class="t ${t}">${LABEL[t]||t}</span>`).join("")}
  <span>${fmt(r.date)}</span><span>${esc([r.tunnel,r.country].filter(Boolean).join(" · ")||"Location not identified")}</span>
  ${cas?`<span class="cas">${cas}</span>`:""}</div>
  <h2><a href="${esc(first.url)}" target="_blank" rel="noopener">${esc(r.headline)}</a></h2>
  ${r.translated?`<div class="orig">${esc(r.headline_original)}</div>`:""}
  <details><summary>${r.source_count} source${r.source_count>1?"s":""} · ${r.languages.join(", ").toUpperCase()}</summary><ul>
  ${r.sources.map(s=>`<li><span class="lang">${esc(s.lang||"?")}</span><a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title_en||s.title)}</a> <span class="sub">${esc(s.outlet)}</span></li>`).join("")}
  </ul></details></div>`}).join(""):`<div class="empty">No incidents match.</div>`;
}
draw();
</script></body></html>"""
