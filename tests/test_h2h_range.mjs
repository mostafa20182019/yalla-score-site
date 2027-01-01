// «آخر 5 · آخر 10 · آخر 15 · الكل» on /h2h (2027-01-01): what a tap shows.
//     node tests/test_h2h_range.mjs     (from the repo root)
import fs from "node:fs";
import vm from "node:vm";
let fails = 0;
const ck = (n, c, x = "") => { console.log((c ? "  ok   " : "  FAIL ") + n + (x && !c ? `  [${x}]` : "")); if (!c) fails++; };
const JS = fs.readFileSync("site_src/snippets/h2h_range_js.html", "utf8").replace(/^\s*<script>/, "").replace(/<\/script>\s*$/, "");
const el = (at = {}) => { const c = new Set(); return { at, hidden: false, textContent: "", ls: [],
  getAttribute: (k) => at[k], setAttribute(k, v) { at[k] = v; }, addEventListener(t, f) { this.ls.push(f); }, click() { this.ls.forEach((f) => f()); },
  classList: { toggle: (k, on) => { on ? c.add(k) : c.delete(k); }, contains: (k) => c.has(k) } }; };
function page(ws) {                                     // ws: oldest -> newest, a / d / b
  const rows = ws.map((w) => el({ "data-w": w })), chips = [5, 10, 15].filter((k) => ws.length > k).concat(0).map((k) => el({ "data-n": String(k) }));
  const k = { a: el(), d: el(), b: el() };
  const bar = { hidden: true, querySelectorAll: () => chips };
  const sum = { hidden: true, querySelector: (s) => k[s.match(/"(.)"/)[1]] };
  const box = { querySelector: (s) => (s === ".h2h-rng" ? bar : sum), querySelectorAll: () => rows };
  vm.runInNewContext(JS, { document: { getElementById: () => box } });
  const tap = (n) => chips.find((c) => c.at["data-n"] === String(n)).click();
  return { rows, chips, bar, sum, tap, t: () => [k.a, k.d, k.b].map((e) => e.textContent).join("-"), shown: () => rows.map((r, i) => (r.hidden ? null : i)).filter((i) => i !== null) };
}
const ws = [..."aaaaaaaaaabbbbbddddd".slice(0, 20)];     // 20: ten a, five b, five d (the newest)
let p = page(ws);
ck("opens on the newest ten, and its buttons show", p.shown().join() === "10,11,12,13,14,15,16,17,18,19" && !p.bar.hidden && !p.sum.hidden, p.shown().join());
ck("the tally is the ten's own", p.t() === "0-5-5", p.t());
ck("the first shown row has no line over it", p.rows[10].classList.contains("h2h-g1") && !p.rows[0].classList.contains("h2h-g1"));
p.tap(5); ck("last 5", p.shown().length === 5 && p.shown()[0] === 15 && p.t() === "0-5-0", p.t());
p.tap(15); ck("last 15", p.shown().length === 15 && p.t() === "5-5-5", p.t());
p.tap(0); ck("all", p.shown().length === 20 && p.t() === "10-5-5", p.t());
ck("one button is pressed at a time", p.chips.filter((c) => c.at["aria-pressed"] === "true").length === 1 && p.chips[3].classList.contains("is-on"));
p = page([..."abdabdab"]);
ck("eight matches open on all of them", p.shown().length === 8 && p.t() === "3-2-3", p.t());
console.log(fails ? `${fails} FAILED` : "ALL OK");
process.exit(fails ? 1 : 0);
