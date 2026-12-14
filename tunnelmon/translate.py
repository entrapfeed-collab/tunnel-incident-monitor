"""Headline translation to English, with a cache so each headline is translated once.

Providers (set "translator" in config.json, or TUNNELMON_TRANSLATOR env var):
  mymemory        free, no key (about 5,000 characters/day anonymous; set MYMEMORY_EMAIL for 50,000)
  libretranslate  self-hosted or hosted LibreTranslate; set LIBRETRANSLATE_URL (+ LIBRETRANSLATE_API_KEY)
  deepl           DeepL API; set DEEPL_API_KEY (free tier keys end in ':fx')
  none            keep headlines in the original language
Only headlines that already passed the tunnel-incident filter are translated, which keeps usage small.
"""
import json
import os
import urllib.parse
import urllib.request

from .sources import USER_AGENT


class Translator:
    def __init__(self, provider: str, store=None, log=print):
        self.provider = (os.environ.get("TUNNELMON_TRANSLATOR") or provider or "none").lower()
        self.store = store
        self.log = log
        self.failures = 0

    def __call__(self, text: str, src: str | None) -> str | None:
        if not text or not src or src == "en" or self.provider == "none":
            return None
        if self.store:
            cached = self.store.cached_translation(text)
            if cached:
                return cached
        if self.failures >= 3:   # provider down or quota used up: stop trying this run
            return None
        try:
            out = getattr(self, "_" + self.provider)(text, src)
        except Exception as e:
            self.failures += 1
            self.log(f"  translate ({self.provider}) failed: {e}")
            return None
        if out and self.store:
            self.store.save_translation(text, src, out)
        return out

    @staticmethod
    def _post(url, data: dict, headers=None):
        body = urllib.parse.urlencode(data).encode()
        h = {"User-Agent": USER_AGENT, **(headers or {})}
        with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=h), timeout=30) as r:
            return json.loads(r.read())

    def _mymemory(self, text, src):
        params = {"q": text[:480], "langpair": f"{src}|en"}
        if os.environ.get("MYMEMORY_EMAIL"):
            params["de"] = os.environ["MYMEMORY_EMAIL"]
        url = "https://api.mymemory.translated.net/get?" + urllib.parse.urlencode(params)
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=30) as r:
            data = json.loads(r.read())
        if str(data.get("responseStatus")) != "200":
            raise RuntimeError(data.get("responseDetails"))
        return data["responseData"]["translatedText"]

    def _libretranslate(self, text, src):
        url = os.environ.get("LIBRETRANSLATE_URL", "").rstrip("/") + "/translate"
        data = {"q": text, "source": src, "target": "en", "format": "text"}
        if os.environ.get("LIBRETRANSLATE_API_KEY"):
            data["api_key"] = os.environ["LIBRETRANSLATE_API_KEY"]
        return self._post(url, data)["translatedText"]

    def _deepl(self, text, src):
        key = os.environ["DEEPL_API_KEY"]
        host = "api-free.deepl.com" if key.endswith(":fx") else "api.deepl.com"
        res = self._post(f"https://{host}/v2/translate", {"text": text, "target_lang": "EN"},
                         {"Authorization": f"DeepL-Auth-Key {key}"})
        return res["translations"][0]["text"]
