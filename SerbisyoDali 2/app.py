"""
SerbisyoDali - Flask application

Routes
    GET  /        the chatbot page
    GET  /health  liveness and data-load check
    POST /chat    one user message -> structured JSON reply
    POST /reset   forget a conversation (the "start over" button)

/chat runs the whole pipeline for every message:
    preprocess + classify (nlp/)  ->  fact manager  ->  rule engine  ->  decision handler
    ->  response generator (selected language)

Privacy and safety choices
    * Conversation facts are held in memory only, under a random session id, and are dropped
      after SERBISYODALI_SESSION_TTL_MIN minutes of inactivity. Nothing is written to disk.
    * Message text is never logged. Logs carry status, intent, language and timing only.
    * The browser never receives credentials. This app has none that the page could use;
      optional translation credentials (Phase 7) are read from the server environment only.
"""

import logging
import os
import re
import threading
import time
import uuid
from collections import deque

from flask import Flask, jsonify, render_template, request

try:  # optional: load a local .env if python-dotenv is installed
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # pragma: no cover
    pass

from inference.decision_handler import get_engine, process_turn
from inference.fact_manager import FactManager, FACT_DEFS
from response.response_generator import generate
from translation.translator import Translator

APP_VERSION = "1.0.0"
SESSION_ID_RE = re.compile(r"^[0-9a-f]{32}$")
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
log = logging.getLogger("serbisyodali")


def _int_env(name, default):
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


class SessionStore:
    """Short-lived in-memory conversations. Bounded in size and age."""

    def __init__(self, ttl_seconds=1800, max_sessions=2000, clock=time.monotonic):
        self.ttl, self.max, self.clock = ttl_seconds, max_sessions, clock
        self._items = {}                 # sid -> {"fm", "last", "lock"}
        self._guard = threading.Lock()

    def _purge(self, now):
        for sid in [s for s, v in self._items.items() if now - v["last"] > self.ttl]:
            del self._items[sid]
        while len(self._items) >= self.max:  # drop the least recently used
            del self._items[min(self._items, key=lambda s: self._items[s]["last"])]

    def get(self, sid):
        """Return (sid, entry). Unknown, expired or malformed ids start a fresh conversation."""
        with self._guard:
            now = self.clock()
            self._purge(now)
            if sid and SESSION_ID_RE.match(sid) and sid in self._items:
                entry = self._items[sid]
            else:
                sid = uuid.uuid4().hex
                entry = {"fm": FactManager(), "lock": threading.Lock(), "last": now}
                self._items[sid] = entry
            entry["last"] = now
            return sid, entry

    def drop(self, sid):
        with self._guard:
            return self._items.pop(sid, None) is not None

    def __len__(self):
        with self._guard:
            return len(self._items)


class RateLimiter:
    """Sliding-window limit per client address. Simple protection for a public demo."""

    def __init__(self, limit, window=60, clock=time.monotonic):
        self.limit, self.window, self.clock = limit, window, clock
        self._hits = {}
        self._guard = threading.Lock()

    def allow(self, key):
        with self._guard:
            now = self.clock()
            q = self._hits.setdefault(key, deque())
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            if len(self._hits) > 5000:  # keep memory bounded
                for k in [k for k, v in self._hits.items() if not v or now - v[-1] > self.window]:
                    del self._hits[k]
            return True


def _error(code, message, status):
    return jsonify({"error": {"code": code, "message": message}}), status


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        MAX_CONTENT_LENGTH=16 * 1024,
        MAX_MESSAGE_CHARS=_int_env("SERBISYODALI_MAX_MESSAGE_CHARS", 1000),
        SESSION_TTL_MIN=_int_env("SERBISYODALI_SESSION_TTL_MIN", 30),
        MAX_SESSIONS=_int_env("SERBISYODALI_MAX_SESSIONS", 2000),
        RATE_LIMIT_PER_MIN=_int_env("SERBISYODALI_RATE_LIMIT_PER_MIN", 40),
        JSON_AS_ASCII=False,
    )
    if config:
        app.config.update(config)

    store = SessionStore(app.config["SESSION_TTL_MIN"] * 60, app.config["MAX_SESSIONS"])
    limiter = RateLimiter(app.config["RATE_LIMIT_PER_MIN"])
    app.extensions["session_store"] = store
    app.extensions["rate_limiter"] = limiter
    translator = (config or {}).get("TRANSLATOR") or Translator.from_env()
    app.extensions["translator"] = translator
    engine = get_engine()  # loads rules, services and sources once; fails fast if data is broken

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        resp.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' https://cdn.jsdelivr.net; "
            "style-src 'self' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; "
            "base-uri 'self'; form-action 'self'; frame-ancestors 'none'")
        if request.path.startswith(("/chat", "/health", "/reset")):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/")
    def index():
        from response.response_templates import BLURB, PROGRAM_NAME_OVERRIDE, T
        programs = [{"id": sid, "name": PROGRAM_NAME_OVERRIDE.get(sid, svc["service_name"]),
                     "en": BLURB.get(sid, {}).get("en", ""), "ceb": BLURB.get(sid, {}).get("ceb", "")}
                    for sid, svc in engine.services.items()]
        return render_template("index.html", programs=programs, disclaimer=T["disclaimer"], version=APP_VERSION)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "version": APP_VERSION, "services": len(engine.services),
                        "rules": len(engine.rules), "sources": len(engine.sources),
                        "languages": ["en", "ceb"], "translation": translator.status()})

    @app.post("/chat")
    def chat():
        started = time.perf_counter()
        # X-Forwarded-For is client-controlled, so it is honoured only when running behind a trusted proxy.
        client = request.remote_addr or "?"
        if os.environ.get("SERBISYODALI_TRUST_PROXY") == "1" and request.headers.get("X-Forwarded-For"):
            client = request.headers["X-Forwarded-For"].split(",")[-1].strip()
        if not limiter.allow(client):
            return _error("rate_limited", "Too many messages. Please wait a moment and try again.", 429)

        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return _error("bad_request", "Send a JSON object with a 'message' field.", 400)
        message = body.get("message")
        if not isinstance(message, str):
            return _error("bad_request", "'message' must be text.", 400)
        message = CONTROL_CHARS.sub(" ", message).strip()
        if not message:
            return _error("empty_message", "Please type a message.", 400)
        if len(message) > app.config["MAX_MESSAGE_CHARS"]:
            return _error("message_too_long", f"Please keep the message under {app.config['MAX_MESSAGE_CHARS']} characters.", 400)
        lang = body.get("language", "en")
        if lang not in ("en", "ceb"):
            return _error("bad_language", "language must be 'en' or 'ceb'.", 400)
        choice = body.get("choice")
        if choice is not None and not isinstance(choice, str):
            return _error("bad_request", "'choice' must be text.", 400)
        sid_in = body.get("session_id")
        if sid_in is not None and not isinstance(sid_in, str):
            return _error("bad_request", "'session_id' must be text.", 400)

        sid, entry = store.get(sid_in)
        try:
            with entry["lock"]:
                decision = process_turn(message, entry["fm"], engine=engine, choice=choice)
                reply = generate(decision, lang, translator=translator)
                known = {k: v for k, v in entry["fm"].snapshot().items()
                         if v != "UNKNOWN" and FACT_DEFS[k].get("type") != "topic"}
        except Exception:  # never leak internals or message text
            log.exception("chat pipeline failed (session %s)", sid[:8])
            return _error("server_error", "Something went wrong on our side. Please try again.", 500)

        log.info("chat session=%s lang=%s intent=%s kind=%s status=%s ms=%d", sid[:8], lang,
                 decision["intent"], decision["response_kind"], decision["status"],
                 (time.perf_counter() - started) * 1000)
        return jsonify({**reply, "session_id": sid, "turn": decision["turn"],
                        "region": decision.get("region"), "place": decision.get("place"),
                        "understood_facts": known,
                        "new_session": sid != sid_in})

    @app.post("/reset")
    def reset():
        body = request.get_json(silent=True) or {}
        sid = body.get("session_id") if isinstance(body, dict) else None
        dropped = bool(isinstance(sid, str) and store.drop(sid))
        return jsonify({"reset": True, "had_session": dropped})

    @app.errorhandler(404)
    def not_found(_):
        return _error("not_found", "Page not found.", 404)

    @app.errorhandler(405)
    def wrong_method(_):
        return _error("method_not_allowed", "That method is not allowed here.", 405)

    @app.errorhandler(413)
    def too_large(_):
        return _error("payload_too_large", "That request is too large.", 413)

    return app


app = create_app()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=_int_env("PORT", 5000),
            debug=os.environ.get("FLASK_DEBUG", "0") == "1")
