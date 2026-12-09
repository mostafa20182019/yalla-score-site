// /pi/... - a squad's player photos and flags served from our own domain (2026-12-03).
//
//     node tests/test_player_images.mjs
//
// The team card asked the feed's image store from the reader's browser; on the
// owner's office PC the security software stops that host and every photo was
// missing. The Worker now fetches a photo once and the edge keeps it. What must
// hold: only numbers reach the upstream URL, only an image is passed on, a
// failure is a quiet 404.
import assert from "node:assert/strict";

const calls = [];
let upstream = () => new Response(new Uint8Array([137, 80, 78, 71]), { headers: { "content-type": "image/png" } });
globalThis.fetch = async (u) => { calls.push(String(u)); return upstream(String(u)); };
const store = new Map();
globalThis.caches = { default: {
  match: async (k) => { const r = store.get(k.url); return r ? r.clone() : undefined; },
  put: async (k, r) => { store.set(k.url, r); } } };

const { default: worker, playerImageUrl, feedImageUrl } = await import(new URL("../worker.js", import.meta.url).href);
const waits = [];
const get = async (path, method = "GET") => {
  const res = await worker.fetch(new Request("https://elgoon.com" + path, { method }), {}, { waitUntil: (p) => waits.push(p) });
  await Promise.all(waits.splice(0));
  return res;
};
let n = 0;
const ok = async (msg, fn) => { await fn(); n++; console.log("  ok   " + msg); };

await ok("1 an athlete's path names his photo at his image version; version 0 = none", () => {
  assert.ok(playerImageUrl("/pi/a/56/3941").endsWith("d_Athletes:default.png/v56/Athletes/3941"));
  assert.ok(playerImageUrl("/pi/a/0/3941").endsWith("d_Athletes:default.png/Athletes/3941"));
});
await ok("2 a country's path names its round flag", () =>
  assert.ok(playerImageUrl("/pi/c/131").endsWith("d_Countries:Round:default.png/Countries/Round/131")));
await ok("3 only numbers: a name, a slash, a dot, a query in the path, another folder - nothing", () => {
  for (const p of ["/pi/a/56/abc", "/pi/a/56/39/41", "/pi/a/56/3941.png", "/pi/c/../x", "/pi/c/13a", "/pi/x/1", "/pi/a/3941", "/pi/"])
    assert.equal(playerImageUrl(p), null, p);
});
await ok("4 the photo is served as an image, kept a month, from the feed's store", async () => {
  const r = await get("/pi/a/56/3941");
  assert.equal(r.status, 200);
  assert.equal(r.headers.get("content-type"), "image/png");
  assert.match(r.headers.get("cache-control"), /max-age=2592000/);
  assert.ok(calls.at(-1).startsWith("https://imagecache.365scores.com/") && calls.at(-1).endsWith("/v56/Athletes/3941"));
});
await ok("5 the second reader gets it from the edge: the store is not asked again", async () => {
  const before = calls.length;
  const r = await get("/pi/a/56/3941");
  assert.equal(r.status, 200);
  assert.equal(calls.length, before);
});
await ok("6 a path that is not a number never reaches the store", async () => {
  const before = calls.length;
  assert.equal((await get("/pi/a/56/evil")).status, 404);
  assert.equal((await get("/pi/c/131", "POST")).status, 404);
  assert.equal(calls.length, before);
});
await ok("7 the store answering with a page, an error or nothing at all: a quiet short-lived 404, never passed on", async () => {
  upstream = () => new Response("<html>blocked</html>", { headers: { "content-type": "text/html" } });
  let r = await get("/pi/c/7");
  assert.equal(r.status, 404); assert.equal(await r.text(), "");
  upstream = () => new Response("no", { status: 500, headers: { "content-type": "image/png" } });
  assert.equal((await get("/pi/c/8")).status, 404);
  upstream = () => { throw new Error("down"); };
  r = await get("/pi/c/9");
  assert.equal(r.status, 404);
  assert.match(r.headers.get("cache-control"), /max-age=300/);
});

// /im/... (2026-12-09) - the feed images the build no longer copies into the
// deploy. The path must rebuild the URL the build mirrored byte for byte:
// tests/test_worker_images.py checks the same pairs from the Python side.
const IM = "https://imagecache.365scores.com/image/upload/f_png,";
const IM_PAIRS = [
  ["/im/a/64/11/122017", IM + "w_64,h_64,c_limit,q_auto:eco,dpr_2,d_Athletes:default.png/v11/Athletes/122017"],
  ["/im/a/68/0/100495", IM + "w_68,h_68,c_limit,q_auto:eco,dpr_2,d_Athletes:default.png/Athletes/100495"],
  ["/im/t/68/5/8201", IM + "w_68,h_68,c_limit,q_auto:eco,dpr_2,d_Competitors:default1.png/v5/Competitors/8201"],
  ["/im/c/68/4/624", IM + "w_68,h_68,c_limit,q_auto:eco,dpr_2,d_Competitions:default1.png/v4/Competitions/624"],
];
await ok("8 an /im/ path rebuilds the feed image URL the build mirrored", () => {
  for (const [p, u] of IM_PAIRS) assert.equal(feedImageUrl(p), u, p);
});
await ok("9 /im/: only the three kinds, the two sizes and numbers", () => {
  for (const p of ["/im/x/68/1/2", "/im/a/100/1/2", "/im/a/64/1/abc", "/im/a/64/1/2.png", "/im/a/64/2", "/im/a/64/1/2/3", "/im/"])
    assert.equal(feedImageUrl(p), null, p);
});
await ok("10 /im/ is served through the Worker like /pi/", async () => {
  upstream = () => new Response(new Uint8Array([137, 80, 78, 71]), { headers: { "content-type": "image/png" } });
  const r = await get("/im/t/68/5/8201");
  assert.equal(r.status, 200);
  assert.equal(calls.at(-1), IM_PAIRS[2][1]);
});

console.log(`\nALL OK (${n})`);
