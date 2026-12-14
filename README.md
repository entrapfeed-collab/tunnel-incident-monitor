# Tunnel Incident Monitor

Finds news of **fires, crashes and other emergencies in road and rail tunnels anywhere in the world**, filters out the noise, groups reports of the same event across outlets and languages into one incident, translates headlines to English, and publishes:

- `docs/index.html`: a searchable feed page (filter by type, country, text; drills hidden by default)
- `docs/incidents.json` and `docs/incidents.csv`: the same data for spreadsheets or other tools
- `docs/feed.xml`: an RSS feed of incidents, one item per incident (usable later to drive a group/page post automation)

Pure Python standard library. No packages to install, no paid APIs, no accounts needed for the default setup.

## Sources

| Source | What it gives | Notes |
|---|---|---|
| Bing News RSS search | Headlines from about 40 country markets in 19 languages | 2 to 3 searches per market. Public RSS only; article pages are never downloaded. Bing's robots.txt allows `/news/search`. |
| GDELT DOC 2.0 API | Worldwide news in 65 languages | Free, open. GDELT allows one request every 5 s; when it answers "busy" (common on shared GitHub runners) the app retries after 20, 60 and 120 s. |
| Google News RSS search | Off by default | `news.google.com/robots.txt` disallows all automated clients, so the app leaves it off and would skip it even if switched on. |
| Extra RSS/Atom feeds | Any tunnel operator, highway agency or fire service feed you add | Add to `extra_rss_feeds` in `config.json`. |

Every request checks the site's `robots.txt` first and is skipped if disallowed.

## How it decides what is a tunnel incident

1. **Language-aware keyword filter** on the original headline (before any translation): the headline must contain a tunnel word (tunnel, Tunnel/-tunnel compounds, galleria, túnel, tunel, σήραγγα, тоннель, トンネル, 터널, 隧道, सुरंग, نفق …) **and** an incident word (fire, crash, Brand, Unfall, incendie, incendio, pożar, 火災, 事故, 화재 …).
2. **Exclusions**: carpal tunnel, tunnel vision, wind tunnel, "light at the end of the tunnel", Tunnel to Towers, military/smuggling tunnels, art galleries, and "what to do if…" explainers.
3. **Time window**: only items published in the last `lookback_days` (old evergreen pages that resurface are dropped).
4. **Extraction**: incident type (fire, crash, hazmat, explosion, rail, flood, collapse, drill), tunnel name (≈100 well-known tunnels plus name patterns in 5 languages), country (tunnel → city/region → country name → URL section → news edition, strongest first), dead and injured counts.
5. **Grouping**: articles join an existing incident when they share a tunnel name, place or road number; or the same country and death toll; or (for major events with 5+ dead) any same-country report within 48 h that names no other tunnel; or near-identical wording. Two different named tunnels never merge.
6. **Translation**: only headlines that passed the filter are translated, and each is cached, so free quotas go a long way.

Everything is stored in `data/tunnelmon.db` (SQLite), including rejected items and the reason, so the filter can be audited and tuned.

## Quick start (local)

```bash
cd tunnel-incident-monitor
python3 -m tunnelmon run          # fetch, filter, translate, group, write docs/
open docs/index.html              # macOS; on Windows: start docs\index.html
python3 -m tunnelmon stats        # counts in the database
python3 -m tunnelmon reprocess    # re-filter and regroup stored articles after editing word lists
```

Needs Python 3.10 or newer. A full run makes about 90 Bing News requests (paced 2 s apart) and 2 GDELT requests, so it takes 3 to 8 minutes depending on how busy GDELT is.

## Running on a schedule

**Option A: cron on any always-on machine**

```cron
17 */3 * * * cd /path/to/tunnel-incident-monitor && /usr/bin/python3 -m tunnelmon run --quiet
```

**Option B: GitHub Actions + GitHub Pages (free, nothing to host)**

1. Create a GitHub repository and push this folder to it.
2. The workflow in `.github/workflows/monitor.yml` runs every 3 hours (and on demand from the Actions tab), then commits the updated database and `docs/` back to the repo.
3. In the repo's *Settings → Pages*, choose *Deploy from a branch*, branch `main`, folder `/docs`. The feed is then live at `https://<user>.github.io/<repo>/`.
4. Put that URL in `site_url` in `config.json` so the RSS feed links back to it.

## Configuration (`config.json`)

| Key | Default | Meaning |
|---|---|---|
| `lookback_days` | 3 | How far back each search looks. |
| `group_window_days` | 7 | How long an incident stays open for new reports to join it. |
| `display_days` | 30 | How many days of incidents the page and exports show. |
| `languages` | 19 languages | Which language vocabularies/searches to run (codes in `tunnelmon/lang.py`). |
| `editions` | all | Limit Bing News to country codes, e.g. `["US","GB","DE","FR","IT","CH","AT","JP","CN"]`. |
| `translator` | `mymemory` | `mymemory`, `libretranslate`, `deepl` or `none`. |
| `gdelt_queries` | 2 queries | GDELT search strings. |
| `extra_rss_feeds` | `[]` | e.g. `[{"name": "My agency", "url": "https://…/rss", "lang": "en", "country_code": "US"}]` |

### Translation options

- **mymemory** (default): free, no key, about 5,000 characters per day anonymously (≈50–80 headlines). Set the `MYMEMORY_EMAIL` environment variable to raise it to 50,000.
- **deepl**: set `DEEPL_API_KEY` (the free tier allows 500,000 characters a month).
- **libretranslate**: set `LIBRETRANSLATE_URL` (and `LIBRETRANSLATE_API_KEY` if the server needs one).
- **none**: headlines stay in their original language; filtering still works because it runs on the original text.

If the translator fails three times in a run it is skipped for the rest of that run, and the untranslated headlines are kept.

## Tuning

- Missed a real incident? Check its row in `articles` (`reason` column) and add the missing word to that language in `tunnelmon/lang.py`.
- Getting noise? Add a phrase to `EXCLUDE` in `tunnelmon/lang.py`.
- Wrong or missing country/tunnel? Add the tunnel to `KNOWN_TUNNELS` or a place to `PLACES` in `tunnelmon/gazetteer.py`.

```sql
-- what was rejected and why, last 3 days
SELECT reason, lang, title FROM articles WHERE relevant=0 AND first_seen > datetime('now','-3 day');
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The tests run the whole pipeline offline on `tests/fixtures/sample_items.json`: 37 real headlines from December 2026 coverage (the Fujian/Jikeng tunnel fire in six languages, plus Lincoln, Medway, Engelberg, Tauern, Lo Prado, Túnel de Oriente, Mumbai Coastal Road and others) and 8 invented edge cases (carpal tunnel, Tunnel to Towers, wind tunnel, art gallery fire, a drill).

## Limits

- Classification uses headlines (and the RSS summary when present), not full articles, so a vague headline such as "Highway closed after incident" will be missed.
- Bing News and GDELT can change their formats or rate-limit busy IP addresses; failed searches are logged and the run continues.
- Locations are best effort. "Location not identified" is shown rather than a guess when nothing in the text pins it down.
- This is a news monitor, not an official incident record. Verify before acting on anything it shows.

## Files

```
tunnelmon/
  lang.py        per-language tunnel/incident words, searches, news editions/markets, exclusions
  gazetteer.py   countries (multilingual), places, ~100 known tunnels
  sources.py     Bing News RSS, GDELT (with back-off), extra feeds, robots.txt check
  classify.py    relevance filter, incident types, tunnel names, casualties
  translate.py   MyMemory / DeepL / LibreTranslate with cache
  dedup.py       grouping articles into incidents
  store.py       SQLite
  render.py      HTML page, JSON, CSV, RSS
  cli.py         command line (python -m tunnelmon run|render|stats)
config.json
.github/workflows/monitor.yml
tests/
```
