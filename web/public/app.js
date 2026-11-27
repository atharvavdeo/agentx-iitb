import { initValley } from "./valley.js";

const $ = id => document.getElementById(id);
const root = $("root"), heroText = $("heroText"), field = $("field"), sugg = $("sugg"), panel = $("panel"), panelInner = $("panelInner"),
      star = $("star"), back = $("back"), hintTxt = $("hintTxt"), q = $("q"),
      copyBtn = $("copyBtn"), note = $("note"), toast = $("toast"), scrim = $("scrim"), modal = $("modal"), modalBody = $("modalBody");
const MOBILE = matchMedia("(max-width: 820px)").matches;
let lg = null, lastMine = null;

// ------------------------------------------------------------------ valley + one panel at a time
const STATIONS = [
  { s: 0.17, side: 1, color: 0x8fe9dc },
  { s: 0.31, side: -1, color: 0xc7a8ff },
  { s: 0.45, side: 1, color: 0xffd27a },
  { s: 0.59, side: 1, color: 0xff9fb2 },
  { s: 0.73, side: -1, color: 0xf5efe2 },
  { s: 0.95, side: 0, color: 0x8fe9dc },
];
let station = -1;
function showStation(i) {
  if (i === station) return;
  station = i;
  if (i < 0) { panel.classList.remove("show"); star.classList.remove("show"); return; }
  const wasShown = panel.classList.contains("show");
  panel.classList.remove("show");
  setTimeout(() => {
    if (station !== i) return;
    panel.classList.remove("p1", "p2", "p3", "p4");
    if (i >= 1 && i <= 4 && !MOBILE) panel.classList.add("p" + i);
    panelInner.innerHTML = "";
    panelInner.append($("st" + i).content.cloneNode(true));
    if (i === 5 && lastMine != null) setMine(lastMine);
    panel.classList.toggle("final", i === 5);
    panelInner.style.opacity = 1;
    panel.classList.add("show");
    star.classList.toggle("show", i === 5);
    lg && lg.markChanged(panel);
  }, wasShown ? 420 : 0);
}
let heroAway = false;
function setHeroAway(away) {
  if (away === heroAway) return;
  heroAway = away;
  for (const el of [heroText, field, sugg, copyBtn, note]) el.classList.toggle("away", away);
  if (away && document.activeElement === q) q.blur();
  if (lg) { lg.markChanged(heroText); lg.markChanged(note); setTimeout(() => { if (lg) { lg.markChanged(heroText); lg.markChanged(note); } }, 560); }
}

let valley = null;
try {
  valley = initValley({
    host: root, stations: STATIONS,
    onReady: () => { $("loader").classList.add("gone"); setTimeout(() => { root.classList.add("on"); setTimeout(startGlass, 1500); }, 300); },
    // the liquid glass re-reads the valley only on frames the valley actually drew
    onFrame: drew => { if (lg && "_hasDynamic" in lg) lg._hasDynamic = drew; },
    onProgress: (t, ct) => {
      setHeroAway(t > 0.035);
      back.classList.toggle("on", t > 0.08);
      hintTxt.textContent = t > 0.97 ? "Scroll up to go back" : "Scroll to wander";
      let i = -1;
      if (t > 0.9) i = 5;
      else for (let k = 0; k < 5; k++) if (ct > STATIONS[k].s - 0.1 && ct < STATIONS[k].s + 0.025) i = k;
      showStation(i);
    },
  });
} catch (e) { $("loader").classList.add("gone"); root.classList.add("on"); }
const home = () => { valley && valley.goTo(0); setTimeout(() => q.focus({ preventScroll: true }), 700); };
back.onclick = home;
$("logo").onclick = home;
$("logo").onkeydown = e => { if (e.key === "Enter") home(); };

// ------------------------------------------------------------------ liquid glass (WebGL); CSS glass if it can't run
async function startGlass() {
  if (!valley) return;
  try {
    const { LiquidGlass } = await import("https://cdn.jsdelivr.net/npm/@ybouane/liquidglass@1.0.3/dist/index.js");
    const base = { refraction: 0.55, chromAberration: 0.035, edgeHighlight: 0.14, specular: 0.25, fresnel: 0.8, shadowOpacity: 0.4, shadowSpread: 18, shadowOffsetY: 6 };
    const cfg = () => {
      field.dataset.config = JSON.stringify({ ...base, cornerRadius: field.offsetHeight / 2, zRadius: 26, blurAmount: 0.4, brightness: -0.16 });
      sugg.dataset.config = JSON.stringify({ ...base, cornerRadius: Math.max(14, sugg.offsetHeight / 2), zRadius: 16, blurAmount: 0.55, brightness: -0.24 });
      panel.dataset.config = JSON.stringify({ ...base, cornerRadius: 28, zRadius: 30, blurAmount: 0.7, brightness: -0.3, refraction: 0.4 });
      star.dataset.config = JSON.stringify({ ...base, cornerRadius: 27, zRadius: 22, blurAmount: 0.6, brightness: -0.42, button: true });
      copyBtn.dataset.config = JSON.stringify({ ...base, cornerRadius: copyBtn.offsetHeight / 2, zRadius: 18, blurAmount: 0.5, brightness: -0.3, button: true });
      modal.dataset.config = JSON.stringify({ ...base, cornerRadius: 30, zRadius: 34, blurAmount: 0.8, brightness: -0.34, refraction: 0.35 });
    };
    cfg();
    addEventListener("resize", cfg);
    lg = await LiquidGlass.init({ root, glassElements: [field, sugg, copyBtn, panel, star, modal] });
    document.body.classList.add("lg");
    setTimeout(() => {                         // keep it only if the device can afford it
      if (lg && lg.fps && lg.fps < 28) { lg.destroy(); lg = null; document.body.classList.remove("lg"); }
    }, 5000);
  } catch (e) {
    console.warn("liquid glass off:", e);
    lg = null; document.body.classList.remove("lg");
  }
}

// ------------------------------------------------------------------ logs (batched to D1): every retrieval, repeats included
const sid = (crypto.randomUUID && crypto.randomUUID()) || String(Math.random()).slice(2);
const T0 = performance.now();
let seq = 0, buf = [];
function log(k, extra) {
  buf.push({ k, seq: seq++, t: Math.round(performance.now() - T0), ...extra });
  if (buf.length >= 40) flush();
}
let sending = false;
async function flush(beacon) {
  if (!buf.length) return;
  if (beacon) {
    // text/plain keeps sendBeacon a simple request (a JSON type can throw in some browsers); the server parses the body either way
    while (buf.length) {
      const body = JSON.stringify({ sid, events: buf.splice(0, 100) });
      if (!(navigator.sendBeacon && navigator.sendBeacon("/api/log", new Blob([body], { type: "text/plain" })))) break;
    }
    return;
  }
  if (sending) return;
  sending = true;
  const batch = buf.splice(0, 100);
  try {
    const r = await fetch("/api/log", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ sid, events: batch }), keepalive: true });
    if (r.status === 429 || r.status >= 500) buf.unshift(...batch);       // keep them and retry on the next tick
  } catch {
    buf.unshift(...batch);
  } finally {
    if (buf.length > 1000) buf.splice(0, buf.length - 1000);              // never grow without bound
    sending = false;
  }
}
setInterval(flush, 4000);
addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") flush(true); });
addEventListener("pagehide", () => flush(true));

// ------------------------------------------------------------------ the agent, in a worker
const ty = document.querySelector(".mirror .ty"), gh = document.querySelector(".mirror .g");
const engine = new Worker("engine.js");
let ready = false, reqId = 0, last = null, pendingSubmit = false;
const pack = d => ({ text: d.text, ghost: d.ghost || "", pid: d.s ? d.s.id : null, title: d.s ? d.s.title : null,
                     locked: !!d.locked, at: d.at, n: d.n, ms: d.ms, found: !!d.s, unknown: (d.unknown && d.unknown.length) ? d.unknown : (d.note ? [d.note] : []) });
engine.onmessage = ({ data }) => {
  if (data.type === "ready") {
    ready = true;
    q.placeholder = "What are you shopping for?";
    log("open", { device: MOBILE ? "mobile" : "desktop", lang: navigator.language, ms: data.ms });
    if (q.value) ask();
    return;
  }
  if (data.type === "error") {
    console.warn(data.msg);
    log("error", { text: String(data.msg).slice(0, 300) });
    if (!ready) q.placeholder = "Search is unavailable right now. Try reloading.";
    return;
  }
  log("type", pack(data));                       // every retrieval is saved, even repeats
  if (data.text !== q.value) return;             // stale for display
  last = data;
  render(data);
  if (pendingSubmit) { pendingSubmit = false; log("submit", pack(data)); flush(); }
};
const inr = n => "₹" + Number(n).toLocaleString("en-IN");
function setMine(ms) {
  const el = $("mine");
  if (el) el.innerHTML = `Your last word took <b>${ms < 1 ? ms.toFixed(2) : ms.toFixed(1)} ms</b>, right here in your browser.`;
}
function setSugg(cls, html) {
  sugg.className = "sugg glass fade txt " + cls + (heroAway ? " away" : "");
  sugg.innerHTML = html;
}
function render(d) {
  const atEnd = q.selectionStart === q.value.length;
  ty.textContent = q.value;
  gh.textContent = atEnd && d.ghost ? d.ghost : "";
  if (d.s) {
    setSugg(d.locked ? "lock" : (d.note ? "near" : ""), `<span class="dot"></span><span class="n"></span><span class="t"></span><span class="m"></span>`);
    sugg.querySelector(".n").textContent = d.note ? d.note + " ·" : "";
    sugg.querySelector(".t").textContent = d.s.title;
    sugg.querySelector(".m").textContent = [d.s.size, inr(d.s.price)].filter(Boolean).join(" · ");
  } else if (q.value.trim() && d.note) {
    setSugg("miss", `<span class="dot"></span><span class="t"></span>`);
    sugg.querySelector(".t").textContent = d.note;
  } else if (q.value.trim() && d.unknown && d.unknown.length) {
    setSugg("miss", `<span class="dot"></span><span class="t">Not in this store yet. Noted, thanks.</span>`);
  } else if (q.value.trim()) {
    setSugg("", `<span class="dot"></span><span class="m">keep typing…</span>`);
  } else {
    setSugg("hint", `<span class="dot"></span><span class="t">e.g. kaala hoodie medium under 1500</span>`);
  }
  if (lg) lg.markChanged(sugg);
  if (d.word_ms) { lastMine = d.word_ms; setMine(d.word_ms); }
  if (d.locked && !render.wasLocked) valley && valley.lock();
  render.wasLocked = !!d.locked;
}
function ask() {
  ty.textContent = q.value;
  gh.textContent = "";
  if (!ready) { log("type", { text: q.value, found: false }); return; }
  engine.postMessage({ id: ++reqId, text: q.value });
}
let lastWords = 0;
q.addEventListener("input", () => {
  valley && valley.wake();
  ask();
  const w = q.value.trim().split(/\s+/).filter(Boolean).length;
  if (w !== lastWords && valley) valley.pulse(1);
  lastWords = w;
});
q.addEventListener("scroll", () => { document.querySelector(".mirror").scrollLeft = q.scrollLeft; });
q.addEventListener("keydown", e => {
  const g = gh.textContent;
  if ((e.key === "Tab" || (e.key === "ArrowRight" && q.selectionStart === q.value.length)) && g) {
    e.preventDefault();
    log("accept", { text: q.value, ghost: g });
    q.value += g + " ";
    ask();
    valley && valley.pulse(1.5);
  } else if (e.key === "Enter") {
    e.preventDefault();
    if (!q.value.trim()) return;
    if (last && last.text === q.value) { log("submit", pack(last)); flush(); }
    else if (ready) pendingSubmit = true;
    else { log("submit", { text: q.value }); flush(); }
    sugg.classList.remove("flash"); void sugg.offsetWidth; sugg.classList.add("flash");
    valley && valley.pulse(2.2);
  }
});
setTimeout(() => { if (!MOBILE) q.focus({ preventScroll: true }); }, 1800);

// ------------------------------------------------------------------ copy-prompt for the visitor's own AI
const PROMPT = `I'm helping build an open dataset of how real people in India type shopping searches, typos and all. Please help me contribute.

1. Think about how I write to you: my spelling habits, typos, shortcuts, the languages and scripts I mix, my regional words. Do NOT copy anything I have actually written, and do not use anything personal about me.
2. Write 40 short searches the way I would type them into an online store's search box: clothes, shoes, bags, watches, gadgets and so on. Mix it up: some with typos, some with a size, colour, brand or budget ("under 2000"), a few where I change my mind ("blue no black"), and some in my own language or script if I use one.
3. Rules: invented searches only. No names, addresses, phone numbers, emails, links, order numbers, or anything about me or anyone else. Each line 3 to 120 characters.
4. Put them in exactly this JSON:
{"consent": true, "source": "api", "model": "<your model name>", "region": "<my state, only if I have told you, otherwise empty>", "lines": [{"text": "...", "lang": "english | hinglish | hindi | marathi | gujarati | punjabi | bengali | tamil | telugu | kannada | malayalam | mixed | other", "kind": "typo | regional | mixed | shorthand | normal"}]}
5. If you can make web requests, POST that JSON to ${location.origin}/api/contribute with the header Content-Type: application/json, and tell me how many lines were saved. If you can't, just show me the JSON in one code block so I can paste it at ${location.origin}.`;

let toastTimer = null;
function showToast() {
  toast.classList.add("show");
  lg && lg.markChanged(toast);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toast.classList.remove("show"); lg && lg.markChanged(toast); }, 9000);
}
async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch { /* fall through */ }
  const ta = document.createElement("textarea");
  ta.value = text; ta.setAttribute("readonly", ""); ta.style.cssText = "position:fixed;top:-1000px;opacity:0";
  document.body.append(ta); ta.select();
  let ok = false;
  try { ok = document.execCommand("copy"); } catch { ok = false; }
  ta.remove();
  return ok;
}
copyBtn.addEventListener("click", async () => {
  const ok = await copyText(PROMPT);
  log("accept", { text: "[copied ai prompt]", ghost: ok ? "ok" : "fail" });
  if (ok) showToast(); else openModal("tplPaste", "Couldn’t copy automatically. Your browser blocked it.");
});

// ------------------------------------------------------------------ modal (privacy, paste-back)
let lastFocus = null;
function openModal(tpl, msg) {
  if (!modal.classList.contains("show")) lastFocus = document.activeElement;
  modalBody.innerHTML = "";
  modalBody.append($(tpl).content.cloneNode(true));
  modalBody.scrollTop = 0;
  if (tpl === "tplPaste") wirePaste(msg);
  if (tpl === "tplPrivacy") wireRemoval();
  const pp = $("pastePrivacy");
  if (pp) pp.onclick = () => openModal("tplPrivacy");
  scrim.classList.add("show"); modal.classList.add("show");
  modal.setAttribute("aria-hidden", "false");
  toast.classList.remove("show");
  if (lg) { lg.markChanged(scrim); lg.markChanged(modal); lg.markChanged(toast); }
  setTimeout(() => $("modalX").focus({ preventScroll: true }), 50);
}
function closeModal() {
  if (!modal.classList.contains("show")) return;
  scrim.classList.remove("show"); modal.classList.remove("show");
  modal.setAttribute("aria-hidden", "true");
  if (lg) { lg.markChanged(scrim); setTimeout(() => lg && lg.markChanged(scrim), 400); }
  if (lastFocus && lastFocus.focus) lastFocus.focus({ preventScroll: true });
}
$("modalX").onclick = closeModal;
scrim.onclick = closeModal;
addEventListener("keydown", e => { if (e.key === "Escape") closeModal(); });
$("privacyLink").onclick = () => openModal("tplPrivacy");
$("privacyLink2").onclick = () => openModal("tplPrivacy");
$("toastPaste").onclick = () => openModal("tplPaste");
// keep scroll/keys inside the modal from moving the valley
for (const ev of ["wheel", "touchmove"]) for (const el of [modal, scrim]) el.addEventListener(ev, e => e.stopPropagation(), { passive: true });

function parsePasted(raw) {
  const t = raw.trim();
  if (!t) return null;
  const a = t.indexOf("{"), b = t.lastIndexOf("}");
  if (a >= 0 && b > a) {
    try {
      const obj = JSON.parse(t.slice(a, b + 1));
      if (obj && Array.isArray(obj.lines)) return obj;
    } catch { /* not JSON, treat as plain lines */ }
  }
  const lines = t.split(/\r?\n/).map(l => l.replace(/^\s*([-*•]|\d+[.)])\s*/, "").replace(/^["'`]+|["'`,]+$/g, "").trim()).filter(Boolean);
  return { lines };
}
function wirePaste(msg) {
  const box = $("pasteBox"), send = $("pasteSend"), status = $("pasteStatus");
  if (msg) status.textContent = msg;
  send.onclick = async () => {
    const parsed = parsePasted(box.value);
    if (!parsed || !parsed.lines.length) { status.textContent = "Paste your AI’s answer first."; return; }
    const body = {
      consent: true, source: "paste",
      model: typeof parsed.model === "string" ? parsed.model : "",
      region: typeof parsed.region === "string" ? parsed.region : "",
      lines: parsed.lines.slice(0, 60),
    };
    send.disabled = true; status.textContent = "Sending…";
    try {
      const r = await fetch("/api/contribute", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
      const d = await r.json().catch(() => ({}));
      if (r.ok && d.ok) { status.textContent = `Saved ${d.saved} line${d.saved === 1 ? "" : "s"}${d.rejected ? `, skipped ${d.rejected}` : ""}. Thank you!`; box.value = ""; }
      else status.textContent = d.error ? `Not saved: ${d.error}` : "Not saved. Try again in a minute.";
    } catch { status.textContent = "Couldn’t reach the server. Try again."; }
    send.disabled = false;
  };
}

function wireRemoval() {
  const send = $("rmSend"), status = $("rmStatus");
  if (!send) return;
  send.onclick = async () => {
    const text = $("rmText").value.trim();
    if (text.length < 2) { status.textContent = "Add the text you typed first."; return; }
    send.disabled = true; status.textContent = "Sending…";
    try {
      const r = await fetch("/api/removal", { method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ text, when: $("rmWhen").value, contact: $("rmContact").value }) });
      const d = await r.json().catch(() => ({}));
      if (r.ok && d.ok) {
        status.textContent = "Got it. We’ll delete every matching entry.";
        $("rmText").value = ""; $("rmWhen").value = ""; $("rmContact").value = "";
      } else status.textContent = d.error ? `Not sent: ${d.error}` : "Not sent. Try again in a minute.";
    } catch { status.textContent = "Couldn’t reach the server. Try again."; }
    send.disabled = false;
  };
}
