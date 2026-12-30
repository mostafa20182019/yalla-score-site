// «نتيجة توقعاتك» reads a final score from the live feed (2026-12-30, the
// owner: «ماتش بيخلص ومبيظهرش فيها غير بعد اكتر من نص ساعة»). The page's REAL
// script runs against a small fake browser; /live.json is a list the test
// holds. Run: node tests/test_calc_live_result.mjs
import fs from "node:fs";
import vm from "node:vm";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const html = fs.readFileSync(path.join(here, "..", "site_src", "snippets", "calc_js.html"), "utf8");
const SCRIPT = /<script>([\s\S]*)<\/script>/.exec(html)[1];
const tpl = fs.readFileSync(path.join(here, "..", "site_src", "templates", "calc.html"), "utf8");

let fails = 0;
const ck = (name, ok, extra = "") => { console.log((ok ? "  ok   " : "  FAIL ") + name + (ok || !extra ? "" : "  [" + extra + "]")); if (!ok) fails++; };
const tick = (ms = 40) => new Promise(r => setTimeout(r, ms));

class El {
  constructor(tag = "div", id = "") { this.tag = tag; this.id = id; this.children = []; this.attrs = {}; this.ls = {}; this.className = ""; this.hidden = false; this.parentNode = null; this._t = ""; this.style = {}; this.classList = { add() {}, remove() {}, toggle() {} }; }
  set textContent(v) { this.children = []; this._t = String(v); }
  get textContent() { return this._t + this.children.map(c => c.textContent).join(""); }
  appendChild(c) { c.parentNode = this; this.children.push(c); return c; }
  removeChild(c) { this.children = this.children.filter(x => x !== c); c.parentNode = null; return c; }
  insertBefore(c, ref) { c.parentNode = this; const i = this.children.indexOf(ref); this.children.splice(i < 0 ? this.children.length : i, 0, c); return c; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  addEventListener(e, f) { (this.ls[e] = this.ls[e] || []).push(f); }
  click() { (this.ls.click || []).forEach(f => f({})); }
  querySelector(sel) { return this.find(e => sel[0] === "." && (" " + e.className + " ").includes(" " + sel.slice(1) + " ")); }
  find(f) { for (const c of this.children) { if (f(c)) return c; const d = c.find ? c.find(f) : null; if (d) return d; } return null; }
  all(f, out = []) { for (const c of this.children) { if (f(c)) out.push(c); if (c.all) c.all(f, out); } return out; }
  scrollIntoView() {}
}
function store(init) {
  const m = new Map(Object.entries(init || {}));
  return { m, getItem: k => (m.has(k) ? m.get(k) : null), setItem: (k, v) => { m.set(k, String(v)); }, removeItem: k => { m.delete(k); },
    get length() { return m.size; }, clear() { m.clear(); } };
}

const FUTURE = Math.floor(Date.now() / 1000) + 86400;
const DATA = (near, done) => ({
  teams: ["أ", "ب", "ج", "د", "هـ", "و"].map((n, i) => ({ n, c: "", p: 5, w: 3, d: 1, l: 1, gf: 9, ga: 5, pts: 20 - i })),
  rounds: [{ r: 19, m: [["m1", 0, 1, "الأحد", FUTURE], ["m2", 2, 3, "الأحد", FUTURE], ["m3", 4, 5, "الأحد", FUTURE]] }],
  done: done || [], near: near || [],
});
// the two matches of round 18 the reader picked: gone from the list, no final score in the build
const NEAR = [["k1", 18, "هال سيتي", "ليدز يونايتد", "", ""], ["k2", 18, "توتنهام هوتسبر", "برايتون", "", ""]];
const PAST = () => ({ "elgoonCalc:england:past": JSON.stringify({ k1: ["a", Date.now()], k2: ["a", Date.now()] }) });

function open(opt) {
  const ids = {}, asked = [];
  const root = new El("div", "calc"); root.attrs["data-slug"] = "england";
  if (opt.cid !== null) root.attrs["data-cid"] = String(opt.cid === undefined ? 7 : opt.cid);
  const src = new El("script", "calcData"); src._t = JSON.stringify(opt.data);
  const page = new El("main");
  const get = id => {
    if (id === "calc") return root;
    if (id === "calcData") return src;
    if (!ids[id]) { ids[id] = new El("div", id); (id.indexOf("calcRes") === 0 && id !== "calcRes" || id === "calcShotR" ? get("calcRes") : page).appendChild(ids[id]); }
    return ids[id];
  };
  const doc = { getElementById: get, createElement: t => new El(t), createTextNode: t => { const e = new El("#text"); e._t = String(t); return e; }, title: "t", hidden: !!opt.hidden };
  const ctx = {
    document: doc,
    location: { hash: "", search: "", origin: "https://elgoon.com", pathname: "/calc/england", host: "elgoon.com", reload() {} },
    navigator: { userAgent: "Mozilla/5.0 (Linux; Android 14) Chrome/131" },
    localStorage: store(opt.local), sessionStorage: store(),
    setTimeout: (f, ms) => setTimeout(f, ms >= 1000 ? 15 : ms),
    clearTimeout, JSON, Math, Date, Object, String, Number, Array, RegExp, encodeURIComponent, console,
    fetch: async (p, init) => {
      asked.push(p);
      if (p !== "/live.json") return { ok: true, json: async () => ({ ok: true, known: false }) };
      if (opt.feed === "down") throw new Error("offline");
      const games = typeof opt.feed === "function" ? opt.feed(asked.filter(x => x === "/live.json").length) : opt.feed;
      return { ok: true, json: async () => ({ ok: true, games }) };
    },
  };
  ctx.window = { addEventListener() {}, matchMedia: () => ({ matches: false }) };
  vm.runInNewContext(SCRIPT, ctx);
  return { asked, live: () => asked.filter(x => x === "/live.json").length, doc,
    title: () => get("calcResT").textContent, note: () => get("calcResN").textContent, list: () => get("calcResL").textContent,
    rows: () => get("calcResL").children.length, shown: () => !get("calcRes").hidden };
}
const G = (h, a, hs, as_, live = false, c = 7) => ({ id: 1, h, a, hs, as: as_, live, min: "", gt: 0, hf: 0, c, d: "2026-12-29" });

console.log("1. the page names the competition for the feed");
ck("1 the calculator root carries the competition's live id", /id="calc"[^>]*data-cid="\{\{ cid \}\}"/.test(tpl));

console.log("2. two picks wait; the feed says both ended");
let p = open({ data: DATA(NEAR), local: PAST(), feed: [G("هال سيتي", "ليدز يونايتد", 0, 5), G("توتنهام هوتسبر", "برايتون", 1, 1)] });
await tick();
ck("2a the feed was asked once and both results are on the page", p.live() === 1 && p.rows() === 2, p.live() + " " + p.rows());
ck("2b the count is his own: one right out of two", p.note() === "أصبت في 1 من 2." && p.title() === "نتيجة توقعاتك في الجولة 18", p.note());
ck("2c the scores are the feed's, home goals on the home side", p.list().includes("هال سيتي0-5ليدز يونايتد") && p.list().includes("توتنهام هوتسبر1-1برايتون"), p.list());
await tick(80);
ck("2d nothing waits any more: the feed is not asked again", p.live() === 1, String(p.live()));

console.log("3. a match still being played is not a result");
p = open({ data: DATA(NEAR), local: PAST(), feed: n => (n < 3 ? [G("هال سيتي", "ليدز يونايتد", 0, 2, true)] : [G("هال سيتي", "ليدز يونايتد", 0, 5)]) });
await tick(20);
ck("3a in play: no result is shown for it", !p.list().includes("هال سيتي"), p.list());
await tick(120);
ck("3b asked again until the whistle, then the result appears", p.live() >= 3 && p.list().includes("هال سيتي0-5ليدز يونايتد"), p.live() + " " + p.list());

console.log("4. only his own matches, only this competition, only the same two sides");
p = open({ data: DATA(NEAR), local: PAST(), feed: [G("هال سيتي", "ليدز يونايتد", 3, 0, false, 11), G("ليدز يونايتد", "هال سيتي", 2, 2), G("إيفرتون", "مانشستر سيتي", 0, 0)] });
await tick();
ck("4 another competition, the reverse fixture and a match he did not pick change nothing", p.rows() === 0, String(p.rows()));

console.log("5. the built score is the one that stays");
p = open({ data: DATA(NEAR.slice(1), [["k1", 18, "هال سيتي", "ليدز يونايتد", "", "", 0, 5]]), local: PAST(), feed: [G("هال سيتي", "ليدز يونايتد", 9, 9), G("توتنهام هوتسبر", "برايتون", 1, 1)] });
await tick();
ck("5 a match the build already scored is not rewritten by the feed", p.list().includes("هال سيتي0-5ليدز يونايتد") && !p.list().includes("9"), p.list());

console.log("6. a page with nothing waiting asks nothing");
p = open({ data: DATA(NEAR), local: {}, feed: [G("هال سيتي", "ليدز يونايتد", 0, 5)] });
await tick();
ck("6a no pick of his waits: the feed is not asked", p.live() === 0, String(p.live()));
p = open({ data: DATA([]), local: PAST(), feed: [G("هال سيتي", "ليدز يونايتد", 0, 5)] });
await tick();
ck("6b the page names no match for the feed: not asked", p.live() === 0, String(p.live()));
p = open({ data: DATA(NEAR), local: PAST(), cid: null, feed: [G("هال سيتي", "ليدز يونايتد", 0, 5)] });
await tick();
ck("6c no competition id on the page: not asked", p.live() === 0, String(p.live()));

console.log("7. a feed that does not answer breaks nothing");
p = open({ data: DATA(NEAR), local: PAST(), feed: "down" });
await tick(60);
ck("7 the page still stands and tries again later", p.live() >= 2 && p.rows() === 0, String(p.live()));
p.doc.hidden = true;

console.log("8. alef and ta-marbuta spellings match, as on the live table");
p = open({ data: DATA([["k1", 18, "أرسنال", "برينتفورد", "", ""]]), local: { "elgoonCalc:england:past": JSON.stringify({ k1: ["h", Date.now()] }) }, feed: [G("ارسنال", "برينتفورد", 2, 0)] });
await tick();
ck("8 «أرسنال» in the page = «ارسنال» in the feed", p.note() === "توقعك صحيح.", p.note());

console.log(fails ? `\n${fails} FAILED` : "\nALL OK");
setTimeout(() => process.exit(fails ? 1 : 0), 50);
