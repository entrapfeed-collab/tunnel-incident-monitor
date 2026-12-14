"""Decide whether a headline is a real tunnel incident, and pull facts out of it."""
import re
from .lang import LANGS, EXCLUDE, DRILL
from . import gazetteer

FLAGS = re.I | re.U
_TUNNEL = {k: re.compile(v["tunnel"], FLAGS) for k, v in LANGS.items()}
_INCIDENT = {k: re.compile(v["incident"], FLAGS) for k, v in LANGS.items()}
_ANY_TUNNEL = re.compile("|".join(v["tunnel"] for v in LANGS.values()), FLAGS)
_ANY_INCIDENT = re.compile("|".join(v["incident"] for v in LANGS.values()), FLAGS)
_EXCLUDE = re.compile("|".join(EXCLUDE), FLAGS)
_DRILL = re.compile(DRILL, FLAGS)

# Incident type vocab across languages. Each type is one regex; order matters only for display.
TYPES = {
    "fire": r"\bfires?\b|blaze|flames?|ablaze|\bsmoke\b|\bburn|brand|brenn|feuer|flamm|rauch|incendi|\bfeu\b|fumée|"
            r"fiamme|fuoco|\bfumo\b|fuego|llamas|\bhumo\b|incêndi|\bfogo\b|chamas|fumaça|vuur|\brook\b|brann|røyk|"
            r"\brök\b|brænd|pożar|płon|požár|hoří|πυρκαγ|φωτιά|yang[ıi]n|alev|пожар|возгоран|горит|загорел|"
            r"火災|火事|炎上|出火|화재|火灾|起火|着火|著火|燃烧|燃燒|大火|आग|حريق|نيران",
    "crash": r"crash|collision|collided|accident|wreck|pile-?up|overturn|jackknif|rear-?ended|plunge|\bhits?\b|"
             r"unfall|kollision|zusammensto|aufgefahren|accident|carambolage|percut|incidente|scontro|tamponament|"
             r"ribaltat|choque|colisi|volc|acidente|colis[ãa]o|batida|capot|ongeval|ongeluk|botsing|aanrijding|"
             r"olycka|krock|ulykke|kollisjon|krasj|sammenstød|wypad|zderzen|kolizj|karambol|nehod|sráž|bourač|"
             r"τροχαί|σύγκρουσ|ατύχημα|kaza|çarpış|devril|дтп|авари|столкнов|事故|衝突|追突|사고|충돌|추돌|"
             r"车祸|車禍|相撞|追尾|追撞|हादसा|दुर्घटना|टक्कर|حادث|تصادم",
    "hazmat": r"hazmat|hazardous|dangerous goods|chemical|gas leak|tanker|fuel spill|\bspill|gefahrgut|"
              r"matières dangereuses|merci pericolose|mercancías peligrosas|produtos perigosos|gevaarlijke stoffen|"
              r"危险品|危険物|위험물|химичес|опасн",
    "explosion": r"explosi|explod|blast|\bexplos|esplos|wybuch|výbuch|έκρηξ|patlama|взрыв|爆発|爆炸|폭발|विस्फोट|انفجار",
    "rail": r"\btrain\b|\brail|derail|subway|\bmetro\b|\bzug\b|\bbahn\b|entgleis|\btrain\b|déraill|\btreno\b|deragliat|"
            r"\btren\b|descarril|\btrem\b|\btrein\b|\btåg\b|\btog\b|pociąg|vlak|τρέν|tren\b|поезд|электрич|列車|電車|"
            r"열차|地铁|列车|火车",
    "flood": r"flood|überschwemm|hochwasser|inond|allagat|inunda|alag|overstrom|översvämm|oversvøm|powódź|zatop|"
             r"затоп|浸水|冠水|침수|淹",
    "collapse": r"collaps|cave-in|eingestürzt|einsturz|effondr|crollat|crollo|derrumb|colapso|desab|ingestort|"
                r"zawal|zřícen|обрушен|崩落|崩壊|붕괴|坍塌|塌方",
}
_TYPES = {k: re.compile(v, FLAGS) for k, v in TYPES.items()}

_NUM = r"(\d{1,4})"
_DEAD = re.compile(
    _NUM + r"\s*(?:people\s+|persons?\s+|personas\s+|personnes\s+|persone\s+|pessoas\s+|menschen\s+)?"
    r"(?:dead|killed|died|deaths|fatalities|tote\b|toten|todesopfer|morts|muertos|fallecidos|morti|mortos|doden|"
    r"döda|døde|ofiar|zabit|ölü|murieron|fallecieron|morirono|morreram|moururent|starben|погиб|人死亡|人遇难|人遇難|人罹難|人死|명\s*사망|명 숨져)"
    r"|(?:killing|kills|kill|kost(?:et|en)|tötet)\s+(?:at least\s+|mindestens\s+)?" + _NUM +
    r"|claim(?:s|ed|ing)?\s+" + _NUM + r"\s+lives" +
    r"|(?:at least|mindestens|au moins|al menos|almeno|pelo menos)\s+" + _NUM +
    r"\s*(?:people\s+|personas\s+|persone\s+|pessoas\s+|menschen\s+)?(?:dead|killed|tote|morts|muertos|morti|mortos)", FLAGS)
_HURT = re.compile(
    _NUM + r"\s*(?:people\s+|persons?\s+|personas\s+|persone\s+|personnes\s+)?"
    r"(?:injured|hurt|wounded|verletzte?|blessés|heridos|feriti|feridos|gewonden|rannych|yaralı|пострадав|"
    r"人受伤|人受傷|人負傷|人けが|명\s*부상)", FLAGS)

GENERIC_NAME_WORDS = {
    "the", "a", "an", "this", "that", "highway", "traffic", "road", "rail", "railway", "train", "motorway",
    "freeway", "expressway", "underground", "subway", "metro", "chinese", "china", "fujian", "state", "city",
    "new", "busy", "major", "main", "east", "west", "north", "south", "northbound", "southbound", "eastbound",
    "westbound", "deadly", "fatal", "fire", "crash", "car", "truck", "lorry", "bus", "vehicle", "inside",
    "in", "at", "near", "into", "through", "of", "and", "after", "before", "watch", "video", "update",
    "breaking", "live", "photos", "police", "officials", "drivers", "local",
}
_GENERIC_DE = re.compile(r"^(?:autobahn|straßen|strassen|eisenbahn|bahn|s-bahn|u-bahn|verkehrs|stadt|fußgänger|"
                         r"fussgänger|tunnel|lkw|rettungs|flucht|sicherheits|weg|basis|haupt)tunnel", re.I)

_NAME_PATTERNS = [
    # English: "Jikeng Tunnel", "Ted Williams Tunnel", "Lo Prado Tunnel"
    re.compile(r"((?:[A-Z][\w'’\.\-]+\s){1,4})(?:Road\s|Rail\s|Highway\s|Motorway\s)?Tunnels?\b"),
    # German / Dutch / Nordic compounds: "Engelbergtunnel", "Coentunnel", "Seelisbergtunnel"
    re.compile(r"\b([A-ZÄÖÜÅØÆ][a-zäöüßåøæ\-]{2,}tunnel(?:en|s)?)\b"),
    # French: "tunnel du Mont-Blanc", "tunnel de la Croix-Rousse"
    re.compile(r"tunnel (?:du |de la |de l'|des |de |d')([A-ZÉ][\w\-']+(?:[ \-][A-ZÉ][\w\-']+){0,3})"),
    # Italian: "galleria Cozzo Battaglia", "traforo del Frejus"
    re.compile(r"(?:galleria|traforo) (?:del |della |dello |di |dei )?([A-Z][\w']+(?: [A-Z][\w']+){0,3})"),
    # Spanish / Portuguese: "túnel Lo Prado", "Túnel de Oriente", "túnel da Linha"
    re.compile(r"[Tt][úu]nel (?:de |del |da |do |dos )?(?:la |los |las |el )?([A-ZÁÉÍÓÚ][\w]+(?: [A-ZÁÉÍÓÚ][\w]+){0,3})"),
]


def _clean_en_name(raw: str):
    words = raw.strip().split()
    while words and words[0].lower().strip("'’.") in GENERIC_NAME_WORDS:
        words.pop(0)
    if not words or all(w.lower() in GENERIC_NAME_WORDS for w in words):
        return None
    if words[-1].lower() in {"in", "at", "near", "into"}:
        return None
    return " ".join(words)


def tunnel_name(*texts: str):
    for text in texts:
        if not text:
            continue
        name, _country = gazetteer.known_tunnel(text)
        if name:
            return name
    for text in texts:
        if not text:
            continue
        for i, rx in enumerate(_NAME_PATTERNS):
            for m in rx.finditer(text):
                raw = m.group(1)
                if i == 0:
                    cleaned = _clean_en_name(raw)
                    if cleaned:
                        return cleaned + " Tunnel"
                elif i == 1:
                    if not _GENERIC_DE.match(raw):
                        return raw
                else:
                    if raw.split()[0].lower() not in GENERIC_NAME_WORDS:
                        return ("Tunnel " if i == 2 else "Galleria " if i == 3 else "Túnel ") + raw
    return None


def casualties(*texts: str):
    dead = hurt = None
    for text in texts:
        if not text:
            continue
        for m in _DEAD.finditer(text):
            n = next(int(g) for g in m.groups() if g)
            dead = max(dead or 0, n)
        for m in _HURT.finditer(text):
            hurt = max(hurt or 0, int(m.group(1)))
        if re.search(r"\b(?:one|1) (?:person |man |woman |driver )?(?:dies|died|dead|killed)\b|"
                     r"\bdriver (?:dies|died|killed)\b", text, re.I) and not dead:
            dead = 1
        if re.search(r"\b(?:one|1) (?:person |man |woman |driver )?(?:hurt|injured)\b", text, re.I) and not hurt:
            hurt = 1
    return dead, hurt


def incident_types(*texts: str):
    joined = " ".join(t for t in texts if t)
    found = [k for k, rx in _TYPES.items() if rx.search(joined)]
    if _DRILL.search(joined):
        found.append("drill")
    return found


def assess(title: str, summary: str = "", lang: str | None = None, title_en: str | None = None):
    """Return dict(relevant: bool, reason: str, score: int)."""
    text = f"{title} {summary or ''}"
    texts = [text] + ([title_en] if title_en else [])
    if any(_EXCLUDE.search(t) for t in texts):
        return {"relevant": False, "reason": "excluded phrase", "score": 0}
    t_rx = _TUNNEL.get(lang, _ANY_TUNNEL)
    i_rx = _INCIDENT.get(lang, _ANY_INCIDENT)
    score = 0
    tunnel_in_title = bool(t_rx.search(title) or _ANY_TUNNEL.search(title) or (title_en and _TUNNEL["en"].search(title_en)))
    tunnel_anywhere = tunnel_in_title or bool(_ANY_TUNNEL.search(text))
    inc_in_title = bool(i_rx.search(title) or (title_en and _INCIDENT["en"].search(title_en)))
    inc_anywhere = inc_in_title or bool(_ANY_INCIDENT.search(text))
    score += 2 if tunnel_in_title else (1 if tunnel_anywhere else 0)
    score += 2 if inc_in_title else (1 if inc_anywhere else 0)
    if gazetteer.known_tunnel(text)[0]:
        score += 1
    if not tunnel_anywhere:
        return {"relevant": False, "reason": "no tunnel word", "score": score}
    if not inc_anywhere:
        return {"relevant": False, "reason": "no incident word", "score": score}
    if not tunnel_in_title:
        return {"relevant": False, "reason": "tunnel only in summary", "score": score}
    return {"relevant": score >= 3, "reason": "ok" if score >= 3 else "low score", "score": score}
