// The season's count in the calculator (2026-12-31, the owner: «في الجولة
// الأولى جبت 5 من عشرة والعاشرة 6 من عشرة يبقى معايا 11 من عشرين»): the
// page's REAL script against the fake browser and the REAL Worker module of
// test_calc_cloud.mjs (its harness is read from that file, so the two tests
// drive the same browser). Run: node tests/test_calc_total.mjs
import fs from "node:fs";
import vm from "node:vm";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { picksApi } from "../picks.js";

const here = path.dirname(fileURLToPath(import.meta.url));
const html = fs.readFileSync(path.join(here, "..", "site_src", "snippets", "calc_js.html"), "utf8");
const SCRIPT = /<script>([\s\S]*)<\/script>/.exec(html)[1];
const other = fs.readFileSync(path.join(here, "test_calc_cloud.mjs"), "utf8");
const a = other.indexOf("// ---- a fake D1 holding calc_picks ----"), b = other.indexOf('console.log("1.');
if (a < 0 || b < a) { console.log("  FAIL the harness of test_calc_cloud.mjs was not found"); process.exit(1); }
const H = new Function("picksApi", "vm", "SCRIPT", "Request", "Headers", "URL",
  other.slice(a, b) + "; return { fakeDB, profile, open, DATA };")(picksApi, vm, SCRIPT, Request, Headers, URL);

let fails = 0;
const ck = (name, ok, extra = "") => { console.log((ok ? "  ok   " : "  FAIL ") + name + (ok || !extra ? "" : "  [" + extra + "]")); if (!ok) fails++; };
const tick = (ms = 40) => new Promise(r => setTimeout(r, ms));
const TK = "elgoonCalc:england:tot";
const NOW = Date.now();
// round 16 ended: أ 2-1 ب (home), ج 0-0 د (draw)
const data = extra => { const d = H.DATA(); if (extra) d.done = extra; return d; };
const withPast = (pf, past) => pf.local.setItem("elgoonCalc:england:past", JSON.stringify(past));
const totEl = pg => pg.sent && null;

console.log("1. a pick that met its final score is counted, for good");
let env = { DB: H.fakeDB() }, pf = H.profile();
withPast(pf, { old1: ["h", NOW], old2: ["a", NOW] });            // one right, one wrong
let pg = H.open(pf, env); await tick();
let tot = JSON.parse(pf.local.getItem(TK) || "{}");
ck("round 16: one right, one wrong in the record", JSON.stringify(tot) === '{"old1":[16,1],"old2":[16,0]}', JSON.stringify(tot));
ck("the count goes to our copy under the league + season, as <round>-<match>",
   pg.sent.some(([p, b]) => p === "/picks/save" && b.slug === "england--t" && JSON.stringify(b.picks) === '{"16-old1":"h","16-old2":"a"}'),
   JSON.stringify(pg.sent.map(x => [x[0], x[1].slug])));

console.log("2. the next round adds to it - after the first round's picks were forgotten");
pf.local.setItem("elgoonCalc:england:past", JSON.stringify({ n1: ["h", NOW], n2: ["d", NOW], n3: ["a", NOW] }));   // round 16's picks are gone
pg = H.open(pf, env, { data: data([["n1", 17, "أ", "ب", "", "", 1, 0], ["n2", 17, "ج", "د", "", "", 2, 2], ["n3", 17, "هـ", "و", "", "", 3, 0]]) }); await tick();
tot = JSON.parse(pf.local.getItem(TK) || "{}");
const sum = t => [Object.values(t).reduce((s, v) => s + v[1], 0), Object.keys(t).length];
ck("1 of 2, then 2 of 3: the record holds 3 of 5", sum(tot).join("/") === "3/5", JSON.stringify(tot));

console.log("3. a corrected score corrects its entry, never a second one");
pg = H.open(pf, env, { data: data([["n1", 17, "أ", "ب", "", "", 1, 1], ["n2", 17, "ج", "د", "", "", 2, 2], ["n3", 17, "هـ", "و", "", "", 3, 0]]) }); await tick();
tot = JSON.parse(pf.local.getItem(TK) || "{}");
ck("n1 became a draw: 2 of 5", sum(tot).join("/") === "2/5", JSON.stringify(tot));

console.log("4. the browser is emptied: the count comes back with the number");
const cookie = pf.cookie;
ck("the browser had its number", /^[A-Za-z0-9_-]{22}$/.test(cookie));
pf.local.clear(); pf.session.clear();
pg = H.open(pf, env, { data: data([]) }); await tick(80);
tot = JSON.parse(pf.local.getItem(TK) || "{}");
ck("2 of 5 again, from our copy", sum(tot).join("/") === "2/5", JSON.stringify(tot));

console.log("5. another browser starts at nothing");
const pf2 = H.profile();
pg = H.open(pf2, env); await tick();
ck("no record, no write of a count", !pf2.local.getItem(TK) && !pg.sent.some(([p, b]) => b.slug === "england--t"));

console.log("6. wiring");
const tpl = fs.readFileSync(path.join(here, "..", "site_src", "templates", "calc.html"), "utf8");
ck("the page carries the season and the place for the count", tpl.includes('data-season="{{ season }}"') && tpl.includes('id="calcTot"'));
ck("one round is not a count: shown from two rounds", SCRIPT.includes("if(shared||r<2){ e.hidden=true; return; }"));
ck("a friend's shared picks are never counted", SCRIPT.includes("if(!shared){\n      var tch=false;") || SCRIPT.includes("if(!shared){\r\n      var tch=false;"));

console.log(fails ? `\n${fails} FAILED` : "\nALL OK");
process.exit(fails ? 1 : 0);
