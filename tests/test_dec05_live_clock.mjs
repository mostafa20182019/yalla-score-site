// The live clock counts seconds, and added time too (2026-12-05).
//
//     node tests/test_dec05_live_clock.mjs      (from the repo root)
//
// The owner: «عايز المباراة اللى شغالة لايف تعد بالثوانى زى 365scores والوقت
// الضايع يعد برضه لإن الوقت الضايع مبيظهرش عندى بيظهر +45 و +90».
// The feed's game page carries preciseGameTime; the Worker sends it as ps
// (seconds) and the page counts from it every second. Measured live that
// evening: 42:31 with gameTime 43; in stoppage 45:18 with gameTime 46 - or
// 45:00 held, for a match the feed does not time past the half.
import fs from "node:fs";

let fails = 0;
const ck = (msg, cond, extra = "") => {
  console.log((cond ? "  ok   " : "  FAIL ") + msg + (extra && !cond ? `  [${extra}]` : ""));
  if (!cond) fails += 1;
};

const { preciseSecs, liveFields, forwardOnly, endClaim } = await import(new URL("../worker.js", import.meta.url).href);
const pg = (m, s, gt, more = {}) => ({ gameTime: gt, gameTimeDisplay: `${gt}'`, shortStatusText: gt > 45 ? "2" : "1",
  preciseGameTime: { minutes: m, seconds: s, autoProgress: true, clockDirection: 1 }, ...more });

console.log("1. the Worker: the clock in seconds");
ck("42:31 while the feed's minute says 43", preciseSecs(pg(42, 31, 43)) === 42 * 60 + 31);
ck("stoppage the feed times: 45:18 with minute 46", preciseSecs(pg(45, 18, 46, { shortStatusText: "1" })) === 45 * 60 + 18);
ck("the clock held at 45:00 is passed as it is (the page reads it as «not timed»)", preciseSecs(pg(45, 0, 45)) === 2700);
ck("no precise time (a list row): no seconds", preciseSecs({ gameTime: 43 }) === 0);
ck("a clock that does not run by itself, or runs down: no seconds",
   preciseSecs({ gameTime: 43, preciseGameTime: { minutes: 42, seconds: 31, autoProgress: false, clockDirection: 1 } }) === 0
   && preciseSecs({ gameTime: 43, preciseGameTime: { minutes: 42, seconds: 31, autoProgress: true, clockDirection: -1 } }) === 0);
ck("a clock that disagrees with the feed's own minute: no seconds", preciseSecs(pg(42, 31, 60)) === 0 && preciseSecs(pg(10, 0, 0)) === 0);
ck("broken numbers: no seconds", preciseSecs(pg(42, 75, 43)) === 0 && preciseSecs(pg("x", 1, 43)) === 0 && preciseSecs(pg(-1, 5, 1)) === 0);
ck("liveFields carries it", liveFields(pg(79, 55, 80)).ps === 79 * 60 + 55 && liveFields(pg(79, 55, 80)).hf === 2);
ck("never in the break", liveFields(pg(45, 0, 45, { statusText: "شوط", shortStatusText: "شوط" })).ps === 0);
const back = forwardOnly({ live: true, hs: 1, as: 0, ps: 900 }, { live: 0, hs: 1, as_: 0 }, Date.now());
ck("a game the store already ended carries no clock", back.live === false && back.ps === 0);
const cl = endClaim({ live: false, hs: 1, as: 0, ps: 4000 }, { live: 1, hf: 2, first_seen: Date.now(), changed_at: Date.now() }, Date.now());
ck("an end not yet confirmed carries no clock", cl.live === true && cl.ps === 0);
const src = fs.readFileSync(new URL("../worker.js", import.meta.url), "utf8");
ck("the served snapshot carries ps for a live game only", src.includes("...(g.live && g.ps > 0 ? { ps: g.ps } : {}),"));
ck("only the detail's clock is used", src.includes("g.ps = d.live ? (d.ps || 0) : 0;"));

console.log("2. the page: counting");
const js = fs.readFileSync(new URL("../site_src/snippets/live_js.html", import.meta.url), "utf8");
const m = js.match(/var CAP=\{[^}]*\};[\s\S]*?function calcMin\(g,at\)\{[\s\S]*?\n  \}/);
ck("the clock code is found in live_js.html", !!m);
if (m) {
  let NOW = 1_800_000_000_000;
  const mk = () => new Function("Date", `var STALE=150000; ${m[0]}; return {ckBase:ckBase,clock:clock,calcMin:calcMin,CK:CK};`)({ now: () => NOW });
  const game = (hf, ps, more = {}) => ({ id: 7, live: true, min: "", gt: Math.floor(ps / 60) + 1, hf, ps, ...more });
  let L = mk(), g = game(1, 42 * 60 + 31);
  L.ckBase(g, NOW);
  ck("the feed's clock as it is: 42:31", L.clock(g) === "42:31");
  NOW += 1000; ck("a second later: 42:32", L.clock(g) === "42:32");
  NOW += 28000; ck("half a minute later: 43:00", L.clock(g) === "43:00");
  L.calcMin(g, NOW - 29000); ck("the row's minute text is the clock", g.min === "43:00");
  NOW += 3 * 60000; ck("our own counting never invents added time: at the end of the half it is «45+»", L.clock(g) === "45+");

  L = mk(); g = game(1, 45 * 60 + 18); L.ckBase(g, NOW);
  ck("stoppage the feed times: 45+0:18", L.clock(g) === "45+0:18");
  NOW += 60000; ck("... and it counts: 45+1:18", L.clock(g) === "45+1:18");
  L = mk(); g = game(2, 93 * 60 + 5); L.ckBase(g, NOW);
  ck("second half: 90+3:05", L.clock(g) === "90+3:05");
  L = mk(); g = game(4, 121 * 60 + 9); L.ckBase(g, NOW);
  ck("extra time: 120+1:09", L.clock(g) === "120+1:09");
  L = mk(); g = game(2, 61 * 60 + 7); L.ckBase(g, NOW - 10000);
  ck("the reply's age is counted in: read 10 s ago at 61:07 = 61:17", L.clock(g) === "61:17");

  L = mk(); g = game(1, 2700, { gt: 45 }); L.ckBase(g, NOW);
  NOW += 40000;
  ck("the feed holding 45:00 is not timing the stoppage: «45+», no invented seconds", L.clock(g) === "45+");

  L = mk(); g = game(2, 70 * 60); L.ckBase(g, NOW);
  NOW += 30000;                                   // on screen: 70:30
  L.ckBase(game(2, 70 * 60 + 22), NOW);           // the new reply is 8 s behind it
  ck("a reply a few seconds behind the screen does not move the clock back", L.clock(g) === "70:30");
  L.ckBase(game(2, 70 * 60 + 41), NOW);
  ck("a reply ahead of the screen moves it forward", L.clock(g) === "70:41");
  L.ckBase(game(2, 69 * 60), NOW);
  ck("a reply far behind is a correction and is taken", L.clock(g) === "69:00");
  L.ckBase(game(2, 2700 + 12, { hf: 2 }), NOW);
  ck("a new period starts its own clock", L.clock(game(2, 0)) === "45:12");

  L = mk(); g = game(1, 44 * 60 + 50); L.ckBase(g, NOW);
  NOW += 30000;                                   // on screen: «45+» (our count passed the end)
  const st = game(1, 45 * 60 + 12); L.ckBase(st, NOW);
  ck("once the feed itself is in added time the seconds show", L.clock(st) === "45+0:12");

  L = mk();
  const none = (x) => { L.ckBase(x, NOW); return L.clock(x) === ""; };
  ck("no clock: a game without seconds, the break, an ended game",
     none({ id: 1, live: true, gt: 30, hf: 1 }) && none(game(1, 600, { min: "استراحة" })) && none(game(1, 600, { live: false })));
  ck("no clock: seconds that do not belong to the period (a second half at 12:00, a half 30 minutes over)",
     none(game(2, 720)) && none(game(1, 75 * 60)) && none(game(0, 600)));
  const plain = { id: 9, live: true, min: "", gt: 30, hf: 1 }; L.ckBase(plain, NOW); L.calcMin(plain, NOW);
  ck("a game without seconds keeps the minute", plain.min === "30'");
  const off = game(1, 600); L.ckBase(off, NOW); L.ckBase({ ...off, ps: 0 }, NOW);
  ck("a game that loses its seconds loses its clock", L.clock(off) === "");
}

console.log("3. the page: painting");
ck("the reply sets the baselines once, from the moment the worker read the feed",
   js.includes("var ckAt=last.at-Math.max(0,Math.min(90,Number(d.age)||0))*1000;")
   && js.includes("last.gs.forEach(function(g){ckBase(g,ckAt);});"));
const tick = (js.split("document.querySelectorAll('[data-ck]')")[0].split("setInterval(function(){").pop() || "")
  + (js.split("document.querySelectorAll('[data-ck]')")[1] || "").split("},1000);")[0];
ck("a ticker runs every second", js.includes("document.querySelectorAll('[data-ck]')") && js.split("document.querySelectorAll('[data-ck]')")[1].includes("},1000);"));
ck("... only on a visible page, with a live match, and never on a reply too old to be true",
   tick.includes("document.visibilityState!=='visible'") && tick.includes("!hadLive") && tick.includes("Date.now()-last.at>STALE"));
ck("... and it changes text only (no row is rebuilt, nothing can flash)", tick.includes("textContent=t") && !tick.includes("innerHTML") && !tick.includes("paint("));
ck("the row, the home card, the match page and the favourites strip all carry the clock's mark",
   js.includes("ckSpan('lv-min',g)") && js.includes("'مباشر الآن · '+ckSpan('',g)") && js.includes("'جارية الآن · '+ckSpan('',g)") && js.includes("ckSpan('fv-min',hit)"));
const fx = fs.readFileSync(new URL("../site_src/snippets/live_fx_js.html", import.meta.url), "utf8");
const tc = fs.readFileSync(new URL("../site_src/snippets/team_card_js.html", import.meta.url), "utf8");
ck("so do the rounds list and the team card", fx.includes('data-ck="') && tc.includes('class="tc-lv-min" data-ck="'));
ck("the rounds list is not rebuilt on every second", !/sig=.*g\.min\|\|''/.test(fx));
const css = fs.readFileSync(new URL("../site_src/style.css", import.meta.url), "utf8");
ck("the clock reads left to right with digits of one width",
   css.includes("[data-ck]{direction:ltr;unicode-bidi:isolate;font-variant-numeric:tabular-nums}"));

console.log(fails ? `\n${fails} FAILED` : "\nALL OK");
process.exit(fails ? 1 : 0);
