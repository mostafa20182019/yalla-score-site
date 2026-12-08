// «توقعاتي على كل متصفحاتي» (2026-12-08), THE BROWSER SIDE: the real
// snippets/sync_js.html run in two pretend browsers (Chrome, and Facebook's
// own) against the real Worker handler and one pretend D1. The user's own
// case end to end: picks made in Chrome, a Facebook link opened, the jump,
// and the picks found in Facebook's browser the next time.
//   node tests/test_sync_browser.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fakeDb } from "./sync_fake_db.mjs";

const worker = (await import(new URL("../worker.js", import.meta.url).href)).default;
const SRC = readFileSync(new URL("../site_src/snippets/sync_js.html", import.meta.url), "utf8")
  .replace(/^\s*<script>/, "").replace(/<\/script>\s*$/, "");

class Store {
  constructor() { this.m = new Map(); }
  get length() { return this.m.size; }
  key(i) { return [...this.m.keys()][i] ?? null; }
  getItem(k) { return this.m.has(k) ? this.m.get(k) : null; }
  setItem(k, v) { this.m.set(k, String(v)); }
  removeItem(k) { this.m.delete(k); }
}

// one browser: its own storage; every page view runs the script afresh
function browser(db, { calls } = {}) {
  const ls = new Store();
  const b = { ls, reloads: 0, posts: [], page: null };
  b.open = (path, { calc = true, search = "", links = [] } = {}) => {
    const ss = b.ss || (b.ss = new Store());
    const listeners = {};
    const slotKids = [];
    const mkEl = (tag) => {
      const e = { tag, kids: [], attrs: {}, hidden: false, textContent: "", value: "", _l: {},
        appendChild(k) { e.kids.push(k); return k; }, get firstChild() { return e.kids[0] || null; },
        setAttribute(k, v) { e.attrs[k] = String(v); }, getAttribute(k) { return k in e.attrs ? e.attrs[k] : null; },
        addEventListener(n, f) { e._l[n] = f; } };
      return e;
    };
    const slot = mkEl("div");
    const location = { pathname: path, search, hash: "", href: "https://elgoon.com" + path + search,
      reload() { b.reloads++; } };
    const document = { visibilityState: "visible",
      getElementById: (i) => (calc && i === "calc" ? {} : null),
      querySelectorAll: (q) => (q === ".sync-slot" ? [slot] : []),
      createElement: mkEl,
      addEventListener(n, f) { listeners[n] = f; } };
    const history = { replaceState(_a, _b, u) { location.search = u.includes("?") ? u.slice(u.indexOf("?")) : ""; } };
    const fetch = async (u, init) => {
      b.posts.push(u);
      if (calls) calls.push(u);
      const r = await worker.fetch(new Request("https://elgoon.com" + u, { method: init.method, body: init.body,
        headers: { ...init.headers, origin: "https://elgoon.com" } }), { DB: db }, { waitUntil() {} });
      return { json: () => r.json() };
    };
    const window = { localStorage: ls, fetch, JSON, Promise, crypto: globalThis.crypto };
    const timers = [];
    const run = new Function("window", "document", "location", "history", "sessionStorage", "fetch", "setTimeout", "setInterval", SRC);
    run(window, document, location, history, ss, fetch, (f, ms) => { timers.push([f, ms]); }, () => 0);
    b.page = { window, document, location, slot, listeners, timers, S: window.elgoonSync };
    return b.page;
  };
  return b;
}
const settle = async () => { for (let i = 0; i < 30; i++) await new Promise(r => setTimeout(r, 0)); };
let n = 0;
const ok = async (msg, fn) => { await fn(); n++; console.log("  ok   " + msg); };
const PICKS = '{"m1":"h","m2":"d"}';

await ok("1 a browser that keeps nothing never calls the Worker - not even with the calculator's empty «{}»", async () => {
  const db = fakeDb(), b = browser(db);
  b.ls.setItem("elgoonCalc:egypt", "{}");
  b.open("/calc/egypt"); await settle();
  assert.equal(b.posts.length, 0); assert.equal(db.dev.size, 0);
  assert.equal(b.ls.getItem("elgoonSync") === null || !JSON.parse(b.ls.getItem("elgoonSync")).id, true);
});

await ok("2 THE USER'S CASE: picks in Chrome, a Facebook link, the jump - and the picks are in Facebook's browser next time", async () => {
  const db = fakeDb(), chrome = browser(db), fb = browser(db);
  // Chrome: he picks; the script sends them up
  chrome.ls.setItem("elgoonCalc:egypt", PICKS);
  chrome.open("/calc/egypt"); await settle();
  assert.equal(db.dev.size, 1);
  // Facebook's browser: nothing of his. The page's jump asks for a ticket.
  const p = fb.open("/calc/egypt", { search: "?f=round-result" }); await settle();
  assert.equal(fb.posts.length, 0);
  const a = { href: "intent://elgoon.com/calc/egypt?f=round-result#Intent;scheme=https;end", attrs: {},
    getAttribute(k) { return k === "href" ? a.href : (a.attrs[k] ?? null); }, setAttribute(k, v) { if (k === "href") a.href = v; else a.attrs[k] = v; } };
  let went = "";
  p.S.ticketed(a, () => { went = a.href; }); await settle();
  const m = /^intent:\/\/elgoon\.com\/calc\/egypt\?f=round-result&sl=([a-f0-9]{24})#Intent;scheme=https;end$/.exec(went);
  assert.ok(m, went);
  // the jump lands in Chrome with the ticket: handed in, and gone from the address
  const c2 = chrome.open("/calc/egypt", { search: "?f=round-result&sl=" + m[1] }); await settle();
  assert.equal(c2.location.search, "?f=round-result");
  assert.ok(chrome.posts.includes("/sync/join"));
  assert.equal(chrome.reloads, 0);                         // Chrome already had the picks: nothing to redraw
  assert.equal(new Set(db.dev.values()).size, 1);          // one group for the two browsers
  // later: another Facebook link. His picks come down, and the page is drawn again with them
  fb.ss = null;
  fb.open("/calc/egypt"); await settle();
  assert.equal(fb.ls.getItem("elgoonCalc:egypt"), PICKS);
  assert.equal(fb.reloads, 1);
});

await ok("3 from then on a pick made in either browser reaches the other", async () => {
  const db = fakeDb(), chrome = browser(db), fb = browser(db);
  chrome.ls.setItem("elgoonCalc:egypt", PICKS);
  chrome.open("/calc/egypt"); await settle();
  const a = { href: "intent://elgoon.com/x#Intent;end", attrs: {}, getAttribute(k) { return k === "href" ? a.href : null; }, setAttribute(k, v) { if (k === "href") a.href = v; } };
  fb.open("/calc/egypt").S.ticketed(a, () => {}); await settle();
  chrome.open("/", { calc: false, search: "?sl=" + /sl=([a-f0-9]{24})/.exec(a.href)[1] }); await settle();
  // a pick in Facebook's browser, sent when he leaves the page
  const p = fb.open("/calc/spain"); await settle();
  await new Promise(r => setTimeout(r, 5));
  fb.ls.setItem("elgoonCalc:spain", '{"s1":"a"}');
  p.document.visibilityState = "hidden"; p.listeners.visibilitychange(); await settle();
  chrome.open("/", { calc: false }); await settle();
  assert.equal(chrome.ls.getItem("elgoonCalc:spain"), '{"s1":"a"}');
  assert.equal(chrome.reloads, 0);                         // the home page shows no picks: nothing is redrawn
  // and a newer pick in Chrome replaces the older one there
  await new Promise(r => setTimeout(r, 5));
  chrome.ls.setItem("elgoonCalc:spain", '{"s1":"h"}');
  chrome.open("/calc/spain"); await settle();
  fb.ss = null; fb.open("/calc/spain"); await settle();
  assert.equal(fb.ls.getItem("elgoonCalc:spain"), '{"s1":"h"}');
});

await ok("4 no answer from the Worker: the jump still goes, plain, after its two seconds - and nothing is lost", async () => {
  const dead = fakeDb({ dead: true }), b = browser(dead);
  b.ls.setItem("elgoonVote:77", "h");
  const p = b.open("/calc/egypt"); await settle();
  const a = { href: "intent://elgoon.com/x#Intent;end", attrs: {}, getAttribute(k) { return k === "href" ? a.href : null; }, setAttribute(k, v) { if (k === "href") a.href = v; } };
  let went = 0;
  p.S.ticketed(a, () => { went++; }); await settle();
  assert.equal(went, 1); assert.equal(a.href, "intent://elgoon.com/x#Intent;end");
  const t = p.timers.find(x => x[1] === 2000); assert.ok(t);
  t[0](); assert.equal(went, 1);                           // the two-second fallback never fires it twice
  assert.equal(b.ls.getItem("elgoonVote:77"), "h"); assert.equal(b.reloads, 0);
});

await ok("5 BY HAND: «أظهر الرمز» in one browser, six letters in the other - joined, and told so", async () => {
  const db = fakeDb(), chrome = browser(db), safari = browser(db);
  chrome.ls.setItem("elgoonCalc:egypt", PICKS);
  const c = chrome.open("/calc/egypt"); await settle();
  const [open, box] = c.slot.kids;
  assert.equal(open.textContent, "عندك توقعات على متصفح آخر؟"); assert.equal(box.hidden, true);
  open._l.click(); assert.equal(box.hidden, false);
  const show = box.kids[1].kids[0], code = box.kids[1].kids[1];
  show._l.click(); await settle();
  assert.match(code.textContent, /^[A-Z2-9]{6}$/); assert.equal(code.hidden, false);
  const s = safari.open("/calc/egypt"); await settle();
  const sbox = s.slot.kids[1], inp = sbox.kids[2].kids[0], go = sbox.kids[2].kids[1], msg = sbox.kids[3];
  inp.value = "12"; go._l.click(); await settle();
  assert.equal(msg.textContent, "الرمز ستة حروف وأرقام."); assert.equal(safari.posts.length, 0);
  inp.value = code.textContent === "ZZZZZZ" ? "YYYYYY" : "ZZZZZZ"; go._l.click(); await settle();
  assert.equal(msg.textContent, "الرمز غير صحيح أو انتهت مدته.");
  inp.value = " " + code.textContent.toLowerCase(); go._l.click(); await settle();
  assert.equal(msg.textContent, "تم الربط. توقعاتك الآن على المتصفحين.");
  assert.equal(safari.ls.getItem("elgoonCalc:egypt"), PICKS);
  s.timers.filter(x => x[1] === 900).forEach(x => x[0]());
  assert.equal(safari.reloads, 1);
});

await ok("6 a page is redrawn once, never in a loop", async () => {
  const db = fakeDb(), a = browser(db), b = browser(db);
  a.ls.setItem("elgoonCalc:egypt", PICKS); a.open("/calc/egypt"); await settle();
  const lk = { href: "intent://elgoon.com/x#Intent;end", getAttribute(k) { return k === "href" ? lk.href : null; }, setAttribute(k, v) { if (k === "href") lk.href = v; } };
  b.open("/", { calc: false }).S.ticketed(lk, () => {}); await settle();
  a.open("/", { calc: false, search: "?sl=" + /sl=([a-f0-9]{24})/.exec(lk.href)[1] }); await settle();
  b.open("/calc/egypt"); await settle();
  assert.equal(b.reloads, 1);
  // the reloaded page, and a second change straight after: no second reload inside the guard's window
  await new Promise(r => setTimeout(r, 5));
  a.ls.setItem("elgoonCalc:egypt", '{"m1":"a"}'); a.open("/calc/egypt"); await settle();
  b.open("/calc/egypt"); await settle();
  assert.equal(b.reloads, 1);
  assert.equal(b.ls.getItem("elgoonCalc:egypt"), '{"m1":"a"}');
});

console.log(`\nALL OK (${n})`);
