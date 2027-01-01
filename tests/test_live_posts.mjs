// Live Facebook posts from the edge (liveposts.js, growth plan weeks 2-3).
//
//   node tests/test_live_posts.mjs
//
// Checked: a goal the store DISCOVERS in a live Egyptian-scope match is posted
// once (photo post with our card when it exists, the score with spaces), a
// goal already on the board at first sight is not, non-scope matches (Arsenal,
// the Saudi Al-Ahli, the Port Said «المصري») never post, a second refresh
// does not re-post, a VAR reversal edits the goal's own post, no token = no
// post and no failure, and the official XI goes out once in its window only
// when both sides have eleven names.
import assert from "node:assert/strict";
import { goalMessage, isMinute, postScope, goalScope, parseLineups, XI_MIN_MS, htMessage, ftMessage, CURATED_LIVE } from "../liveposts.js";

let fails = [];
const ck = (name, cond, extra = "") => {
  console.log((cond ? "  ok   " : "  FAIL ") + name + (extra ? `  [${extra}]` : ""));
  if (!cond) fails.push(name);
};

/* ------------------------------------------------------------- fake D1 */
function fakeD1() {
  const state = new Map(), queue = new Map(), articles = [], goals = [], meta = new Map();
  const fb = new Map();                        // "kind|ref" -> row
  const exec = (sql, b) => {
    if (sql.startsWith("CREATE TABLE") || sql.startsWith("ALTER TABLE")) return { results: [] };
    if (sql.includes("/*ls_rows*/")) return { results: [...state.values()] };
    if (sql.includes("/*ls_snap*/")) return { first: meta.has("snapshot") ? { v: meta.get("snapshot") } : null };
    if (sql.includes("/*ls_prev*/") && b.length > 100) throw new Error("D1_ERROR: too many SQL variables");   // the real cap (2026-10-18)
    if (sql.includes("/*ls_prev*/")) {
      // api.stalePrev: the rows as an OVERLAPPING refresh read them before this
      // one's batch landed (the cross-isolate race of 2026-10-17); used once
      const src = api.stalePrev || state; api.stalePrev = null;
      return { results: b.map(id => src.get(id)).filter(Boolean) };
    }
    if (sql.includes("/*lg_open*/")) return { results: goals.filter(g => g.game_id === b[0]).map(g => ({ seq: g.seq, side: g.side, player: g.player || null, minute: g.minute || null, cancelled: g.cancelled ? 1 : 0, held: g.held || 0 })) };
    if (sql.includes("/*lg_name*/")) { const g = goals.find(x => x.game_id === b[3] && x.seq === b[4]); if (g) { g.player = b[0]; g.minute = b[1] || ""; g.tag = b[2] || ""; g.held = 0; } return { results: [], meta: { changes: g ? 1 : 0 } }; }
    if (sql.includes("/*lg_restore*/")) { const g = goals.find(x => x.game_id === b[2] && x.seq === b[3]); if (g) { g.cancelled = 0; g.cancelled_at = 0; g.minute = b[0] || ""; g.tag = b[1] || ""; } return { results: [], meta: { changes: g ? 1 : 0 } }; }
    if (sql.includes("/*fb_forget*/")) { fb.delete(`${b[0]}|${b[1]}`); return { results: [], meta: { changes: 1 } }; }
    if (sql.includes("/*lg_fix*/")) { const g = goals.find(x => x.game_id === b[3] && x.seq === b[4]); if (g) { g.player = b[0]; g.minute = b[1] || ""; g.tag = b[2] || ""; } return { results: [], meta: { changes: g ? 1 : 0 } }; }
    if (sql.includes("/*fb_retitle*/")) { const r = fb.get(`${b[1]}|${b[2]}`); if (r && !r.post_id) r.title = b[0]; return { results: [], meta: { changes: r ? 1 : 0 } }; }
    if (sql.includes("/*lg_confirm*/")) { const g = goals.find(x => x.game_id === b[0] && x.seq === b[1] && x.held && !x.cancelled); if (g) g.held = 0; return { results: [], meta: { changes: g ? 1 : 0 } }; }
    if (sql.includes("/*lg_ins*/")) {
      // the conditional form carries (game_id, changed_at) the refresh diffed against
      if (b.length > 13 && (state.get(b[13]) || {}).changed_at !== b[14]) return { results: [], meta: { changes: 0 } };
      if (goals.find(g => g.game_id === b[0] && g.seq === b[1])) return { results: [], meta: { changes: 0 } };
      goals.push({ game_id: b[0], seq: b[1], side: b[2], player: b[3] || "", minute: b[4] || "", cancelled: 0, cancelled_at: 0, held: b[12] || 0 });
      return { results: [], meta: { changes: 1 } };
    }
    if (sql.includes("/*lg_cancel*/")) {
      for (const g of goals) if (g.game_id === b[1] && g.side === b[2] && g.player === b[3] && g.minute === b[4] && !g.cancelled) { g.cancelled = 1; g.cancelled_at = b[0]; }
      return { results: [] };
    }
    if (sql.includes("/*lg_cancel_last*/")) {
      const mine = goals.filter(g => g.game_id === b[1] && g.side === b[2] && !g.cancelled);
      if (mine.length) { const last = mine[mine.length - 1]; last.cancelled = 1; last.cancelled_at = b[0]; }
      return { results: [] };
    }
    if (sql.includes("/*lg_list*/")) return { results: goals.filter(g => g.game_id === b[0] && !g.cancelled).map(g => ({ side: g.side, player: g.player, minute: g.minute, tag: g.tag || "" })) };
    if (sql.includes("/*lg_row*/")) { const g = goals.find(x => x.game_id === b[0] && x.seq === b[1]); return { first: g ? { cancelled: g.cancelled ? 1 : 0 } : null }; }
    if (sql.includes("/*lg_cancelled*/")) {
      const [gid, side, p1, , m1] = b;
      const hit = goals.filter(g => g.game_id === gid && g.side === side && g.cancelled && (p1 === "" || g.player === p1) && (m1 === "" || g.minute === m1))
                       .sort((x, y) => (y.cancelled_at - x.cancelled_at) || (y.seq - x.seq))[0];
      return { first: hit ? { seq: hit.seq } : null };
    }
    if (sql.includes("/*ls_upsert*/")) {
      const [game_id, c, h, a, hs, as_, live, min, gt, hf, goalsJ, first_seen, seen_at, changed_at] = b;
      const prev = state.get(game_id);
      if (prev && b.length > 14 && prev.changed_at !== b[14]) return { results: [], meta: { changes: 0 } };   // the row moved on
      state.set(game_id, { game_id, c, h, a, hs, as_, live, min, gt, hf, goals: goalsJ, first_seen, seen_at, changed_at });
      return { results: [], meta: { changes: 1 } };
    }
    if (sql.includes("/*ls_purge*/")) return { results: [] };
    if (sql.includes("/*lm_set*/")) { meta.set(b[0], b[1]); return { results: [] };
    }
    if (sql.includes("/*rq_ins*/")) { queue.set(b[0], {}); return { results: [] }; }
    if (sql.includes("/*rq_due*/")) return { results: [] };
    if (sql.includes("/*rq_purge*/")) return { results: [] };
    // ---- fb_posted
    if (sql.includes("/*fb_claim*/")) {
      const k = `${b[0]}|${b[1]}`;
      if (fb.has(k)) return { results: [], changes: 0 };
      fb.set(k, { kind: b[0], ref_id: b[1], title: b[2], claimed_at: b[3], post_id: null });
      return { results: [], changes: 1 };
    }
    if (sql.includes("/*fb_rec*/")) { const r = fb.get(`${b[2]}|${b[3]}`); if (r) { r.post_id = b[0]; r.posted_at = b[1]; } return { results: [], changes: r ? 1 : 0 }; }
    if (sql.includes("/*fb_stale*/")) return { results: [...fb.values()].filter(r => r.kind === b[0] && !r.post_id && r.claimed_at < b[1] && r.claimed_at > b[2]).map(r => ({ ref_id: r.ref_id, title: r.title, claimed_at: r.claimed_at })) };
    // the fallback's lock (2026-11-20): move claimed_at only while it is the value that was read
    if (sql.includes("/*fb_take*/")) {
      const r = fb.get(`${b[1]}|${b[2]}`);
      if (r && !r.post_id && r.claimed_at === b[3]) { r.claimed_at = b[0]; return { results: [], changes: 1 }; }
      return { results: [], changes: 0 };
    }
    if (sql.includes("/*fb_row*/")) { const r = fb.get(`${b[0]}|${b[1]}`); return { first: r ? { post_id: r.post_id, claimed_at: r.claimed_at } : null }; }
    if (sql.includes("/*fb_find*/")) { const r = fb.get(`${b[0]}|${b[1]}`); return { first: r && r.post_id ? { post_id: r.post_id } : null }; }
    if (sql.includes("/*fb_drop*/")) { const r = fb.get(`${b[0]}|${b[1]}`); if (r && !r.post_id) fb.delete(`${b[0]}|${b[1]}`); return { results: [] }; }
    throw new Error("fake D1: unknown statement " + sql.slice(0, 60));
  };
  const mk = (sql) => ({
    sql, _b: [],
    bind(...a) { this._b = a; return this; },
    async all() { return exec(sql, this._b); },
    async first() { const r = exec(sql, this._b); return "first" in r ? r.first : (r.results[0] || null); },
    async run() { const r = exec(sql, this._b); return { success: true, meta: { changes: r.changes ?? 1 } }; },
  });
  const api = { state, fb, goals, meta, stalePrev: null, prepare: (sql) => mk(sql), batch: async (st) => st.map(s => exec(s.sql, s._b)) };
  return api;
}

/* ------------------------------------------------------------- upstream */
const team = (id, name, score) => ({ id, name, score });
const live = (id, comp, h, a, hs, as_, extra = {}) => ({
  id, statusGroup: 3, competitionId: comp, statusText: "الشوط الثاني", shortStatusText: "2",
  gameTime: 70, gameTimeDisplay: "70'", homeCompetitor: team(id * 10, h, hs), awayCompetitor: team(id * 10 + 1, a, as_), ...extra,
});
const sched = (id, comp, h, a, startMs) => ({
  id, statusGroup: 2, competitionId: comp, startTime: new Date(startMs).toISOString(),
  homeCompetitor: team(id * 10, h, -1), awayCompetitor: team(id * 10 + 1, a, -1),
});
// a game/ detail with a goal list (so the store diffs by key, not by score)
const detailFor = {};
const DETAIL = (hs, as_, goals, lineups) => ({ game: {
  statusGroup: 3, homeCompetitor: { id: 1, score: hs, lineups: lineups && lineups.h }, awayCompetitor: { id: 2, score: as_, lineups: lineups && lineups.a },
  members: [{ id: 11, name: "زيزو" }, { id: 12, name: "عمر جابر" }, ...Array.from({ length: 30 }, (_, i) => ({ id: 100 + i, name: `لاعب ${i + 1}` }))],
  events: goals.map(g => ({ eventType: { name: "هدف" }, competitorId: g.s === "h" ? 1 : 2, playerId: g.pid, gameTime: g.m })),
  statusText: "الشوط الثاني", shortStatusText: "2", gameTime: 70, gameTimeDisplay: "70'",
} });
// pos = the feed's field positions (keeper on the goal line, three lines behind him)
const XI = (n, pos = true) => ({
  members: Array.from({ length: n }, (_, i) => ({ id: 100 + i, status: 1,
    ...(pos ? { yardFormation: { fieldLine: i ? 25 * Math.min(4, Math.ceil(i / 3)) : 0, fieldSide: (i % 4) * 33 } } : {}) })),
  formation: "4-3-3", hasFieldPositions: pos });

let LIST = { games: [] };
const fbCalls = [];
const ghCalls = [];
let ghOk = true;
let cardOk = true;
globalThis.fetch = async (url, init) => {
  const u = String(url);
  if (u.includes("/games/current/")) return Response.json(LIST);
  if (u.includes("/web/game/")) {
    const gid = Number(u.match(/gameId=(\d+)/)[1]);
    return detailFor[gid] ? Response.json(detailFor[gid]) : new Response("no", { status: 500 });
  }
  if (u.startsWith("https://api.github.com/")) {
    ghCalls.push(JSON.parse(init.body || "{}"));
    return new Response(null, { status: ghOk ? 204 : 500 });
  }
  if (u.startsWith("https://graph.facebook.com/")) {
    const p = Object.fromEntries(new URLSearchParams(init.body));
    fbCalls.push({ path: u.replace("https://graph.facebook.com/v23.0/", ""), ...p });
    return Response.json({ id: `P${fbCalls.length}`, post_id: `P${fbCalls.length}` });
  }
  return new Response("no", { status: 500 });
};
globalThis.caches = { default: { match: async () => undefined, put: async () => {} } };

const worker = (await import(new URL("../worker.js", import.meta.url).href)).default;
const db = fakeD1();
// LIST_LAG_MS -1 = the list's wait is off for the scenarios below, which test
// the cancel machinery on a score that falls at once; the audit's own
// scenarios at the end of the file run with production's wait (envReal)
const env = { DB: db, FB_PAGE_TOKEN: "tok", LIST_LAG_MS: -1, END_CONFIRM_MS: 0,   // ...and an end is believed at once (block F tests the wait)
              ASSETS: { fetch: async () => new Response(cardOk ? "img" : "no", { status: cardOk ? 200 : 404 }) } };
const tick = () => worker.scheduled({ cron: "* * * * *" }, env, {});
const posts = () => fbCalls.filter(c => c.path === "me/photos" || c.path === "me/feed");

/* ---------------------------------------------- 1 pure helpers */
ck("1 scope: الأهلي in the Egyptian league, مصر in the AFCON qualifiers",
   postScope({ c: 552, h: "الأهلي", a: "سموحة" }) && postScope({ c: 588, h: "مصر", a: "أنغولا" }));
ck("2 scope: the Saudi الأهلي and the Port Said المصري are OUT; Arsenal (every curated club, 2026-10-17) is IN",
   !postScope({ c: 649, h: "الأهلي", a: "التعاون" }) && postScope({ c: 7, h: "أرسنال", a: "توتنهام" })
   && !postScope({ c: 552, h: "المصري", a: "إنبي" }) && postScope({ c: 573, h: "طرابزون سبور", a: "ليل" })
   && !postScope({ c: 7, h: "إيفرتون", a: "توتنهام" }) && CURATED_LIVE.length === 14
   // Al Hilal Omdurman: out of the curated clubs since 2027-01-01 (the user's
   // word) - its own match gets no card; against بيراميدز it is Pyramids' match
   && !postScope({ c: 624, h: "الهلال السوداني", a: "حوريا" }) && postScope({ c: 624, h: "بيراميدز", a: "الهلال السوداني" })
   && !postScope({ c: 624, h: "الهلال", a: "حوريا" }) && !postScope({ c: 624, h: "هلال الساحل", a: "حوريا" })
   // the two Saudi clubs (2026-12-28): their bare names in the Saudi league, the King's Cup and
   // the AFC Champions League - never Libya's «الهلال» / «النصر» (559), never «النصر العماني»
   && postScope({ c: 649, h: "الهلال", a: "الفتح" }) && postScope({ c: 5501, h: "الزلفي", a: "النصر" })
   && postScope({ c: 623, h: "النصر", a: "الوصل" }) && postScope({ c: 623, h: "السد", a: "الهلال" })
   && !postScope({ c: 559, h: "الهلال", a: "الأخضر" }) && !postScope({ c: 559, h: "النصر", a: "الأخضر" })
   && !postScope({ c: 623, h: "النصر العماني", a: "الوصل" }) && !postScope({ c: 649, h: "الفتح", a: "التعاون" })
   && !postScope({ c: 649, h: "الهلال السوداني", a: "التعاون" })
   && postScope({ c: 627, h: "كيتارا", a: "الأهلي" })                       // the Egyptian club in the Confederation Cup
   && !postScope({ c: 627, h: "جامعة ويلوالو أديجرات", a: "الأهلي طرابلس" }));   // the Libyan namesake (2026-10-17)
const gm = goalMessage({ id: 901, c: 552, h: "الزمالك", a: "الإسماعيلي", hs: 2, as: 0 }, { s: "h", p: "زيزو", m: "63", t: "ج" });
ck("3 goal text: spaced score, scorer, minute, penalty, match link, hashtags",
   gm.startsWith("⚽ هدف للزمالك!\nالزمالك 2 - 0 الإسماعيلي") && gm.includes("🥅 زيزو · الدقيقة 63 · ركلة جزاء")
   && gm.includes("https://elgoon.com/m/901") && gm.endsWith("#الجون #الزمالك #الإسماعيلي"), gm);
ck("4 goal text never carries a betting word", !gm.includes("مراهنة"));
// 2026-10-24 (Pyramids 3-0 El Merrikh Bentiu): a score-only goal first seen
// during the break carried the Worker's break label as its minute and the
// post read «الدقيقة استراحة». A minute is a number or nothing.
const gmHT = goalMessage({ id: 902, c: 624, h: "بيراميدز", a: "المريخ بنتو", hs: 3, as: 0 }, { s: "h", m: "استراحة" });
ck("4b the break label is never printed as a minute",
   !gmHT.includes("الدقيقة") && !gmHT.includes("استراحة") && gmHT.startsWith("⚽ هدف لبيراميدز!\nبيراميدز 3 - 0 المريخ بنتو"), gmHT);
import { livePosts } from "../liveposts.js";
const _skip = await livePosts({ DB: fakeD1(), FB_PAGE_TOKEN: "tok" }, { posts: [{ g: { id: 1, c: 552, h: "الزمالك", a: "الإسماعيلي", hs: 1, as: 0 }, seq: 1, ev: { s: "h", m: "70'" } }] });
ck("4d the edge itself refuses a goal post with no scorer (nothing claimed, nothing posted)",
   _skip.skipped === 1 && _skip.posted === 0 && _skip.dispatched === 0, JSON.stringify(_skip));
ck("4c isMinute: digits or digits+digits only",
   isMinute("63") && isMinute("45+2") && !isMinute("استراحة") && !isMinute("") && !isMinute(null));
ck("5 parseLineups: eleven named starters each side, else null",
   parseLineups(DETAIL(0, 0, [], { h: XI(11), a: XI(11) }).game).a.xi.length === 11
   && parseLineups(DETAIL(0, 0, [], { h: XI(11), a: XI(10) }).game) === null);

/* ------------------------------------------- 2 first sight: no posts */
detailFor[901] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 20 }]);
// five+ games: a shorter list is what worker.js treats as a DEGRADED reply
// and re-fetches per competition (the fake would then answer 12 times)
LIST = { games: [
  live(901, 552, "الزمالك", "الإسماعيلي", 1, 0),
  live(902, 7, "إيفرتون", "توتنهام", 1, 1),
  live(903, 649, "الأهلي", "النصر", 1, 0),
  live(904, 11, "خيتافي", "إلتشي", 0, 0),
  live(905, 552, "بيراميدز", "زد", 0, 0),       // never gets a detail: score-only path
  live(906, 17, "بولونيا", "جنوى", 0, 0),
] };
await tick();
ck("6 goals already on the board at first sight are NOT posted", posts().length === 0, JSON.stringify(posts()));
ck("7 ...but they are in the goal log", db.goals.length === 1);

/* -------------------------------------------- 3 a goal discovered live */
detailFor[901] = DETAIL(2, 0, [{ s: "h", pid: 11, m: 20 }, { s: "h", pid: 12, m: 63 }]);
LIST.games[0] = live(901, 552, "الزمالك", "الإسماعيلي", 2, 0);
LIST.games[1] = live(902, 7, "إيفرتون", "توتنهام", 2, 1);     // Everton scores: not a curated club
LIST.games[2] = live(903, 649, "الأهلي", "النصر", 2, 0);      // Saudi Al-Ahli scores: out of scope
await tick();
ck("8 exactly ONE post: the Zamalek goal, as a PHOTO with our card",
   posts().length === 1 && posts()[0].path === "me/photos" && posts()[0].url === "https://elgoon.com/media/matchup-901-preview.jpg",
   JSON.stringify(posts()));
ck("9 the caption is the goal text", (posts()[0].caption || "").startsWith("⚽ هدف للزمالك!\nالزمالك 2 - 0 الإسماعيلي") && posts()[0].caption.includes("عمر جابر"));
ck("10 the lock row records the post id", db.fb.get("goal|901:2") && db.fb.get("goal|901:2").post_id === "P1");

/* ------------------------------------------------ 4 no re-post */
await tick();
ck("11 the same refresh again posts nothing", posts().length === 1);

/* ----------------------------------------------- 5 VAR reversal */
detailFor[901] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 20 }]);
LIST.games[0] = live(901, 552, "الزمالك", "الإسماعيلي", 1, 0);
await tick();
ck("12a a VAR reversal is NOT written on the post at once (user, 2026-12-06: طرابزون سبور 24')",
   !fbCalls.some(c => c.path === "P1") && db.fb.has("goalcancel|901:2") && !db.fb.get("goalcancel|901:2").post_id);
db.fb.get("goalcancel|901:2").claimed_at -= 4 * 60;             // still cancelled three minutes on
await tick();
const edit = fbCalls.find(c => c.path === "P1");
ck("12 a VAR reversal still standing after the wait EDITS the goal's own post", !!edit && edit.message.startsWith("❌ أُلغي الهدف"), JSON.stringify(fbCalls.slice(-1)));
ck("13 ...and posts nothing new", posts().length === 1);

/* ---------------------------------------- 6 score-only goal (no list) */
LIST.games[4] = live(905, 552, "بيراميدز", "زد", 1, 0);
await tick();
// THE HOLD (user, 2026-10-24): a goal only the score knows waits one refresh
ck("14 a score-only goal (no detail) is HELD: logged, not posted",
   posts().length === 1 && db.goals.some(g => g.game_id === 905 && g.held === 1), JSON.stringify(db.goals.filter(g => g.game_id === 905)));
await tick();
ck("14a the next refresh still carrying the score is NOT enough: no name, no post (user, 2026-10-24)",
   posts().length === 1 && db.goals.find(g => g.game_id === 905).held === 1);
detailFor[905] = DETAIL(1, 0, [{ s: "h", pid: 12, m: 70 }]);     // the detail arrives, naming it
await tick();
ck("14b the name is the confirmation: posted once, with the scorer, on the held row",
   posts().length === 2 && posts()[1].caption.startsWith("⚽ هدف لبيراميدز!\nبيراميدز 1 - 0 زد") && posts()[1].caption.includes("🥅 عمر جابر · الدقيقة 70")
   && db.goals.filter(g => g.game_id === 905).length === 1 && db.goals.find(g => g.game_id === 905).held === 0, JSON.stringify(posts().slice(-1)));
await tick();
ck("14c ...and only once", posts().length === 2);

/* ------------------------------- 6b a re-attributed goal is not a goal */
detailFor[901] = DETAIL(1, 0, [{ s: "h", pid: 12, m: 20 }]);          // same score, the scorer corrected
await tick();
ck("14b a corrected scorer (same score) posts nothing and edits nothing",
   posts().length === 2 && !fbCalls.slice(-1).some(c => c.path === "P1" && c.message.includes("كان: الزمالك 1 - 0") && fbCalls.length > 4),
   JSON.stringify(fbCalls.slice(-1)));

/* ------------------------------------------------- 7 no card -> text */
cardOk = false;
LIST.games[4] = live(905, 552, "بيراميدز", "زد", 2, 0);
detailFor[905] = DETAIL(2, 0, [{ s: "h", pid: 12, m: 70 }, { s: "h", pid: 11, m: 80 }]);
await tick();
ck("15 without our card the goal goes out as a text post", posts().length === 3 && posts()[2].path === "me/feed", JSON.stringify(posts().slice(-1)));
cardOk = true;

/* ------------------------------------------------- 8 no token */
const envNoTok = { DB: fakeD1(), ASSETS: env.ASSETS };
const filler = [live(951, 11, "خيتافي", "إلتشي", 0, 0), live(952, 17, "بولونيا", "جنوى", 0, 0),
                live(953, 25, "ماينتس", "أوجسبورج", 0, 0), live(954, 35, "نانت", "لوريان", 0, 0)];
LIST = { games: [live(950, 552, "الأهلي", "سموحة", 0, 0), ...filler] };
await worker.scheduled({ cron: "* * * * *" }, envNoTok, {});
LIST = { games: [live(950, 552, "الأهلي", "سموحة", 1, 0), ...filler] };
const before = fbCalls.length;
await worker.scheduled({ cron: "* * * * *" }, envNoTok, {});
ck("16 no FB_PAGE_TOKEN: the refresh works, nothing is posted, no lock is taken",
   fbCalls.length === before && envNoTok.DB.goals.length === 1 && envNoTok.DB.fb.size === 0);

/* ------------------------------------------------- 9 the official XI */
const now = Date.now();
detailFor[960] = DETAIL(0, 0, [], { h: XI(11), a: XI(10) });     // away XI incomplete
LIST = { games: [
  sched(960, 588, "مصر", "أنغولا", now + 60 * 60 * 1000),          // 60 min away: in the window
  sched(961, 552, "المصري", "إنبي", now + 60 * 60 * 1000),         // not our scope
  sched(962, 552, "الأهلي", "سموحة", now + 3 * 60 * 60 * 1000),    // 3h away: not yet
] };
const n0 = posts().length;
await tick();
ck("17 XI not announced in full yet: nothing posted, no lock", posts().length === n0 && !db.fb.has("xi|960"));
detailFor[960] = DETAIL(0, 0, [], { h: XI(11), a: XI(11) });
await tick();
ck("18 both XIs complete: ONE lineup post, in the window, for مصر only",
   posts().length === n0 + 1 && posts()[n0].caption.startsWith("📋 التشكيل الرسمي: مصر × أنغولا")
   && posts()[n0].caption.includes("(4-3-3)") && posts()[n0].caption.split("لاعب").length === 23, JSON.stringify(posts().slice(-1)));
await tick();
ck("19 the XI is never posted twice", posts().length === n0 + 1);
// 19b-19d (2026-10-20): names without field positions wait for them until
// 55 minutes before kick-off, then go out as they are
LIST = { games: [sched(963, 552, "بترول أسيوط", "الزمالك", now + 60 * 60 * 1000)] };
detailFor[963] = DETAIL(0, 0, [], { h: XI(11), a: XI(11, false) });
ck("19b parseLineups flags the missing positions", parseLineups(detailFor[963].game).pos === false
   && parseLineups(DETAIL(0, 0, [], { h: XI(11), a: XI(11) }).game).pos === true);
await tick();
ck("19c one side without positions, 60 minutes before kick-off: wait, no lock", posts().length === n0 + 1 && !db.fb.has("xi|963"));
LIST = { games: [sched(963, 552, "بترول أسيوط", "الزمالك", now + 52 * 60 * 1000)] };
await tick();
ck("19d ...52 minutes before: the XI goes out as it is", posts().length === n0 + 2
   && posts()[n0 + 1].caption.startsWith("📋 التشكيل الرسمي: بترول أسيوط × الزمالك") && db.fb.get("xi|963").post_id);
ck("20 the window: 44 minutes before is too late to start, 81 too early",
   XI_MIN_MS === 45 * 60 * 1000);

/* ------------------------------------ 10 half-time and full-time (2026-10-17) */
const ht = (id, comp, h, a, hs, as_) => live(id, comp, h, a, hs, as_, { statusText: "شوط", shortStatusText: "شوط", gameTimeDisplay: "45'", gameTime: 45 });
const over = (id, comp, h, a, hs, as_) => live(id, comp, h, a, hs, as_, { statusGroup: 4, statusText: "انتهت", shortStatusText: "انتهت", justEnded: true });
const withStatus = (d, extra) => ({ game: { ...d.game, ...extra } });
const HT_STATUS = { statusText: "شوط", shortStatusText: "شوط", gameTimeDisplay: "45'", gameTime: 45 };
detailFor[970] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 30 }]);
LIST = { games: [live(970, 7, "ليفربول", "برينتفورد", 1, 0), live(971, 7, "إيفرتون", "فولهام", 0, 0), ...filler] };
await tick();                                                    // first sight, in play
const n1 = posts().length;
detailFor[970] = withStatus(DETAIL(1, 0, [{ s: "h", pid: 11, m: 30 }]), HT_STATUS);   // the detail (fresher) says break too
LIST.games[0] = ht(970, 7, "ليفربول", "برينتفورد", 1, 0);
LIST.games[1] = ht(971, 7, "إيفرتون", "فولهام", 0, 0);           // not curated: no post
await tick();
ck("21 the half-time whistle posts ONCE for the curated game, with the score and the scorer",
   posts().length === n1 + 1 && posts()[n1].caption.startsWith("⏸️ نهاية الشوط الأول: ليفربول 1 - 0 برينتفورد")
   && posts()[n1].caption.includes("ليفربول: زيزو 30'") && posts()[n1].caption.includes("الدوري الإنجليزي"),
   JSON.stringify(posts().slice(-1)));
await tick();
ck("22 the break goes on: no second half-time post", posts().length === n1 + 1 && db.fb.has("ht|970"));
detailFor[970] = DETAIL(2, 0, [{ s: "h", pid: 11, m: 30 }, { s: "h", pid: 12, m: 78 }]);
LIST.games[0] = live(970, 7, "ليفربول", "برينتفورد", 2, 0);
await tick();
// 2026-11-20 -> 11-22 goal cards were for the Egyptian and Sudanese sides
// only; the user brought them back for every curated club on 11-22
ck("23 a European curated club's second-half goal posts its «هدف!» again (2026-11-22)",
   posts().length === n1 + 2 && posts()[n1 + 1].caption.startsWith("⚽ هدف لليفربول!\nليفربول 2 - 0 برينتفورد"), JSON.stringify(posts().slice(-1)));
ck("23b goal scope: every curated club IN (الأهلي، بيراميدز، مصر، ليفربول، أرسنال، طرابزون سبور); الهلال السوداني (2027-01-01), the Saudi الأهلي and المصري OUT",
   goalScope({ c: 552, h: "الأهلي", a: "سموحة" }) && goalScope({ c: 624, h: "بيراميدز", a: "الهلال السوداني" })
   && goalScope({ c: 588, h: "مصر", a: "أنغولا" }) && !goalScope({ c: 624, h: "الهلال السوداني", a: "حوريا" })
   && goalScope({ c: 7, h: "ليفربول", a: "برينتفورد" }) && goalScope({ c: 7, h: "أرسنال", a: "توتنهام" })
   && goalScope({ c: 573, h: "طرابزون سبور", a: "ليل" }) && CURATED_LIVE.every(s => s.goals)
   && !goalScope({ c: 7, h: "إيفرتون", a: "فولهام" })
   && goalScope({ c: 649, h: "الهلال", a: "الفتح" }) && goalScope({ c: 623, h: "النصر", a: "الوصل" })
   && !goalScope({ c: 649, h: "الأهلي", a: "التعاون" }) && !goalScope({ c: 552, h: "المصري", a: "إنبي" }));
detailFor[970] = withStatus(DETAIL(2, 0, [{ s: "h", pid: 11, m: 30 }, { s: "h", pid: 12, m: 78 }]), { statusGroup: 4, statusText: "انتهت", shortStatusText: "انتهت" });
LIST.games[0] = over(970, 7, "ليفربول", "برينتفورد", 2, 0);
LIST.games[1] = over(971, 7, "إيفرتون", "فولهام", 1, 1);
await tick();
ck("24 the final whistle posts ONCE for the curated game, with both scorers",
   posts().length === n1 + 3 && posts()[n1 + 2].caption.startsWith("🏁 انتهت المباراة: ليفربول 2 - 0 برينتفورد")
   && posts()[n1 + 2].caption.includes("زيزو 30'") && posts()[n1 + 2].caption.includes("عمر جابر 78'")
   && posts()[n1 + 2].caption.includes("https://elgoon.com/m/970"), JSON.stringify(posts().slice(-1)));
await tick();
ck("25 an ended game stays ended: no second full-time post", posts().length === n1 + 3 && db.fb.has("ft|970") && !db.fb.has("ft|971"));
// the store bug the full-time post exposed: a fresh read with no goal list
// (no detail) must not cancel the logged goals
detailFor[980] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 40 }]);
LIST = { games: [live(980, 11, "برشلونة", "خيتافي", 1, 0), ...filler] };
await tick();
delete detailFor[980];                                            // the detail endpoint fails now
LIST.games[0] = live(980, 11, "برشلونة", "خيتافي", 1, 0, { statusGroup: 4, statusText: "انتهت", shortStatusText: "انتهت" });   // no justEnded, no detail
await tick();
ck("27 an ended game with no goal list keeps its logged goals (not cancelled as VAR)",
   db.goals.filter(x => x.game_id === 980 && !x.cancelled).length === 1
   && posts().slice(-1)[0].caption.includes("برشلونة: زيزو 40'"), JSON.stringify(posts().slice(-1)));
// 2026-10-17 (Betis x Barcelona half-time: «لامين يامال 10'» twice): the same
// (side, scorer, minute) logged twice is a slip of the log, never two goals -
// the whistle text and the card payload name it once
detailFor[981] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 10 }]);
LIST = { games: [live(981, 11, "برشلونة", "ريال بيتيس", 1, 0), ...filler] };
await tick();
db.goals.push({ game_id: 981, seq: 2, side: "h", player: "زيزو", minute: "10", cancelled: 0, cancelled_at: 0 });
detailFor[981] = withStatus(DETAIL(1, 0, [{ s: "h", pid: 11, m: 10 }]), { statusGroup: 4, statusText: "انتهت", shortStatusText: "انتهت" });
LIST.games[0] = over(981, 11, "برشلونة", "ريال بيتيس", 1, 0);
await tick();
ck("27b a scorer row logged twice is named ONCE in the full-time post",
   posts().slice(-1)[0].caption.startsWith("🏁 انتهت المباراة: برشلونة 1 - 0 ريال بيتيس")
   && posts().slice(-1)[0].caption.split("زيزو 10'").length === 2, JSON.stringify(posts().slice(-1)));
ck("26 the pure messages carry hashtags and no betting word",
   htMessage({ id: 1, c: 552, h: "الأهلي", a: "الزمالك", hs: 0, as: 0, goals: [] }).endsWith("#الجون #الأهلي #الزمالك")
   && !ftMessage({ id: 1, c: 552, h: "الأهلي", a: "الزمالك", hs: 1, as: 0, goals: [{ s: "h", p: "زيزو", m: "12", t: "ج" }] }).includes("مراهنة")
   && ftMessage({ id: 1, c: 552, h: "الأهلي", a: "الزمالك", hs: 1, as: 0, goals: [{ s: "h", p: "زيزو", m: "12", t: "ج" }] }).includes("الأهلي: زيزو 12' (ض.ج)"));

/* ----------------------- 10b two refreshes overlap (2026-10-17 Kitara) */
// «هدف! كيتارا 1 - 2 الأهلي» went out at 82' and again at 83': the one-minute
// cron and a visitor's background refresh ran in different isolates, both
// diffed the same 1-1 "before", and the slower one logged the goal under the
// next seq and posted it. The slower one must post NOTHING.
detailFor[990] = DETAIL(1, 1, [{ s: "h", pid: 11, m: 30 }, { s: "a", pid: 21, m: 50 }]);
LIST = { games: [live(990, 627, "كيتارا", "الأهلي", 1, 1), ...filler] };
await tick();                                                     // first sight, 1-1
const nRace = posts().length;
const staleRows = new Map([...db.state].map(([k, v]) => [k, { ...v }]));
const fastAt = Date.now() - 2000;
db.state.set(990, { ...db.state.get(990), as_: 2, changed_at: fastAt });                       // the fast refresh landed 1-2 ...
db.goals.push({ game_id: 990, seq: 3, side: "a", player: "", minute: "82'", cancelled: 0, cancelled_at: 0 });   // ... logged the goal ...
db.fb.set("goal|990:3", { kind: "goal", ref_id: "990:3", title: "x", claimed_at: 1, post_id: "PF" });    // ... and posted it
db.stalePrev = staleRows;                                         // the slow refresh still holds 1-1
delete detailFor[990];                                            // and its detail lagged (score-only path)
LIST.games[0] = live(990, 627, "كيتارا", "الأهلي", 1, 2, { gameTimeDisplay: "83'", gameTime: 83 });
await tick();
ck("20b the slower of two overlapping refreshes posts NO second «هدف!» for the same goal",
   posts().length === nRace && !db.goals.find(g => g.game_id === 990 && g.seq === 4),
   JSON.stringify([posts().slice(-1), db.goals.filter(g => g.game_id === 990)]));
ck("20c ...and leaves the state the faster one wrote (1-2) untouched",
   db.state.get(990).as_ === 2 && db.state.get(990).changed_at === fastAt);

/* --------------------------- 10c the kick-off post (2026-10-18) */
// user: «عايز نعمل بوست عند بداية مباراة للفرق المميزة». An upcoming game has
// no state row, so the kick-off is the FIRST sight of a curated game in play
// within its opening minutes; a game first seen at 70' gets no «انطلقت».
const nKo = posts().length;
// (the DETAIL helper says 70' by default and the detail overrides the list's minute - the kick-off needs 1')
detailFor[985] = withStatus(DETAIL(0, 0, [], undefined), { statusText: "الشوط الأول", shortStatusText: "1", gameTime: 1, gameTimeDisplay: "1'" });
detailFor[986] = DETAIL(0, 0, [], undefined);
LIST = { games: [live(985, 7, "ليفربول", "فياريال", 0, 0, { statusText: "الشوط الأول", shortStatusText: "1", gameTime: 1, gameTimeDisplay: "1'" }),
                 live(986, 7, "تشيلسي", "توتنهام", 0, 0),           // first seen at 70': the store missed the start
                 live(987, 7, "بيرنلي", "فولهام", 0, 0, { gameTime: 1, gameTimeDisplay: "1'" }),   // not curated
                 ...filler] };
await tick();
ck("20d the first sight of a curated game in its opening minute posts «انطلقت المباراة» once, nothing for the others",
   posts().length === nKo + 1 && posts()[nKo].caption.startsWith("🔔 انطلقت المباراة: ليفربول × فياريال")
   && posts()[nKo].caption.includes("https://elgoon.com/m/985") && db.fb.has("ko|985") && !db.fb.has("ko|986") && !db.fb.has("ko|987"),
   JSON.stringify(posts().slice(-1)));
LIST.games[0] = live(985, 7, "ليفربول", "فياريال", 0, 0, { gameTime: 2, gameTimeDisplay: "2'" });
detailFor[985] = withStatus(DETAIL(0, 0, [], undefined), { statusText: "الشوط الأول", shortStatusText: "1", gameTime: 2, gameTimeDisplay: "2'" });
await tick();
ck("20e the next minute posts no second kick-off", posts().length === nKo + 1);

/* --------------------------- 10d the second-half post (2026-11-22) */
// user: «عايز ينزل بوست بداية الشوط الثانى للمباريات». Once, the refresh that
// first sees period 2 in play after the break (or after the first half, when
// a refresh missed the break), in its opening minutes only.
const H1 = (m) => ({ statusText: "الشوط الأول", shortStatusText: "1", gameTime: m, gameTimeDisplay: `${m}'` });
const H2 = (m) => ({ statusText: "الشوط الثاني", shortStatusText: "2", gameTime: m, gameTimeDisplay: `${m}'` });
const nSh = posts().length;
detailFor[3001] = withStatus(DETAIL(1, 0, [{ s: "h", pid: 11, m: 30 }]), H1(40));
LIST = { games: [live(3001, 7, "ليفربول", "برينتفورد", 1, 0, H1(40)), live(3002, 7, "إيفرتون", "فولهام", 0, 0, H1(40)),
                 live(3003, 7, "أرسنال", "توتنهام", 0, 0, H1(40)), live(3005, 7, "ليفربول", "بيرنلي", 0, 0, H1(40)), ...filler] };
await tick();
detailFor[3001] = withStatus(DETAIL(1, 0, [{ s: "h", pid: 11, m: 30 }]), HT_STATUS);
LIST.games[0] = live(3001, 7, "ليفربول", "برينتفورد", 1, 0, HT_STATUS);
LIST.games[1] = live(3002, 7, "إيفرتون", "فولهام", 0, 0, HT_STATUS);
await tick();
const nSh1 = posts().length;
ck("20f the break before it: the half-time post only", nSh1 === nSh + 1 && db.fb.has("ht|3001") && !db.fb.has("sh|3001"));
detailFor[3001] = withStatus(DETAIL(1, 0, [{ s: "h", pid: 11, m: 30 }]), H2(46));
LIST.games[0] = live(3001, 7, "ليفربول", "برينتفورد", 1, 0, H2(46));
LIST.games[1] = live(3002, 7, "إيفرتون", "فولهام", 0, 0, H2(46));     // not curated: no post
LIST.games[2] = live(3003, 7, "أرسنال", "توتنهام", 0, 0, H2(47));       // the break was missed: still a second half
LIST.games[3] = live(3005, 7, "ليفربول", "بيرنلي", 0, 0, H2(62));       // first seen in play at 62': too late to say «انطلق»
LIST.games.push(live(3004, 7, "تشيلسي", "برينتفورد", 0, 0, H2(47)));    // never seen before: no «before», no post
await tick();
const shPosts = posts().slice(nSh1);
ck("20g «▶️ انطلق الشوط الثاني» once per curated game back from the break, with the score and the first-half scorer",
   shPosts.length === 2 && shPosts.some(x => x.caption.startsWith("▶️ انطلق الشوط الثاني: ليفربول 1 - 0 برينتفورد")
     && x.caption.includes("ليفربول: زيزو 30'") && x.caption.includes("https://elgoon.com/m/3001"))
   && db.fb.has("sh|3001") && db.fb.has("sh|3003"), JSON.stringify(shPosts));
ck("20h nothing for a club we do not follow, a game first seen in the second half, or a restart seen past 50'",
   !db.fb.has("sh|3002") && !db.fb.has("sh|3004") && !db.fb.has("sh|3005"));
for (const [i, m] of [[0, 47], [2, 48]]) LIST.games[i] = { ...LIST.games[i], ...H2(m) };
detailFor[3001] = withStatus(DETAIL(1, 0, [{ s: "h", pid: 11, m: 30 }]), H2(47));
await tick();
ck("20i the next minute posts no second «انطلق الشوط الثاني»", posts().length === nSh1 + 2);

/* ------------------------------- 11 the line-up CARD path (2026-10-17) */
const envGh = { ...env, GH_TOKEN: "gh" };
const tickGh = () => worker.scheduled({ cron: "* * * * *" }, envGh, {});
const now2 = Date.now();
detailFor[990] = DETAIL(0, 0, [], { h: XI(11), a: XI(11) });
LIST = { games: [sched(990, 552, "الزمالك", "سموحة", now2 + 60 * 60 * 1000)] };
const n2 = posts().length;
await tickGh();
ck("28 with GH_TOKEN the XI is DISPATCHED to fb-post.yml (xi=<game>), not posted from the edge",
   ghCalls.length === 1 && ghCalls[0].inputs && ghCalls[0].inputs.xi === "990" && posts().length === n2
   && db.fb.has("xi|990") && !db.fb.get("xi|990").post_id, JSON.stringify(ghCalls));
await tickGh();
ck("29 the next minute neither re-dispatches nor posts (the runner's turn)", ghCalls.length === 1 && posts().length === n2);
db.fb.get("xi|990").claimed_at -= 13 * 60;                   // the runner never came back
await tickGh();
ck("30 ...but 12 minutes later the text post goes out as the fallback",
   posts().length === n2 + 1 && posts()[n2].caption.startsWith("📋 التشكيل الرسمي: الزمالك × سموحة") && db.fb.get("xi|990").post_id);
ghOk = false;
detailFor[991] = DETAIL(0, 0, [], { h: XI(11), a: XI(11) });
LIST = { games: [sched(991, 552, "الأهلي", "إنبي", now2 + 60 * 60 * 1000)] };
await tickGh();
ck("31 a failed dispatch falls straight back to the text post", posts().length === n2 + 2 && db.fb.get("xi|991").post_id, JSON.stringify(ghCalls.slice(-1)));
ghOk = true;

/* ------------------------------------ 12 the goal CARD path (2026-10-17) */
const gh0 = ghCalls.length, n3 = posts().length;
detailFor[995] = DETAIL(0, 0, []);
LIST = { games: [live(995, 552, "الأهلي", "كيتارا", 0, 0), ...filler] };
await tickGh();                                                  // first sight
detailFor[995] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 66 }]);
LIST.games[0] = live(995, 552, "الأهلي", "كيتارا", 1, 0);
await tickGh();
const gd = ghCalls.slice(gh0).find(c => c.inputs && c.inputs.goal);
ck("32 with GH_TOKEN a live goal is DISPATCHED as a card (goal=<json>), not posted from the edge",
   !!gd && JSON.parse(gd.inputs.goal).g.id === 995 && JSON.parse(gd.inputs.goal).ev.p === "زيزو" && posts().length === n3
   && db.fb.has("goal|995:1") && !db.fb.get("goal|995:1").post_id, JSON.stringify(ghCalls.slice(gh0)));
ck("33 the claim keeps the WHOLE goal text for the fallback", db.fb.get("goal|995:1").title.includes("\n") && db.fb.get("goal|995:1").title.startsWith("⚽ هدف للأهلي!\nالأهلي 1 - 0 كيتارا"));
await tickGh();
ck("34 the next minute posts nothing (the runner's turn)", posts().length === n3);
db.fb.get("goal|995:1").claimed_at -= 5 * 60;                // the runner never came back
await tickGh();
ck("35 ...after 4 minutes the goal text goes out from the edge", posts().length === n3 + 1 && posts()[n3].caption.startsWith("⚽ هدف للأهلي!\nالأهلي 1 - 0 كيتارا") && db.fb.get("goal|995:1").post_id, JSON.stringify(posts().slice(-1)));
await tickGh();
ck("36 ...once", posts().length === n3 + 1);

/* ---------------------------- 13 half-time / full-time as CARDS (2026-10-17) */
const gh1 = ghCalls.length, n4 = posts().length;
detailFor[996] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 30 }]);
LIST = { games: [live(996, 552, "الزمالك", "إنبي", 1, 0), ...filler] };
await tickGh();                                                  // first sight, in play
detailFor[996] = withStatus(DETAIL(1, 0, [{ s: "h", pid: 11, m: 30 }]), HT_STATUS);
LIST.games[0] = ht(996, 552, "الزمالك", "إنبي", 1, 0);
await tickGh();
const wd = ghCalls.slice(gh1).find(c => c.inputs && c.inputs.whistle);
ck("37 with GH_TOKEN the half-time whistle is DISPATCHED as a card (whistle=<json>) with the logged goals",
   !!wd && JSON.parse(wd.inputs.whistle).kind === "ht" && JSON.parse(wd.inputs.whistle).goals.length === 1
   && JSON.parse(wd.inputs.whistle).goals[0].p === "زيزو" && posts().length === n4 && db.fb.has("ht|996"), JSON.stringify(ghCalls.slice(gh1)));
db.fb.get("ht|996").claimed_at -= 5 * 60;                     // the runner never came back
await tickGh();
ck("38 ...and 4 minutes later the half-time text goes out from the edge",
   posts().length === n4 + 1 && posts()[n4].caption.startsWith("⏸️ نهاية الشوط الأول: الزمالك 1 - 0 إنبي") && posts()[n4].caption.includes("الزمالك: زيزو 30'"), JSON.stringify(posts().slice(-1)));

/* ------- 14 the phantom score-only goal (2026-10-24, Pyramids 2-1 -> 4-0) */
// the list showed an away goal for ONE refresh and no detail named it. With
// THE HOLD the goal is logged, not posted; the next refresh decides.
const n5 = posts().length;
LIST = { games: [live(997, 624, "بيراميدز", "المريخ بنتو", 2, 0), ...filler] };
await tick();                                                    // first sight at 2-0
LIST.games[0] = live(997, 624, "بيراميدز", "المريخ بنتو", 2, 1);
await tick();
ck("39 the refresh that sees a score-only goal posts nothing: the row is held",
   posts().length === n5 && db.goals.some(g => g.game_id === 997 && g.side === "a" && g.held === 1), JSON.stringify(db.goals.filter(g => g.game_id === 997)));
LIST.games[0] = live(997, 624, "بيراميدز", "المريخ بنتو", 2, 0);
await tick();
ck("40 the score back down cancels the held row - the phantom never reaches the page, nothing to edit",
   posts().length === n5 && db.goals.find(g => g.game_id === 997 && g.side === "a").cancelled === 1
   && !fbCalls.slice(-1).some(c => c.message && c.message.includes("لم يُحتسب")), JSON.stringify(fbCalls.slice(-1)));
// a real score-only goal: held, confirmed by the next refresh, posted; and if
// the score falls AFTER that, its post is edited
LIST.games[0] = live(997, 624, "بيراميدز", "المريخ بنتو", 2, 1);
await tick();                                                    // held (seq 2)
await tick();                                                    // still held: no name yet
ck("41 a score-only goal stays held until a detail NAMES it; then it is posted with the name",
   posts().length === n5 && (detailFor[997] = DETAIL(2, 1, [{ s: "h", pid: 11, m: 23 }, { s: "h", pid: 11, m: 28 }, { s: "a", pid: 12, m: 71 }]), true));   // the list must add up to the score or gameDetail drops it
await tick();
ck("41b ...posted once, named, on the held row",
   posts().length === n5 + 1 && posts()[n5].caption.startsWith("⚽ هدف للمريخ بنتو!\nبيراميدز 2 - 1 المريخ بنتو") && posts()[n5].caption.includes("🥅 عمر جابر · الدقيقة 71")
   && db.goals.filter(g => g.game_id === 997 && g.side === "a" && !g.cancelled).length === 1, JSON.stringify(posts().slice(-1)));
const phantomId = `P${fbCalls.indexOf(posts()[n5]) + 1}`;
delete detailFor[997];                                           // the detail fails again; the list falls back to 2-0
LIST.games[0] = live(997, 624, "بيراميدز", "المريخ بنتو", 2, 0);
await tick();
db.fb.get(`goalcancel|997:${db.goals.filter(g => g.game_id === 997 && g.side === "a").slice(-1)[0].seq}`).claimed_at -= 4 * 60;
await tick();
const edit2 = fbCalls.slice(-1)[0];
ck("42 the score falling after the post EDITS it («لم يُحتسب», not «VAR» - nobody named it)",
   posts().length === n5 + 1 && edit2 && edit2.path === phantomId && edit2.message.startsWith("❌ الهدف لم يُحتسب")
   && !edit2.message.includes("VAR") && edit2.message.includes("كان: بيراميدز 2 - 0 المريخ بنتو"), JSON.stringify(edit2));
// the card path (GH_TOKEN): a held goal is not dispatched either; a confirmed
// one is, and its 4-minute text fallback must not resend it once cancelled
const gh2 = ghCalls.length, n6 = posts().length;
LIST = { games: [live(998, 624, "بيراميدز", "المريخ بنتو", 2, 0), ...filler] };
await tickGh();                                                  // first sight
LIST.games[0] = live(998, 624, "بيراميدز", "المريخ بنتو", 2, 1);
await tickGh();
ck("43 with GH_TOKEN a held goal is neither dispatched nor claimed",
   ghCalls.length === gh2 && !db.fb.has("goal|998:1") && posts().length === n6);
LIST.games[0] = live(998, 624, "بيراميدز", "المريخ بنتو", 2, 0);
await tickGh(); await tickGh();
ck("44 ...and once the score fell back, never", ghCalls.length === gh2 && !db.fb.has("goal|998:1") && posts().length === n6);
LIST.games[0] = live(998, 624, "بيراميدز", "المريخ بنتو", 2, 1);
await tickGh();                                                  // held
detailFor[998] = DETAIL(2, 1, [{ s: "h", pid: 11, m: 23 }, { s: "h", pid: 11, m: 28 }, { s: "a", pid: 12, m: 71 }]);
await tickGh();                                                  // named -> dispatched
ck("45 a goal the detail names is dispatched as a card and claimed",
   ghCalls.length === gh2 + 1 && db.fb.has("goal|998:2") && !db.fb.get("goal|998:2").post_id && posts().length === n6, JSON.stringify(ghCalls.slice(-1)));
delete detailFor[998];
LIST.games[0] = live(998, 624, "بيراميدز", "المريخ بنتو", 2, 0);
await tickGh();                                                  // the score is back: the row is cancelled
db.fb.get("goal|998:2").claimed_at -= 5 * 60;                    // the runner never came back
await tickGh();
ck("46 the 4-minute text fallback does NOT resend a cancelled goal; the claim is dropped",
   posts().length === n6 && !db.fb.has("goal|998:2"), JSON.stringify(posts().slice(-1)));
// a detail that names the held goal on the next refresh posts it once, named
const n7 = posts().length;
LIST = { games: [live(999, 552, "الأهلي", "إنبي", 0, 0), ...filler] };
await tick();                                                    // first sight, no detail
LIST.games[0] = live(999, 552, "الأهلي", "إنبي", 1, 0);
await tick();                                                    // held
ck("47 held while no detail names it", posts().length === n7 && db.goals.filter(g => g.game_id === 999).length === 1);
detailFor[999] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 20 }]);
await tick();
ck("48 the detail naming it is the confirmation: posted ONCE, with the name, on the same row",
   posts().length === n7 + 1 && posts()[n7].caption.includes("🥅 زيزو · الدقيقة 20") && db.goals.filter(g => g.game_id === 999).length === 1
   && db.goals.find(g => g.game_id === 999).held === 0, JSON.stringify(posts().slice(-1)) + JSON.stringify(db.goals.filter(g => g.game_id === 999)));
await tick();
ck("49 and never again", posts().length === n7 + 1);

/* ------------- 15 a penalty shoot-out is not a goal list (2026-10-24) */
// El Merrikh 1-0 Horoya: the detail carried the 70' goal AND nine shoot-out
// kicks as «هدف» events (stageId/statusId 11, minute past 120); counted as
// goals, the list no longer matched the score and the match lost its scorer
const n8 = posts().length;
LIST = { games: [live(1000, 624, "الأهلي", "حوريا", 0, 0), ...filler] };
await tick();                                                    // first sight
const so = DETAIL(1, 0, [{ s: "h", pid: 11, m: 70 }]);
for (let i = 0; i < 9; i++) so.game.events.push({ eventType: { name: "هدف", subTypeName: "ركلة جزاء" }, competitorId: i % 2 ? 2 : 1,
                                                  playerId: 100 + i, gameTime: 121 + (i >> 1), stageId: 11, statusId: 11, hideFromLineup: true });
detailFor[1000] = so;
LIST.games[0] = live(1000, 624, "الأهلي", "حوريا", 1, 0);
await tick();
ck("50 the shoot-out kicks are ignored: the one real goal is posted, named",
   posts().length === n8 + 1 && posts()[n8].caption.includes("🥅 زيزو · الدقيقة 70")
   && db.goals.filter(g => g.game_id === 1000 && !g.cancelled).length === 1, JSON.stringify(posts().slice(-1)));

/* ------------------------------------------------ the audit of 2026-11-20 */
// Every scenario above runs with the list's wait switched OFF (env.LIST_LAG_MS
// = -1): they test the cancel machinery itself, on a score that falls at once.
// These run as production does - the list is behind the detail, not a referee.
const envReal = { ...env };
delete envReal.LIST_LAG_MS;
const tickReal = () => worker.scheduled({ cron: "* * * * *" }, envReal, {});
const snapGame = (id) => (JSON.parse(db.meta.get("snapshot")).games || []).find(g => g.id === id);

// H1: the detail gave a goal, the next refresh has only the (older) list
LIST = { games: [live(2001, 552, "الأهلي", "سموحة", 0, 0), ...filler] };
await tickReal();
detailFor[2001] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 60 }]);
LIST.games[0] = live(2001, 552, "الأهلي", "سموحة", 0, 0);       // the list has not caught up
const nA = posts().length;
await tickReal();
const goalPostA = posts()[nA];
ck("A1 the detail's goal is posted while the list still says 0-0",
   posts().length === nA + 1 && goalPostA && goalPostA.caption.startsWith("⚽ هدف للأهلي!\nالأهلي 1 - 0 سموحة"), JSON.stringify(posts().slice(-1)));
const callsA = fbCalls.length;
delete detailFor[2001];                                        // the detail call fails this minute
await tickReal();
ck("A2 a refresh with ONLY the older list does not take the goal back: no edit, no «لم يُحتسب», the row not cancelled",
   fbCalls.length === callsA && db.goals.filter(g => g.game_id === 2001 && g.cancelled).length === 0, JSON.stringify(fbCalls.slice(callsA)));
ck("A3 ...and the page is still served 1-0, not 0-0",
   (snapGame(2001) || {}).hs === 1 && (snapGame(2001) || {}).as === 0, JSON.stringify(snapGame(2001)));
LIST.games[0] = live(2001, 552, "الأهلي", "سموحة", 1, 0);       // the list catches up
await tickReal();
ck("A4 once the list catches up nothing is posted twice", posts().length === nA + 1 && fbCalls.length === callsA);

// H1, the other half: a score that is STILL lower once the list's lag has passed is real
LIST = { games: [live(2002, 552, "الزمالك", "زد", 1, 0), ...filler] };
await tickReal();
LIST.games[0] = live(2002, 552, "الزمالك", "زد", 0, 0);
await tickReal();
ck("B1 inside the wait a lower list score is held", (snapGame(2002) || {}).hs === 1);
db.state.get(2002).changed_at -= 4 * 60 * 1000;                // four minutes later
await tickReal();
ck("B2 after the wait the lower score goes through - a real decision is not hidden for ever",
   (snapGame(2002) || {}).hs === 0, JSON.stringify(snapGame(2002)));

// H2: the detail ended the match; a later refresh has only a list that still says live
LIST = { games: [live(2003, 552, "بيراميدز", "المصري", 2, 0), ...filler] };
await tickReal();
detailFor[2003] = withStatus(DETAIL(2, 0, [{ s: "h", pid: 11, m: 10 }, { s: "h", pid: 11, m: 20 }]),
                             { statusGroup: 4, statusText: "انتهت", shortStatusText: "انتهت" });
const nC = posts().length;
await tickReal();
ck("C1 the detail's final whistle is served and posted once",
   (snapGame(2003) || {}).live === false && posts().length === nC + 1 && posts()[nC].caption.startsWith("🏁"), JSON.stringify(posts().slice(-1)));
delete detailFor[2003];
await tickReal(); await tickReal();
ck("C2 an ended match does not come back to «مباشر» from the list, and gets no second full-time post",
   (snapGame(2003) || {}).live === false && db.state.get(2003).live === 0 && posts().length === nC + 1, JSON.stringify(snapGame(2003)));

// H1, part three: a goal cancelled by the score, then GIVEN AGAIN, is a goal again
LIST = { games: [live(2004, 552, "الأهلي", "الجونة", 0, 0), ...filler] };
await tick();
detailFor[2004] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 33 }]);
LIST.games[0] = live(2004, 552, "الأهلي", "الجونة", 1, 0);
await tick();
delete detailFor[2004];
LIST.games[0] = live(2004, 552, "الأهلي", "الجونة", 0, 0);      // taken back (the wait is off in `env`)
await tick();
ck("D1 the goal is cancelled", db.goals.filter(g => g.game_id === 2004 && !g.cancelled).length === 0);
detailFor[2004] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 33 }]);  // ...and given again
LIST.games[0] = live(2004, 552, "الأهلي", "الجونة", 1, 0);
const nD = posts().length, cD = fbCalls.length;
await tick();
// changed 2026-12-06 (طرابزون سبور 24': posted, «أُلغي», standing again): the
// goal given back is the SAME goal - its row is restored, never a second post,
// and the cancellation still waiting is dropped, so the post was never touched
ck("D2 the same goal given back RESTORES its row: one goal, no second post, the post never edited",
   db.goals.filter(g => g.game_id === 2004).length === 1 && !db.goals.find(g => g.game_id === 2004).cancelled
   && posts().length === nD && fbCalls.length === cD && !db.fb.has("goalcancel|2004:1"), JSON.stringify([db.goals.filter(g => g.game_id === 2004), fbCalls.slice(cD)]));
// ...and when the cancellation was already on the post, it is undone
const pD = db.fb.get("goal|2004:1").post_id;
delete detailFor[2004];
LIST.games[0] = live(2004, 552, "الأهلي", "الجونة", 0, 0);
await tick();
db.fb.get("goalcancel|2004:1").claimed_at -= 4 * 60;
await tick();
ck("D3 a goal still gone after the wait: the post says «أُلغي»",
   fbCalls.slice(-1)[0].path === pD && fbCalls.slice(-1)[0].message.startsWith("❌"), JSON.stringify(fbCalls.slice(-1)));
detailFor[2004] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 33 }]);
LIST.games[0] = live(2004, 552, "الأهلي", "الجونة", 1, 0);
const nD4 = posts().length;
await tick();
ck("D4 given back after that: the same post is edited back to the goal, still no second post",
   fbCalls.slice(-1)[0].path === pD && fbCalls.slice(-1)[0].message.startsWith("✅ الهدف قائم بعد المراجعة\n⚽ هدف للأهلي!\nالأهلي 1 - 0 الجونة")
   && posts().length === nD4 && db.goals.filter(g => g.game_id === 2004 && !g.cancelled).length === 1, JSON.stringify(fbCalls.slice(-1)));

// ...but his goal disallowed at 40' does not swallow a real one of his at 75'
LIST = { games: [live(2005, 552, "الأهلي", "الجونة", 0, 0), ...filler] };
await tick();
detailFor[2005] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 40 }]);
LIST.games[0] = live(2005, 552, "الأهلي", "الجونة", 1, 0);
await tick();
detailFor[2005] = DETAIL(0, 0, []);
LIST.games[0] = live(2005, 552, "الأهلي", "الجونة", 0, 0);
await tick();
detailFor[2005] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 75 }]);
LIST.games[0] = live(2005, 552, "الأهلي", "الجونة", 1, 0);
const nD5 = posts().length;
await tick();
ck("D5 the same scorer's NEW goal 35 minutes later is a new goal: its own row and its own post",
   posts().length === nD5 + 1 && posts()[nD5].caption.includes("الدقيقة 75")
   && db.goals.filter(g => g.game_id === 2005).length === 2 && db.goals.find(g => g.game_id === 2005 && g.seq === 1).cancelled,
   JSON.stringify(db.goals.filter(g => g.game_id === 2005)));

// A STATUS IN THE NAME FIELD (user, 2026-12-06: طرابزون سبور 90+1 - the card
// said «الهدف الغي» as the scorer; the feed then named بول أوناتشو, 3-0 stood)
{
  const withStatus = (d) => { d.game.members.push({ id: 13, name: "الهدف الغي" }); return d; };
  LIST = { games: [live(2006, 78, "طرابزون سبور", "كورام بيليديسبور", 2, 0), ...filler] };
  detailFor[2006] = DETAIL(2, 0, [{ s: "h", pid: 11, m: 10 }, { s: "h", pid: 12, m: 24 }]);
  await tick();
  const nS = posts().length;
  detailFor[2006] = withStatus(DETAIL(3, 0, [{ s: "h", pid: 11, m: 10 }, { s: "h", pid: 12, m: 24 }, { s: "h", pid: 13, m: 91 }]));
  LIST.games[0] = live(2006, 78, "طرابزون سبور", "كورام بيليديسبور", 3, 0);
  {
    await tick();
    ck("H1 «الهدف الغي» is no scorer: nothing is posted, the goal is held from the score",
       posts().length === nS && !posts().some(p => (p.caption || "").includes("الغي"))
       && db.goals.some(g => g.game_id === 2006 && g.held === 1 && !g.player), JSON.stringify(db.goals.filter(g => g.game_id === 2006)));
    detailFor[2006] = DETAIL(3, 0, [{ s: "h", pid: 11, m: 10 }, { s: "h", pid: 12, m: 24 }, { s: "h", pid: 100, m: 91 }]);
    await tick();
    ck("H2 the real scorer arrives: ONE goal post, with his name",
       posts().length === nS + 1 && posts()[nS].caption.includes("🥅 لاعب 1 · الدقيقة 91") && !posts()[nS].caption.includes("الغي"),
       JSON.stringify(posts().slice(nS)));
  }
}

// THE END, CONFIRMED (الزمالك 1-0 النادي الأفريقي, 28 November 2026: the feed
// said «ended» in the 79th minute, the full-time post and the push went out,
// then the match was live again). As production runs: no END_CONFIRM_MS in env.
const envEnd = { ...envReal };
delete envEnd.END_CONFIRM_MS;
const tickEnd = () => worker.scheduled({ cron: "* * * * *" }, envEnd, {});
const ENDED = { statusGroup: 4, statusText: "انتهت", shortStatusText: "انتهت" };
LIST = { games: [live(2010, 552, "الزمالك", "النادي الأفريقي", 1, 0), ...filler] };
detailFor[2010] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 5 }]);
await tickEnd();
db.state.get(2010).first_seen = Date.now() - 97 * 60 * 1000;     // kicked off 97 minutes ago: the 79th minute
detailFor[2010] = withStatus(DETAIL(1, 0, [{ s: "h", pid: 11, m: 5 }]), ENDED);
const nEnd = posts().length;
await tickEnd();
ck("N1 an end the feed claims in the 79th minute is not believed: still live, no minute, no full-time post",
   (snapGame(2010) || {}).live === true && !(snapGame(2010) || {}).min && db.state.get(2010).live === 1 && posts().length === nEnd,
   JSON.stringify([snapGame(2010), posts().slice(nEnd)]));
const claimAt = db.state.get(2010).changed_at;
db.state.get(2010).first_seen = Date.now() - 98 * 60 * 1000;
await tickEnd();
ck("N2 a second refresh inside the wait still holds it, and the claim keeps its own clock",
   (snapGame(2010) || {}).live === true && posts().length === nEnd && db.state.get(2010).changed_at === claimAt);
detailFor[2010] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 5 }]);      // the feed says live again
db.state.get(2010).first_seen = Date.now() - 99 * 60 * 1000;
await tickEnd();
ck("N3 the feed says live again: the match plays on, nothing was posted, the claim is gone",
   (snapGame(2010) || {}).live === true && posts().length === nEnd && Number(db.state.get(2010).hf) !== 9, JSON.stringify(db.state.get(2010)));
detailFor[2010] = withStatus(DETAIL(1, 0, [{ s: "h", pid: 11, m: 5 }]), ENDED);
db.state.get(2010).first_seen = Date.now() - 110 * 60 * 1000;    // long enough to be over
await tickEnd();
ck("N4 an end after the match has run its length is believed at once, posted once",
   (snapGame(2010) || {}).live === false && posts().length === nEnd + 1 && posts()[nEnd].caption.startsWith("🏁"), JSON.stringify(posts().slice(nEnd)));

// ...and a match that really stops early (abandoned) is announced once the claim has stood
LIST = { games: [live(2011, 552, "الأهلي", "إنبي", 0, 0), ...filler] };
detailFor[2011] = DETAIL(0, 0, []);
await tickEnd();
detailFor[2011] = withStatus(DETAIL(0, 0, []), ENDED);
const nEnd2 = posts().length;
await tickEnd();
ck("N5 an early end is held", (snapGame(2011) || {}).live === true && posts().length === nEnd2);
db.state.get(2011).changed_at -= 4 * 60 * 1000;                  // the claim has stood four minutes
if (db.state.get(2011).first_seen) db.state.get(2011).first_seen = Date.now() - 30 * 60 * 1000;
await tickEnd();
ck("N6 a claim the feed keeps to is believed after the wait: ended, one full-time post",
   (snapGame(2011) || {}).live === false && db.state.get(2011).live === 0 && posts().length === nEnd2 + 1, JSON.stringify(snapGame(2011)));

// H4: two refreshes find the same stale claim at the same moment
const { goalFallbacks } = await import(new URL("../liveposts.js", import.meta.url).href);
db.fb.set("goal|3001:1", { kind: "goal", ref_id: "3001:1", title: "⚽ هدف! الأهلي 1 - 0 سموحة\n🥅 زيزو · الدقيقة 12",
                           claimed_at: Math.floor(Date.now() / 1000) - 10 * 60, post_id: null });
const nE = posts().length;
await Promise.all([goalFallbacks(envGh, Date.now()), goalFallbacks(envGh, Date.now()), goalFallbacks(envGh, Date.now())]);
ck("E1 three overlapping fallbacks publish a stale claim ONCE",
   posts().length === nE + 1 && !!db.fb.get("goal|3001:1").post_id, `${posts().length - nE} posts`);
await goalFallbacks(envGh, Date.now());
ck("E2 ...and never again", posts().length === nE + 1);
db.fb.set("goal|3002:1", { kind: "goal", ref_id: "3002:1", title: "⚽ هدف! الزمالك 1 - 0 زد\n🥅 شيكابالا · الدقيقة 5",
                           claimed_at: Math.floor(Date.now() / 1000) - 10 * 60, post_id: null });
db.fb.get("goal|3002:1").claimed_at += 1;                      // the runner took it a moment ago (store.take)
const staleSeen = { ref_id: "3002:1", claimed_at: db.fb.get("goal|3002:1").claimed_at - 1 };
const takeStmt = db.prepare("/*fb_take*/ UPDATE fb_posted SET claimed_at = ? WHERE kind = ? AND ref_id = ? AND post_id IS NULL AND claimed_at = ?");
const rTake = await takeStmt.bind(Math.floor(Date.now() / 1000), "goal", "3002:1", staleSeen.claimed_at).run();
ck("E3 a claim the runner has taken cannot be taken by the fallback that read it before", rTake.meta.changes === 0);

// THE BUDGET (audit 2026-11-20): a refresh in which nothing happened reads no goal log
const realPrepare = db.prepare;
let opened = 0, prepared = 0;
db.prepare = (sql) => { prepared += 1; if (sql.includes("/*lg_open*/")) opened += 1; return realPrepare(sql); };
LIST = { games: [live(4001, 552, "الأهلي", "سموحة", 1, 0), live(4002, 552, "الزمالك", "زد", 0, 0), ...filler] };
detailFor[4001] = DETAIL(1, 0, [{ s: "h", pid: 11, m: 12 }]);
await tick();                                                   // first sight of the two
opened = 0; prepared = 0;
await tick(); await tick();                                     // nothing moves
ck("F1 an idle refresh reads NO goal log, however many games are listed", opened === 0, `${opened} lg_open over two idle refreshes`);
ck("F2 ...and stays a handful of statements, not one per game", prepared / 2 <= 12, `${prepared / 2} statements a refresh for ${LIST.games.length} games`);
opened = 0;
detailFor[4001] = DETAIL(2, 0, [{ s: "h", pid: 11, m: 12 }, { s: "h", pid: 11, m: 40 }]);
LIST.games[0] = live(4001, 552, "الأهلي", "سموحة", 2, 0);
const nF = posts().length;
await tick();
ck("F3 a goal reads the log of THAT game only, and is still logged and posted",
   opened === 1 && posts().length === nF + 1 && db.goals.filter(g => g.game_id === 4001 && !g.cancelled).length === 2, `${opened} lg_open`);
opened = 0;
LIST.games[1] = live(4002, 552, "الزمالك", "زد", 1, 0);         // a score-only goal on the other game
await tick();
ck("F4 a score that moved with no goal list reads its log too (the held row needs the next seq)",
   opened === 1 && db.goals.filter(g => g.game_id === 4002 && g.held).length === 1, `${opened} lg_open`);
db.prepare = realPrepare;

// THE SCORER CORRECTED (user, 2026-12-06: حوريا × بيراميدز - «إبراهيما كابا»
// posted, the feed then gave the goal to «عبد الرحمن مجدي»)
const pidG2 = db.fb.get("goal|4001:2") && db.fb.get("goal|4001:2").post_id;
const nG = posts().length, cG = fbCalls.length;
detailFor[4001] = DETAIL(2, 0, [{ s: "h", pid: 11, m: 12 }, { s: "h", pid: 12, m: 40 }]);   // same 2-0, 40' now عمر جابر
await tick();
const g4001 = db.goals.filter(g => g.game_id === 4001);
ck("G1 a corrected scorer RENAMES the same log row: no new row, nothing cancelled",
   g4001.length === 2 && !g4001.some(g => g.cancelled) && g4001.find(g => g.seq === 2).player === "عمر جابر", JSON.stringify(g4001));
const fixEdit = fbCalls.slice(cG).find(c => c.path === pidG2);
ck("G2 without the runner the wrong post's caption is EDITED to say who scored, nothing new is posted",
   !!pidG2 && !!fixEdit && fixEdit.message.startsWith("✏️ تصحيح: سجّل الهدف عمر جابر وليس زيزو") && posts().length === nG,
   JSON.stringify(fbCalls.slice(cG)));
await tick();
ck("G3 ...once", fbCalls.slice(cG).filter(c => c.path === pidG2).length === 1);
detailFor[4001] = DETAIL(2, 0, [{ s: "h", pid: 11, m: 12 }, { s: "h", pid: 12, m: 41 }]);   // only the minute moved
const cG2 = fbCalls.length;
await tick();
ck("G4 the same scorer at a corrected minute: the row follows, no correction is announced",
   db.goals.find(g => g.game_id === 4001 && g.seq === 2).minute === "41" && fbCalls.length === cG2, JSON.stringify(fbCalls.slice(cG2)));
// the card path: the runner reposts and deletes (fb_post.goal_fix)
detailFor[4010] = DETAIL(0, 0, []);
LIST = { games: [live(4010, 624, "حوريا", "بيراميدز", 0, 0), ...filler] };
await tickGh();
detailFor[4010] = DETAIL(0, 1, [{ s: "a", pid: 11, m: 38 }]);
LIST.games[0] = live(4010, 624, "حوريا", "بيراميدز", 0, 1);
await tickGh();
db.fb.get("goal|4010:1").post_id = "P-WRONG";                    // the runner posted «زيزو»
const ghG = ghCalls.length;
detailFor[4010] = DETAIL(0, 1, [{ s: "a", pid: 12, m: 38 }]);
await tickGh();
const fixD = ghCalls.slice(ghG).find(c => c.inputs && c.inputs.goal);
const fixJ = fixD ? JSON.parse(fixD.inputs.goal) : {};
ck("G5 with GH_TOKEN the correction is DISPATCHED: the new scorer, the wrong post's id and the old name",
   fixJ.seq === 1 && fixJ.ev && fixJ.ev.p === "عمر جابر" && fixJ.fix && fixJ.fix.pid === "P-WRONG" && fixJ.fix.old.p === "زيزو",
   JSON.stringify(ghCalls.slice(ghG)));
await tickGh();
ck("G6 ...once", ghCalls.slice(ghG).filter(c => c.inputs && c.inputs.goal).length === 1);
// a correction that lands while the card is still being drawn: the fallback text must name the right scorer
detailFor[4011] = DETAIL(0, 0, []);
LIST = { games: [live(4011, 624, "حوريا", "بيراميدز", 0, 0), ...filler] };
await tickGh();
detailFor[4011] = DETAIL(0, 1, [{ s: "a", pid: 11, m: 38 }]);
LIST.games[0] = live(4011, 624, "حوريا", "بيراميدز", 0, 1);
await tickGh();
detailFor[4011] = DETAIL(0, 1, [{ s: "a", pid: 12, m: 38 }]);
await tickGh();
ck("G7 an open claim (not posted yet) takes the corrected text, so the fallback cannot post the wrong name",
   db.fb.get("goal|4011:1").title.includes("عمر جابر") && !db.fb.get("goal|4011:1").title.includes("زيزو"), db.fb.get("goal|4011:1").title);

console.log(fails.length ? `\n${fails.length} FAILED: ${fails.join("; ")}` : "\nALL LIVE POST TESTS PASSED");
process.exit(fails.length ? 1 : 0);
