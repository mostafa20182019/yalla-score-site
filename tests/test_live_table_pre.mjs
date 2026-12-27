// The live table when the SOURCE already counts the match in play (2026-12-28,
// the owner: the table «بيتحدث بس بعد وقت طويل»). The page's REAL script runs
// over a small fake table. Run: node tests/test_live_table_pre.mjs
import fs from "node:fs";
import vm from "node:vm";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const SCRIPT = /<script>([\s\S]*)<\/script>/.exec(
  fs.readFileSync(path.join(here, "..", "site_src", "snippets", "live_table_js.html"), "utf8"))[1];

let fails = 0;
const ck = (name, ok, extra = "") => { console.log((ok ? "  ok   " : "  FAIL ") + name + (ok || !extra ? "" : "  [" + extra + "]")); if (!ok) fails++; };

class CL { constructor() { this.s = new Set(); } add(...a) { a.forEach(x => this.s.add(x)); } remove(...a) { a.forEach(x => this.s.delete(x)); }
  toggle(x, on) { if (on === undefined ? !this.s.has(x) : on) this.s.add(x); else this.s.delete(x); } contains(x) { return this.s.has(x); } }
class El {
  constructor(tag, text = "") { this.tag = tag; this.children = []; this.attrs = {}; this.classList = new CL(); this._t = String(text); this.parentNode = null; }
  get textContent() { return this.children.length ? this.children.map(c => c.textContent).join("") : this._t; }
  set textContent(v) { this.children = []; this._t = String(v); }
  get innerHTML() { return this._t; } set innerHTML(v) { this.children = []; this._t = String(v); }
  appendChild(c) { if (c.parentNode) c.parentNode.children = c.parentNode.children.filter(x => x !== c); c.parentNode = this; this.children.push(c); return c; }
  removeChild(c) { this.children = this.children.filter(x => x !== c); }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  hasAttribute(k) { return k in this.attrs; }
  insertAdjacentHTML(_w, h) { const e = new El("span", "مباشر"); if (/lt-lvb/.test(h)) e.classList.add("lt-lvb"); this.appendChild(e); }
  querySelector(sel) { return this.find(sel); }
  find(sel) {
    const want = sel.split(" ").pop();
    for (const c of this.children) {
      if ((want[0] === "." && c.classList.contains(want.slice(1))) || c.tag === want) return c;
      const d = c.find(sel); if (d) return d;
    }
    return null;
  }
}
// rows: [name, pos, played, w, d, l, gf, ga, gd, pts, pc, lb?]
function table(rows) {
  const tbl = new El("div"); tbl.attrs["data-cid"] = "7";
  const head = new El("div"); head.classList.add("lt-head"); tbl.appendChild(head);
  const tb = new El("tbody"); tbl.appendChild(tb);
  for (const r of rows) {
    const tr = new El("tr");
    tr.appendChild(new El("td", r[1]));
    const nm = new El("td"); nm.classList.add("lt-team"); nm.appendChild(new El("bdi", r[0])); tr.appendChild(nm);
    r.slice(2, 10).forEach(v => tr.appendChild(new El("td", v)));
    if (r[10] != null) tr.attrs["data-pc"] = String(r[10]);
    if (r[11]) tr.attrs["data-lb"] = r[11].join(",");
    tb.appendChild(tr);
  }
  return { tbl, read: () => tb.children.map(tr => [tr.children[1].textContent, ...tr.children.filter((_, i) => i !== 1).map(td => +td.textContent)]),
           live: () => !!tbl.find(".lt-lvb") };
}
function run(t, games) {
  let on = null;
  const ctx = { window: { __lvGames: games }, document: { querySelectorAll: () => [t.tbl], addEventListener: (_e, f) => { on = f; } },
                JSON, Date, Object, String, Number, parseInt, isNaN, Array };
  vm.runInNewContext(SCRIPT, ctx);
  return (g) => { ctx.window.__lvGames = g; on(); };
}
const G = (h, a, hs, as, live = true) => ({ c: 7, h, a, hs, as, live, d: new Date().toISOString().slice(0, 10) });
const row = (t, n) => t.read().find(r => r[0] === n);

console.log("1. the source has NOT counted the match (the case that always worked)");
let t = table([["أ", 1, 10, 6, 2, 2, 15, 8, 7, 20, 10], ["ب", 2, 10, 6, 1, 3, 14, 9, 5, 19, 10], ["ج", 3, 10, 5, 3, 2, 12, 9, 3, 18, 10]]);
let fire = run(t, []);
fire([G("ب", "ج", 1, 0)]);
ck("ب 1-0 up: 11 played, 22 points, first", JSON.stringify(row(t, "ب")) === JSON.stringify(["ب", 1, 11, 7, 1, 3, 15, 9, 6, 22]), JSON.stringify(row(t, "ب")));

console.log("2. the source counts the match from the kick-off, at 0-0 (the slow table)");
// fetched at 0-0: both rows say played 11 and one more draw; the build wrote the rows before the match
const PRE_B = [10, 6, 1, 3, 14, 9, 5, 19], PRE_C = [10, 5, 3, 2, 12, 9, 3, 18];
const mk = (withPre) => table([["أ", 1, 10, 6, 2, 2, 15, 8, 7, 20, 10],
  ["ب", 2, 11, 6, 2, 3, 14, 9, 5, 20, 10, withPre ? PRE_B : null], ["ج", 3, 11, 5, 4, 2, 12, 9, 3, 19, 10, withPre ? PRE_C : null]]);
t = mk(false); fire = run(t, []);
fire([G("ب", "ج", 1, 0)]);
ck("without the row before the match: nothing is added (never twice) - the table stands still, as he saw",
   row(t, "ب")[9] === 20 && row(t, "ب")[2] === 11 && t.live());
t = mk(true); fire = run(t, []);
fire([G("ب", "ج", 1, 0)]);
ck("with it: ب 1-0 up is 11 played, 7 wins, 22 points, first - at once",
   JSON.stringify(row(t, "ب")) === JSON.stringify(["ب", 1, 11, 7, 1, 3, 15, 9, 6, 22]), JSON.stringify(row(t, "ب")));
ck("and ج is 11 played, 3 lost, still 18 points - the source's draw point is gone", JSON.stringify(row(t, "ج")) === JSON.stringify(["ج", 3, 11, 5, 3, 3, 12, 10, 2, 18]), JSON.stringify(row(t, "ج")));
fire([G("ب", "ج", 1, 1)]);
ck("the equaliser: 20 and 19, one draw more each, the match counted ONCE", row(t, "ب")[9] === 20 && row(t, "ج")[9] === 19 && row(t, "ب")[2] === 11 && row(t, "ج")[4] === 4);
fire([G("ب", "ج", 1, 2)]);
ck("ج goes ahead: 21 points and second, ب stays on 19", row(t, "ج")[9] === 21 && row(t, "ج")[1] === 1 && row(t, "ب")[9] === 19, JSON.stringify(t.read()));
fire([G("ب", "ج", 1, 2, false)]);
ck("the whistle: the source's own row is shown again (it counts the match), nothing added on top",
   row(t, "ب")[2] === 11 && row(t, "ب")[9] === 20 && !t.live(), JSON.stringify(row(t, "ب")));

console.log("3. the row before the match is used only when it is safe");
t = table([["أ", 1, 10, 6, 2, 2, 15, 8, 7, 20, 10], ["ب", 2, 11, 6, 2, 3, 14, 9, 5, 20, 10, [9, 6, 1, 2, 14, 9, 5, 19]], ["ج", 3, 11, 5, 4, 2, 12, 9, 3, 19, 10, PRE_C]]);
fire = run(t, []); fire([G("ب", "ج", 1, 0)]);
ck("a kept row that is not «our count» of matches: the match is left out for both sides", row(t, "ب")[9] === 20 && row(t, "ج")[9] === 19);
t = table([["أ", 1, 10, 6, 2, 2, 15, 8, 7, 20, 10], ["ب", 2, 11, 6, 2, 3, 14, 9, 5, 20, 10, [10, 6, 1, 2, 14, 9, 5, 19]], ["ج", 3, 11, 5, 4, 2, 12, 9, 3, 19, 10, PRE_C]]);
fire = run(t, []); fire([G("ب", "ج", 1, 0)]);
ck("a kept row that does not add up (10 played, 9 results): left out", row(t, "ب")[9] === 20);
t = table([["أ", 1, 10, 6, 2, 2, 15, 8, 7, 20, 10], ["ب", 2, 10, 6, 1, 3, 14, 9, 5, 19, 10, PRE_B], ["ج", 3, 11, 5, 4, 2, 12, 9, 3, 19, 10, PRE_C]]);
fire = run(t, []); fire([G("ب", "ج", 1, 0)]);
ck("one side counted by the source, the other not: each from its own right row", row(t, "ب")[9] === 22 && row(t, "ب")[2] === 11 && row(t, "ج")[9] === 18 && row(t, "ج")[2] === 11, JSON.stringify(t.read()));

console.log();
console.log(fails ? fails + " FAILED" : "ALL OK");
process.exit(fails ? 1 : 0);
