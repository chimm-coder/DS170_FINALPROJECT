/* SerbisyoDali chat UI. Talks only to this server's /chat and /reset. No keys, no third-party calls.
   All server text is inserted as plain text nodes, never parsed as markup. */
(function () {
  "use strict";

  var STR = {
    en: {
      welcome: "Hello. Tell me what you need help with, for example a hospital bill, funeral costs, fare home, work, a small business, school costs, or farming. I will check which of eight programs may fit and ask only what I need.",
      thinking: "Checking...", send: "Send",
      neterr: "I could not reach the server. Please check your connection and try again.",
      rate: "That was too fast. Please wait a moment and try again.",
      generic: "Something went wrong on our side. Please try again.",
      yes: "Yes", no: "No", number: "Please type a number.",
      docs: "Documents commonly asked for", apply: "How to apply", sources: "Official sources", offices: "Office",
      machine: "Part of this reply was machine-translated.",
      st: { POTENTIAL_MATCH: "May fit", NEEDS_CLARIFICATION: "Needs a few details", NOT_MATCHED: "Does not appear to match" },
      suggest: [
        "My father is in the hospital and we cannot pay the bill.",
        "I lost my job after the typhoon. Is there emergency work?",
        "I want a scholarship for college.",
        "I am a rice farmer registered in RSBSA with 1 hectare."
      ]
    },
    ceb: {
      welcome: "Maayong adlaw. Isulti ang imong gikinahanglan, pananglitan bayranan sa ospital, gasto sa lubong, pamasahe pauli, trabaho, gamay nga negosyo, gasto sa eskwela, o pagpanguma. Susihon nako kung hain sa walo ka programa ang mahimong angay ug mangutana lang ko sa kinahanglan.",
      thinking: "Gisusi...", send: "Ipadala",
      neterr: "Wala ko maka-konek sa server. Palihog susiha ang imong koneksyon ug sulayi pag-usab.",
      rate: "Paspas kaayo. Palihog paghulat sa makadiyot ug sulayi pag-usab.",
      generic: "Naay problema sa among kiliran. Palihog sulayi pag-usab.",
      yes: "Oo", no: "Dili", number: "Palihog isulat ang numero.",
      docs: "Mga dokumento nga kasagarang gipangayo", apply: "Unsaon pag-apply", sources: "Opisyal nga tinubdan", offices: "Opisina",
      machine: "Ang usa ka bahin niini gi-machine translate.",
      st: { POTENTIAL_MATCH: "Mahimong angay", NEEDS_CLARIFICATION: "Nagkinahanglan ug detalye", NOT_MATCHED: "Dili ingon nga angay" },
      suggest: [
        "Na-admit akong papa sa ospital ug wala mi ikabayad.",
        "Nawad-an ko ug trabaho human sa bagyo. Naa bay emergency nga trabaho?",
        "Gusto ko ug scholarship sa kolehiyo.",
        "Mag-uuma ko ug humay, nakalista sa RSBSA, usa ka ektarya akong yuta."
      ]
    }
  };
  var ICONS = { DSWD_AICS_MED: "heart-pulse", DSWD_AICS_BURIAL: "flower-2", DSWD_AICS_TRANSPO: "bus", DOLE_TUPAD: "hard-hat",
                DSWD_SLP: "store", CHED_TDP: "graduation-cap", DOLE_SPES: "briefcase", DA_RFFA: "wheat" };
  var BADGE = { POTENTIAL_MATCH: "", NEEDS_CLARIFICATION: "more", NOT_MATCHED: "no" };

  var $ = function (id) { return document.getElementById(id); };
  var log = $("log"), form = $("form"), msg = $("msg"), sendBtn = $("send"), suggest = $("suggest");
  var store = function (area) {  // storage can be blocked (private mode); the page must still work
    return { get: function (k) { try { return window[area].getItem(k); } catch (e) { return null; } },
             set: function (k, v) { try { window[area].setItem(k, v); } catch (e) {} },
             del: function (k) { try { window[area].removeItem(k); } catch (e) {} } };
  };
  var local = store("localStorage"), session = store("sessionStorage");
  var lang = local.get("sd.lang") === "ceb" ? "ceb" : "en";
  var sid = session.get("sd.sid") || null;
  var busy = false;

  function el(tag, attrs) {
    var n = document.createElement(tag), i, c;
    for (var k in (attrs || {})) {
      if (k === "class") n.className = attrs[k]; else if (k === "text") n.textContent = attrs[k]; else n.setAttribute(k, attrs[k]);
    }
    for (i = 2; i < arguments.length; i++) { c = arguments[i]; if (c) n.appendChild(typeof c === "string" ? document.createTextNode(c) : c); }
    return n;
  }
  function icon(name) { return el("i", { "data-lucide": name, "aria-hidden": "true" }); }
  function paint() { if (window.lucide && window.lucide.createIcons) window.lucide.createIcons(); }
  function safeUrl(u) { return /^https:\/\//i.test(u) ? u : null; }

  /* ---------- language ---------- */
  function setLang(l) {
    lang = l === "ceb" ? "ceb" : "en";
    local.set("sd.lang", lang);
    document.documentElement.lang = lang === "ceb" ? "ceb" : "en";
    document.querySelectorAll('input[name="lang"]').forEach(function (r) { r.checked = r.value === lang; });
    document.querySelectorAll("[data-en]").forEach(function (n) { n.textContent = n.getAttribute("data-" + lang) || n.getAttribute("data-en"); });
    msg.setAttribute("placeholder", msg.getAttribute("data-ph-" + lang));
    sendBtn.setAttribute("aria-label", STR[lang].send);
    renderSuggestions();
  }
  function renderSuggestions() {
    suggest.textContent = "";
    STR[lang].suggest.forEach(function (s) {
      var b = el("button", { type: "button", class: "chip", text: s });
      b.addEventListener("click", function () { send(s); });
      suggest.appendChild(b);
    });
  }

  /* ---------- rendering ---------- */
  function bubble(kind, node) {
    var b = el("div", { class: "msg " + kind });
    b.appendChild(node);
    log.appendChild(b);
    return b;
  }
  function textBlock(t) { var d = el("div"); String(t || "").split("\n\n").forEach(function (p) { if (p) d.appendChild(el("p", { text: p })); }); return d; }
  function card(c, clickable) {
    var s = STR[lang], inner = [
      icon(ICONS[c.service_id] || "file-text"),
      el("div", {}, el("b", { text: c.service_name }), c.blurb ? el("small", { text: c.blurb }) : null,
         el("span", { class: "badge " + (BADGE[c.status] || ""), text: s.st[c.status] || "" }))];
    var n = clickable ? el("button", { type: "button", class: "card" }) : el("div", { class: "card" });
    inner.forEach(function (x) { n.appendChild(x); });
    return n;
  }

  function renderReply(r) {
    var s = STR[lang], body = el("div"), stack = el("div", { class: "stack" }), kind = r.response_kind;
    var shown = r.text;
    if (kind === "multi_choice" && r.choices.length) {   // the cards below already list the programs
      shown = shown.split("\n").filter(function (l) { return l.indexOf("- ") !== 0; }).join("\n").replace(/\n{3,}/g, "\n\n");
    }
    body.appendChild(textBlock(shown));
    body.appendChild(stack);

    if (kind === "multi_choice" && r.choices.length) {
      r.choices.forEach(function (c) {
        var b = card(c, true);
        b.addEventListener("click", function () { send(c.service_name, c.service_id); });
        stack.appendChild(b);
      });
    } else if (r.candidate_services.length > 1 && kind !== "needs_clarification") {
      r.candidate_services.forEach(function (c) { stack.appendChild(card(c, false)); });
    }

    var qs = r.questions || [];
    qs.forEach(function (q) {
      var box = el("div", { class: "q" }, el("div", { text: q.text }));
      if (qs.length === 1 && q.answer_type === "bool") {
        var row = el("div", { class: "row" });
        [s.yes, s.no].forEach(function (label) {
          var b = el("button", { type: "button", class: "chip", text: label });
          b.addEventListener("click", function () { send(label); });
          row.appendChild(b);
        });
        box.appendChild(row);
      } else if (q.answer_type === "age" || q.answer_type === "hectares") {
        box.appendChild(el("div", { class: "note", text: s.number }));
      }
      stack.appendChild(box);
    });

    (r.required_documents || []).forEach(function (d) {
      var ul = el("ul");
      d.documents.forEach(function (x) { ul.appendChild(el("li", {}, x.name, el("span", { class: "tag", text: x.level_label }))); });
      stack.appendChild(el("details", { open: "" }, el("summary", { text: s.docs }), ul));
    });
    (r.application_instructions || []).forEach(function (i) {
      stack.appendChild(el("div", { class: "how" }, el("b", { text: s.apply }), el("span", { text: i.text })));
    });
    (r.offices || []).forEach(function (o) {
      stack.appendChild(el("div", { class: "how" }, el("b", { text: s.offices }),
        el("span", { text: [o.office, o.landline, o.mobile_or_sms, o.email].filter(Boolean).join(" | ") })));
    });
    var links = (r.official_sources || []).filter(function (x) { return safeUrl(x.url); });
    if (links.length) {
      var ul2 = el("ul", { class: "src" });
      links.forEach(function (x) {
        ul2.appendChild(el("li", {}, el("a", { href: safeUrl(x.url), target: "_blank", rel: "noopener noreferrer", text: x.title }), " (" + x.issuer + ")"));
      });
      stack.appendChild(el("div", {}, el("b", { class: "note", text: s.sources }), ul2));
    }
    if (r.machine_translated_segments > 0) stack.appendChild(el("div", { class: "note", text: s.machine }));
    if (!stack.childNodes.length) body.removeChild(stack);

    var b = bubble("bot", body);
    paint();
    var still = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    b.scrollIntoView({ block: "start", behavior: still ? "auto" : "smooth" });
    if (qs.length) msg.focus({ preventScroll: true });
  }

  function showError(text) { var b = bubble("bot err", textBlock(text)); b.scrollIntoView({ block: "nearest" }); }

  /* ---------- talking to the server ---------- */
  function setBusy(v) { busy = v; sendBtn.disabled = v; suggest.querySelectorAll("button").forEach(function (b) { b.disabled = v; }); }

  function send(text, choice) {
    text = (text || "").trim();
    if (!text || busy) return;
    setBusy(true);
    suggest.hidden = true;
    bubble("user", el("p", { text: text }));
    msg.value = ""; autosize();
    var wait = bubble("bot", el("p", { text: STR[lang].thinking }));
    wait.setAttribute("aria-busy", "true");
    var body = { message: text, language: lang };
    if (sid) body.session_id = sid;
    if (choice) body.choice = choice;
    fetch("/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .then(function (res) { return res.json().then(function (j) { return { ok: res.ok, status: res.status, j: j }; }); })
      .then(function (x) {
        log.removeChild(wait);
        if (!x.ok) { showError(x.status === 429 ? STR[lang].rate : (x.j && x.j.error && x.j.error.message) || STR[lang].generic); return; }
        sid = x.j.session_id; session.set("sd.sid", sid);
        renderReply(x.j);
      })
      .catch(function () { if (wait.parentNode) log.removeChild(wait); showError(STR[lang].neterr); })
      .then(function () { setBusy(false); });
  }

  function restart() {
    var old = sid; sid = null; session.del("sd.sid");
    if (old) fetch("/reset", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ session_id: old }) }).catch(function () {});
    log.textContent = ""; suggest.hidden = false; welcome(); setBusy(false);
  }
  function welcome() { bubble("bot", textBlock(STR[lang].welcome)); }

  function autosize() { msg.style.height = "auto"; msg.style.height = Math.min(msg.scrollHeight, 144) + "px"; }

  /* ---------- wiring ---------- */
  document.querySelectorAll('input[name="lang"]').forEach(function (r) { r.addEventListener("change", function () { setLang(r.value); }); });
  form.addEventListener("submit", function (e) { e.preventDefault(); send(msg.value); });
  msg.addEventListener("keydown", function (e) { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(msg.value); } });
  msg.addEventListener("input", autosize);
  $("restart").addEventListener("click", restart);

  setLang(lang);
  welcome();
  paint();
})();
