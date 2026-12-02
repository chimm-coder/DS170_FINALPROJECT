"""
SerbisyoDali - optional machine translation (Google Cloud Translation, Basic v2, Cebuano `ceb`)

What this is
    Google Cloud Translation is an external neural machine translation service. It is NOT a model
    trained by this project. It is used only as a supporting fallback: reviewed English and
    Cebuano templates (response/response_templates.py, data/rules.json) are always preferred,
    and the service is asked only for system-written text that has no reviewed Cebuano version.

Safeguards
    * Off by default. Enabled only when SERBISYODALI_MACHINE_TRANSLATION=fallback (or "on")
      AND GOOGLE_TRANSLATE_API_KEY is set. Read from the server environment, never hardcoded,
      never sent to the browser, never logged.
    * Only final reply text is sent. The person's message, facts, session id and region are never
      passed to this module, so they cannot be sent to Google.
    * Program names, document names, acronyms, URLs, amounts and legal citations are wrapped as
      do-not-translate and then CHECKED in the output. If any is missing or altered the machine
      text is discarded and the caller falls back to English.
    * Timeout, error handling, a cache, and a circuit breaker so a failing service cannot slow
      down chat replies.

Live check with real credentials:   python -m translation.translator --check
"""

import html
import json
import logging
import os
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
from collections import OrderedDict

log = logging.getLogger("serbisyodali.translation")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENDPOINT = "https://translation.googleapis.com/language/translate/v2"
TARGET = "ceb"
MAX_CHARS = 2000

_ACRONYMS = ("DSWD|DOLE|CHED|DA|UniFAST|PESO|CSWDO|MSWDO|AICS|TUPAD|SLP|SPES|RFFA|RCEF|RSBSA|TDP|TES|4Ps|NBI|ID|"
             "Pantawid|Listahanan|SerbisyoDali")
PATTERNS = [
    re.compile(r"https?://[^\s<>\")]+"),
    re.compile(r"\b(?:Republic Act|R\.?A\.?)\s*(?:No\.?\s*)?\d+\b", re.I),
    re.compile(r"\b(?:DO|MC|JMC|AO)\s*\d+(?:-[A-Z])?(?:\s*(?:s\.|series of)\s*\d{4})?", re.I),
    re.compile(r"(?:PHP|₱|Php)\s?\d[\d,]*(?:\.\d+)?|\b\d[\d,]*(?:\.\d+)?\s?(?:pesos|hectares?)\b", re.I),
    re.compile(rf"\b(?:{_ACRONYMS})\b"),
]


def _load_protected_names():
    """Official program and document names, longest first. Missing files just mean fewer names."""
    names = set()
    try:
        with open(os.path.join(ROOT, "data", "services.json"), encoding="utf-8") as f:
            for s in json.load(f):
                names.add(s.get("service_name", ""))
        with open(os.path.join(ROOT, "data", "rules.json"), encoding="utf-8") as f:
            for r in json.load(f)["rules"]:
                for d in r["expected_conclusion"].get("documents", []):
                    names.add(d["name"])
    except (OSError, ValueError, KeyError):
        pass
    try:
        from response.response_templates import PROGRAM_NAME_OVERRIDE
        names.update(PROGRAM_NAME_OVERRIDE.values())
    except ImportError:  # pragma: no cover
        pass
    return sorted((n for n in names if n), key=len, reverse=True)


def find_protected(text, names):
    """Non-overlapping spans (start, end) of text that must survive translation unchanged."""
    spans = []
    for n in names:
        for m in re.finditer(re.escape(n), text):
            spans.append((m.start(), m.end()))
    for p in PATTERNS:
        for m in p.finditer(text):
            spans.append((m.start(), m.end()))
    spans.sort(key=lambda s: (s[0], -(s[1] - s[0])))
    out, end = [], -1
    for s, e in spans:
        if s >= end:
            out.append((s, e))
            end = e
    return out


def _mask(text, spans):
    parts, pos = [], 0
    for s, e in spans:
        parts.append(html.escape(text[pos:s], quote=False))
        parts.append('<span class="notranslate">' + html.escape(text[s:e], quote=False) + "</span>")
        pos = e
    parts.append(html.escape(text[pos:], quote=False))
    return "".join(parts)


def _unmask(text):
    text = re.sub(r"</?span[^>]*>", "", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"[ \t]+", " ", html.unescape(text)).strip()


def _http_transport(url, body, timeout):
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (fixed https endpoint)
        return resp.status, resp.read()


class Translator:
    """English -> Cebuano supplement. `translate()` never raises and never returns unchecked text."""

    def __init__(self, mode="off", api_key=None, timeout=4.0, transport=None, cache_size=256,
                 breaker_threshold=3, breaker_cooldown=60.0, clock=time.monotonic, protected_names=None):
        self.mode = mode if mode in ("off", "fallback") else "off"
        self._key = api_key or None
        self.timeout, self._transport, self._clock = timeout, transport or _http_transport, clock
        self._cache, self._cache_size = OrderedDict(), cache_size
        self._fails, self._open_until = 0, 0.0
        self._threshold, self._cooldown = breaker_threshold, breaker_cooldown
        self._names = protected_names if protected_names is not None else _load_protected_names()
        self._lock = threading.Lock()
        self.calls = 0  # live requests made (for tests and health)

    @classmethod
    def from_env(cls, env=None):
        env = os.environ if env is None else env
        raw = (env.get("SERBISYODALI_MACHINE_TRANSLATION") or "off").strip().lower()
        mode = "fallback" if raw in ("on", "fallback", "true", "1") else "off"
        try:
            timeout = float(env.get("SERBISYODALI_TRANSLATE_TIMEOUT", "4"))
        except ValueError:
            timeout = 4.0
        return cls(mode=mode, api_key=(env.get("GOOGLE_TRANSLATE_API_KEY") or "").strip() or None, timeout=timeout)

    # ---- state
    @property
    def available(self):
        return self.mode == "fallback" and bool(self._key)

    def status(self):
        """Safe to expose on /health: never includes the key."""
        if self.mode == "off":
            reason = "disabled"
        elif not self._key:
            reason = "no_api_key"
        elif self._clock() < self._open_until:
            reason = "circuit_open"
        else:
            reason = "ready"
        return {"mode": self.mode, "available": reason == "ready", "reason": reason, "target": TARGET}

    # ---- translation
    def translate(self, text):
        """Return {"text", "machine": bool, "reason"}. On any problem: the original English, machine=False."""
        fail = lambda reason: {"text": text, "machine": False, "reason": reason}
        if not text or not text.strip():
            return fail("empty")
        if not self.available:
            return fail("disabled" if self.mode == "off" else "no_api_key")
        if len(text) > MAX_CHARS:
            return fail("too_long")
        with self._lock:
            hit = self._cache.get(text)
            if hit is not None:
                self._cache.move_to_end(text)
                return {"text": hit, "machine": True, "reason": "cache"}
            if self._clock() < self._open_until:
                return fail("circuit_open")

        spans = find_protected(text, self._names)
        payload = json.dumps({"q": [_mask(text, spans)], "source": "en", "target": TARGET, "format": "html"}).encode("utf-8")
        url = ENDPOINT + "?" + urllib.parse.urlencode({"key": self._key})
        try:
            self.calls += 1
            status, body = self._transport(url, payload, self.timeout)
            if status != 200:
                raise RuntimeError(f"http_{status}")
            out = _unmask(json.loads(body.decode("utf-8"))["data"]["translations"][0]["translatedText"])
        except Exception as exc:  # network, timeout, HTTP, malformed JSON: all become a fallback
            self._record_failure()
            # Log the exception class only: messages can contain the request URL, which holds the key.
            log.warning("machine translation failed: %s", type(exc).__name__)
            return fail("error:" + type(exc).__name__)

        problem = self._check(text, spans, out)
        if problem:
            log.warning("machine translation rejected: %s", problem)
            return fail("rejected:" + problem)
        with self._lock:
            self._fails = 0
            self._cache[text] = out
            while len(self._cache) > self._cache_size:
                self._cache.popitem(last=False)
        return {"text": out, "machine": True, "reason": "ok"}

    def _check(self, original, spans, out):
        if not out:
            return "empty_output"
        if "<" in out and ">" in out:
            return "markup_left"
        if not (0.3 <= len(out) / max(1, len(original)) <= 3.0):
            return "length_ratio"
        for s, e in spans:
            if original[s:e] not in out:
                return "protected_term_changed"
        return None

    def _record_failure(self):
        with self._lock:
            self._fails += 1
            if self._fails >= self._threshold:
                self._open_until = self._clock() + self._cooldown
                self._fails = 0

    def supplement(self, english, reviewed_ceb=None):
        """Reviewed Cebuano if there is one; otherwise machine text if safe; otherwise English.
        Returns (text, used_machine)."""
        if reviewed_ceb:
            return reviewed_ceb, False
        r = self.translate(english)
        return r["text"], r["machine"]


def _cli_check():  # pragma: no cover - needs real credentials and network
    tr = Translator.from_env()
    print("status:", tr.status())
    if not tr.available:
        print("Set SERBISYODALI_MACHINE_TRANSLATION=fallback and GOOGLE_TRANSLATE_API_KEY first (see .env.example).")
        return 1
    sample = "Bring your Valid ID to the DSWD Crisis Intervention Unit. Documents may cost PHP 150. See https://www.dswd.gov.ph"
    r = tr.translate(sample)
    print("machine:", r["machine"], "| reason:", r["reason"])
    print(r["text"])
    return 0 if r["machine"] else 2


if __name__ == "__main__":  # pragma: no cover
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    sys.exit(_cli_check() if "--check" in sys.argv else print(__doc__) or 0)
