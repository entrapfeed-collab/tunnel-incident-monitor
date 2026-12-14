"""Small multilingual gazetteer used to place an incident in a country.

Order of evidence (strongest first):
  1. a known tunnel name in the text            -> KNOWN_TUNNELS
  2. a city / region name in the text           -> PLACES
  3. a country name or adjective in the text    -> COUNTRIES
  4. the Google News edition / GDELT source country (marked as a guess)
Extend these lists freely; matching is case-insensitive.
"""
import re

COUNTRIES = {
    "United States": ["united states", "u.s.", "usa", "american", "estados unidos", "états-unis", "etats-unis",
                      "stati uniti", "vereinigte staaten", "usa", "美国", "米国", "미국"],
    "Canada": ["canada", "canadian", "kanada", "canadá"],
    "Mexico": ["mexico", "méxico", "mexican", "mexique", "messico", "mexiko"],
    "United Kingdom": ["united kingdom", "britain", "british", "england", "english channel", "scotland", "scottish",
                       "wales", "welsh", "northern ireland", "royaume-uni", "regno unito", "reino unido", "großbritannien", "英国"],
    "Ireland": ["ireland", "irish", "irlande", "irlanda", "irland"],
    "France": ["france", "french", "frankreich", "francia", "frança", "法国", "フランス"],
    "Germany": ["germany", "german", "deutschland", "allemagne", "germania", "alemania", "alemanha", "德国", "ドイツ"],
    "Austria": ["austria", "austrian", "österreich", "autriche", "奥地利"],
    "Switzerland": ["switzerland", "swiss", "schweiz", "suisse", "svizzera", "suiza", "suíça", "瑞士"],
    "Italy": ["italy", "italian", "italia", "italie", "italien", "意大利", "イタリア"],
    "Spain": ["spain", "spanish", "españa", "espagne", "spagna", "spanien", "西班牙"],
    "Portugal": ["portugal", "portuguese", "portogallo"],
    "Belgium": ["belgium", "belgian", "belgique", "belgië", "belgien", "belgio", "bélgica", "brussels", "bruxelles", "brussel"],
    "Netherlands": ["netherlands", "dutch", "nederland", "pays-bas", "niederlande", "paesi bassi", "países bajos", "holland"],
    "Norway": ["norway", "norwegian", "norge", "norvège", "norwegen", "norvegia", "noruega", "挪威"],
    "Sweden": ["sweden", "swedish", "sverige", "suède", "schweden", "svezia", "suecia"],
    "Denmark": ["denmark", "danish", "danmark", "danemark", "dänemark", "danimarca", "dinamarca"],
    "Finland": ["finland", "finnish", "suomi", "finlande", "finnland", "finlandia"],
    "Iceland": ["iceland", "icelandic", "ísland"],
    "Poland": ["poland", "polish", "polska", "pologne", "polen", "polonia"],
    "Czech Republic": ["czech", "česk", "tchèque", "tschechien", "repubblica ceca", "chequia"],
    "Slovakia": ["slovakia", "slovak", "slovensk", "slowakei", "slovaquie"],
    "Slovenia": ["slovenia", "slovenian", "sloven", "slowenien", "slovénie"],
    "Croatia": ["croatia", "croatian", "hrvatsk", "kroatien", "croatie", "croazia"],
    "Hungary": ["hungary", "hungarian", "magyar", "ungarn", "hongrie", "ungheria", "hungría"],
    "Greece": ["greece", "greek", "ελλάδ", "griechenland", "grèce", "grecia"],
    "Turkey": ["turkey", "türkiye", "turkish", "türkei", "turquie", "turchia", "turquía"],
    "Russia": ["russia", "russian", "росси", "russland", "russie", "rusia", "俄罗斯"],
    "Ukraine": ["ukraine", "ukrainian", "україн", "украин", "ucrania", "ucraina"],
    "China": ["china", "chinese", "chine", "chinois", "cina", "cinese", "chinesisch", "chinas", "中国", "中國", "中華"],
    "Hong Kong": ["hong kong", "香港"],
    "Taiwan": ["taiwan", "taiwanese", "台湾", "台灣"],
    "Japan": ["japan", "japanese", "japon", "giappone", "japón", "japão", "日本"],
    "South Korea": ["south korea", "korean", "corée du sud", "corea del sur", "corea del sud", "südkorea", "한국", "韩国", "韓国"],
    "India": ["india", "indian", "inde", "indien", "भारत"],
    "Pakistan": ["pakistan", "pakistani"],
    "Nepal": ["nepal", "nepalese"],
    "Indonesia": ["indonesia", "indonesian", "indonésie", "indonesien"],
    "Malaysia": ["malaysia", "malaysian"],
    "Singapore": ["singapore", "singapour", "新加坡"],
    "Thailand": ["thailand", "thai", "thaïlande", "tailandia"],
    "Vietnam": ["vietnam", "vietnamese", "việt nam"],
    "Philippines": ["philippines", "filipino", "filipinas"],
    "Australia": ["australia", "australian", "australie", "australien"],
    "New Zealand": ["new zealand", "nouvelle-zélande", "neuseeland", "nueva zelanda", "aotearoa"],
    "Brazil": ["brazil", "brazilian", "brasil", "brésil", "brasilien", "brasile"],
    "Argentina": ["argentina", "argentine", "argentinien"],
    "Chile": ["chile", "chilean", "chili", "cile"],
    "Colombia": ["colombia", "colombian", "colombie", "kolumbien"],
    "Peru": ["peru", "perú", "pérou"],
    "Ecuador": ["ecuador", "équateur"],
    "Venezuela": ["venezuela"],
    "Israel": ["israel", "israeli", "israël", "以色列"],
    "Lebanon": ["lebanon", "liban", "libano", "لبنان"],
    "United Arab Emirates": ["united arab emirates", "uae", "emirati", "dubai", "abu dhabi", "الإمارات", "دبي"],
    "Saudi Arabia": ["saudi", "arabie saoudite", "السعودية"],
    "Qatar": ["qatar", "قطر"],
    "Egypt": ["egypt", "egyptian", "égypte", "ägypten", "egitto", "مصر"],
    "Iran": ["iran", "iranian", "ایران"],
    "South Africa": ["south africa", "afrique du sud", "südafrika", "sudáfrica"],
    "Morocco": ["morocco", "maroc", "marokko", "marruecos", "المغرب"],
    "Algeria": ["algeria", "algérie", "الجزائر"],
    "Georgia (country)": ["tbilisi", "georgian republic"],
    "Armenia": ["armenia", "armenian", "arménie"],
    "Serbia": ["serbia", "serbian", "srbij", "serbien", "serbie"],
    "Bosnia and Herzegovina": ["bosnia", "bosnie", "bosnien"],
    "Albania": ["albania", "albanie", "albanien"],
    "North Macedonia": ["north macedonia", "macédoine"],
    "Bulgaria": ["bulgaria", "bulgarian", "bulgarie", "bulgarien"],
    "Romania": ["romania", "romanian", "roumanie", "rumänien", "rumania"],
    "Faroe Islands": ["faroe", "føroyar", "færøerne"],
    "Monaco": ["monaco"],
    "Andorra": ["andorra", "andorre"],
    "Liechtenstein": ["liechtenstein"],
    "Luxembourg": ["luxembourg", "luxemburg", "lussemburgo"],
}

# Cities / regions / roads that pin a country (kept short; add your own).
PLACES = {
    "United States": ["new york", "new jersey", "manhattan", "weehawken", "boston", "massachusetts", "california",
                      "san francisco", "oakland", "los angeles", "san pedro", "seattle", "washington", "virginia",
                      "baltimore", "maryland", "pittsburgh", "pennsylvania", "colorado", "denver", "i-70",
                      "oregon", "portland", "wyoming", "chicago", "detroit", "texas", "chp", "nypd", "fdny",
                      "port authority", "hampton roads", "norfolk", "alabama", "mobile, ala", "hawaii"],
    "Canada": ["ontario", "quebec", "québec", "montreal", "montréal", "toronto", "vancouver", "british columbia",
               "windsor", "halifax", "alberta"],
    "United Kingdom": ["london", "m25", "kent", "essex", "medway", "dartford", "liverpool", "birmingham",
                       "manchester", "glasgow", "edinburgh", "cardiff", "conwy", "tyne", "newcastle", "tfl"],
    "France": ["paris", "lyon", "marseille", "savoie", "haute-savoie", "chamonix", "a43", "île-de-france",
               "provence", "nice", "toulouse"],
    "Germany": ["berlin", "hamburg", "münchen", "munich", "stuttgart", "leonberg", "baden-württemberg", "bayern",
                "bavaria", "a81", "a7", "köln", "cologne", "frankfurt", "dresden", "nrw"],
    "Austria": ["tirol", "tyrol", "salzburg", "kärnten", "carinthia", "a10", "tauern", "wien", "vienna",
                "steiermark", "vorarlberg", "asfinag"],
    "Switzerland": ["zürich", "zurich", "bern", "uri", "nidwalden", "ticino", "tessin", "graubünden",
                    "astra", "luzern", "lucerne", "genève", "geneva", "valais", "wallis"],
    "Italy": ["milano", "milan", "roma", "rome", "torino", "turin", "genova", "genoa", "liguria", "a12",
              "toscana", "tuscany", "firenze", "florence", "bologna", "sicilia", "sicily", "catania", "siracusa",
              "messina", "napoli", "naples", "valle d'aosta", "aosta", "trentino", "alto adige", "a22", "autostrade per l'italia"],
    "Spain": ["madrid", "barcelona", "catalu", "valencia", "andaluc", "tenerife", "canarias", "bilbao", "asturias",
              "costa blanca", "alicante", "galicia", "m-30"],
    "Portugal": ["lisboa", "lisbon", "porto", "madeira"],
    "Norway": ["oslo", "bergen", "trondheim", "stavanger", "vestland", "rogaland", "lærdal", "statens vegvesen"],
    "Sweden": ["stockholm", "göteborg", "gothenburg", "malmö", "trafikverket"],
    "Denmark": ["copenhagen", "københavn", "øresund"],
    "Netherlands": ["amsterdam", "rotterdam", "utrecht", "den haag", "rijkswaterstaat"],
    "Belgium": ["antwerp", "antwerpen", "anvers", "liège", "brugge", "bruges", "gent", "ghent", "e17", "e19", "leopold ii", "kennedytunnel"],
    "Poland": ["warszaw", "warsaw", "kraków", "krakow", "gdańsk", "zakopiank"],
    "Czech Republic": ["praha", "prague", "brno", "blanka"],
    "Greece": ["athens", "αθήνα", "thessaloniki", "θεσσαλονίκη", "tempi", "τέμπη"],
    "Turkey": ["istanbul", "İstanbul", "ankara", "izmir", "avrasya", "eurasia tunnel"],
    "Russia": ["moscow", "москв", "петербург", "st. petersburg"],
    "China": ["fujian", "福建", "ningde", "宁德", "寧德", "shanxi", "山西", "shaanxi", "陕西", "sichuan", "四川", "chongqing", "重庆", "yunnan",
              "云南", "guizhou", "贵州", "guangdong", "广东", "zhejiang", "浙江", "hubei", "湖北", "hunan", "湖南",
              "beijing", "北京", "shanghai", "上海", "shenzhen", "深圳", "gansu", "甘肃", "xinjiang", "新疆", "jikeng"],
    "Japan": ["tokyo", "東京", "osaka", "大阪", "kanagawa", "神奈川", "hokkaido", "北海道", "shizuoka", "静岡",
              "yamanashi", "山梨", "sasago", "笹子", "nagano", "長野", "kyushu", "九州"],
    "South Korea": ["seoul", "서울", "busan", "부산", "gyeonggi", "경기", "gangwon", "강원"],
    "India": ["mumbai", "delhi", "kashmir", "jammu", "himachal", "uttarakhand", "uttarkashi", "silkyara",
              "bengaluru", "bangalore", "kolkata", "chennai", "hyderabad", "kerala", "atal tunnel", "zojila"],
    "Australia": ["sydney", "melbourne", "brisbane", "perth", "adelaide", "new south wales", "nsw", "victoria",
                  "queensland", "lane cove", "westconnex", "burnley tunnel"],
    "New Zealand": ["auckland", "wellington", "christchurch", "nzta", "waka kotahi"],
    "Chile": ["santiago", "valparaíso", "ruta 68", "lo prado"],
    "Colombia": ["medellín", "medellin", "bogotá", "bogota", "antioquia", "la línea", "túnel de oriente", "cali"],
    "Brazil": ["são paulo", "sao paulo", "rio de janeiro", "minas gerais", "santa catarina"],
    "Argentina": ["buenos aires", "mendoza"],
    "Mexico": ["ciudad de méxico", "cdmx", "jalisco", "guadalajara", "monterrey"],
    "Hong Kong": ["kowloon", "lion rock", "cross-harbour", "cross harbour"],
    "Singapore": ["kpe", "mce", "nsc"],
    "United Arab Emirates": ["sharjah"],
}

# Well-known tunnels -> (canonical name, country). Matched before anything else.
KNOWN_TUNNELS = {
    "lincoln tunnel": ("Lincoln Tunnel", "United States"),
    "holland tunnel": ("Holland Tunnel", "United States"),
    "queens-midtown tunnel": ("Queens-Midtown Tunnel", "United States"),
    "queens midtown tunnel": ("Queens-Midtown Tunnel", "United States"),
    "hugh l. carey tunnel": ("Hugh L. Carey Tunnel", "United States"),
    "carey tunnel": ("Hugh L. Carey Tunnel", "United States"),
    "brooklyn-battery tunnel": ("Hugh L. Carey Tunnel", "United States"),
    "ted williams tunnel": ("Ted Williams Tunnel", "United States"),
    "sumner tunnel": ("Sumner Tunnel", "United States"),
    "callahan tunnel": ("Callahan Tunnel", "United States"),
    "o'neill tunnel": ("O'Neill Tunnel", "United States"),
    "caldecott tunnel": ("Caldecott Tunnel", "United States"),
    "eisenhower tunnel": ("Eisenhower-Johnson Memorial Tunnel", "United States"),
    "fort pitt tunnel": ("Fort Pitt Tunnel", "United States"),
    "squirrel hill tunnel": ("Squirrel Hill Tunnel", "United States"),
    "baltimore harbor tunnel": ("Baltimore Harbor Tunnel", "United States"),
    "fort mchenry tunnel": ("Fort McHenry Tunnel", "United States"),
    "hampton roads bridge-tunnel": ("Hampton Roads Bridge-Tunnel", "United States"),
    "chesapeake bay bridge-tunnel": ("Chesapeake Bay Bridge-Tunnel", "United States"),
    "green river tunnel": ("Green River Tunnel", "United States"),
    "vista ridge tunnel": ("Vista Ridge Tunnel", "United States"),
    "detroit-windsor tunnel": ("Detroit-Windsor Tunnel", "United States"),
    "seattle tunnel": ("SR 99 Tunnel", "United States"),
    "sr 99 tunnel": ("SR 99 Tunnel", "United States"),
    "lafontaine": ("Louis-Hippolyte-La Fontaine Tunnel", "Canada"),
    "george massey tunnel": ("George Massey Tunnel", "Canada"),
    "dartford": ("Dartford Crossing Tunnels", "United Kingdom"),
    "blackwall tunnel": ("Blackwall Tunnel", "United Kingdom"),
    "rotherhithe tunnel": ("Rotherhithe Tunnel", "United Kingdom"),
    "silvertown tunnel": ("Silvertown Tunnel", "United Kingdom"),
    "medway tunnel": ("Medway Tunnel", "United Kingdom"),
    "conwy tunnel": ("Conwy Tunnel", "United Kingdom"),
    "tyne tunnel": ("Tyne Tunnel", "United Kingdom"),
    "mersey tunnel": ("Mersey Tunnel", "United Kingdom"),
    "queensway tunnel": ("Queensway Tunnel", "United Kingdom"),
    "kingsway tunnel": ("Kingsway Tunnel", "United Kingdom"),
    "clyde tunnel": ("Clyde Tunnel", "United Kingdom"),
    "hindhead tunnel": ("Hindhead Tunnel", "United Kingdom"),
    "channel tunnel": ("Channel Tunnel", "United Kingdom / France"),
    "eurotunnel": ("Channel Tunnel", "United Kingdom / France"),
    "tunnel sous la manche": ("Channel Tunnel", "United Kingdom / France"),
    "mont-blanc": ("Mont Blanc Tunnel", "France / Italy"),
    "mont blanc": ("Mont Blanc Tunnel", "France / Italy"),
    "monte bianco": ("Mont Blanc Tunnel", "France / Italy"),
    "fréjus": ("Fréjus Tunnel", "France / Italy"),
    "frejus": ("Fréjus Tunnel", "France / Italy"),
    "traforo del frejus": ("Fréjus Tunnel", "France / Italy"),
    "gotthard": ("Gotthard Road Tunnel", "Switzerland"),
    "gottardo": ("Gotthard Road Tunnel", "Switzerland"),
    "seelisberg": ("Seelisberg Tunnel", "Switzerland"),
    "san bernardino": ("San Bernardino Tunnel", "Switzerland"),
    "belchen": ("Belchen Tunnel", "Switzerland"),
    "engelberg": ("Engelberg Tunnel", "Germany"),
    "rennsteig": ("Rennsteig Tunnel", "Germany"),
    "elbtunnel": ("Elbe Tunnel", "Germany"),
    "tauerntunnel": ("Tauern Tunnel", "Austria"),
    "tauern tunnel": ("Tauern Tunnel", "Austria"),
    "katschberg": ("Katschberg Tunnel", "Austria"),
    "arlberg": ("Arlberg Tunnel", "Austria"),
    "plabutsch": ("Plabutsch Tunnel", "Austria"),
    "brenner": ("Brenner Base Tunnel", "Austria / Italy"),
    "gran sasso": ("Gran Sasso Tunnel", "Italy"),
    "lærdal": ("Lærdal Tunnel", "Norway"),
    "laerdal": ("Lærdal Tunnel", "Norway"),
    "oslofjord": ("Oslofjord Tunnel", "Norway"),
    "ryfast": ("Ryfast", "Norway"),
    "gudvanga": ("Gudvanga Tunnel", "Norway"),
    "øresund": ("Øresund Tunnel", "Denmark / Sweden"),
    "oresund": ("Øresund Tunnel", "Denmark / Sweden"),
    "coentunnel": ("Coen Tunnel", "Netherlands"),
    "ijtunnel": ("IJ Tunnel", "Netherlands"),
    "beneluxtunnel": ("Benelux Tunnel", "Netherlands"),
    "kennedytunnel": ("Kennedy Tunnel", "Belgium"),
    "leopold ii": ("Leopold II Tunnel", "Belgium"),
    "blanka": ("Blanka Tunnel Complex", "Czech Republic"),
    "avrasya": ("Eurasia Tunnel", "Turkey"),
    "eurasia tunnel": ("Eurasia Tunnel", "Turkey"),
    "sasago": ("Sasago Tunnel", "Japan"),
    "笹子トンネル": ("Sasago Tunnel", "Japan"),
    "kan-etsu": ("Kan-Etsu Tunnel", "Japan"),
    "jikeng": ("Jikeng Tunnel", "China"),
    "qinling": ("Qinling Zhongnanshan Tunnel", "China"),
    "lion rock tunnel": ("Lion Rock Tunnel", "Hong Kong"),
    "cross-harbour tunnel": ("Cross-Harbour Tunnel", "Hong Kong"),
    "silkyara": ("Silkyara Tunnel", "India"),
    "atal tunnel": ("Atal Tunnel", "India"),
    "coastal road tunnel": ("Mumbai Coastal Road Tunnel", "India"),
    "lane cove tunnel": ("Lane Cove Tunnel", "Australia"),
    "sydney harbour tunnel": ("Sydney Harbour Tunnel", "Australia"),
    "burnley tunnel": ("Burnley Tunnel", "Australia"),
    "domain tunnel": ("Domain Tunnel", "Australia"),
    "clem jones tunnel": ("Clem Jones Tunnel", "Australia"),
    "terrace tunnel": ("Terrace Tunnel", "New Zealand"),
    "waterview tunnel": ("Waterview Tunnel", "New Zealand"),
    "lo prado": ("Lo Prado Tunnel", "Chile"),
    "túnel de oriente": ("Túnel de Oriente", "Colombia"),
    "tunel de oriente": ("Túnel de Oriente", "Colombia"),
    "la línea": ("La Línea Tunnel", "Colombia"),
    "tres de mayo": ("Túnel Tres de Mayo", "Spain"),
    "tres mayo": ("Túnel Tres de Mayo", "Spain"),
    "cozzo battaglia": ("Galleria Cozzo Battaglia", "Italy"),
    "direttissima": ("A1 Direttissima tunnels", "Italy"),
}


def _boundary(term: str) -> str:
    # Latin-script terms get word boundaries; CJK/other scripts are matched as plain substrings.
    if re.match(r"^[\w\-\.' ]+$", term, re.ASCII) or re.match(r"^[a-zà-ÿ\-\.' ]+$", term):
        return r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])"
    return re.escape(term)


_COUNTRY_RE = [(c, re.compile("|".join(_boundary(t) for t in terms), re.I)) for c, terms in COUNTRIES.items()]
_PLACE_RE = [(c, re.compile("|".join(_boundary(t.strip()) for t in terms), re.I)) for c, terms in PLACES.items()]
def _tunnel_rx(k):
    rx = _boundary(k)
    if " " not in k and re.match(r"^[a-zà-ÿ\-]+$", k):   # German/Dutch compounds: "Engelbergtunnel"
        rx += "|" + re.escape(k) + r"tunnel"
    return re.compile(rx, re.I)


_TUNNEL_RE = [(k, _tunnel_rx(k), v) for k, v in KNOWN_TUNNELS.items()]

# ISO-ish Google News edition country -> name (used only as a fallback guess).
EDITION_COUNTRY = {
    "US": "United States", "GB": "United Kingdom", "AU": "Australia", "CA": "Canada", "IN": "India",
    "NZ": "New Zealand", "ZA": "South Africa", "SG": "Singapore", "IE": "Ireland", "DE": "Germany",
    "AT": "Austria", "CH": "Switzerland", "FR": "France", "BE": "Belgium", "IT": "Italy", "ES": "Spain",
    "MX": "Mexico", "AR": "Argentina", "CL": "Chile", "CO": "Colombia", "BR": "Brazil", "PT": "Portugal",
    "NL": "Netherlands", "SE": "Sweden", "NO": "Norway", "PL": "Poland", "CZ": "Czech Republic",
    "GR": "Greece", "TR": "Turkey", "RU": "Russia", "JP": "Japan", "KR": "South Korea", "CN": "China",
    "TW": "Taiwan", "HK": "Hong Kong", "EG": "Egypt", "AE": "United Arab Emirates",
}


def known_tunnel(text: str):
    for _k, rx, (name, country) in _TUNNEL_RE:
        if rx.search(text):
            return name, country
    return None, None


def country_from_url(url: str):
    """Many news URLs carry a section like /switzerland/ or /china/: weak but useful evidence."""
    path = re.sub(r"[/_\-\.]+", " ", url.split("//", 1)[-1].split("/", 1)[-1].lower())
    hits = [c for c, rx in _COUNTRY_RE if rx.search(path)]
    return hits[0] if len(set(hits)) == 1 else None


def find_country(text: str):
    """Return (country, evidence) from free text, or (None, None)."""
    _name, country = known_tunnel(text)
    if country:
        return country, "tunnel"
    for country, rx in _PLACE_RE:
        if rx.search(text):
            return country, "place"
    hits = [c for c, rx in _COUNTRY_RE if rx.search(text)]
    if hits:
        return hits[0], "country"
    return None, None
