// The calculator's picks and their copy on our side (picks.js), end to end:
// the page's REAL script runs against a small fake browser, its requests go to
// the REAL Worker module over a fake D1, and the browser's storage is then
// emptied the ways a phone empties it. Run: node tests/test_calc_cloud.mjs
import fs from "node:fs";
import vm from "node:vm";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { picksApi, cleanPicks, cleanPast, cookieId, newId, MAX_PICKS } from "../picks.js";

const here = path.dirname(fileURLToPath(import.meta.url));
const html = fs.readFileSync(path.join(here, "..", "site_src", "snippets", "calc_js.html"), "utf8");
const SCRIPT = /<script>([\s\S]*)<\/script>/.exec(html)[1];
const worker = fs.readFileSync(path.join(here, "..", "worker.js"), "utf8");
const privacy = fs.readFileSync(path.join(here, "..", "site_src", "templates", "privacy.html"), "utf8");

let fails = 0;
const ck = (name, ok, extra = "") => { console.log((ok ? "  ok   " : "  FAIL ") + name + (ok || !extra ? "" : "  [" + extra + "]")); if (!ok) fails++; };
const tick = (ms = 30) => new Promise(r => setTimeout(r, ms));

// ---- a fake D1 holding calc_picks ----
function fakeDB() {
  const rows = new Map(); let writes = 0, reads = 0, down = false;
  return {
    rows, writes: () => writes, reads: () => reads, setDown(v) { down = v; },
    prepare(sql) {
      let a = [];
      const st = {
        bind(...x) { a = x; return st; },
        async run() {
          if (down) throw new Error("D1 quota");
          if (/INSERT INTO calc_picks/.test(sql)) { writes++; rows.set(a[0] + "|" + a[1], { picks: a[2], past: a[3], ts: a[4] }); }
          return {};
        },
        async first() { if (down) throw new Error("D1 quota"); reads++; return rows.get(a[0] + "|" + a[1]) || null; },
      };
      return st;
    },
  };
}

// ---- a fake browser: one "profile" = storage + cookie + IndexedDB ----
class El {
  constructor(tag = "div", id = "") { this.tag = tag; this.id = id; this.children = []; this.attrs = {}; this.ls = {}; this.className = ""; this.hidden = false; this.parentNode = null; this._t = ""; this.classList = { add() {}, remove() {}, toggle() {} }; this.style = {}; }
  set textContent(v) { this.children = []; this._t = String(v); }
  get textContent() { return this._t + this.children.map(c => c.textContent).join(""); }
  appendChild(c) { c.parentNode = this; this.children.push(c); return c; }
  insertBefore(c, ref) { c.parentNode = this; const i = this.children.indexOf(ref); this.children.splice(i < 0 ? this.children.length : i, 0, c); return c; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  addEventListener(e, f) { (this.ls[e] = this.ls[e] || []).push(f); }
  click() { (this.ls.click || []).forEach(f => f({})); }
  querySelector(sel) { return this.find(e => sel[0] === "." && (" " + e.className + " ").includes(" " + sel.slice(1) + " ")) || (sel === ".calc-cloud" ? null : new El()); }
  find(f) { for (const c of this.children) { if (f(c)) return c; const d = c.find ? c.find(f) : null; if (d) return d; } return null; }
  all(f, out = []) { for (const c of this.children) { if (f(c)) out.push(c); if (c.all) c.all(f, out); } return out; }
  scrollIntoView() {}
}
function store(init) {
  const m = new Map(Object.entries(init || {}));
  return { m, getItem: k => (m.has(k) ? m.get(k) : null), setItem: (k, v) => { m.set(k, String(v)); }, removeItem: k => { m.delete(k); },
    get length() { return m.size; }, clear() { m.clear(); } };
}
function profile() { return { local: store(), session: store(), cookie: "", idb: new Map() }; }

const FUTURE = Math.floor(Date.now() / 1000) + 86400;
const DATA = () => ({
  teams: ["أ", "ب", "ج", "د", "هـ", "و"].map((n, i) => ({ n, c: "", p: 5, w: 3, d: 1, l: 1, gf: 9, ga: 5, pts: 20 - i })),
  rounds: [{ r: 17, m: [["m1", 0, 1, "الأحد", FUTURE], ["m2", 2, 3, "الأحد", FUTURE], ["m3", 4, 5, "الأحد", FUTURE]] },
           { r: 18, m: [["m4", 0, 2, "السبت", FUTURE + 7 * 86400]] }],
  done: [["old1", 16, "أ", "ب", "", "", 2, 1], ["old2", 16, "ج", "د", "", "", 0, 0]],
});

// open the calculator page in a profile; requests go to the Worker module
function open(pf, env, opt = {}) {
  const ids = {}, sent = [];
  const root = new El("div", "calc"); root.attrs["data-slug"] = "england";
  const src = new El("script", "calcData"); src._t = JSON.stringify(opt.data || DATA());
  const bar = new El("p"); const wrap = new El("div"); wrap.appendChild(bar); const page = new El("main");
  const get = id => {
    if (id === "calc") return root;
    if (id === "calcData") return src;
    if (!ids[id]) { ids[id] = new El("div", id); (id === "calcCount" ? bar : page).appendChild(ids[id]); }
    return ids[id];
  };
  let reloaded = 0;
  const timers = [];
  const ctx = {
    document: { getElementById: get, createElement: t => new El(t), createTextNode: t => { const e = new El("#text"); e._t = String(t); return e; }, title: "t" },
    location: { hash: opt.hash || "", search: "", origin: "https://elgoon.com", pathname: "/calc/england", host: "elgoon.com", reload() { reloaded++; } },
    navigator: { userAgent: "Mozilla/5.0 (Linux; Android 14) Chrome/131", storage: { persist() { ctx.__persist = (ctx.__persist || 0) + 1; return Promise.resolve(true); } } },
    localStorage: pf.local, sessionStorage: pf.session,
    indexedDB: { open() {
      const rq = {};
      const db = { transaction() { return { objectStore() { return {
        get(k) { const g = {}; setTimeout(() => { g.result = pf.idb.get(k); g.onsuccess && g.onsuccess(); }, 0); return g; },
        put(v, k) { pf.idb.set(k, v); return {}; } }; } }; } };
      setTimeout(() => { rq.result = db; rq.onsuccess && rq.onsuccess(); }, 0);
      return rq;
    } },
    // the debounce is real code; only its length is cut for the test
    setTimeout: (f, ms) => { const t = setTimeout(f, ms >= 1000 ? 5 : ms); timers.push(t); return t; },
    clearTimeout, JSON, Math, Date, Object, String, Number, Array, RegExp, encodeURIComponent, console,
    fetch: async (p, init) => {
      sent.push([p, JSON.parse(init.body)]);
      if (opt.offline) throw new Error("offline");
      const h = new Headers({ Origin: "https://elgoon.com", "content-type": "application/json" });
      if (pf.cookie) h.set("cookie", "ec=" + pf.cookie);
      const r = await picksApi(new Request("https://elgoon.com" + p, { method: "POST", headers: h, body: init.body }), env, new URL("https://elgoon.com" + p));
      const sc = r.headers.get("set-cookie");
      if (sc) pf.cookie = /^ec=([^;]+)/.exec(sc)[1];
      return r;
    },
  };
  ctx.alert = t => { ctx.__alert = t; };
  ctx.window = { addEventListener() {}, matchMedia: () => ({ matches: false }), fetch: ctx.fetch };
  vm.runInNewContext(SCRIPT, ctx);
  const btns = () => get("calcMatches").all(e => e.tag === "button");
  return { sent, reloaded: () => reloaded, btns, note: () => get("calcResN").textContent, bar: () => wrap.textContent,
    tap(i) { btns()[i].click(); }, picked: () => btns().filter(b => b.attrs["aria-pressed"] === "true").length,
    persist: () => ctx.__persist || 0, alerted: () => ctx.__alert || "", five() { for (let i = 0; i < 5; i++) get("calcCount").click(); } };
}
const picksOf = pf => JSON.parse(pf.local.getItem("elgoonCalc:england") || "{}");
const row = (env, pf) => { const r = env.DB.rows.get(pf.cookie + "|england"); return r ? JSON.parse(r.picks) : null; };

console.log("1. a pick goes to the browser AND to our copy");
let env = { DB: fakeDB() }, pf = profile();
let pg = open(pf, env); await tick();
ck("a browser that never picked: one question, no number yet, no write", pg.sent.length === 1 && pg.sent[0][0] === "/picks/load" && !pf.cookie && env.DB.writes() === 0 && env.DB.reads() === 0);
ck("and the box says this browser never saved a pick", /لم يُحفظ منه اختيار/.test(pg.note()), pg.note());
pg.tap(0); pg.tap(4); pg.tap(8); await tick(60);
ck("three taps: three picks in the browser", JSON.stringify(picksOf(pf)) === '{"m1":"h","m2":"d","m3":"a"}', pf.local.getItem("elgoonCalc:england"));
ck("ONE write for the three taps (the wait gathers them), the same picks in the copy",
   env.DB.writes() === 1 && JSON.stringify(row(env, pf)) === '{"m1":"h","m2":"d","m3":"a"}', String(env.DB.writes()));
ck("the browser now holds its number three ways: cookie, localStorage, IndexedDB",
   /^[A-Za-z0-9_-]{22}$/.test(pf.cookie) && pf.local.getItem("elgoonCalcId") === pf.cookie && pf.idb.get("id") === pf.cookie);
ck("the browser was asked to keep this site's storage", pg.persist() === 1, String(pg.persist()));
pg = open(pf, env); await tick(60);
ck("opening again with the same picks: nothing asked, nothing written", pg.sent.length === 0 && env.DB.writes() === 1, JSON.stringify(pg.sent));

pg.five(); await tick(60);
ck("five taps on the count line: the box says the copy holds the three picks", /النسخة عندنا: مفتوحة 3 · منتهية 0/.test(pg.alerted()), pg.alerted());
console.log("2. the browser empties its storage - the cookie still knows the number");
const id = pf.cookie;
pf.local.clear(); pf.session.clear(); pf.idb.clear();
pg = open(pf, env); await tick(60);
ck("the page asks for the copy, puts the three picks back and draws itself again",
   pg.reloaded() === 1 && JSON.stringify(picksOf(pf)) === '{"m1":"h","m2":"d","m3":"a"}', pf.local.getItem("elgoonCalc:england") + " r" + pg.reloaded());
pg = open(pf, env); await tick(60);
ck("after that: the three picks are ticked, and the page says they were brought back", pg.picked() === 3 && /استرجعنا اختياراتك/.test(pg.bar()), pg.picked() + " " + pg.bar());
ck("no second reload, no question asked twice", pg.reloaded() === 0 && !pg.sent.some(x => x[0] === "/picks/load"));
pg = open(pf, env); await tick(60);
ck("and the line is said once only", !/استرجعنا/.test(pg.bar()));

console.log("3. cookies cleared too - IndexedDB alone is enough");
pf.local.clear(); pf.session.clear(); pf.cookie = "";
pg = open(pf, env); await tick(80);
ck("the number comes from IndexedDB, the picks come back", pg.reloaded() === 1 && Object.keys(picksOf(pf)).length === 3 && pf.cookie === id, pf.cookie);

console.log("4. only localStorage survives (cookie + IndexedDB gone): nothing was lost anyway");
pf.session.clear(); pf.cookie = ""; pf.idb.clear();
pg = open(pf, env); await tick(60);
ck("the picks are there and the cookie is given back on the next save", pg.picked() === 3);

console.log("5. the copy never loses to an emptied browser");
pf.local.clear(); pf.session.clear(); pf.idb.clear(); pf.cookie = id;
pg = open(pf, env, { offline: true }); await tick(60);
pg.tap(3); await tick(60);
ck("no answer from us: the tap is kept in the browser but NOT written over the copy",
   JSON.stringify(picksOf(pf)) === '{"m2":"h"}' && !pg.sent.some(x => x[0] === "/picks/save") && JSON.stringify(row(env, pf)) === '{"m1":"h","m2":"d","m3":"a"}', JSON.stringify(pg.sent.map(x => x[0])));
pg = open(pf, env); await tick(60);
ck("the next opening asks BEFORE it writes: his one tap wins its match, the copy fills the other two",
   pg.reloaded() === 1 && JSON.stringify(picksOf(pf)) === '{"m2":"h","m1":"h","m3":"a"}', JSON.stringify(picksOf(pf)));
pg = open(pf, env); await tick(60);
ck("and the copy then holds the three, with his change", JSON.stringify(row(env, pf)) === '{"m2":"h","m1":"h","m3":"a"}', JSON.stringify(row(env, pf)));
env.DB.setDown(true); pf.local.clear(); pf.session.clear();
pg = open(pf, env); await tick(60); pg.tap(4); await tick(60);
ck("our store is down (503): the page works from the browser, the copy is untouched", pg.picked() === 1 && !pg.sent.some(x => x[0] === "/picks/save"));
env.DB.setDown(false); pf.local.clear(); pf.session.clear();
pg = open(pf, env); pg.tap(8); pg.tap(7); await tick(80);
ck("a tap made while the copy was on its way is kept, and the copy fills the rest",
   picksOf(pf).m3 === "d" && picksOf(pf).m1 === "h" && Object.keys(picksOf(pf)).length === 3, JSON.stringify(picksOf(pf)));

console.log("6. a pick whose match kicked off while the browser was empty");
pg = open(pf, env); await tick(60);
const d2 = DATA(); d2.rounds[0].m.shift(); d2.done.push(["m1", 17, "أ", "ب", "", "", 1, 0]);
pf.local.clear(); pf.session.clear();
pg = open(pf, env, { data: d2 }); await tick(60);
pg = open(pf, env, { data: d2 }); await tick(60);
const past = JSON.parse(pf.local.getItem("elgoonCalc:england:past") || "{}");
ck("brought back from the copy, m1 has ended: it is in «نتيجة توقعاتك», not lost", past.m1 && past.m1[0] === "h" && /توقعك صحيح|أصبت/.test(pg.note()), JSON.stringify(past) + pg.note());

console.log("7. another browser, another number");
const pf2 = profile();
pg = open(pf2, env); await tick(60);
ck("a second browser sees none of the first one's picks", pg.picked() === 0 && !pf2.cookie);

console.log("8. the Worker's own checks");
const call = async (p, body, h = {}) => picksApi(new Request("https://elgoon.com" + p, { method: "POST", headers: { Origin: "https://elgoon.com", ...h }, body: JSON.stringify(body) }), env, new URL("https://elgoon.com" + p));
ck("another site's page cannot read or write", (await call("/picks/load", { slug: "england" }, { Origin: "https://evil.example" })).status === 403);
ck("GET is refused", (await picksApi(new Request("https://elgoon.com/picks/load"), env, new URL("https://elgoon.com/picks/load"))).status === 405);
ck("a league name that is not a slug is refused", (await call("/picks/save", { slug: "../x", picks: { a: "h" } })).status === 400);
ck("only a match key and h / d / a are kept", JSON.stringify(cleanPicks({ m1: "h", "<b>": "h", m2: "x", m3: ["h"], m4: "d" })) === '{"m1":"h","m4":"d"}');
ck("a finished pick keeps its pick and its time, nothing else", JSON.stringify(cleanPast({ m1: ["a", 5.9, "x"], m2: "a", m3: ["q", 1] })) === '{"m1":["a",5]}');
const big = {}; for (let i = 0; i < 900; i++) big["k" + i] = "h";
ck("a flood of keys is cut", Object.keys(cleanPicks(big)).length === MAX_PICKS);
ck("a forged cookie is not a number", cookieId(new Request("https://x/", { headers: { cookie: "ec=<script>; a=b" } })) === "" && cookieId(new Request("https://x/", { headers: { cookie: "a=b; ec=" + id } })) === id);
ck("a new number is 22 safe characters, never the same twice", /^[A-Za-z0-9_-]{22}$/.test(newId()) && newId() !== newId());
const w0 = env.DB.writes();
const r0 = await call("/picks/save", { slug: "england", picks: {}, past: {} });
ck("nothing to keep and no number: no row, no cookie", env.DB.writes() === w0 && !r0.headers.get("set-cookie"));
const r1 = await call("/picks/save", { slug: "england", picks: { m1: "h" } });
ck("the cookie is unreadable by scripts, sent to /picks only, kept 400 days",
   /HttpOnly/.test(r1.headers.get("set-cookie")) && /Path=\/picks;/.test(r1.headers.get("set-cookie")) && /Secure/.test(r1.headers.get("set-cookie")) && /Max-Age=34560000/.test(r1.headers.get("set-cookie")));
ck("answers are never cached", r1.headers.get("cache-control") === "no-store");

console.log("9. wiring");
ck("the five-tap box asks our copy now and prints what it holds", /النسخة عندنا: مفتوحة /.test(SCRIPT) && /لا رد من السيرفر/.test(SCRIPT));
ck("the Worker routes /picks/save and /picks/load to picks.js", /import \{ picksApi \} from "\.\/picks\.js"/.test(worker) && /"\/picks\/save" \|\| url\.pathname === "\/picks\/load"/.test(worker));
ck("the privacy page says the picks have a copy on our side, under a random number", /نحتفظ بنسخة منها عندنا/.test(privacy) && /رقم عشوائي/.test(privacy));
ck("a page that opened empty writes only after the copy answered", /cloudOK=!!\(RAW\[0\]\|\|RAW\[1\]\)/.test(SCRIPT) && /if\(!cloudOK\|\|shared/.test(SCRIPT));

console.log();
console.log(fails ? fails + " FAILED" : "ALL OK");
process.exit(fails ? 1 : 0);
