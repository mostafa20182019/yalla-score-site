// «توقعاتي على كل متصفحاتي» (2026-12-08): POST /sync keeps a browser's picks
// under its own random id, a ticket (the jump from an app's browser) or a
// code (typed by hand) joins two browsers into one group, the newer value of
// a key wins, and a failure never costs the reader what his browser holds.
//   node tests/test_worker_sync.mjs
import assert from "node:assert/strict";

const mod = await import(new URL("../worker.js", import.meta.url).href);
const worker = mod.default;

import { fakeDb } from "./sync_fake_db.mjs";

const A = "a".repeat(32), B = "b".repeat(32), C = "c".repeat(32);
const post = (path, body, { origin = "https://elgoon.com", method = "POST" } = {}) =>
  new Request("https://elgoon.com" + path, { method, headers: origin ? { origin } : {}, body: method === "POST" ? JSON.stringify(body) : undefined });
const call = async (db, path, body, opt) => {
  const r = await worker.fetch(post(path, body, opt), { DB: db }, { waitUntil() {} });
  return { status: r.status, j: await r.json().catch(() => null), h: r.headers };
};
let n = 0;
const ok = async (msg, fn) => { await fn(); n++; console.log("  ok   " + msg); };
const T = Date.now() - 5000;
const egypt = { "elgoonCalc:egypt": ['{"m1":"h","m2":"d"}', T] };

await ok("1 a browser with nothing to keep is not written", async () => {
  const db = fakeDb();
  const r = await call(db, "/sync", { id: A, items: {} });
  assert.deepEqual(r.j, { ok: true, items: {}, n: 0 });
  assert.equal(db.dev.size, 0); assert.equal(db.grp.size, 0); assert.equal(db.writes, 0);
});

await ok("2 the first picks are kept under the browser's own id, and come back to it", async () => {
  const db = fakeDb();
  const r = await call(db, "/sync", { id: A, items: egypt });
  assert.equal(r.j.ok, true); assert.deepEqual(r.j.items, egypt); assert.equal(r.j.n, 1);
  assert.equal(db.dev.size, 1);
  const again = await call(db, "/sync", { id: A, items: {} });
  assert.deepEqual(again.j.items, egypt);
  assert.equal(r.h.get("cache-control"), "no-store");
});

await ok("3 a sync that changes nothing writes nothing", async () => {
  const db = fakeDb();
  await call(db, "/sync", { id: A, items: egypt });
  const w = db.writes;
  await call(db, "/sync", { id: A, items: egypt });
  await call(db, "/sync", { id: A, items: {} });
  assert.equal(db.writes, w);
});

await ok("4 the newer value of a key wins; an older one changes nothing", async () => {
  const db = fakeDb();
  await call(db, "/sync", { id: A, items: egypt });
  const newer = await call(db, "/sync", { id: A, items: { "elgoonCalc:egypt": ['{"m1":"a"}', T + 1000] } });
  assert.equal(newer.j.items["elgoonCalc:egypt"][0], '{"m1":"a"}');
  const older = await call(db, "/sync", { id: A, items: { "elgoonCalc:egypt": ['{"m1":"d"}', T - 9000] } });
  assert.equal(older.j.items["elgoonCalc:egypt"][0], '{"m1":"a"}');
});

await ok("5 only the pages' own keys, short strings and sane times are taken", async () => {
  const now = Date.now();
  const c = mod.syncClean({ "elgoonCalc:egypt": ["{}", now], "elgoonVote:123": ["h", now + 9e9], "elgoonSync": ["x", now],
    "other": ["x", now], "elgoonVote:9": [5, now], "elgoonVote:8": ["h", 0], "elgoonCalc:big": ["x".repeat(5000), now] }, now);
  assert.deepEqual(Object.keys(c).sort(), ["elgoonCalc:egypt", "elgoonVote:123"]);
  assert.equal(c["elgoonVote:123"][1], now + 60000);
  assert.deepEqual(mod.syncClean(null, now), {}); assert.deepEqual(mod.syncClean([1], now), {});
  const many = {}; for (let i = 0; i < 200; i++) many["elgoonVote:" + i] = ["h", now];
  assert.equal(Object.keys(mod.syncClean(many, now)).length, mod.SYNC_MAX_KEYS);
});

await ok("6 THE JUMP: a ticket from the app's browser joins the phone's browser to it - both then see both", async () => {
  const db = fakeDb();
  // Chrome holds the picks; Facebook's browser holds a vote only
  await call(db, "/sync", { id: A, items: egypt });
  const t = await call(db, "/sync/ticket", { id: B });
  assert.match(t.j.tok, /^[a-f0-9]{24}$/);
  await call(db, "/sync", { id: B, items: { "elgoonVote:77": ["h", T] } });
  // the jump lands in Chrome, which hands the ticket in with what it holds
  const j = await call(db, "/sync/join", { id: A, tok: t.j.tok, items: egypt });
  assert.equal(j.j.ok, true); assert.equal(j.j.n, 2);
  assert.deepEqual(Object.keys(j.j.items).sort(), ["elgoonCalc:egypt", "elgoonVote:77"]);
  // back in Facebook's browser: the picks made in Chrome are there
  const fb = await call(db, "/sync", { id: B, items: {} });
  assert.deepEqual(fb.j.items["elgoonCalc:egypt"], egypt["elgoonCalc:egypt"]);
  assert.equal(db.grp.size, 1);                       // one group, the other is gone
  // and a pick made there afterwards reaches Chrome
  await call(db, "/sync", { id: B, items: { "elgoonCalc:spain": ['{"x":"d"}', T + 50] } });
  assert.ok((await call(db, "/sync", { id: A, items: {} })).j.items["elgoonCalc:spain"]);
});

await ok("7 a ticket works once, and not after its ten minutes", async () => {
  const db = fakeDb();
  const t = (await call(db, "/sync/ticket", { id: B })).j.tok;
  assert.equal((await call(db, "/sync/join", { id: A, tok: t })).j.ok, true);
  const second = await call(db, "/sync/join", { id: C, tok: t });
  assert.equal(second.status, 404); assert.equal(second.j.why, "bad");
  const t2 = (await call(db, "/sync/ticket", { id: B })).j.tok;
  db.tok.get(t2).exp = Date.now() - 1;
  assert.equal((await call(db, "/sync/join", { id: C, tok: t2 })).status, 404);
});

await ok("8 THE CODE: six letters without I, L, O, 0, 1; typed in any case; joins like a ticket", async () => {
  const db = fakeDb();
  await call(db, "/sync", { id: A, items: egypt });
  const c = (await call(db, "/sync/code", { id: A })).j.code;
  assert.match(c, /^[ABCDEFGHJKMNPQRSTUVWXYZ2-9]{6}$/);
  const j = await call(db, "/sync/join", { id: B, tok: " " + c.toLowerCase() + " " });
  assert.equal(j.j.ok, true); assert.equal(j.j.n, 2);
  assert.deepEqual(j.j.items, egypt);
});

await ok("9 a wrong code is counted, and past the day's cap every code is refused", async () => {
  const db = fakeDb();
  assert.equal((await call(db, "/sync/join", { id: A, tok: "ZZZZZZ" })).status, 404);
  assert.equal((await call(db, "/sync/join", { id: A, tok: "not a code!" })).status, 400);
  const day = new Date().toISOString().slice(0, 10);
  assert.equal(db.day.get(day + "|sync_bad"), 1);
  const c = (await call(db, "/sync/code", { id: B })).j.code;
  db.day.set(day + "|sync_bad", mod.SYNC_BAD_CAP);
  assert.equal((await call(db, "/sync/join", { id: A, tok: c })).status, 503);
});

await ok("10 the day's writes stop at the cap: the browser is told, nothing is lost", async () => {
  const db = fakeDb();
  db.day.set(new Date().toISOString().slice(0, 10) + "|sync", mod.SYNC_CAP);
  const r = await call(db, "/sync", { id: A, items: egypt });
  assert.equal(r.status, 503); assert.equal(r.j.ok, false);
  assert.equal(db.dev.size, 0);
});

await ok("11 only a POST from the site itself, with a real id and a body of sane size", async () => {
  const db = fakeDb();
  assert.equal((await call(db, "/sync", { id: A, items: egypt }, { origin: "https://evil.example" })).status, 400);
  assert.equal((await call(db, "/sync", {}, { method: "GET" })).status, 400);
  assert.equal((await call(db, "/sync", { id: "abc", items: egypt })).status, 400);
  assert.equal((await call(db, "/sync/other", { id: A })).status, 404);
  assert.equal((await call(db, "/sync", { id: A, items: { "elgoonCalc:x": ["y".repeat(mod.SYNC_MAX_BODY), 1] } })).status, 413);
  const bad = await worker.fetch(new Request("https://elgoon.com/sync", { method: "POST", headers: { origin: "https://elgoon.com" }, body: "{not json" }), { DB: db }, { waitUntil() {} });
  assert.equal(bad.status, 400);
  assert.equal(db.writes, 0);
});

await ok("12 a store that is down or missing answers 503 JSON, never an error page", async () => {
  const r = await call(fakeDb({ dead: true }), "/sync", { id: A, items: egypt });
  assert.equal(r.status, 503); assert.deepEqual(r.j, { ok: false });
  const none = await worker.fetch(post("/sync", { id: A, items: egypt }), {}, { waitUntil() {} });
  assert.equal(none.status, 503);
});

await ok("13 joining a browser to its own group changes nothing but the ticket", async () => {
  const db = fakeDb();
  await call(db, "/sync", { id: A, items: egypt });
  const t = (await call(db, "/sync/ticket", { id: A })).j.tok;
  const j = await call(db, "/sync/join", { id: A, tok: t });
  assert.equal(j.j.ok, true); assert.equal(j.j.n, 1); assert.deepEqual(j.j.items, egypt);
  assert.equal(db.grp.size, 1); assert.equal(db.tok.size, 0);
});

console.log(`\nALL OK (${n})`);
