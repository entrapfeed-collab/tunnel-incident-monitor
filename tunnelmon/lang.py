"""Per-language vocabulary.

Each language has:
  tunnel    regex that finds a tunnel word (compounds allowed where the language builds them)
  incident  regex of incident words (fire, crash, casualties, evacuation, hazmat ...)
  queries   search strings sent to Google News for that language
  editions  Google News editions (hl, gl, ceid) that publish in that language
Regexes are matched case-insensitively against the ORIGINAL headline + summary,
so filtering works before (and without) translation.
"""

LANGS = {
    "en": {
        "name": "English",
        "tunnel": r"\btunnels?\b|\beurotunnel\b|\bchunnel\b",
        "incident": r"\bfires?\b|\bblaze\b|\bflames?\b|\bablaze\b|\bsmoke\b|\bburn(?:s|ed|ing|t)?\b|"
                    r"\bcrash(?:es|ed)?\b|\bcollision\b|\bcollided?\b|\baccident\b|\bwreck\b|\bpile-?up\b|"
                    r"\boverturn(?:s|ed)?\b|\bjackknif\w*|\bexplosion\b|\bexplod\w*|\bhazmat\b|\bspill\b|"
                    r"\bevacuat\w*|\btrapped\b|\bkill(?:s|ed|ing)?\b|\bdead\b|\bdies?\b|\bdied\b|\binjur\w*|\bhurt\b|"
                    r"\bderail\w*|\bflood(?:s|ed|ing)?\b|\bcollaps\w*|\bplunges?\b|\bstruck\b|\bhits?\b",
        "queries": ["tunnel (fire OR blaze OR flames OR smoke)",
                    "tunnel (crash OR collision OR accident OR overturned OR derailed)"],
        "editions": [("en-US", "US", "US:en"), ("en-GB", "GB", "GB:en"), ("en-AU", "AU", "AU:en"),
                     ("en-CA", "CA", "CA:en"), ("en-IN", "IN", "IN:en"), ("en-NZ", "NZ", "NZ:en"),
                     ("en-ZA", "ZA", "ZA:en"), ("en-SG", "SG", "SG:en"), ("en-IE", "IE", "IE:en")],
    },
    "de": {
        "name": "German",
        "tunnel": r"tunnel",  # catches compounds: Engelbergtunnel, Tunnelbrand
        "incident": r"brand|brenn|feuer|flammen|rauch|unfall|crash|kollision|zusammensto|aufgefahren|"
                    r"explosion|gefahrgut|evakuier|tote?\b|todesopfer|verletzt|entgleis|überschwemm|eingestürzt",
        "queries": ["Tunnel Brand", "Tunnel Unfall", "Tunnelbrand"],
        "editions": [("de", "DE", "DE:de"), ("de-AT", "AT", "AT:de"), ("de-CH", "CH", "CH:de")],
    },
    "fr": {
        "name": "French",
        "tunnel": r"\btunnels?\b",
        "incident": r"incendie|\bfeu\b|flammes|fumée|accident|collision|carambolage|percut|explosion|"
                    r"évacu|\bmorts?\b|\btués?\b|bless|déraill|inond|effondr",
        "queries": ["tunnel incendie", "tunnel accident"],
        "editions": [("fr", "FR", "FR:fr"), ("fr-BE", "BE", "BE:fr"), ("fr-CH", "CH", "CH:fr"),
                     ("fr-CA", "CA", "CA:fr")],
    },
    "it": {
        "name": "Italian",
        "tunnel": r"\bgalleri[ae]\b|\btunnel\b|\btrafor[oi]\b",
        "incident": r"incendi|fiamme|\bfuoco\b|\bfumo\b|incident|scontro|tamponament|ribaltat|esplosion|"
                    r"evacuat|\bmort[oi]\b|\bvittim|ferit|deragliat|allagat|crollat",
        "queries": ["galleria incendio", "galleria incidente", "tunnel incendio"],
        "editions": [("it", "IT", "IT:it"), ("it-CH", "CH", "CH:it")],
    },
    "es": {
        "name": "Spanish",
        "tunnel": r"\bt[úu]nel(?:es)?\b",
        "incident": r"incendi|fuego|llamas|humo|accidente|incidente|choque|colisi[óo]n|volc[óo]|volcad|"
                    r"explosi[óo]n|evacu|muert|fallec|herid|atrapad|descarril|inund|derrumb|colapso",
        "queries": ["túnel incendio", "túnel accidente"],
        "editions": [("es", "ES", "ES:es"), ("es-419", "MX", "MX:es-419"), ("es-419", "AR", "AR:es-419"),
                     ("es-419", "CL", "CL:es-419"), ("es-419", "CO", "CO:es-419")],
    },
    "pt": {
        "name": "Portuguese",
        "tunnel": r"\bt[úu]ne(?:l|is)\b",
        "incident": r"incêndi|incendi|fogo|chamas|fumaça|fumo|acidente|colis[ãa]o|batida|capot|explos|"
                    r"evacu|mort|ferid|descarril|alag|desab",
        "queries": ["túnel incêndio", "túnel acidente"],
        "editions": [("pt-BR", "BR", "BR:pt-419"), ("pt-PT", "PT", "PT:pt-150")],
    },
    "nl": {
        "name": "Dutch",
        "tunnel": r"tunnel",
        "incident": r"brand|vuur|rook|ongeval|ongeluk|botsing|botst|bots[te]n|aanrijding|kettingbotsing|explosie|"
                    r"geëvacueerd|evacu|dode|gewond|ontspoor",
        "queries": ["tunnel brand", "tunnel ongeval"],
        "editions": [("nl", "NL", "NL:nl"), ("nl-BE", "BE", "BE:nl")],
    },
    "sv": {"name": "Swedish", "tunnel": r"tunnel", "incident": r"brand|brinn|rök|olycka|krock|kollision|explosion|död|omkom|skadad",
           "queries": ["tunnel brand", "tunnel olycka"], "editions": [("sv", "SE", "SE:sv")]},
    "no": {"name": "Norwegian", "tunnel": r"tunnel", "incident": r"brann|brenn|røyk|ulykke|kollisjon|krasj|eksplosjon|død|omkom|skadd",
           "queries": ["tunnel brann", "tunnel ulykke"], "editions": [("no", "NO", "NO:no")]},
    "da": {"name": "Danish", "tunnel": r"tunnel", "incident": r"brand|brænd|røg|ulykke|kollision|sammenstød|eksplosion|død|omkom|kvæstet",
           "queries": [], "editions": []},   # no Danish Google News edition; matched via GDELT
    "pl": {"name": "Polish", "tunnel": r"\btunel\w*", "incident": r"pożar|ogień|płon|dym|wypad|zderzen|kolizj|karambol|wybuch|eksploz|ewakuac|zgin|nie żyje|rann",
           "queries": ["tunel pożar", "tunel wypadek"], "editions": [("pl", "PL", "PL:pl")]},
    "cs": {"name": "Czech", "tunnel": r"\btunel\w*", "incident": r"požár|hoř|kouř|nehod|sráž|bourač|výbuch|evakuac|zemřel|zahynul|zraněn",
           "queries": ["tunel požár", "tunel nehoda"], "editions": [("cs", "CZ", "CZ:cs")]},
    "el": {"name": "Greek", "tunnel": r"σήραγγ|τούνελ", "incident": r"φωτιά|πυρκαγι|καπν|τροχαί|σύγκρουσ|ατύχημα|έκρηξ|νεκρ|τραυματ|εκκένωσ",
           "queries": ["σήραγγα φωτιά", "τούνελ τροχαίο"], "editions": [("el", "GR", "GR:el")]},
    "tr": {"name": "Turkish", "tunnel": r"tünel", "incident": r"yang[ıi]n|alev|duman|kaza|çarpış|devril|patlama|tahliye|öldü|hayatını kaybet|yaral",
           "queries": ["tünel yangın", "tünel kaza"], "editions": [("tr", "TR", "TR:tr")]},
    "ru": {"name": "Russian", "tunnel": r"тоннел|туннел", "incident": r"пожар|возгоран|горит|загорел|дым|дтп|авари|столкнов|взрыв|эвакуир|погиб|пострада",
           "queries": ["тоннель пожар", "тоннель ДТП"], "editions": [("ru", "RU", "RU:ru")]},
    "ja": {"name": "Japanese", "tunnel": r"トンネル", "incident": r"火災|火事|炎上|出火|煙|事故|衝突|追突|爆発|避難|死亡|けが|負傷|通行止め",
           "queries": ["トンネル 火災", "トンネル 事故"], "editions": [("ja", "JP", "JP:ja")]},
    "ko": {"name": "Korean", "tunnel": r"터널", "incident": r"화재|연기|사고|충돌|추돌|폭발|대피|사망|부상",
           "queries": ["터널 화재", "터널 사고"], "editions": [("ko", "KR", "KR:ko")]},
    "zh": {"name": "Chinese", "tunnel": r"隧道|隧洞", "incident": r"火灾|火災|起火|着火|著火|燃烧|燃燒|大火|浓烟|濃煙|事故|车祸|車禍|相撞|追尾|追撞|爆炸|疏散|死亡|遇难|罹難|受伤|受傷",
           "queries": ["隧道 火灾", "隧道 事故"],
           "editions": [("zh-CN", "CN", "CN:zh-Hans"), ("zh-TW", "TW", "TW:zh-Hant"), ("zh-HK", "HK", "HK:zh-Hant")]},
    "hi": {"name": "Hindi", "tunnel": r"सुरंग", "incident": r"आग|धुआं|हादसा|दुर्घटना|टक्कर|विस्फोट|मौत|घायल",
           "queries": ["सुरंग आग", "सुरंग हादसा"], "editions": [("hi", "IN", "IN:hi")]},
    "ar": {"name": "Arabic", "tunnel": r"نفق|أنفاق", "incident": r"حريق|نيران|دخان|حادث|تصادم|انفجار|إخلاء|مصرع|وفاة|إصاب",
           "queries": ["نفق حريق", "نفق حادث"], "editions": [("ar", "EG", "EG:ar"), ("ar", "AE", "AE:ar")]},
}

# GDELT reports language names; map them to our codes.
GDELT_LANG = {
    "English": "en", "German": "de", "French": "fr", "Italian": "it", "Spanish": "es", "Portuguese": "pt",
    "Dutch": "nl", "Swedish": "sv", "Norwegian": "no", "Danish": "da", "Polish": "pl", "Czech": "cs",
    "Greek": "el", "Turkish": "tr", "Russian": "ru", "Japanese": "ja", "Korean": "ko", "Chinese": "zh",
    "Hindi": "hi", "Arabic": "ar",
}

# Things that contain a tunnel word but are not tunnel incidents (any language).
EXCLUDE = [
    r"carpal tunnel", r"tunnel vision", r"end of the tunnel", r"wind tunnel", r"tunnel to towers",
    r"tunnel of love", r"smuggling tunnel", r"\bhamas\b", r"hezbollah", r"\bidf\b", r"\bgaza\b",
    r"cross[- ]border tunnel", r"\btunnel ?(?:rat|book)", r"galleria d'arte", r"galleria commerciale",
    r"art gallery", r"karpaltunnel", r"syndrome du canal carpien", r"\bwhat to do\b", r"\bhow to\b", r"怎么办", r"怎麼辦", r"一篇说清楚", r"一篇說清楚", r"どうすれば", r"대처법", r"요령",
    r"was (?:zu )?tun(?: ist)?,? wenn", r"verhalten bei", r"tips for", r"\bque faire\b", r"qué hacer",
]

# Headline words that mark a drill / exercise rather than a real event.
DRILL = r"\bdrill\b|\bexercise\b|übung|\bexercice\b|esercitazione|simulacro|simulação|oefening|övning|øvelse|ćwiczeni|cvičen|訓練|훈련|演练|учени"
