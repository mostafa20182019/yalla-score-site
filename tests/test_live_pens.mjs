// A finished shoot-out in the LIVE layer (2026-12-03).
//
//     node tests/test_live_pens.mjs
//
// The page of اليونان × الإكوادور تحت 17 was built with «ترجيح 3 - 2» and the
// reader still saw «ترجيح 2 - 2» for two days (user: «لسه دى زى ما هيه»): the
// live layer repainted the row from the feed's penaltyScore - a counter the
// feed stops updating. An ended game now carries the game page's count
// (worker.pensFromStages, the rule of fetch_data.pens_from_stages) or none,
// and a finished row keeps the count its page was built with.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { pensFromStages, kicksScored, shootScore, forwardOnly } from "../worker.js";

const game = (hs, as, sh, sa, extra = {}) => ({
  homeCompetitor: { score: hs }, awayCompetitor: { score: as },
  stages: [{ id: 9, homeCompetitorScore: hs, awayCompetitorScore: as },
           { id: 11, homeCompetitorScore: sh, awayCompetitorScore: sa, ...extra }],
});
let n = 0;
const ok = (msg, fn) => { fn(); n++; console.log("  ok   " + msg); };

ok("1 the stage IS the kicks: 2-2 and 4-3 is a 4-3 shoot-out (2026-12-07; the stale list count is not read)", () =>
  assert.deepEqual(pensFromStages(game(2, 2, 4, 3, { homeCompetitorExtraScore: 2, awayCompetitorExtraScore: 2 })), { ph: 4, pa: 3, hs: 2, as: 2 }));
ok("1b a score that carries the kicks is cleaned: 7-8 with 5-6 is 2-2, 3-2 with 3-2 is 0-0; one they do not explain is left", () => {
  assert.deepEqual(pensFromStages(game(7, 8, 5, 6)), { ph: 5, pa: 6, hs: 2, as: 2 });
  assert.deepEqual(pensFromStages(game(3, 2, 3, 2)), { ph: 3, pa: 2, hs: 0, as: 0 });
  assert.deepEqual(pensFromStages(game(3, 1, 4, 3)), { ph: 4, pa: 3, hs: 3, as: 1 });
});
ok("2 a goalless tie: the stage is the kicks themselves", () =>
  assert.deepEqual(pensFromStages(game(0, 0, 2, 3)), { ph: 2, pa: 3, hs: 0, as: 0 }));
ok("3 level, negative, no stage, no game: nothing", () => {
  assert.equal(pensFromStages(game(1, 1, 3, 3)), null);
  assert.equal(pensFromStages(game(2, 2, -1, 4)), null);
  assert.equal(pensFromStages({ homeCompetitor: { score: 1 }, awayCompetitor: { score: 1 }, stages: [] }), null);
  assert.equal(pensFromStages(null), null);
});

// 2027-01-01: المقاولون العرب × القناة, the feed's own ten kicks (round 4 taken again)
const ks = (h, a) => [...h.map(([n, s]) => [1, n, s]), ...a.map(([n, s]) => [2, n, s])]
  .map(([c, n, s]) => ({ stageId: 11, competitorId: c, gameTimeDisplay: String(n), eventType: { id: s ? 1 : 6 } }));
const H5 = [[1, 1], [2, 1], [3, 1], [4, 1], [5, 1]], A4 = [[1, 0], [2, 1], [3, 1], [4, 0], [4, 1]];
const withKicks = (g, ev) => ({ ...g, homeCompetitor: { ...g.homeCompetitor, id: 1 }, awayCompetitor: { ...g.awayCompetitor, id: 2 }, events: ev });
ok("3b the kicks themselves win over a stage that added the match's goals: 5-3, not 6-4", () =>
  assert.deepEqual(pensFromStages(withKicks(game(1, 1, 6, 4), ks(H5, A4))), { ph: 5, pa: 3, hs: 1, as: 1 }));
ok("3c a list of kicks that is not whole, or not over, is not counted: the stage stands", () => {
  assert.equal(kicksScored(withKicks(game(1, 1, 4, 3), ks(H5.slice(1), A4))), null);
  assert.equal(kicksScored(withKicks(game(1, 1, 4, 3), ks(H5.slice(0, 3), A4.slice(0, 3)))), null);
  assert.deepEqual(pensFromStages(withKicks(game(1, 1, 4, 3), [])), { ph: 4, pa: 3, hs: 1, as: 1 });
});

const w = readFileSync(new URL("../worker.js", import.meta.url), "utf8");
ok("4 the list's penaltyScore is sent only while the game is live", () => {
  assert.ok(w.includes("...(sg === 3 && (h.penaltyScore ?? -1) >= 0 && (a.penaltyScore ?? -1) >= 0"));
  assert.ok(!/\.\.\.\(\(h\.penaltyScore \?\? -1\) >= 0/.test(w));
});
ok("5 an ended shoot-out's game page is asked once, and its count is what an ended game carries", () => {
  assert.ok(w.includes("const shoot = sg === 4 && !PENS_DONE.has(g.id)"));
  assert.ok(w.includes("if (d.pens && !g.live) {"));
  assert.ok(w.includes("...(sg === 4 && PENS_DONE.has(g.id) ? PENS_DONE.get(g.id) : {}),"));
  assert.ok(w.includes("const pens = sg === 4 ? pensFromStages(game) : null;"));
});

const js = readFileSync(new URL("../site_src/snippets/live_js.html", import.meta.url), "utf8");
ok("6 the browser: a live row shows the feed's running count; a finished row keeps the page's own", () => {
  assert.ok(js.includes("if(g.live){ if(hasP)pen="));
  assert.ok(js.includes("else if(pOld&&!pOld.hasAttribute('data-lv-p'))pen=pOld.outerHTML;"));
});
ok("7 the browser: with no count on the page, a finished match shows the feed's only when somebody won it", () =>
  assert.ok(js.includes("else if(hasP&&g.ph!==g.pa)pen='<span class=\"mpen\" data-lv-p")));

// the paint itself, with the snippet's own lines
const m = js.match(/var hasP=[\s\S]*?\+pen;/);
assert.ok(m, "the paint block is where the test expects it");
// the minute chip is drawn by the snippet own helper (the running clock, 2026-12-05)
const CKS = (js.match(/function ckSpan[^]*?return [^;]*;/) || [""])[0] + "}";
const paint = (g, oldHtml) => {
  const pOld = oldHtml == null ? null : { outerHTML: oldHtml, hasAttribute: (a) => oldHtml.includes(a) };
  const mid = { querySelector: () => pOld, innerHTML: "" };
  const sc = g.hs + " - " + g.as;
  new Function("g", "mid", "sc", CKS + m[0])(g, mid, sc);
  return mid.innerHTML;
};
const BUILT = '<span class="mpen" title="ركلات الترجيح">ترجيح <b>3 - 2</b></span>';
ok("8 the screenshot: the page says 3 - 2, the feed says 2 - 2 - the reader sees 3 - 2", () => {
  const h = paint({ hs: 1, as: 1, live: false, ph: 2, pa: 2 }, BUILT);
  assert.ok(h.includes("3 - 2") && !h.includes("2 - 2"), h);
});
ok("9 a finished row with no built count and a level feed count shows no shoot-out line", () =>
  assert.ok(!paint({ hs: 1, as: 1, live: false, ph: 2, pa: 2 }, null).includes("mpen")));
ok("10 a shoot-out in progress shows the running count, level or not", () =>
  assert.ok(paint({ hs: 1, as: 1, live: true, min: "ر.ت", ph: 2, pa: 2 }, null).includes("ترجيح <b>2 - 2</b>")));
ok("11 just ended, the page not rebuilt yet: the worker's checked count shows, and a later one replaces it", () => {
  const first = paint({ hs: 1, as: 1, live: false, ph: 3, pa: 2 }, null);
  assert.ok(first.includes("data-lv-p") && first.includes("3 - 2"));
  assert.ok(paint({ hs: 1, as: 1, live: false, ph: 4, pa: 3 }, first.slice(first.indexOf("<span"))).includes("4 - 3"));
});

// 2026-12-10 (user: إسبانيا × السنغال تحت 17 ended 0-0 and read «4 - 2»): the
// feed adds the kicks to a LIVE shoot-out's score; worker.shootScore takes
// them out before the store's forward-only rule can hold them up.
const sg = (hs, as, ph, pa, extra = {}) => ({ hs, as, ph, pa, ...extra });
ok("12 the screenshot: 4-2 with kicks 4-2 is 0-0, and forwardOnly does not hold 4-2 after it", () => {
  const g = shootScore(sg(4, 2, 4, 2, { live: false }));
  assert.deepEqual([g.hs, g.as], [0, 0]);
  forwardOnly(g, { live: 1, hs: 0, as_: 0, changed_at: 1000 }, 2000, 600000);
  assert.deepEqual([g.hs, g.as], [0, 0]);
});
ok("13 a live shoot-out kick by kick: 1-0 / 2-1 over a 0-0 match stay 0-0", () => {
  assert.deepEqual((({ hs, as }) => [hs, as])(shootScore(sg(1, 0, 1, 0))), [0, 0]);
  assert.deepEqual((({ hs, as }) => [hs, as])(shootScore(sg(3, 2, 2, 1))), [1, 1]);
});
ok("14 level kicks are decided by the stored score: 2-2 with 1-1 is 1-1 after a 1-1 match, 2-2 after a 2-2 one", () => {
  assert.deepEqual((({ hs, as }) => [hs, as])(shootScore(sg(2, 2, 1, 1), { hs: 1, as_: 1 })), [1, 1]);
  assert.deepEqual((({ hs, as }) => [hs, as])(shootScore(sg(2, 2, 1, 1), { hs: 2, as_: 2 })), [2, 2]);
  assert.deepEqual((({ hs, as }) => [hs, as])(shootScore(sg(2, 2, 1, 1))), [2, 2]);
});
ok("15 a score the kicks do not explain, or no kicks at all, is left as it is", () => {
  assert.deepEqual((({ hs, as }) => [hs, as])(shootScore(sg(3, 1, 4, 3))), [3, 1]);
  assert.deepEqual((({ hs, as }) => [hs, as])(shootScore({ hs: 2, as: 1 })), [2, 1]);
  assert.deepEqual((({ hs, as }) => [hs, as])(shootScore(sg(2, 1, 0, 0))), [2, 1]);
});
ok("16 the store applies it before forwardOnly, and the reader before it returns", () => {
  const w = readFileSync(new URL("../worker.js", import.meta.url), "utf8");
  assert.ok(/shootScore\(g, p\);[^\n]*\n(?:\s*\/\/[^\n]*\n)*\s*forwardOnly\(/.test(w));
  assert.ok(w.includes("for (const g of games) shootScore(g);"));
});

console.log(`\nALL OK (${n})`);
