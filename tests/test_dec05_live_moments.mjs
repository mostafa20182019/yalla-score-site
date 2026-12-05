// «آخر ما حدث»: live moments from the feed's counters (2026-12-05).
//
//     node tests/test_dec05_live_moments.mjs      (from the repo root)
//
// The owner: «لما اضغط على مباراة شغالة... يظهرلى احداث المباراة زى رمية تماس
// لبرشلونة، كورنر لسيلتا فيجو» - then «ابنيه من غير رميات التماس». The feed
// names no such events; it counts them per team. A counter that rises between
// two reads close together is a moment. Nothing is said whose time we do not
// know.
import fs from "node:fs";

let fails = 0;
const ck = (msg, cond, extra = "") => {
  console.log((cond ? "  ok   " : "  FAIL ") + msg + (extra && !cond ? `  [${extra}]` : ""));
  if (!cond) fails += 1;
};

const W = await import(new URL("../worker.js", import.meta.url).href);
const { momentCounts, momentDiff, moments, MOMENT_KEYS } = W;

console.log("1. the counters");
const doc = { statistics: [
  { id: 8, competitorId: 132, value: "2" }, { id: 8, competitorId: 158, value: "1" },
  { id: 9, competitorId: 132, value: "0" }, { id: 9, competitorId: 158, value: "3" },
  { id: 4, competitorId: 132, value: "4" }, { id: 4, competitorId: 158, value: "1" },
  { id: 25, competitorId: 132, value: "0" }, { id: 13, competitorId: 132, value: "7" }, { id: 13, competitorId: 158, value: "8" },
  { id: 10, competitorId: 132, value: "68%" }, { id: 21, competitorId: 132, value: "9" }, { id: 8, competitorId: 132, value: "x" },
] };
const n0 = momentCounts(doc, 132);
ck("corners, offsides, shots on target, the post, free kicks - by side",
   n0 && n0.h.co === 2 && n0.a.co === 1 && n0.a.of === 3 && n0.h.so === 4 && n0.h.po === 0 && n0.a.fk === 8);
ck("no throw-ins (the owner's word), no possession, nothing else",
   !Object.values(MOMENT_KEYS).includes("th") && Object.keys(MOMENT_KEYS).length === 5 && !("poss" in n0.h));
ck("no stats, or no home id: nothing", momentCounts({}, 132) === null && momentCounts(doc, null) === null);

console.log("2. a rise is a moment");
const N = (h, a) => ({ h: { co: 0, of: 0, so: 0, po: 0, fk: 0, ...h }, a: { co: 0, of: 0, so: 0, po: 0, fk: 0, ...a } });
const cur = (h, a, more = {}) => ({ n: N(h, a), hs: 0, as: 0, min: "56'", ...more });
const prev = (h, a, more = {}) => ({ n: N(h, a), hs: 0, as: 0, ...more });
let log = momentDiff(prev({ co: 2 }, {}), cur({ co: 2 }, { co: 1 }), []);
ck("a corner for the away side, with the feed's minute and its number in the match",
   log.length === 1 && log[0].k === "co" && log[0].s === "a" && log[0].n === 1 && log[0].m === "56'");
const same = [];
ck("nothing rose: the very same log comes back (so nothing is written)", momentDiff(prev({ co: 2 }, {}), cur({ co: 2 }, {}), same) === same);
ck("the first read of a game (no earlier numbers) says nothing: we do not know when they fell",
   momentDiff(null, cur({ co: 5, fk: 9 }, { of: 2 }), []).length === 0);
ck("a jump of three at once is the feed catching up, not three moments", momentDiff(prev({}, {}), cur({ fk: 3 }, {}), []).length === 0);
log = momentDiff(prev({}, {}), cur({ co: 2 }, {}), []);
ck("two at once are two lines, numbered", log.length === 2 && log[0].n === 1 && log[1].n === 2);
ck("a moment another data centre already wrote is not written twice",
   momentDiff(prev({ co: 2 }, {}), cur({ co: 3 }, {}), [{ k: "co", s: "h", n: 3, m: "55'" }]).length === 1);
ck("the shot that was the goal is not a line (the timeline has the goal)",
   momentDiff(prev({ so: 3 }, {}), cur({ so: 4 }, {}, { hs: 1 }), []).length === 0
   && momentDiff(prev({}, { so: 1 }), cur({}, { so: 2 }, { as: 1 }), []).length === 0);
ck("a shot on target with no goal is a line", momentDiff(prev({ so: 3 }, {}), cur({ so: 4 }, {}), [])[0].k === "so");
log = momentDiff(prev({}, {}), cur({ of: 1 }, { fk: 1 }), []);
ck("an offside flag is one line, not also the free kick it gives", log.length === 1 && log[0].k === "of" && log[0].s === "h");
ck("a free kick on its own is a line", momentDiff(prev({}, {}), cur({}, { fk: 1 }), [])[0].k === "fk");
log = momentDiff(prev({ co: 3 }, {}), cur({ co: 2 }, {}), [{ k: "co", s: "h", n: 2, m: "50'" }, { k: "co", s: "h", n: 3, m: "55'" }]);
ck("a counter the feed takes back removes its line", log.length === 1 && log[0].n === 2);
ck("... also on a read after a gap", momentDiff(null, cur({ co: 2 }, {}), [{ k: "co", s: "h", n: 3, m: "55'" }]).length === 0);
let big = []; for (let i = 1; i <= 60; i++) big.push({ k: "fk", s: "h", n: i, m: "1'" });
ck("the log is kept short", momentDiff(prev({ fk: 60 }, {}), cur({ fk: 61 }, {}), big).length === W.MOMENT_KEEP);

console.log("3. the store");
const mkEnv = () => {
  const rows = new Map(); const q = [];
  return { rows, q, DB: { prepare(sql) { return { _b: [], bind(...b) { this._b = b; return this; },
    async run() { q.push(sql); if (/INSERT INTO live_moments/.test(sql)) rows.set(this._b[0], this._b[1]); return {}; },
    async first() { q.push(sql); return rows.has(this._b[0]) ? { log: rows.get(this._b[0]) } : null; } }; } } };
};
const mkCache = () => { const m = new Map(); return { m, async match(k) { return m.has(k.url) ? new Response(m.get(k.url)) : undefined; },
  async put(k, r) { m.set(k.url, await r.text()); } }; };
const env = mkEnv(), cache = mkCache();
const read = (h, a, more = {}) => ({ n: N(h, a), hs: 0, as: 0, min: "60'", play: true, ...more });
let out = await moments(env, cache, 77, read({ co: 4 }, {}));
ck("the first read writes nothing and says nothing", out.length === 0 && !env.rows.has(77));
out = await moments(env, cache, 77, read({ co: 5 }, {}));
ck("the next read, close to it, sees the corner and stores it once", out.length === 1 && JSON.parse(env.rows.get(77)).length === 1);
const writes = () => env.q.filter(x => /INSERT INTO live_moments/.test(x)).length;
const w1 = writes();
out = await moments(env, cache, 77, read({ co: 5 }, {}));
ck("a read with nothing new writes nothing and serves the same line", writes() === w1 && out.length === 1);
cache.m.clear();
out = await moments(env, cache, 77, read({ co: 7 }, { fk: 2 }));
ck("after a gap (the last numbers aged out) the rises are not moments", out.length === 1 && writes() === w1);
out = await moments(env, cache, 77, read({ co: 8 }, { fk: 2 }, { play: false, min: "" }));
ck("the break or an ended game says nothing new, and does not become the numbers to compare with",
   out.length === 1 && JSON.parse(cache.m.values().next().value).n.h.co === 7);
ck("no database, or no counters: no lines, no error",
   (await moments({}, cache, 77, read({}, {}))).length === 0 && (await moments(env, cache, 77, null)).length === 0);
const boom = { DB: { prepare() { throw new Error("d1 down"); } } };
ck("a database failure is no lines, never an error on the page's reply", (await moments(boom, cache, 78, read({}, {}))).length === 0);

console.log("4. the wiring");
const src = fs.readFileSync(new URL("../worker.js", import.meta.url), "utf8");
ck("the route takes the private numbers off the reply and adds the lines",
   src.includes("const cur = ev._mo; delete ev._mo;") && src.includes("if (mo.length) ev.mo = mo;"));
ck("in play = live, a real minute, not the break", src.includes('play: !!lf && lf.min !== "استراحة" && MINUTE_RE.test(lf.min || "")'));
ck("the feed's licensed moment widget is not used", !/GetWidget|lmtsrcf|SportRadarLMT/.test(src.replace(/\/\*[\s\S]*?\*\//g, "")));
const js = fs.readFileSync(new URL("../site_src/snippets/live_js.html", import.meta.url), "utf8");
const blk = (js.split("function paintMoments(hero,g,ev){")[1] || "").split("\n  }")[0];
ck("the match page paints them", js.includes("paintMoments(hero,g,EV);") && !!blk);
ck("only while the match is live, and no lines = no box",
   blk.includes("MO_ON&&g.live&&ev.mo&&ev.mo.length") && blk.includes("sec.parentNode.removeChild(sec)"));
ck("newest on top, a few only", blk.includes("mo.slice(-MO_SHOW).reverse()") && /MO_SHOW=6/.test(js));
ck("a row painted with the sides swapped names the right club", blk.includes("var home=(e.s==='h')!==!!g.sw;"));
ck("names and minutes are escaped", blk.includes("escH(e.m)") && blk.includes("escH(home?hn:an)"));
ck("the wording: five kinds, no throw-in, and it says where it comes from",
   js.includes("MO_TXT={co:'ركنية لصالح ',of:'تسلل على ',so:'تسديدة على المرمى من ',po:'كرة في القائم من ',fk:'ركلة حرة لصالح '}")
   && !/تماس/.test(blk) && blk.includes("وقد تتأخر نحو نصف دقيقة"));
ck("until the owner says yes it shows only to a browser that asked with ?mo=1",
   js.includes("var MO_ON=false,MO_SHOW=6;") && js.includes("MO_ON=localStorage.getItem('elgoonMo')==='1';"));

console.log(fails ? `\n${fails} FAILED` : "\nALL OK");
process.exit(fails ? 1 : 0);
