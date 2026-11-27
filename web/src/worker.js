// Serves the page and stores anonymous data in D1.
//
//   POST /api/log         search events from the page (same origin only)
//   POST /api/contribute  example searches written by a visitor's own AI, scrubbed before storage
//   POST /api/removal     a visitor asks us to delete something they typed (same origin only)
//
// There is no read endpoint. The data can only be read by the Cloudflare account owner (wrangler d1).
// IP addresses are used in memory as a rate-limit key and are never stored.

const LOG_KINDS = new Set(["open", "type", "accept", "submit", "error"]);
const MAX_BODY = 64 * 1024;
const LANGS = new Set(["english", "hinglish", "hindi", "marathi", "gujarati", "punjabi", "bengali", "tamil", "telugu",
  "kannada", "malayalam", "odia", "assamese", "urdu", "mixed", "other"]);
const KINDS = new Set(["typo", "regional", "mixed", "shorthand", "normal"]);

const str = (v, n) => (v == null ? null : String(v).slice(0, n));
const num = v => (typeof v === "number" && Number.isFinite(v) ? v : null);
const json = (obj, status = 200, extra = {}) =>
  new Response(JSON.stringify(obj), { status, headers: { "content-type": "application/json; charset=utf-8", "x-content-type-options": "nosniff", "cache-control": "no-store", ...extra } });

// Lines that could carry personal data are rejected outright, never "cleaned" and kept.
const PII = [
  /[\w.+-]+@[\w-]+\.[\w.]+/,                 // email
  /@\w/,                                      // handles
  /(https?:\/\/|www\.|\.com\b|\.in\b|\.org\b)/i,
  /(\d[\s-]?){7,}/,                           // phone, card, account, id numbers (7+ digits)
  /\b\d{6}\b(?!\s*(rs|₹|rupees|inr))/i,       // pin codes
  /\b(my name|naam|address|pata|flat|house no|street|road|nagar|colony|sector|aadhaar|pan card|password|otp|upi|ifsc)\b/i,
];
// Letters of any script, digits, spaces and light punctuation. No markup, no control characters.
const ALLOWED = /^[\p{L}\p{M}\p{N} .,'’"?!&+\-/₹%()]+$/u;

function cleanLine(raw) {
  if (typeof raw !== "string") return null;
  const t = raw.normalize("NFC").replace(/\s+/g, " ").trim();
  if (t.length < 3 || t.length > 120) return null;
  if (!ALLOWED.test(t)) return null;
  if (PII.some(re => re.test(t))) return null;
  return t;
}

function sameOrigin(req, url) {
  // browsers always send Origin on POST (fetch and sendBeacon); scripts without it are refused
  return req.headers.get("origin") === url.origin;
}

async function limited(limiter, key) {
  if (!limiter) return false;                 // binding missing (local dev): no limit
  try { return !(await limiter.limit({ key })).success; } catch (e) { console.error("ratelimit", String(e)); return false; }
}

async function readJson(req) {
  const len = Number(req.headers.get("content-length") || 0);
  if (len > MAX_BODY) return null;
  const text = await req.text();
  if (text.length > MAX_BODY) return null;
  try { return JSON.parse(text); } catch { return null; }
}

async function handleLog(req, env, url) {
  if (!sameOrigin(req, url)) return new Response("forbidden", { status: 403 });
  const ip = req.headers.get("cf-connecting-ip") || "local";
  if (await limited(env.RL, ip)) return new Response("slow down", { status: 429 });
  const body = await readJson(req);
  const sid = str(body && body.sid, 64);
  const events = Array.isArray(body && body.events) ? body.events.slice(0, 100) : [];
  if (!sid || !/^[\w-]{8,64}$/.test(sid) || !events.length) return new Response("bad request", { status: 400 });
  const country = str(req.cf && req.cf.country, 4);
  const now = new Date().toISOString();
  const stmt = env.DB.prepare(
    `INSERT INTO events (ts, sid, seq, t_client, kind, text, ghost, product_id, title, locked, commit_at, words, ms, device, lang, country, found, unknown)
     VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, ?11, ?12, ?13, ?14, ?15, ?16, ?17, ?18)`);
  const rows = events.filter(e => e && LOG_KINDS.has(e.k)).map(e => stmt.bind(
    now, sid, num(e.seq), num(e.t), e.k, str(e.text, 300), str(e.ghost, 60), str(e.pid, 16), str(e.title, 120),
    e.locked ? 1 : 0, num(e.at), num(e.n), num(e.ms), e.device === "mobile" || e.device === "desktop" ? e.device : null,
    str(e.lang, 16), country, e.found == null ? null : (e.found ? 1 : 0),
    str(Array.isArray(e.unknown) ? e.unknown.join(" ") : e.unknown, 200)));
  if (rows.length) await env.DB.batch(rows);
  return new Response(null, { status: 204 });
}

async function handleContribute(req, env, url) {
  // Open to other origins (AI agents call it directly), so it is rate limited and strictly validated.
  const ip = req.headers.get("cf-connecting-ip") || "local";
  if (await limited(env.RL_CONTRIB, ip)) return json({ ok: false, error: "rate limited, try again in a minute" }, 429, CORS);
  // global backstop (the per-IP limiter is approximate): at most 600 stored lines per minute overall
  const since = new Date(Date.now() - 60_000).toISOString();
  const recent = await env.DB.prepare("SELECT count(*) AS n FROM contributions WHERE ts > ?1").bind(since).first("n");
  if (recent > 600) return json({ ok: false, error: "busy, try again in a minute" }, 429, CORS);
  const body = await readJson(req);
  if (!body || typeof body !== "object") return json({ ok: false, error: "send JSON: {\"lines\": [...]}" }, 400, CORS);
  if (body.consent !== true) return json({ ok: false, error: "set \"consent\": true (the person agreed to share these invented examples)" }, 400, CORS);
  const items = Array.isArray(body.lines) ? body.lines.slice(0, 60) : [];
  const model = str(typeof body.model === "string" ? body.model.replace(/[^\w .:-]/g, "") : null, 40);
  const region = str(typeof body.region === "string" ? body.region.replace(/[^\p{L} -]/gu, "") : null, 30);
  const batch = crypto.randomUUID();
  const country = str(req.cf && req.cf.country, 4);
  const now = new Date().toISOString();
  const seen = new Set();
  const stmt = env.DB.prepare(
    `INSERT INTO contributions (ts, batch, source, model, region, lang, kind, text, country)
     VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9)`);
  const rows = [];
  let rejected = 0;
  for (const it of items) {
    const raw = typeof it === "string" ? it : it && it.text;
    const text = cleanLine(raw);
    if (!text || seen.has(text.toLowerCase())) { rejected++; continue; }
    seen.add(text.toLowerCase());
    const lang = typeof it === "object" && LANGS.has(String(it.lang).toLowerCase()) ? String(it.lang).toLowerCase() : null;
    const kind = typeof it === "object" && KINDS.has(String(it.kind).toLowerCase()) ? String(it.kind).toLowerCase() : null;
    rows.push(stmt.bind(now, batch, body.source === "paste" ? "paste" : "api", model, region, lang, kind, text, country));
  }
  if (!rows.length) return json({ ok: false, saved: 0, rejected, error: "no usable lines (3-120 chars, no personal details, no links or long numbers)" }, 422, CORS);
  await env.DB.batch(rows);
  return json({ ok: true, saved: rows.length, rejected }, 200, CORS);
}

async function handleRemoval(req, env, url) {
  if (!sameOrigin(req, url)) return json({ ok: false, error: "forbidden" }, 403);
  const ip = req.headers.get("cf-connecting-ip") || "local";
  if (await limited(env.RL_CONTRIB, ip)) return json({ ok: false, error: "too many requests, try again in a minute" }, 429);
  const body = await readJson(req);
  const text = typeof body?.text === "string" ? body.text.replace(/[\u0000-\u001f]/g, " ").trim().slice(0, 500) : "";
  const when = typeof body?.when === "string" ? body.when.replace(/[\u0000-\u001f]/g, " ").trim().slice(0, 80) : "";
  const contact = typeof body?.contact === "string" ? body.contact.replace(/[\u0000-\u001f]/g, " ").trim().slice(0, 120) : "";
  if (text.length < 2) return json({ ok: false, error: "tell us the text you typed" }, 400);
  await env.DB.prepare("INSERT INTO removal_requests (ts, text, when_hint, contact, status) VALUES (?1, ?2, ?3, ?4, 'open')")
    .bind(new Date().toISOString(), text, when || null, contact || null).run();
  return json({ ok: true });
}

const CORS = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "POST, OPTIONS",
  "access-control-allow-headers": "content-type",
  "access-control-max-age": "86400",
};

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    try {
      if (url.pathname === "/api/log") {
        if (req.method !== "POST") return new Response("method not allowed", { status: 405, headers: { allow: "POST" } });
        return await handleLog(req, env, url);
      }
      if (url.pathname === "/api/contribute") {
        if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
        if (req.method !== "POST") return json({ ok: false, error: "POST JSON here. See the prompt on the home page." }, 405, { ...CORS, allow: "POST" });
        return await handleContribute(req, env, url);
      }
      if (url.pathname === "/api/removal") {
        if (req.method !== "POST") return json({ ok: false, error: "method not allowed" }, 405, { allow: "POST" });
        return await handleRemoval(req, env, url);
      }
      if (url.pathname.startsWith("/api/")) return new Response("not found", { status: 404 });
    } catch (e) {
      return new Response("server error", { status: 500 });   // never echo internals
    }
    return env.ASSETS.fetch(req);
  },
};
