// «من يفوز؟» (2026-12-03, item 57): GET /vote/<id> reads, POST /vote/<id>/<h|d|a>
// adds one; a day's votes stop at the cap; nothing else is written; a broken
// store answers 503 JSON, never an error page.
//   node tests/test_worker_vote.mjs
import assert from "node:assert/strict";

const mod = await import(new URL("../worker.js", import.meta.url).href);
const worker = mod.default, CAP = mod.VOTE_CAP;

function fakeDb({ dead = false } = {}) {
  const votes = new Map(), day = new Map(), log = [];
  return {
    votes, day, log,
    prepare(q) {
      const st = { q, args: [],
        bind(...a) { st.args = a; return st; },
        async run() {
          if (dead) throw new Error("d1 down");
          log.push(q);
          if (q.includes("/*vote_day*/")) {
            const [d, cap] = st.args, n = day.get(d) || 0;
            if (n >= cap) return { meta: { changes: 0 } };
            day.set(d, n + 1);
            return { meta: { changes: 1 } };
          }
          if (q.includes("/*vote_add*/")) {
            const k = st.args[0] + "|" + st.args[1];
            votes.set(k, (votes.get(k) || 0) + 1);
            return { meta: { changes: 1 } };
          }
          return { meta: { changes: 0 } };
        },
        async all() {
          if (dead) throw new Error("d1 down");
          log.push(q);
          return { results: [...votes].filter(([k]) => k.startsWith(st.args[0] + "|")).map(([k, n]) => ({ pick: k.split("|")[1], n })) };
        } };
      return st;
    },
  };
}
const assets = { fetch: async () => new Response("page", { status: 200 }) };
const req = (p, method = "GET", headers = {}) => new Request("https://elgoon.com" + p, { method, headers });
const db = fakeDb(), env = { ASSETS: assets, DB: db };
const call = async (p, method, headers) => { const r = await worker.fetch(req(p, method, headers), env, {}); return [r.status, await r.json(), r]; };

let [s, j, r] = await call("/vote/4886683");
assert.equal(s, 200); assert.deepEqual(j, { ok: true, c: { h: 0, d: 0, a: 0 }, added: false });
assert.equal(r.headers.get("cache-control"), "no-store");
assert.equal(db.votes.size, 0, "a read writes no vote");

[s, j] = await call("/vote/4886683/h", "POST", { origin: "https://elgoon.com" });
assert.equal(s, 200); assert.deepEqual(j, { ok: true, c: { h: 1, d: 0, a: 0 }, added: true });
await call("/vote/4886683/a", "POST");
await call("/vote/4886683/h", "POST");
[s, j] = await call("/vote/4886683");
assert.deepEqual(j.c, { h: 2, d: 0, a: 1 });
[s, j] = await call("/vote/999");
assert.deepEqual(j.c, { h: 0, d: 0, a: 0 }, "another match has its own numbers");

// what a page never sends
for (const [p, m, h] of [["/vote/4886683/x", "POST"], ["/vote/abc/h", "POST"], ["/vote/4886683", "POST"],
                         ["/vote/4886683/h", "GET"], ["/vote/4886683/h", "POST", { origin: "https://evil.example" }],
                         ["/vote/1234567890123/h", "POST"]]) {
  const before = db.votes.get("4886683|h");
  [s] = await call(p, m, h);
  assert.ok(s === 400 || s === 404, `${m} ${p} -> ${s}`);
  assert.equal(db.votes.get("4886683|h"), before, `${m} ${p} wrote a vote`);
}

// the day's cap: the counter stops, and no vote is written past it
const today = new Date().toISOString().slice(0, 10);
db.day.set(today, CAP);
[s, j] = await call("/vote/4886683/d", "POST");
assert.equal(s, 200); assert.equal(j.added, false); assert.equal(j.c.d, 0);
assert.equal(db.day.get(today), CAP);

// a broken store, and no store at all
[s, j] = await (async () => { const r2 = await worker.fetch(req("/vote/1/h", "POST"), { ASSETS: assets, DB: fakeDb({ dead: true }) }, {}); return [r2.status, await r2.json()]; })();
assert.equal(s, 503); assert.equal(j.ok, false);
[s] = await (async () => { const r2 = await worker.fetch(req("/vote/1"), { ASSETS: assets }, {}); return [r2.status]; })();
assert.equal(s, 503);

console.log("ALL OK");
