/* Takes screenshots of the RUNNING site with a headless Chromium. Dev-only.
   Setup (any folder):  npm install puppeteer-core @sparticuz/chromium lucide@0.469.0
   Then:  python app.py   and   NODE_PATH=<folder>/node_modules node evaluation/screenshots.js
   Or, with Playwright instead:  pip install playwright && playwright install chromium  (adapt the same steps).
   LOCAL_LUCIDE (optional) = path to lucide.min.js, served in place of the CDN when the machine is offline.
   Web fonts are not fetched in an offline sandbox, so such screenshots show the fallback fonts. */
const puppeteer = require("puppeteer-core"), _c = require("@sparticuz/chromium"), chromium = _c.default || _c;
const fs = require("fs"), path = require("path");
const BASE = process.env.BASE_URL || "http://127.0.0.1:5000", OUT = path.join(__dirname, "..", "docs", "screenshots");
const LUCIDE = process.env.LOCAL_LUCIDE && fs.existsSync(process.env.LOCAL_LUCIDE) ? fs.readFileSync(process.env.LOCAL_LUCIDE) : null;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function page(browser, w, h, mobile) {
  const p = await browser.newPage();
  await p.setViewport({ width: w, height: h, deviceScaleFactor: mobile ? 2 : 1, isMobile: !!mobile, hasTouch: !!mobile });
  await p.setRequestInterception(true);
  p.on("request", (r) => {
    const u = r.url();
    if (LUCIDE && u.includes("lucide")) return r.respond({ status: 200, contentType: "application/javascript", body: LUCIDE });
    if (u.startsWith("https://fonts.")) return r.abort();      // offline sandbox: use fallback fonts
    r.continue();
  });
  await p.goto(BASE + "/", { waitUntil: "networkidle0" });
  return p;
}
async function say(p, text) {
  await p.type("#msg", text); await p.click("#send");
  await p.waitForFunction(() => !document.querySelector("#log [aria-busy]") && !document.getElementById("send").disabled, { timeout: 8000 });
  await sleep(250);
}
const shot = async (p, name, full) => { await p.screenshot({ path: path.join(OUT, name), fullPage: !!full }); console.log("saved", name); };

(async () => {
  const browser = await puppeteer.launch({ args: chromium.args, executablePath: await chromium.executablePath(), headless: "shell" });
  try {
    let p = await page(browser, 1280, 860);
    await shot(p, "01-desktop-home-english.png", true);
    await say(p, "My father is in the hospital and we cannot pay the bill.");
    await p.evaluate(() => document.getElementById("chat").scrollIntoView());
    await shot(p, "02-desktop-potential-match.png");
    await p.close();

    p = await page(browser, 1280, 860);
    await say(p, "Kailangan nako ug kwarta kay nasakit akong anak unya nawad-an sab ko ug trabaho sa tindahan.");
    await p.evaluate(() => document.getElementById("chat").scrollIntoView());
    await shot(p, "03-desktop-several-concerns.png");
    await p.close();

    p = await page(browser, 390, 844, true);
    await shot(p, "04-mobile-home-english.png");
    await p.click('label:has(input[value="ceb"])').catch(async () => { await p.evaluate(() => { const r = document.querySelector('input[value="ceb"]'); r.click(); }); });
    await sleep(200);
    await say(p, "Gusto ko ug scholarship sa kolehiyo");
    await p.evaluate(() => document.getElementById("chat").scrollIntoView());
    await shot(p, "05-mobile-bisaya-clarification.png");
    await p.evaluate(() => [...document.querySelectorAll("#log .q .chip")][0].click());
    await p.waitForFunction(() => document.querySelectorAll("#log .msg.bot").length >= 3 && !document.querySelector("#log [aria-busy]"), { timeout: 8000 });
    await sleep(300);
    await p.evaluate(() => { const b = document.querySelectorAll("#log .msg.bot"); b[b.length - 1].scrollIntoView({ block: "start" }); });
    await shot(p, "06-mobile-bisaya-potential-match.png");
    await p.close();
  } finally { await browser.close(); }
})().catch((e) => { console.error("screenshots failed:", e.message); process.exit(1); });
