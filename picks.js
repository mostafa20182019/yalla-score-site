// «حاسبة الترتيب»: a copy of the reader's picks on our side (2026-12-27).
//
// The owner, three times in December: «دخلت على التوقعات لقيتها مش موجودة».
// The picks lived ONLY in the browser's localStorage, and a browser can empty
// that without a word (site data cleared, the phone short of room, an app's
// storage reset). Nothing in the page deletes them - so no fix inside the page
// can bring them back. This is the fix outside it: every change is also sent
// here, under a random number that names the BROWSER and nothing else, and a
// page that opens with nothing saved asks for the copy first.
//
//   POST /picks/save  {id?, slug, picks: {match: "h"|"d"|"a"}, past: {match: [pick, ms]}}
//   POST /picks/load  {id?, slug}
//
// The number rides in a cookie the page's script cannot read (HttpOnly, sent
// to /picks only, so no page request carries it and no cache varies on it)
// and the page keeps a second copy of it (localStorage + IndexedDB): the copy
// is found as long as ANY of the three survives. No name, no address, no IP
// is stored - a number, a league, the picks.

const ORIGIN = "https://elgoon.com";
const MAX_BODY = 32768;
export const MAX_PICKS = 420;                 // a 20-club season is 380 matches
const ID = /^[A-Za-z0-9_-]{22}$/;
const SLUG = /^[a-z0-9-]{1,40}$/;
const KEY = /^[A-Za-z0-9-]{1,24}$/;
const COOKIE = "ec";
const YEAR = 34560000;                        // 400 days, the longest a browser keeps

const SCHEMA =
  "CREATE TABLE IF NOT EXISTS calc_picks (id TEXT NOT NULL, slug TEXT NOT NULL, " +
  "picks TEXT NOT NULL, past TEXT NOT NULL, ts INTEGER NOT NULL, PRIMARY KEY (id, slug))";
let ready = false;
async function ensure(env) {
  if (ready) return;
  await env.DB.prepare(SCHEMA).run();
  ready = true;
}

function reply(body, status = 200, id = "") {
  const headers = { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" };
  if (id) headers["set-cookie"] = `${COOKIE}=${id}; Path=/picks; Max-Age=${YEAR}; Secure; HttpOnly; SameSite=Lax`;
  return new Response(JSON.stringify(body), { status, headers });
}

export function newId() {
  const b = new Uint8Array(16);
  crypto.getRandomValues(b);
  let s = "";
  for (const x of b) s += String.fromCharCode(x);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function cookieId(request) {
  const c = request.headers.get("cookie") || "";
  for (const part of c.split(";")) {
    const i = part.indexOf("=");
    if (i > 0 && part.slice(0, i).trim() === COOKIE) {
      const v = part.slice(i + 1).trim();
      return ID.test(v) ? v : "";
    }
  }
  return "";
}

// only what the page itself could have written: a match key and h / d / a
export function cleanPicks(o) {
  const out = {};
  if (!o || typeof o !== "object" || Array.isArray(o)) return out;
  let n = 0;
  for (const k of Object.keys(o)) {
    if (n >= MAX_PICKS) break;
    if (KEY.test(k) && (o[k] === "h" || o[k] === "d" || o[k] === "a")) { out[k] = o[k]; n++; }
  }
  return out;
}

export function cleanPast(o) {
  const out = {};
  if (!o || typeof o !== "object" || Array.isArray(o)) return out;
  let n = 0;
  for (const k of Object.keys(o)) {
    if (n >= MAX_PICKS) break;
    const p = o[k];
    if (!KEY.test(k) || !Array.isArray(p)) continue;
    const t = Number(p[1]);
    if ((p[0] === "h" || p[0] === "d" || p[0] === "a") && Number.isFinite(t) && t > 0) {
      out[k] = [p[0], Math.floor(t)]; n++;
    }
  }
  return out;
}

async function readJson(request) {
  const text = await request.text();
  if (text.length > MAX_BODY) return null;
  try { return JSON.parse(text); } catch (e) { return null; }
}

function parse(s) { try { return JSON.parse(s) || {}; } catch (e) { return {}; } }

export async function picksApi(request, env, url) {
  if (request.method !== "POST") return reply({ error: "POST only" }, 405);
  if ((request.headers.get("Origin") || "") !== ORIGIN) return reply({ error: "forbidden" }, 403);
  if (!env.DB) return reply({ error: "store unavailable" }, 503);
  const body = await readJson(request);
  if (!body || typeof body !== "object") return reply({ error: "bad json" }, 400);
  if (!SLUG.test(String(body.slug || ""))) return reply({ error: "bad league" }, 400);
  // the cookie first; the page's own copy of the number when the cookie is gone
  let id = cookieId(request) || (ID.test(String(body.id || "")) ? String(body.id) : "");
  try {
    await ensure(env);
    if (url.pathname === "/picks/load") {
      // a browser we have never given a number: nothing to look for, no read
      if (!id) return reply({ ok: true, known: false, picks: {}, past: {} });
      const row = await env.DB.prepare("/*calc_load*/ SELECT picks, past, ts FROM calc_picks WHERE id = ? AND slug = ?")
        .bind(id, body.slug).first();
      if (!row) return reply({ ok: true, known: true, id, picks: {}, past: {} }, 200, id);
      return reply({ ok: true, known: true, id, ts: row.ts,
        picks: cleanPicks(parse(row.picks)), past: cleanPast(parse(row.past)) }, 200, id);
    }
    if (url.pathname === "/picks/save") {
      const picks = cleanPicks(body.picks), past = cleanPast(body.past);
      const empty = !Object.keys(picks).length && !Object.keys(past).length;
      // nothing to keep and no number yet: no row, no number
      if (!id && empty) return reply({ ok: true });
      if (!id) id = newId();
      await env.DB.prepare(
        "/*calc_save*/ INSERT INTO calc_picks (id, slug, picks, past, ts) VALUES (?, ?, ?, ?, ?) " +
        "ON CONFLICT(id, slug) DO UPDATE SET picks = excluded.picks, past = excluded.past, ts = excluded.ts"
      ).bind(id, body.slug, JSON.stringify(picks), JSON.stringify(past), Math.floor(Date.now() / 1000)).run();
      return reply({ ok: true, id }, 200, id);
    }
  } catch (e) {
    // a D1 quota wall: say so, never a bare 500 page - the page keeps working
    // from the browser's own copy
    console.log("picks store failed:", e && e.message);
    return reply({ error: "store unavailable" }, 503);
  }
  return reply({ error: "no such route" }, 404);
}
