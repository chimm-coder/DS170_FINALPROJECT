/* Headless UI smoke test: runs static/js/chat.js in jsdom against a RUNNING server.
   Dev-only. Setup:  npm install jsdom   (in any folder), then:
     python app.py                                  (terminal 1)
     NODE_PATH=<folder>/node_modules node evaluation/ui_smoke.js     (terminal 2)
   BASE_URL defaults to http://127.0.0.1:5000. This checks behaviour, not visual appearance. */
const { JSDOM } = require("jsdom");
const fs = require("fs"), path = require("path");
const BASE = process.env.BASE_URL || "http://127.0.0.1:5000";
const js = fs.readFileSync(path.join(__dirname, "..", "static", "js", "chat.js"), "utf8");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const results = [];
const check = (name, ok, extra) => { results.push(ok); console.log((ok ? "PASS " : "FAIL ") + name + (ok ? "" : "  -> " + (extra || ""))); };

async function boot(fetchImpl) {
  const html = await (await fetch(BASE + "/")).text();
  const dom = new JSDOM(html, { url: BASE + "/", runScripts: "outside-only", pretendToBeVisual: true });
  const w = dom.window;
  w.Element.prototype.scrollIntoView = function () {};
  w.matchMedia = w.matchMedia || (() => ({ matches: false }));
  w.fetch = fetchImpl || ((u, o) => fetch(new URL(u, BASE), o));
  w.eval(js);
  return w;
}
async function waitFor(fn, ms = 4000) { const t = Date.now(); while (Date.now() - t < ms) { const v = fn(); if (v) return v; await sleep(25); } return null; }
const bots = (w) => w.document.querySelectorAll("#log .msg.bot");
const txt = (n) => (n && n.textContent) || "";

(async () => {
  let w = await boot(), d = w.document;
  check("welcome bubble and 4 suggestion chips on load", bots(w).length === 1 && d.querySelectorAll("#suggest .chip").length === 4);
  check("English selected by default, html lang=en", d.querySelector('input[value="en"]').checked && d.documentElement.lang === "en");

  // 1. clicking a suggestion gives a potential match with card, documents and official link
  d.querySelectorAll("#suggest .chip")[0].click();
  let reply = await waitFor(() => bots(w).length === 2 && !bots(w)[1].getAttribute("aria-busy") && bots(w)[1].querySelector("details") && bots(w)[1]);
  check("suggestion -> potential match with documents shown", !!reply, txt(bots(w)[1]));
  check("documents list rendered with level tags", reply && reply.querySelectorAll("details li .tag").length > 0);
  check("official links are https and open safely", reply && [...reply.querySelectorAll(".src a")].every((a) => a.href.startsWith("https://") && /noopener/.test(a.rel)) && reply.querySelectorAll(".src a").length > 0);
  check("reply says it may fit, not eligible", /may fit/i.test(txt(reply)) && !/you (are|qualify)/i.test(txt(reply)));
  check("suggestions hidden after first message", d.getElementById("suggest").hidden === true);
  check("session id kept in sessionStorage only", !!w.sessionStorage.getItem("sd.sid") && w.localStorage.getItem("sd.sid") === null);

  // 2. switch to Bisaya, new conversation (facts accumulate within one, so start over first), follow-up with yes/no chips
  d.getElementById("restart").click();
  d.querySelector('input[value="ceb"]').click(); d.querySelector('input[value="ceb"]').dispatchEvent(new w.Event("change", { bubbles: true }));
  check("language switch updates page lang, header copy and placeholder", d.documentElement.lang === "ceb" && /Pangitaa/.test(txt(d.querySelector("h1"))) && /Isulat/.test(d.getElementById("msg").placeholder));
  check("language choice stored in localStorage", w.localStorage.getItem("sd.lang") === "ceb");
  d.getElementById("msg").value = "Gusto ko ug scholarship sa kolehiyo"; d.getElementById("form").dispatchEvent(new w.Event("submit", { cancelable: true }));
  let q = await waitFor(() => d.querySelector("#log .q .chip"));
  check("clarification question shows Oo / Dili chips", !!q && [...d.querySelectorAll("#log .q .chip")].map(txt).join() === "Oo,Dili", [...d.querySelectorAll("#log .q .chip")].map(txt).join());
  const before = bots(w).length;
  q.click();
  const done = await waitFor(() => bots(w).length === before + 1 && bots(w)[before].querySelector("details") && bots(w)[before]);
  check("answering Oo completes the match in Bisaya", !!done && /mahimong angay/i.test(txt(done)), txt(bots(w)[bots(w).length - 1]));

  // 3. several concerns: clickable choices, picking one
  d.getElementById("restart").click();
  check("start over clears log, restores chips, forgets session", bots(w).length === 1 && d.getElementById("suggest").hidden === false && w.sessionStorage.getItem("sd.sid") === null);
  d.querySelector('input[value="en"]').click(); d.querySelector('input[value="en"]').dispatchEvent(new w.Event("change", { bubbles: true }));
  d.getElementById("msg").value = "Kailangan nako ug kwarta kay nasakit akong anak unya nawad-an sab ko ug trabaho sa tindahan.";
  d.getElementById("form").dispatchEvent(new w.Event("submit", { cancelable: true }));
  const choices = await waitFor(() => { const c = d.querySelectorAll("#log button.card"); return c.length === 2 && c; });
  check("two concerns -> two clickable program cards, no duplicate text list", !!choices && !/^- /m.test(txt(bots(w)[bots(w).length - 1].querySelector("div > div > p:first-child")).concat(txt(bots(w)[bots(w).length - 1]))) );
  const n0 = bots(w).length; if (choices) choices[1].click();
  const picked = await waitFor(() => bots(w).length === n0 + 1 && !d.querySelector("#log [aria-busy]") && bots(w)[n0]);
  check("clicking a card continues with that program only", !!picked && d.querySelectorAll("#log button.card").length === 2 && /TUPAD/.test(txt(picked)), txt(picked));

  // 4. hostile text is shown as text, never parsed as markup
  const evil = '<img src=x onerror="window.pwned=1"><script>window.pwned=1</script>';
  d.getElementById("msg").value = evil; d.getElementById("form").dispatchEvent(new w.Event("submit", { cancelable: true }));
  await waitFor(() => !d.querySelector("#log [aria-busy]") && d.querySelectorAll("#log .msg").length > 6);
  check("markup in a message is not executed or inserted", d.querySelectorAll("#log img, #log script").length === 0 && !w.pwned && [...d.querySelectorAll("#log .msg.user")].some((m) => txt(m) === evil));

  // 5. network failure and server errors give a readable message and keep the page usable
  w = await boot(() => Promise.reject(new TypeError("offline"))); d = w.document;
  d.getElementById("msg").value = "hello"; d.getElementById("form").dispatchEvent(new w.Event("submit", { cancelable: true }));
  const err = await waitFor(() => d.querySelector("#log .msg.bot.err"));
  check("offline -> friendly error bubble, send button re-enabled", !!err && /could not reach/i.test(txt(err)) && !d.getElementById("send").disabled);
  w = await boot((u) => Promise.resolve({ ok: false, status: 429, json: () => Promise.resolve({ error: { code: "rate_limited", message: "x" } }) })); d = w.document;
  d.getElementById("msg").value = "hello"; d.getElementById("form").dispatchEvent(new w.Event("submit", { cancelable: true }));
  const err2 = await waitFor(() => d.querySelector("#log .msg.bot.err"));
  check("429 -> rate-limit message", !!err2 && /too fast/i.test(txt(err2)));

  // 6. empty and double sends are ignored
  w = await boot(); d = w.document; let calls = 0; const f0 = w.fetch; w.fetch = (u, o) => { calls++; return f0(u, o); };
  d.getElementById("msg").value = "   "; d.getElementById("form").dispatchEvent(new w.Event("submit", { cancelable: true }));
  d.getElementById("msg").value = "hello"; d.getElementById("form").dispatchEvent(new w.Event("submit", { cancelable: true }));
  d.getElementById("msg").value = "hello again"; d.getElementById("form").dispatchEvent(new w.Event("submit", { cancelable: true }));
  await sleep(400);
  check("blank message ignored; second send blocked while one is pending", calls === 1, "calls=" + calls);

  const failed = results.filter((x) => !x).length;
  console.log(`\n${results.length - failed}/${results.length} UI checks passed`);
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error("smoke test crashed:", e); process.exit(2); });
