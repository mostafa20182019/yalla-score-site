// Elgoon edge worker.
// - fetch: serve the static site (dist/) exactly as before via the ASSETS binding.
// - scheduled: Cloudflare cron (exact, reliable) triggers the GitHub Action
//   `publish.yml` through the workflow_dispatch API, so data refreshes every
//   30 minutes even though GitHub's own free-tier cron is best-effort/delayed.
//   Requires a `GH_TOKEN` secret on the Worker (fine-grained PAT with
//   Actions: Read & write on mostafa20182019/yalla-score-site).
// - /health + the 15-minute watchdog live in health.js (see its header).

import { healthResponse, watchdog } from "./health.js";
import { pushApi } from "./push.js";
// live Facebook posts (goal / VAR / lineup) for the Egyptian scope - see its header;
// needs the Worker secret FB_PAGE_TOKEN, a no-op without it
import { livePosts, lineupPosts, postScope, curatedLive, goalFallbacks, cancelConfirms, homeScope, isStatusText } from "./liveposts.js";

// Live-scores edge endpoint (/live.json): proxies 365scores' current-games
// feed with a 30s edge cache, so every visitor polls US (cheap, same-origin)
// and 365scores sees at most ~2 requests/minute regardless of traffic.
// Fail-empty by design: any upstream problem returns {games:[]} and the
// static site simply behaves as before (15-min refresh).
const LIVE_COMPS = "552,78,649,7,11,17,25,35,572,624,588,7016,573,627,557,560,554,559,7685,553,7808,6994,5582,6822,564,5481"; // EGY,TUR,KSA,PL,PD,SA,BL1,FL1,UCL,CAF-CL,AFCON-Q,UNL,UEL,CAF-CC,MAR,ALG,TUN,LBY,UECL,EGY-CUP,EGY-LCUP,EGY-2,U17-WC,IRQ,SYR,SDN

const S365_HEADERS = {
  "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
  "Accept": "application/json, text/plain, */*",
  "Accept-Language": "ar,en;q=0.9",
  "Origin": "https://www.365scores.com",
  "Referer": "https://www.365scores.com/",
};

const DETAIL_CAP = 12;   // per cache-miss ceiling on game/ detail calls
// 365scores competitions whose live games get detail calls FIRST (Egyptian
// league + CAF CL + AFCON qualifiers, where مصر plays) — the rest fill the
// remaining cap slots. These are also always fetched individually beside a
// healthy multi reply (the AS Port x Zamalek partial-degradation lesson).
const DETAIL_FIRST = new Set([552, 624, 588, 627, 553, 7808]);   // + the Confederation Cup (Egyptian clubs); + the two Egyptian cups (2026-11-03)

// half-time: measured live on 2026-08-23 (Hull x Man Utd) - during the break
// statusText AND shortStatusText are the bare word "شوط" with gameTimeDisplay
// frozen at 45'; in play they are "الشوط الأول/الثاني" and "1"/"2". So the
// break test is EXACT equality with the bare word - a substring would match
// every in-play status too. The استراحة/half-time/HT checks stay as tolerance
// for other wordings. "نهاية الشوط الأول" is the transitional wording right
// after the HT whistle (FULL phrase only — "نهاية الشوط الثاني" is full-time,
// not a break).
function halfTime(g) {
  const stx = (g.statusText || "").trim(), ssx = (g.shortStatusText || "").trim();
  const st = `${stx} ${ssx} ${g.gameTimeDisplay || ""}`;
  return stx === "شوط" || ssx === "شوط"
    || stx.includes("نهاية الشوط الأول") || ssx.includes("نهاية الشوط الأول")
    || st.includes("استراح") || /half\s*-?\s*time/i.test(st) || /\bHT\b/.test(st);
}

// minute fields for a LIVE game object (list item or detail game — same shape):
// min = display text, gt = numeric minute for the client-side minute clock
// (LIVE_JS advances it locally between polls), hf = half (45+/90+ cap)
// a goal's MINUTE is a number («63», «45+2»). The break label is not one:
// on 2026-10-24 a score-only goal first seen during the break (Pyramids 3-0
// El Merrikh Bentiu) went out as «الدقيقة استراحة», and the card drew the word
// unshaped in its minute chip. No minute beats a wrong one.
const MINUTE_RE = /^\d+(\+\d+)?['′]?$/;   // «70'» / «45+2'» as the feed writes them
const goalMinute = (g) => MINUTE_RE.test(g.min || "") ? g.min : null;

// WHICH PERIOD (hf): 1 / 2 = the two halves, 3 / 4 = the two periods of
// EXTRA TIME. Until 2026-11-20 it was «2 when the feed says "2", else 1» - so
// extra time (كهرباء الإسماعيلية 2-2 سيراميكا, Egypt Cup, 20 November) was
// period 1 and the page's minute clock, which caps a first half at 45, showed
// «45+» through the whole of it (user: «المشكلة بس في الدقيقة»).
// The feed's "1" / "2" stand for the halves. Anything else is read from the
// status words when they name extra time, and from the minute itself
// otherwise: past 105 is the second period of extra time, past 90 the first.
// A SECOND HALF's stoppage (minute 95, status "2") stays period 2.
export function period(g) {
  const ss = (g.shortStatusText || "").trim();
  const gt = Number(g.gameTime) > 0 ? Number(g.gameTime) : 0;
  const txt = `${g.statusText || ""} ${ss}`;
  const et = /إضافي|اضافي|extra/i.test(txt);
  // "2" past minute 105 is the second period of extra time, not a second
  // half with sixteen minutes of stoppage
  if (!et && ss === "2") return gt > 105 ? 4 : 2;
  if (!et && ss === "1" && gt <= 90) return 1;
  if (et || gt > 90) {
    if (/الثاني|second/i.test(txt) && et) return 4;
    if (/الأول|الاول|first/i.test(txt) && et) return 3;
    return gt > 105 ? 4 : 3;
  }
  return gt > 45 && ss !== "1" ? 2 : 1;
}

// THE CLOCK IN SECONDS (ps, 2026-12-05 - the owner: «عايز المباراة اللى شغالة
// لايف تعد بالثوانى... والوقت الضايع يعد برضه»). The game page carries
// preciseGameTime {minutes, seconds, autoProgress, clockDirection}; the list
// does not. Measured live the same evening: 42:31 while gameTime says 43, and
// in stoppage either 45:18 (gameTime 46, «45+1'») or - a match the feed does
// not time past the half - 45:00 held. ps = the whole clock in seconds, and 0
// (= no seconds, the page keeps the minute) unless the clock is one that runs
// forward by itself AND agrees with the feed's own minute. Never in the break.
export function preciseSecs(g) {
  const p = g.preciseGameTime;
  if (!p || p.autoProgress !== true || p.clockDirection !== 1) return 0;
  const m = Number(p.minutes), s = Number(p.seconds), gt = Number(g.gameTime) || 0;
  if (!Number.isInteger(m) || !Number.isInteger(s) || m < 0 || s < 0 || s > 59) return 0;
  if (!(gt > 0) || Math.abs(m + 1 - gt) > 1) return 0;
  return m * 60 + s;
}

export function liveFields(g) {
  const ht = halfTime(g);
  return {
    min: ht ? "استراحة" : (g.gameTimeDisplay || ""),
    gt: !ht && g.gameTime > 0 ? g.gameTime : 0,
    hf: period(g),
    ps: ht ? 0 : preciseSecs(g),
  };
}

// One game/ detail call. 2026-09-02 (Ceramica x Modern Sport): the games/current
// LIST lagged this endpoint by ~2 minutes — a 63' goal was listed while the
// list still said 1-0 at 61'. So the detail is the source of ALL numbers for a
// live game (score, minute, half, goals) and the list only discovers which
// games are live. Returns null on any failure → the caller keeps list values.
// Scorer lines mirror fetch_data._goal_rows(): goal events only (VAR-disallowed
// excluded), own-goal side flip, and the reconciliation guard against THIS
// reply's score — a list that doesn't add up is never published.
// A FINISHED shoot-out's count (2026-12-03). The list's penaltyScore is a
// counter the feed stops updating: اليونان × الإكوادور تحت 17 stayed 2-2 - a
// shoot-out nobody won - and this layer painted it over the page's own 3-2
// for two days. The game page's «ركلات الترجيح» stage (id 11) carries the
// final count. Level or negative = not a result = nothing. A finished
// shoot-out never changes: asked once an isolate (PENS_DONE), not on every
// refresh for the days the list keeps it.
// 2026-12-07 (user: «النتيجة غير صحيحة»): the stage IS the kicks - it was
// read as stage - score, and إسبانيا × الأرجنتين (2-2, stage 4-3) said 2-1.
// The feed also hands the kicks inside the score sometimes (مالي × السنغال
// 7-8 = 2-2 and 5-6): hs / as are the match without them - a shoot-out
// starts level, so score - kicks is taken only when THAT is level
// (fetch_data.pens_from_stages + regular_score, the same rule).
export function pensFromStages(game) {
  const st = ((game || {}).stages || []).find(x => x && x.id === 11);
  const h = (game || {}).homeCompetitor || {}, a = (game || {}).awayCompetitor || {};
  if (!st || h.score == null || a.score == null) return null;
  const ph = Math.round(st.homeCompetitorScore), pa = Math.round(st.awayCompetitorScore);
  if (!(Number.isInteger(ph) && Number.isInteger(pa) && ph >= 0 && pa >= 0 && ph !== pa)) return null;
  let hs = Math.round(h.score), as_ = Math.round(a.score);
  if (hs !== as_ && hs - ph === as_ - pa && hs - ph >= 0) { hs -= ph; as_ -= pa; }
  return { ph, pa, hs, as: as_ };
}
const PENS_DONE = new Map();

async function gameDetail(gid) {
  try {
    const r = await fetch(
      `https://webws.365scores.com/web/game/?appTypeId=5&langId=27&gameId=${gid}`,
      { headers: S365_HEADERS, cf: { cacheTtl: 12, cacheEverything: true } });
    if (!r.ok) return null;
    const game = (await r.json()).game || {};
    const home = game.homeCompetitor || {}, away = game.awayCompetitor || {};
    if (home.score == null || home.score < 0 || away.score == null || away.score < 0) return null;
    const sg = game.statusGroup;
    const pens = sg === 4 ? pensFromStages(game) : null;
    // an ended shoot-out: the score without the kicks (the goals below are
    // checked against it)
    const hs = pens ? pens.hs : Math.round(home.score), as_ = pens ? pens.as : Math.round(away.score);
    const out = {
      hs, as: as_,
      // apply score/status only when the detail carries a known status group
      // (3 live / 4 ended); goals are usable either way
      apply: sg === 3 || sg === 4,
      live: sg === 3,
      ...(sg === 3 ? liveFields(game) : { min: "", gt: 0, hf: 0, ps: 0 }),
      goals: null,
      pens,
    };
    const members = {};
    for (const m of game.members || []) members[m.id] = m.name;
    const goals = [];
    for (const ev of game.events || []) {
      const et = ev.eventType || ev.type || {};
      const nm = typeof et === "object" ? (et.name || "") : String(et);
      if (!nm.includes("هدف")) continue;
      if (nm.includes("ملغ") || nm.includes("ألغي") || nm.includes("الغي")) continue;
      // a penalty SHOOT-OUT kick is a «هدف» event too (stageId 11, statusId 11,
      // gameTime past 120): 2026-10-24 El Merrikh 1-0 Horoya carried nine of
      // them and the list no longer added up to the score, so the match lost
      // its only real scorer. Not a goal; the shoot-out is the result's footnote.
      if (ev.stageId === 11 || ev.statusId === 11 || Number(ev.gameTime) > 120) continue;
      let cid = ev.competitorId;
      if (cid == null) cid = ev.num === 1 ? home.id : -1;
      const player = members[ev.playerId]
        || (ev.player && ev.player.name) || ev.playerName;
      if (!player) continue;
      // a STATUS where the name goes (user, 2026-12-06: طرابزون سبور 90+1 -
      // the goal card said «الهدف الغي» as the scorer, a minute later the
      // feed named بول أوناتشو and the goal stood): not a named goal. Left
      // out, the list stops adding up to the score, so the goal is held until
      // a detail names a real player - the post carries him.
      if (isStatusText(player) || isStatusText(ev.subTypeName)) continue;
      let minute = "";
      const gt = Math.trunc(Number(ev.gameTime));
      if (gt > 0) {
        const add = Math.trunc(Number(ev.addedTime || 0));
        minute = add > 0 ? `${gt}+${add}` : String(gt);
      }
      const sub = `${nm} ${ev.subTypeName || ""}`;
      const tag = sub.includes("عكس") ? "عكسية" : (sub.includes("جزاء") ? "ج" : "");
      // the assister (2026-11-06), same rule as fetch_data._goal_rows: the
      // first of extraPlayers, never on an own goal. goalKey ignores it, so
      // adding it re-logs nothing.
      const xp = Array.isArray(ev.extraPlayers) ? ev.extraPlayers : [];
      const ast = tag !== "عكسية" && xp.length ? (members[xp[0]] || "") : "";
      goals.push({ s: cid === home.id ? "h" : "a", p: player, m: minute, t: tag, ...(ast ? { a: ast } : {}) });
    }
    const cnt = () => [goals.filter(g => g.s === "h").length,
                       goals.filter(g => g.s === "a").length];
    let [ch, ca] = cnt();
    if (ch !== hs || ca !== as_) {
      for (const g of goals) if (g.t === "عكسية") g.s = g.s === "h" ? "a" : "h";
      [ch, ca] = cnt();
    }
    if (ch === hs && ca === as_ && goals.length) out.goals = goals;
    return out;
  } catch (e) { return null; }
}

// /live/ev/<gameId>.json - the cards and substitutions of ONE game, for its
// own match page (2026-11-13, user: «الاحداث مبتجيش بسرعة»). The page's events
// list is baked at build time - a build old and more during a match - while
// its score row is painted from /live.json. The goals of the list already
// follow that reply (LIVE_JS paintTimeline); this gives the other two event
// kinds the same age.
// NOT in /live.json and NOT in the store: every page polls that reply, and a
// card is no reason to write a D1 row. This is the same game/ detail URL the
// live refresh already fetches every 12 s for a live game (shared upstream
// cache), asked only by a visitor who has that match page open.
// A JS port of fetch_data._detail_rows(): eventType id 2 = yellow, 3 = red
// (or «بطاقة» / card in the name; «ثانية» = second yellow = red), substitution
// = «تبديل» / "Substitution" with the player going off first in extraPlayers.
// Only games of the competitions we cover; null on any failure.
// Team stats of one game (match_stats.parse_stats ported): the same six
// numbers the finished page shows, read by stable ids, sides by the game's
// home id. null when the feed has none (the CAF competitions carry none).
const STAT_KEYS = { 76: "xg", 79: "xgot", 3: "shots", 4: "sot", 24: "big", 10: "poss" };
// fetch_data.PLAYER_STATS: the player card's numbers, by the feed's stat type id
const PLAYER_STATS = new Set([30, 27, 26, 76, 3, 4, 46, 19, 45, 54, 39, 41, 86, 55, 56, 23, 35]);
function statNum(v) {
  const s = String(v == null ? "" : v).replace("%", "").replace(",", ".").trim();
  if (s === "") return null;
  const f = Number(s);
  return Number.isFinite(f) ? f : null;
}
export function parseStats(doc, homeId) {
  const out = { h: {}, a: {} };
  const hid = homeId ?? (((doc.games || [])[0] || {}).homeCompetitor || {}).id;
  if (hid == null) return null;
  for (const t of doc.statistics || []) {
    const k = STAT_KEYS[t.id];
    if (!k) continue;
    const v = statNum(t.value);
    if (v != null) out[t.competitorId === hid ? "h" : "a"][k] = v;
  }
  return Object.keys(out.h).length && Object.keys(out.a).length ? out : null;
}
async function statsDoc(gid) {
  try {
    const r = await fetch(
      `https://webws.365scores.com/web/game/stats/?appTypeId=5&langId=27&timezoneName=Africa/Cairo&games=${gid}`,
      { headers: S365_HEADERS, cf: { cacheTtl: 20, cacheEverything: true } });
    if (!r.ok) return null;
    return await r.json();
  } catch (e) { return null; }
}

/* ==========================================================================
 * «آخر ما حدث» - LIVE MOMENTS (2026-12-05).
 *
 * The owner: «لما اضغط على مباراة شغالة... يظهرلى احداث المباراة زى رمية تماس
 * لبرشلونة، كورنر لسيلتا فيجو» - then «ابنيه من غير رميات التماس».
 * The feed names only goals, cards and changes as events; its moment-by-moment
 * strip is a licensed third-party widget and is not ours to use. What it DOES
 * give is a counter per team (corners, offsides, shots on target, the post,
 * free kicks). A counter that rises between two reads close together is a
 * moment: «ركنية لصالح سيلتا فيجو».
 *
 * WHAT IS NEVER SAID
 *  - a moment whose time we do not know: the first read of a game, or a read
 *    after a gap (nobody had the page open), only takes the numbers down;
 *  - a jump of more than MOMENT_JUMP at once (the feed catching up);
 *  - a shot on target that was the goal (the timeline has the goal), and the
 *    free kick an offside flag gives (the offside line says it);
 *  - a moment the feed took back: a counter that drops removes its line.
 * The minute is the FEED's minute at the read that saw the rise - up to about
 * forty seconds after the moment itself.
 *
 * One moment = (kind, side, its number in the match): corner 3 of the home
 * side exists once, whichever data centre saw it first. D1 keeps one row a
 * game (live_moments: the log), written only when the log changes; the last
 * numbers READ live in the edge cache for MOMENT_SEEN_SEC - that is the «two
 * reads close together» test, and it costs no D1 write.
 * ======================================================================== */
export const MOMENT_KEYS = { 8: "co", 9: "of", 4: "so", 25: "po", 13: "fk" };
export const MOMENT_JUMP = 2, MOMENT_KEEP = 40, MOMENT_SEEN_SEC = 90;
export function momentCounts(doc, homeId) {
  const out = { h: {}, a: {} };
  if (homeId == null) return null;
  for (const t of (doc || {}).statistics || []) {
    const k = MOMENT_KEYS[t.id];
    if (!k) continue;
    const v = statNum(t.value);
    if (v != null && Number.isInteger(v) && v >= 0) out[t.competitorId === homeId ? "h" : "a"][k] = v;
  }
  return Object.keys(out.h).length && Object.keys(out.a).length ? out : null;
}
// prev = the numbers of the last read {n, hs, as} (null = none close enough),
// cur = this read {n, hs, as, min}, log = the stored lines [{k, s, n, m}].
// Returns the new log (the same array object when nothing changed).
export function momentDiff(prev, cur, log) {
  let out = log || [];
  const drop = (f) => { const l = out.filter(f); if (l.length !== out.length) out = l; };
  for (const s of ["h", "a"]) {
    const o = s === "h" ? "a" : "h";
    for (const k of Object.values(MOMENT_KEYS)) {
      const now = (cur.n[s] || {})[k];
      if (now == null) continue;
      // the feed took a moment back: its line goes, read after a gap or not
      drop((e) => !(e.k === k && e.s === s && e.n > now));
      if (!prev) continue;
      const was = (prev.n[s] || {})[k];
      if (was == null || now <= was || now - was > MOMENT_JUMP) continue;
      if (k === "so" && (s === "h" ? cur.hs > prev.hs : cur.as > prev.as)) continue;
      if (k === "fk" && ((cur.n[o] || {}).of || 0) > ((prev.n[o] || {}).of || 0)) continue;
      for (let n = was + 1; n <= now; n++) {
        if (out.some((e) => e.k === k && e.s === s && e.n === n)) continue;
        if (out === (log || [])) out = out.slice();
        out.push({ k, s, n, m: cur.min || "" });
      }
    }
  }
  if (out.length > MOMENT_KEEP) out = out.slice(-MOMENT_KEEP);
  return out;
}
const MOMENT_SCHEMA = "CREATE TABLE IF NOT EXISTS live_moments (game_id INTEGER PRIMARY KEY, log TEXT, at INTEGER)";
let momentsReady = false;
// The lines to serve for one game, after taking this read into account.
// Any failure = no lines (the page then shows none): never a guess.
export async function moments(env, cache, gid, cur) {
  try {
    if (!env || !env.DB || !cur || !cur.n) return [];
    if (!momentsReady) { await env.DB.prepare(MOMENT_SCHEMA).run(); momentsReady = true; }
    const key = new Request(`https://elgoon.com/live/mo-seen/${gid}`);
    let prev = null;
    if (cache) {
      const hit = await cache.match(key);
      if (hit) { try { prev = await hit.json(); } catch (e) { prev = null; } }
    }
    const row = await env.DB.prepare("/*mo_get*/ SELECT log FROM live_moments WHERE game_id = ?").bind(gid).first();
    let log = [];
    try { log = row && row.log ? JSON.parse(row.log) : []; } catch (e) { log = []; }
    if (!Array.isArray(log)) log = [];
    // only a game in play says anything; the numbers are taken down either way
    const next = cur.play ? momentDiff(prev, cur, log) : log;
    if (next !== log) {
      await env.DB.prepare("/*mo_put*/ INSERT INTO live_moments (game_id, log, at) VALUES (?, ?, ?) " +
                           "ON CONFLICT(game_id) DO UPDATE SET log = excluded.log, at = excluded.at")
        .bind(gid, JSON.stringify(next), Date.now()).run();
      await env.DB.prepare("/*mo_purge*/ DELETE FROM live_moments WHERE at < ?").bind(Date.now() - STATE_KEEP_MS).run();
    }
    if (cache && cur.play) {
      await cache.put(key, new Response(JSON.stringify({ n: cur.n, hs: cur.hs, as: cur.as }), {
        headers: { "content-type": "application/json", "cache-control": `public, max-age=${MOMENT_SEEN_SEC}` } }));
    }
    return next;
  } catch (e) { return []; }
}

export async function gameEvents(gid) {
  try {
    const [r, sdoc] = await Promise.all([
      fetch(`https://webws.365scores.com/web/game/?appTypeId=5&langId=27&gameId=${gid}`,
            { headers: S365_HEADERS, cf: { cacheTtl: 12, cacheEverything: true } }),
      statsDoc(gid),
    ]);
    const sr = sdoc ? parseStats(sdoc, null) : null;
    if (!r.ok) return null;
    const game = (await r.json()).game || {};
    if (!game.id || !LIVE_COMPS.split(",").includes(String(game.competitionId))) return null;
    const home = game.homeCompetitor || {};
    const members = {}, jersey = {};
    for (const m of game.members || []) { members[m.id] = (m.name || "").trim(); jersey[m.id] = m.jerseyNumber; }
    const side = (ev) => ev.competitorId == null
      ? (ev.num === 1 ? "h" : "a") : (ev.competitorId === home.id ? "h" : "a");
    const minute = (ev) => {
      const gt = Math.trunc(Number(ev.gameTime));
      if (!(gt > 0)) return "";
      const add = Math.trunc(Number(ev.addedTime || 0));
      return add > 0 ? `${gt}+${add}` : String(gt);
    };
    const cards = [], subs = [];
    for (const ev of game.events || []) {
      const et = ev.eventType || ev.type || {};
      const nm = typeof et === "object" ? (et.name || "") : String(et);
      const eid = typeof et === "object" ? et.id : null;
      const low = nm.toLowerCase();
      const player = members[ev.playerId];
      if (eid === 2 || eid === 3 || nm.includes("بطاقة") || low.includes("card")) {
        if (!player) continue;
        const red = eid === 3 || nm.includes("حمراء") || low.includes("red") || nm.includes("ثانية");
        cards.push({ s: side(ev), p: player, m: minute(ev), c: red ? "r" : "y" });
      } else if (nm.includes("تبديل") || low.includes("substitution")) {
        const xp = Array.isArray(ev.extraPlayers) ? ev.extraPlayers : [];
        const other = xp.length ? members[xp[0]] : "";
        if (!player || !other) continue;
        subs.push({ s: side(ev), i: player, o: other, m: minute(ev) });
      }
    }
    // the starting XIs (fetch_data._detail_rows): name, number, position and
    // the live rating; a side counts only with exactly 11 starters
    const lineups = {};
    for (const [k, comp] of [["h", home], ["a", game.awayCompetitor || {}]]) {
      const lu = comp.lineups;
      if (!lu || typeof lu !== "object" || lu.isProbable) continue;   // the feed's guess is not a line-up
      const xi = [];
      for (const mm of lu.members || []) {
        if (mm.status !== 1) continue;
        const pid = mm.id ?? mm.playerId ?? mm.athleteId;
        const n = members[pid];
        if (!n) continue;
        const p = { n };
        if (jersey[pid] != null) p.num = jersey[pid];
        if (mm.position && mm.position.name) p.pos = mm.position.name;
        if (Number(mm.ranking) > 0) p.rt = Number(mm.ranking);
        // his numbers in this match (the player card), the ids
        // fetch_data.PLAYER_STATS keeps - by type id, value as the feed writes it
        const st = {};
        for (const s of mm.stats || []) {
          if (s && PLAYER_STATS.has(s.type) && s.value != null && s.value !== "") st[String(s.type)] = String(s.value);
        }
        if (Object.keys(st).length) p.st = st;
        xi.push(p);
      }
      if (xi.length === 11) {
        const f = lu.formation;
        lineups[k] = { f: typeof f === "string" ? f : ((f && f.name) || ""), xi };
        // the bench (fetch_data._detail_rows): the members marked 2 = Substitute
        const b = [];
        for (const mm of lu.members || []) {
          if (mm.status !== 2) continue;
          const pid = mm.id ?? mm.playerId ?? mm.athleteId;
          const n = members[pid];
          if (!n) continue;
          const p = { n };
          if (jersey[pid] != null) p.num = jersey[pid];
          if (mm.position && mm.position.name) p.pos = mm.position.name;
          b.push(p);
        }
        if (b.length) lineups[k].b = b;
      }
    }
    // the substitution orientation guard of _detail_rows: the player coming
    // ON is never a starter - when most changes say otherwise, the feed's
    // convention is the reverse of ours here, so swap them all
    const starters = new Set(Object.values(lineups).flatMap((l) => l.xi.map((p) => p.n)));
    if (subs.length && starters.size) {
      const wrong = subs.filter((s) => starters.has(s.i) && !starters.has(s.o)).length;
      const right = subs.filter((s) => starters.has(s.o) && !starters.has(s.i)).length;
      if (wrong > right) for (const s of subs) [s.i, s.o] = [s.o, s.i];
    }
    // the stats reply names its own home; re-read it against THIS game's
    const stats = sr && (sr.h || sr.a) ? sr : null;
    // what «آخر ما حدث» needs from this read (moments(), taken off the reply
    // by the route): the counters, the score, the feed's minute, and whether
    // the ball is in play (live and not the break)
    const lf = game.statusGroup === 3 ? liveFields(game) : null;
    const mn = momentCounts(sdoc, home.id);
    const _mo = mn && home.score != null && (game.awayCompetitor || {}).score != null
      ? { n: mn, hs: Math.round(home.score), as: Math.round(game.awayCompetitor.score),
          min: lf && MINUTE_RE.test(lf.min || "") ? lf.min : "",
          play: !!lf && lf.min !== "استراحة" && MINUTE_RE.test(lf.min || "") } : null;
    return { id: game.id, live: game.statusGroup === 3, cards, subs,
             ...(Object.keys(lineups).length ? { lineups } : {}),
             ...(stats ? { stats } : {}), _mo };
  } catch (e) { return null; }
}

async function fetchGames(url) {
  const r = await fetch(url, {
    headers: S365_HEADERS,
    cf: { cacheTtl: 12, cacheEverything: true },
  });
  if (!r.ok) return null;
  return (await r.json()).games || [];
}

// The upstream read, as DATA (games + flags). liveScores() wraps it in the
// Response the pre-store code served; refreshLive() feeds it into the D1 store.
async function liveScoresData() {
  const base =
    "https://webws.365scores.com/web/games/current/?appTypeId=5" +
    "&langId=27&timezoneName=Africa/Cairo&showOdds=false";
  const games = [];
  const upcoming = [];    // scheduled games of the live-post scope (lineup window), see liveposts.js
  const wantDetail = [];  // {idx, gid, live, first} — live games + just-ended with a goal
  let ok = false, src = "multi", dt = 0;
  try {
    let raw = null;
    try { raw = await fetchGames(`${base}&competitions=${LIVE_COMPS}`); } catch (e) { raw = null; }
    // 365scores intermittently serves the multi-competition query a degraded
    // near-empty reply (2026-09-01: ONE scheduled PL game, HTTP 200, while a
    // live Egyptian match was in play — single-competition queries kept
    // returning everything). A healthy multi reply carries today's whole
    // window (~dozens of games), so a tiny list = degraded → refetch split
    // per competition and merge (lists are disjoint, no dedup needed).
    if (!raw || raw.length < 5) {
      src = "split";
      const per = await Promise.all(LIVE_COMPS.split(",").map(c =>
        fetchGames(`${base}&competitions=${c}`).catch(() => null)));
      raw = [];
      ok = false;
      for (const list of per) if (list) { ok = true; raw.push(...list); }
    } else {
      ok = true;
      // Partial degradation (2026-09-04): the multi-comp reply was a healthy
      // size yet MISSED the just-ended CAF CL game (AS Port x Zamalek, sg 4)
      // that the single-comp query returned - so /live.json had no final
      // score for it and the match page stayed on the baked "مباشر" dashes.
      // The Egyptian-scope comps are what the site is FOR: always fetch them
      // individually too and merge by game id (2 extra edge-cached calls).
      const extra = await Promise.all([...DETAIL_FIRST].map(c =>
        fetchGames(`${base}&competitions=${c}`).catch(() => null)));
      const seen = new Set(raw.map(g => g.id));
      for (const list of extra) for (const g of list || []) {
        if (!seen.has(g.id)) { seen.add(g.id); raw.push(g); src = "multi+egy"; }
      }
    }
    for (const g of raw) {
        const sg = g.statusGroup;            // 2 scheduled / 3 live / 4 ended
        if (sg === 2 && g.id && g.startTime) {
          const u = { id: g.id, c: g.competitionId || 0, h: (g.homeCompetitor || {}).name || "",
                      a: (g.awayCompetitor || {}).name || "", start: Date.parse(g.startTime) };
          if (u.start && postScope(u)) upcoming.push(u);
        }
        if (sg !== 3 && sg !== 4) continue;  // live + finished (final score)
        const h = g.homeCompetitor || {}, a = g.awayCompetitor || {};
        if (h.score == null || h.score < 0 || a.score == null || a.score < 0) continue;
        // half-time / minute fields: see halfTime() + liveFields() above
        const lf = sg === 3 ? liveFields(g) : { min: "", gt: 0, hf: 0 };
        const c = g.competitionId || 0;
        games.push({
          id: g.id || 0,
          h: h.name || "", a: a.name || "",
          hs: Math.round(h.score), as: Math.round(a.score),
          live: sg === 3,
          // min/gt/hf: minute text + numeric minute + half for the client-side
          // minute clock (LIVE_JS advances it locally between polls)
          min: lf.min, gt: lf.gt, hf: lf.hf,
          // 365scores competition id — LIVE_JS disambiguates same-name clubs
          // across leagues with it (الأهلي = Al Ahly Egypt AND Al-Ahli Saudi)
          c,
          // a shoot-out's kicks (2026-11-10): 365scores' penaltyScore WHILE
          // the shoot-out is on - the running count. After the whistle that
          // counter is not the result (see pensFromStages): an ended game
          // carries the game page's count or none.
          ...(sg === 3 && (h.penaltyScore ?? -1) >= 0 && (a.penaltyScore ?? -1) >= 0
              ? { ph: Math.round(h.penaltyScore), pa: Math.round(a.penaltyScore) } : {}),
          ...(sg === 4 && PENS_DONE.has(g.id) ? PENS_DONE.get(g.id) : {}),
          // the kick-off day in Cairo: LIVE_JS paints a row only when its
          // data-d is this day - two clubs meeting twice in a week (league +
          // cup) must not have one result painted over the other fixture
          d: g.startTime ? cairoDate(Date.parse(g.startTime)) : "",
        });
        // detail call: EVERY live game (fresher score/minute than the list)
        // plus just-ended games with a goal the static build hasn't caught yet
        // ... and an ended shoot-out whose count is not known yet (once)
        const shoot = sg === 4 && !PENS_DONE.has(g.id)
          && (((h.penaltyScore ?? -1) >= 0 && (a.penaltyScore ?? -1) >= 0) || /ترجيح/.test(g.statusText || ""));
        if (g.id && (sg === 3 || shoot || (g.justEnded === true && (h.score > 0 || a.score > 0)))) {
          wantDetail.push({ idx: games.length - 1, gid: g.id, live: sg === 3,
                            first: DETAIL_FIRST.has(c) });
        }
    }
    // priority: live before just-ended, Egyptian/CAF before the rest, capped —
    // each detail call is itself edge-cached 12s so bursts collapse upstream.
    // Games past the cap simply keep their list values (the old behaviour).
    wantDetail.sort((x, y) => ((y.live ? 2 : 0) + (y.first ? 1 : 0))
                            - ((x.live ? 2 : 0) + (x.first ? 1 : 0)));
    await Promise.all(wantDetail.slice(0, DETAIL_CAP).map(async (w) => {
      const d = await gameDetail(w.gid);
      if (!d) return;
      const g = games[w.idx];
      // override ONLY games the LIST says are live: a match the list has
      // already ended must never come back to life because the detail
      // endpoint is slower to record the final whistle (live data may move
      // forward from another source, never backwards). Just-ended games get
      // their goals only.
      if (d.apply && w.live) {
        g.hs = d.hs; g.as = d.as; g.live = d.live;
        g.min = d.min; g.gt = d.gt; g.hf = d.hf;
        g.ps = d.live ? (d.ps || 0) : 0;   // the clock in seconds: the detail's alone
        g.ds = 1;                 // read from the DETAIL this refresh (storeApply: the stronger source)
        dt++;
      }
      if (d.goals) g.goals = d.goals;
      if (d.pens && !g.live) {
        g.ph = d.pens.ph; g.pa = d.pens.pa;
        g.hs = d.pens.hs; g.as = d.pens.as;     // the list's score may carry the kicks
        PENS_DONE.set(w.gid, d.pens);
        if (PENS_DONE.size > 500) PENS_DONE.delete(PENS_DONE.keys().next().value);
      }
    }));
  } catch (e) { /* fail-empty */ }
  return { games, ok, src, dt, upcoming };
}

function liveResponse(data, extra = {}) {
  // an upstream failure must NOT be cached - visitors would all go quiet
  // for minutes mid-match; mark it uncacheable instead
  return new Response(JSON.stringify({ ...data, ts: Date.now(), ...extra }), {
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": data.ok ? "public, max-age=10, s-maxage=5" : "no-store",
    },
  });
}

async function liveScores() {
  return liveResponse(await liveScoresData());
}

/* ==========================================================================
 * The live store (2026-09-13) — a goal, once seen, is REMEMBERED.
 *
 * User's diagnosis, exactly right: «هو معندوش حاجة ثابتة تقول إن فيه هدف».
 * Until now every visit re-read 365scores (a cold /live.json waited on the
 * list + up to 12 detail calls, and an upstream hiccup meant dashes), and a
 * goal existed nowhere on our side until the match was over.
 *
 * Now D1 keeps one row per game the upstream lists today (live_state: score,
 * minute, half, status, the goal list) plus an append-only goal log
 * (live_goals: one row per goal the moment it appears; a VAR reversal marks
 * it cancelled rather than deleting it). /live.json is served FROM the store
 * in milliseconds and the store is refreshed from 365scores in the
 * background - at most once per REFRESH_SEC across all visitors - and by a
 * one-minute cron when nobody is watching.
 *
 * The user's firm rule («لا نعرض رقمًا قد يكون خطأ») is kept by age: a stored
 * row is served only while upstream re-confirmed it within LIVE_TTL_SEC;
 * older rows are not shown (the page falls back to dashes exactly as before).
 * The store never overrides upstream: it is memory, not authority. This does
 * not make 365scores faster - it removes OUR waiting and OUR forgetting.
 * ======================================================================== */
const REFRESH_SEC  = 12;   // background refresh cadence while visitors poll
const LIVE_TTL_SEC = 90;   // a snapshot older than this is not served
const STATE_KEEP_MS = 2 * 24 * 3600 * 1000;   // drop state rows nobody lists any more
// One refresh writes: the snapshot row, the games that CHANGED, and any new
// goals. An unchanged game costs nothing - see storeRead for how freshness is
// proved without touching every row.
const STORE_SCHEMA = [
  "CREATE TABLE IF NOT EXISTS live_state (game_id INTEGER PRIMARY KEY, c INTEGER, h TEXT, a TEXT, " +
  "hs INTEGER, as_ INTEGER, live INTEGER, min TEXT, gt INTEGER, hf INTEGER, goals TEXT, " +
  "first_seen INTEGER, seen_at INTEGER, changed_at INTEGER)",
  "CREATE TABLE IF NOT EXISTS live_goals (game_id INTEGER, seq INTEGER, side TEXT, player TEXT, " +
  "minute TEXT, tag TEXT, score_h INTEGER, score_a INTEGER, c INTEGER, h TEXT, a TEXT, " +
  "seen_at INTEGER, cancelled INTEGER DEFAULT 0, cancelled_at INTEGER, PRIMARY KEY (game_id, seq))",
  "CREATE TABLE IF NOT EXISTS live_meta (k TEXT PRIMARY KEY, v TEXT)",
  // the post-match report queue - see THE REPORT QUEUE below
  "CREATE TABLE IF NOT EXISTS report_queue (game_id INTEGER PRIMARY KEY, c INTEGER, h TEXT, a TEXT, " +
  "hs INTEGER, as_ INTEGER, ended_at INTEGER, due_at INTEGER, tries INTEGER DEFAULT 0, " +
  "done_at INTEGER, done_why TEXT)",
];
let storeReady = false;
async function ensureStore(env) {
  if (storeReady || !env.DB) return;
  await env.DB.batch(STORE_SCHEMA.map(q => env.DB.prepare(q)));
  // live_goals.held (2026-10-24): a score-only goal waits one refresh before
  // it is posted. Added after the table existed, so it is an ALTER on its
  // own - a batch would fail as a whole on «duplicate column» every run after
  // the first.
  try { await env.DB.prepare("ALTER TABLE live_goals ADD COLUMN held INTEGER DEFAULT 0").run(); } catch (e) { /* already there */ }
  storeReady = true;
}

/* ==========================================================================
 * THE REPORT QUEUE (2026-09-13) - a curated club's match gets its report
 * because the match ENDED, not because a slot came round.
 *
 * The site published a preview for 16 of the last 16 curated matches and a
 * report for 8. Nothing was broken: four fixed slots a day, one article per
 * slot, previews and reports competing for the same four - and a match that
 * ended at 23:00 had one chance the next afternoon before its window closed.
 *
 * The final whistle is a fact this Worker already learns every minute: the
 * live store sees a game go from live to ended. So it writes the match into
 * report_queue with a due time ~30 minutes later (long enough for the goal
 * list and the lineups to reach data/, short enough to still be news), and
 * the one-minute cron dispatches match-article.yml when that time comes.
 *
 * The queue row closes when a report for that match_id exists in `articles`
 * (D1 is the writer for articles since 2026-09-10), so a retry cannot produce
 * a second one. It gives up after REPORT_TRIES and leaves the match to the
 * four slots, which stay exactly as they were - a safety net, no longer the
 * only path. The dispatch carries kind=report and NO match_id: match_brief.py
 * --pick --kind report re-decides at run time and owns the daily cap, so
 * there is one place where "how many reports today" is answered.
 * ======================================================================== */
const REPORT_DELAY_MS = 30 * 60 * 1000;   // final whistle -> dispatch
const REPORT_RETRY_MS = 25 * 60 * 1000;   // and again, if no report appeared
const REPORT_TRIES    = 3;                // then leave it to the fixed slots
const REPORT_KEEP_MS  = 3 * 24 * 3600 * 1000;   // purge queue rows this old
// mirrors match_brief.REPORT_DAILY_CAP - here only to avoid dispatching a run
// that would decline anyway; match_brief.py is the authority. It said 4 while
// match_brief said 6, and since the fixed slots stopped (2026-11-26) this
// queue is the only path: 4 was the real cap. 2026-12-03: 6, and a report of
// a HOME side (liveposts.homeScope = match_brief.HOME_SLUGS) is dispatched
// whatever the count - الأهلي 4-0, الزمالك 1-0 and بيراميدز 2-0 in Africa
// (28-29 Nov) waited behind four European reports and were never written.
const REPORT_DAILY_CAP = 6;

// The curated clubs the report queue and the live posts share live in
// liveposts.js (CURATED_LIVE / curatedLive) - one list, imported above.
const cairoDate = (ms) => new Intl.DateTimeFormat("en-CA", {
  timeZone: "Africa/Cairo", year: "numeric", month: "2-digit", day: "2-digit",
}).format(new Date(ms));

const REPORT_INS = "/*rq_ins*/ INSERT OR IGNORE INTO report_queue (game_id, c, h, a, hs, as_, " +
  "ended_at, due_at, tries) VALUES (?,?,?,?,?,?,?,?,0)";

const KICKOFF_MAX_MIN = 5;   // a game first seen in play past this minute gets no «انطلقت» post
const SECOND_HALF_MAX_MIN = 50;   // ...and a second half first seen past 50' gets no «انطلق الشوط الثاني»
const LS_PREV_CHUNK = 80;    // game ids per ls_prev query: D1 allows 100 bound parameters (2026-10-18)
const GOAL_INS = "/*lg_ins*/ INSERT OR IGNORE INTO live_goals (game_id, seq, side, player, minute, tag, " +
  "score_h, score_a, c, h, a, seen_at, held) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)";
// The same insert, applied only while the game's state row is still the one
// this refresh diffed against (changed_at unchanged). Two refreshes overlap
// across isolates - the one-minute cron and a visitor's background refresh -
// and both diff the same "before"; without this the second one logged the
// same goal under the next seq and posted it again (2026-10-17, Kitara x
// Al Ahly: «هدف! 1 - 2» at 82' and again at 83').
const GOAL_INS_IF = "/*lg_ins*/ INSERT OR IGNORE INTO live_goals (game_id, seq, side, player, minute, tag, " +
  "score_h, score_a, c, h, a, seen_at, held) SELECT ?,?,?,?,?,?,?,?,?,?,?,?,? " +
  "WHERE EXISTS (SELECT 1 FROM live_state WHERE game_id = ? AND changed_at IS ?)";
const META_SET = "/*lm_set*/ INSERT INTO live_meta (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v";

async function storeRead(env, now) {
  // ONE ROW. This used to scan live_state on every serve, which measured at
  // 113 rows a request (two days of games) against a free tier of 5M a day -
  // about 40% of the quota spent on re-assembling an answer the refresh had
  // already assembled, and on 2026-09-16 the read limit ran out and stopped
  // article publishing. So the snapshot now carries the payload it describes,
  // exactly as the write side was fixed the day before: one row per refresh
  // instead of one per game.
  //
  // live_state is still the record - storeApply diffs against it and the goal
  // log hangs off it. It is simply no longer on the serving path.
  const metaRows = await env.DB
    .prepare("/*ls_snap*/ SELECT v FROM live_meta WHERE k = 'snapshot'").all();
  const meta = ((metaRows.results || [])[0]) || null;
  let rr = ((metaRows.meta || {}).rows_read) || 0;
  let snap = null;
  try { snap = meta && meta.v ? JSON.parse(meta.v) : null; } catch (e) { snap = null; }
  const last = snap && snap.ts ? Number(snap.ts) : 0;
  // the age rule, once for the whole answer: serve only while the last
  // upstream read is young enough to still be true
  const live = last && (now - last) <= LIVE_TTL_SEC * 1000;
  let games = live && Array.isArray(snap.games) ? snap.games : [];
  if (live && !Array.isArray(snap.games) && Array.isArray(snap.ids)) {
    // A snapshot written by the previous version: it names the ids but not the
    // games. Rather than serve dashes for the minute until the next refresh,
    // fall back to the old scan once. Nothing writes this shape any more, so
    // this path disappears on its own.
    const rows = await env.DB.prepare("/*ls_rows*/ SELECT * FROM live_state").all();
    rr += ((rows.meta || {}).rows_read) || 0;
    const ids = new Set(snap.ids);
    games = (rows.results || []).filter(r => ids.has(r.game_id)).map(r => ({
      id: r.game_id, h: r.h, a: r.a, hs: r.hs, as: r.as_, live: !!r.live,
      min: r.min || "", gt: r.gt || 0, hf: r.hf || 0, c: r.c || 0,
      ...(r.goals ? { goals: JSON.parse(r.goals) } : {}),
    }));
  }
  return { games, last, rr };
}

// one scorer spelled two ways is not a correction (liveposts.js arNorm)
const arNormW = (x) => (x || "").replace(/[أإآ]/g, "ا").replace(/ة/g, "ه").replace(/ى/g, "ي").replace(/\s+/g, " ").trim();

// the same goal on both sides: side + player + minute
const goalKey = (g) => `${g.s}|${g.p || ""}|${g.m || ""}`;

// LIVE DATA NEVER MOVES BACKWARDS FROM THE WEAKER SOURCE (audit 2026-11-20).
// A game is read from two places: its DETAIL (fresher - marked g.ds by
// liveScoresData) and the LIST (about two minutes behind). The detail is
// asked for every live game, but one call can fail, and on a busy evening a
// game can fall past DETAIL_CAP - that refresh then has only the list. Until
// this guard such a refresh could UNDO what the detail had already said:
//   - a goal the detail gave (1-0, posted) met a list still on 0-0: the score
//     path saw «the score went down», cancelled the goal and edited its
//     Facebook post to «الهدف لم يُحتسب» - the page went 1-0, 0-0, 1-0;
//   - a match the detail had ended (full-time post out) met a list still
//     saying live, and was served «مباشر» again.
// So a list-only read never revives an ended match, and never lowers a score
// while the stored one is younger than the list's lag (LIST_LAG_MS): it is
// behind, not a VAR decision. A score still lower after that is real and
// goes through as before; a read from the detail is never held back.
export const LIST_LAG_MS = 3 * 60 * 1000;
export function forwardOnly(g, p, now, lag = LIST_LAG_MS) {
  if (!p || g.ds) return g;
  if (!p.live && g.live) {
    g.live = false; g.hs = p.hs; g.as = p.as_; g.min = ""; g.gt = 0; g.hf = 0; g.ps = 0;
    return g;
  }
  const young = p.changed_at != null && now - Number(p.changed_at) <= lag;
  if (young && (g.hs < p.hs || g.as < p.as_)) {
    g.hs = Math.max(g.hs, p.hs); g.as = Math.max(g.as, p.as_);
  }
  return g;
}

// THE END, CONFIRMED (user, 2026-11-30: «الدقيقة 79 وبعدين بعت notification ان
// الماتش انتهى... الماتش رجع تانى انه شغال»). الزمالك 1-0 النادي الأفريقي, 28
// November: the feed said «ended» for a moment in the 79th minute, the store
// believed it at once, and the full-time post, the push and the page all said
// the match was over - then it came back to life.
// A live game the feed now calls ended is believed at once only when it has
// been in the store long enough to be over (END_SURE_MS since its first
// sight: 90 minutes and the break need more). Earlier than that the end is a
// CLAIM: the game stays live, WITHOUT a minute (none beats a wrong one), the
// claim is stamped on the row (hf = END_CLAIM, changed_at = now), and the
// whistle goes only when the feed still says ended END_CONFIRM_MS later. A
// feed that says live again in between just carries on. A match really
// abandoned, or one the store first saw late, is announced that much later.
export const END_SURE_MS = 105 * 60 * 1000, END_CONFIRM_MS = 3 * 60 * 1000, END_CLAIM = 9;
export function endClaim(g, p, now, confirm = END_CONFIRM_MS) {
  if (!p || !p.live || g.live || !(confirm > 0)) return g;
  if (p.first_seen != null && now - Number(p.first_seen) >= END_SURE_MS) return g;
  if (Number(p.hf) === END_CLAIM && p.changed_at != null && now - Number(p.changed_at) >= confirm) return g;
  g.live = true; g.min = ""; g.gt = 0; g.hf = 0; g.ps = 0; g.claim = 1;
  return g;
}

// Compare the fresh upstream read with the stored rows, write what changed,
// append goal events. Returns {upserts, events} for the log and the tests.
async function storeApply(env, fresh, now) {
  const ids = fresh.games.map(g => g.id).filter(Boolean);
  const prev = {};
  // D1 refuses a statement with more than 100 bound parameters ("too many
  // SQL variables"). The day's list crossed 100 games on 2026-10-18 (109 with
  // the Confederation Cup and the Sunday leagues) and every refresh threw
  // here for two hours - /live.json fell back to the direct read and no
  // kick-off / half-time / goal post went out. Read the previous rows in
  // chunks well under the cap.
  for (let i = 0; i < ids.length; i += LS_PREV_CHUNK) {
    const part = ids.slice(i, i + LS_PREV_CHUNK);
    const q = `/*ls_prev*/ SELECT * FROM live_state WHERE game_id IN (${part.map(() => "?").join(",")})`;
    const r = await env.DB.prepare(q).bind(...part).all();
    for (const row of r.results || []) prev[row.game_id] = row;
  }
  const stmts = [];
  let upserts = 0, events = 0, ended = 0;
  const posts = [], cancels = [];   // goals discovered LIVE + VAR reversals -> liveposts.js
  const fixes = [];                 // a posted goal whose scorer the feed corrected -> liveposts.js
  const restores = [];              // a cancelled goal the feed gave back -> liveposts.js
  const hts = [], ends = [], kos = [], shs = [];   // half-time / final whistle / kick-off / second half -> liveposts.js
  const goalRow = (g, seq, ev, p = null, held = 0) => (p
    ? env.DB.prepare(GOAL_INS_IF).bind(g.id, seq, ev.s, ev.p || null, ev.m || null, ev.t || null, g.hs, g.as, g.c, g.h, g.a, now, held,
                                       g.id, p.changed_at == null ? null : Number(p.changed_at))
    : env.DB.prepare(GOAL_INS).bind(g.id, seq, ev.s, ev.p || null, ev.m || null, ev.t || null, g.hs, g.as, g.c, g.h, g.a, now, held));
  for (const g of fresh.games) {
    if (!g.id) continue;
    const p = prev[g.id];
    // env.LIST_LAG_MS: the tests of the cancel machinery itself switch the wait off
    forwardOnly(g, p, now, env.LIST_LAG_MS != null ? Number(env.LIST_LAG_MS) : LIST_LAG_MS);
    // env.END_CONFIRM_MS: the tests of the whistle itself switch the wait off
    endClaim(g, p, now, env.END_CONFIRM_MS != null ? Number(env.END_CONFIRM_MS) : END_CONFIRM_MS);
    const oldGoals = p && p.goals ? JSON.parse(p.goals) : [];
    const newGoals = g.goals || [];
    // the list kept for diffing when this refresh brings none: a goal the
    // score path cancels below leaves it too, so the same goal GIVEN AGAIN
    // (a VAR decision reversed, or the detail returning) is a new key - logged
    // and posted again, not silently ignored against a row left cancelled
    let keptList = null;
    if (!p) {
      // first sight of this game today: the goals already on the board are
      // events ONLY when the detail names them (scorer + minute). A bare score
      // with no list - a match first seen at 2-2 - seeds nothing: we cannot say
      // when those goals fell, and nameless untimed rows would only pollute the
      // log. Goals from here on are caught by the score diff below.
      newGoals.forEach((ev, i) => { stmts.push(goalRow(g, i + 1, ev)); events += 1; });
    } else {
      // the open rows of this game's log in one read: the next seq, and the
      // NAMELESS rows the score-only path below logged while the detail
      // lagged - a named goal that arrives later fills one of those instead
      // of becoming a second row (2026-10-17: Betis x Barcelona's half-time
      // post listed «لامين يامال 10'» twice)
      // (every row counts for the next seq - a cancelled seq is never reused;
      // only live rows can be named)
      // ...but ONLY for a game where something moved (audit 2026-11-20). This
      // read ran for every listed game on every refresh, one awaited query
      // each: 104 statements for 100 games on a refresh in which nothing had
      // happened, some 2 million row reads a day against a budget of 5 - and
      // every one of them made the refresh slower, which widens the window
      // two refreshes overlap in. The log is needed to diff a goal list whose
      // keys changed, or a score that changed; a game that did neither logs,
      // names and cancels nothing below, so it is not read.
      const _old = new Set(oldGoals.map(goalKey)), _new = new Set(newGoals.map(goalKey));
      const moved = (g.goals !== undefined && (newGoals.length || oldGoals.length))
        ? (newGoals.some(ev => !_old.has(goalKey(ev))) || oldGoals.some(ev => !_new.has(goalKey(ev))))
        : (g.hs !== p.hs || g.as !== p.as_);
      const logRows = !moved ? [] : ((await env.DB.prepare("/*lg_open*/ SELECT seq, side, player, minute, cancelled, held FROM live_goals WHERE game_id = ? ORDER BY seq")
        .bind(g.id).all()).results) || [];
      let seq = logRows.reduce((m, r) => Math.max(m, Number(r.seq) || 0), 0);
      const openRows = logRows.filter(r => !r.cancelled);
      const nameless = { h: openRows.filter(r => r.side === "h" && !r.player),
                         a: openRows.filter(r => r.side === "a" && !r.player) };
      // THE HOLD (user, 2026-10-24, twice: first «انشر الهدف الذي لم تسمّه
      // التفاصيل بعد تأكيد التحديث التالي», then - on a Tottenham 77' post with
      // no scorer - «عايز كله يكون فيه اسم مسجل الهدف»). A goal the detail
      // names is posted at once. A goal known only from the score going up is
      // logged with held = 1 and NOT posted, by anyone, until a detail names
      // it: the name IS the confirmation, and the post carries it. A score
      // that falls back first cancels a row nobody ever saw (Pyramids 2-1). A
      // goal the feed never names is never a goal post - the half-time and
      // full-time posts still carry the score.
      // the live-post guard (liveposts.js): a goal is POSTED only while the
      // score itself went up since the last refresh, and a reversal is posted
      // only when it went down. A re-attributed goal (new key, same score) or
      // a detail that failed this minute must never fake either.
      let up = (g.hs + g.as) - (p.hs + p.as_);
      // A fresh read with NO goal list at all (the detail was not fetched or
      // failed - e.g. an ended game the list did not flag justEnded) must go
      // by the score, never by keys: otherwise every logged goal "vanishes"
      // and is cancelled as a VAR reversal (found 2026-10-17 by the full-time
      // post, whose scorer lines came back empty).
      if (g.goals !== undefined && (newGoals.length || oldGoals.length)) {
        // the detail's goal list is the truth about WHICH goals: a new key is
        // an event, a vanished key is a VAR reversal
        const prevKeys = new Set(oldGoals.map(goalKey)), nextKeys = new Set(newGoals.map(goalKey));
        // THE SCORER CORRECTED (user, 2026-12-06: حوريا × بيراميدز - the goal
        // post and the push said «إبراهيما كابا», the feed then gave the 38'
        // goal to «عبد الرحمن مجدي», and the half-time post named him). A side
        // whose score did not move, with as many named goals gone as new ones
        // come, has had its goals RE-ATTRIBUTED, not one cancelled and another
        // scored: the same log row (same seq) takes the new name and minute,
        // and when the scorer himself changed, a fix goes to liveposts.js -
        // which reposts the card under the right name and deletes the wrong
        // post (his pick: «Repost + delete old»).
        for (const side of ["h", "a"]) {
          if ((side === "h" ? g.hs - p.hs : g.as - p.as_) !== 0) continue;
          const byMin = (x, y) => (parseInt(x.m, 10) || 0) - (parseInt(y.m, 10) || 0);
          const come = newGoals.filter(ev => ev.s === side && ev.p && !prevKeys.has(goalKey(ev))).sort(byMin);
          const gone = oldGoals.filter(ev => ev.s === side && ev.p && !nextKeys.has(goalKey(ev))).sort(byMin);
          if (!come.length || come.length !== gone.length) continue;
          come.forEach((ev, i) => {
            const old = gone[i];
            const row = openRows.find(r => r.side === side && (r.player || "") === old.p && (r.minute || "") === (old.m || ""));
            prevKeys.add(goalKey(ev)); nextKeys.add(goalKey(old));     // handled here, not below
            if (!row) return;
            stmts.push(env.DB.prepare("/*lg_fix*/ UPDATE live_goals SET player = ?, minute = ?, tag = ? WHERE game_id = ? AND seq = ?")
              .bind(ev.p, ev.m || null, ev.t || null, g.id, row.seq));
            events += 1;
            if (!Number(row.held) && arNormW(ev.p) !== arNormW(old.p)) fixes.push({ g, seq: Number(row.seq), ev, old });
          });
        }
        for (const ev of newGoals) if (!prevKeys.has(goalKey(ev))) {
          // THE GOAL GIVEN BACK (user, 2026-12-06: طرابزون سبور 24' - posted,
          // then «أُلغي», then standing again). A named goal that returns
          // after its row was cancelled - a VAR check, or the feed dropping it
          // for a refresh - is the SAME goal: its row is restored (same seq,
          // same post), never a second goal post. Same scorer, same side, the
          // same minute give or take two (the feed re-times a goal); a goal
          // of his disallowed at 40' does not swallow a real one at 75'. A
          // nameless row the score already logged for this side comes first
          // (the branch below names it).
          const _mn = (x) => parseInt(x, 10);
          const backs = ev.p && !(nameless[ev.s] && nameless[ev.s].length)
            ? logRows.filter(r => Number(r.cancelled) && r.side === ev.s && (r.player || "") === ev.p
                                  && Math.abs((_mn(r.minute) || -99) - (_mn(ev.m) || 99)) <= 2)
            : [];
          const back = backs.find(r => (r.minute || "") === (ev.m || "")) || backs[backs.length - 1];
          if (back) {
            back.cancelled = 0;
            stmts.push(env.DB.prepare("/*lg_restore*/ UPDATE live_goals SET cancelled = 0, cancelled_at = NULL, minute = ?, tag = ? WHERE game_id = ? AND seq = ?")
              .bind(ev.m || null, ev.t || null, g.id, back.seq));
            events += 1;
            if (up > 0) up -= 1;
            if (g.live) restores.push({ g, seq: Number(back.seq), ev });
            continue;
          }
          const open =ev.p && nameless[ev.s] && nameless[ev.s].length ? nameless[ev.s].shift() : null;
          if (open) {
            // the score-only path already logged this goal without a name:
            // name that row, no second row. Posted now if it was still held
            // (the name is the confirmation), never again if it already went out
            stmts.push(env.DB.prepare("/*lg_name*/ UPDATE live_goals SET player = ?, minute = ?, tag = ?, held = 0 WHERE game_id = ? AND seq = ?")
              .bind(ev.p, ev.m || null, ev.t || null, g.id, open.seq));
            events += 1;
            if (Number(open.held) && g.live) posts.push({ g, seq: open.seq, ev, at: stmts.length - 1 });
            continue;
          }
          seq += 1; stmts.push(goalRow(g, seq, ev, p)); events += 1;
          if (g.live && up > 0) { posts.push({ g, seq, ev, at: stmts.length - 1 }); up -= 1; }
        }
        for (const ev of oldGoals) if (!nextKeys.has(goalKey(ev))) {
          if (up < 0) { cancels.push({ g, ev }); up += 1; }
          stmts.push(env.DB.prepare("/*lg_cancel*/ UPDATE live_goals SET cancelled = 1, cancelled_at = ? " +
            "WHERE game_id = ? AND side = ? AND COALESCE(player,'') = ? AND COALESCE(minute,'') = ? AND cancelled = 0")
            .bind(now, g.id, ev.s, ev.p || "", ev.m || ""));
          events += 1;
        }
      } else {
        // no goal list on either side: go by the score alone
        for (const [side, d] of [["h", g.hs - p.hs], ["a", g.as - p.as_]]) {
          for (let i = 0; i < d; i++) {
            // held: a detail naming it posts it - see THE HOLD
            seq += 1; stmts.push(goalRow(g, seq, { s: side, m: goalMinute(g) }, p, 1)); events += 1;
          }
          if (d < 0) {   // the score went DOWN: cancel that side's latest live goal
            // (and liveposts.js edits its post, if one went out - a held row
            // never had one, so the edit finds nothing and does nothing)
            stmts.push(env.DB.prepare("/*lg_cancel_last*/ UPDATE live_goals SET cancelled = 1, cancelled_at = ? " +
              "WHERE game_id = ? AND side = ? AND cancelled = 0 AND seq = " +
              "(SELECT MAX(seq) FROM live_goals WHERE game_id = ? AND side = ? AND cancelled = 0)")
              .bind(now, g.id, side, g.id, side));
            events += 1;
            cancels.push({ g, ev: { s: side } });
            if (keptList === null) keptList = oldGoals.slice();
            for (let k = keptList.length - 1; k >= 0; k--) if (keptList[k].s === side) { keptList.splice(k, 1); break; }
          }
        }
      }
    }
    // THE FINAL WHISTLE: a game we saw live is not live any more. This is the
    // only moment we can be sure the match just ended (a game first seen
    // already finished never transitions - the four fixed slots cover that).
    if (p && p.live && !g.live && curatedLive(g)) {
      stmts.push(env.DB.prepare(REPORT_INS)
        .bind(g.id, g.c, g.h, g.a, g.hs, g.as, now, now + REPORT_DELAY_MS));
      ended += 1;
      ends.push({ g });
    }
    // THE HALF-TIME WHISTLE (2026-10-17): the first refresh that sees the
    // break (liveFields writes min = "استراحة") on a game we saw in play.
    // The lock in liveposts.js makes a repeat harmless, and `changed` below
    // rewrites the row at this transition so the next refresh does not look
    // like one.
    const breakNow = g.live && (g.min || "") === "استراحة", breakBefore = !!p && (p.min || "") === "استراحة";
    if (p && p.live && breakNow && !breakBefore && curatedLive(g)) hts.push({ g });
    // THE KICK-OFF (2026-10-18, user: «بوست عند بداية مباراة للفرق المميزة»):
    // an upcoming game has no state row (storeApply never stores sg 2), so the
    // start is the FIRST sight of a curated game in play, in its opening
    // minutes. The minute cap keeps a store that missed the start (a quiet
    // ten minutes, a cold isolate) from shouting «انطلقت» at 0-1 in the 20th.
    if (!p && g.live && (g.gt || 0) <= KICKOFF_MAX_MIN && (g.min || "") !== "استراحة" && curatedLive(g)) kos.push({ g });
    // THE SECOND HALF (2026-11-22, user: «عايز ينزل بوست بداية الشوط الثانى
    // للمباريات»): a game we saw at the break (or in the first half - a
    // refresh can miss the break) now in play in period 2, in its opening
    // minutes. Extra time is period 3/4, so its restart never says this.
    if (p && p.live && g.live && !breakNow && Number(g.hf) === 2 && (breakBefore || Number(p.hf) === 1)
        && (g.gt || 0) <= SECOND_HALF_MAX_MIN && curatedLive(g)) shs.push({ g });
    // The state row is written only when something MATERIAL changed. The
    // minute is deliberately not in that test (2026-09-17): it ticks for every
    // live game every minute, so including it cost one row write per live game
    // per minute - about 28k on a busy evening, against a free tier of 100k a
    // day that has already blocked article publishing twice this week.
    //
    // Nothing is lost by leaving it out. live_state exists to DIFF against
    // (new goal, VAR reversal, final whistle) and none of that needs the
    // clock; what visitors are served is the snapshot row below, which is
    // rewritten every refresh and carries the fresh minute. The row's own
    // min/gt/hf still update whenever anything else moves.
    // A refresh WITHOUT a usable goal list (the detail failed, or its events
    // still lag the list's score so the counts did not match) keeps the list
    // we already had. Writing null here is what duplicated goals: the next
    // detailed refresh saw an empty "before" and logged every goal on the
    // board again (2026-10-17, «لامين يامال 10'» twice at half-time).
    const goalsJson = g.goals === undefined
      ? (keptList !== null ? (keptList.length ? JSON.stringify(keptList) : null) : (p && p.goals ? p.goals : null))
      : (newGoals.length ? JSON.stringify(newGoals) : null);
    const changed = !p || p.hs !== g.hs || p.as_ !== g.as || !!p.live !== !!g.live
      || (p.goals || null) !== goalsJson || breakNow !== breakBefore
      || (Number(p.hf) === 1 && Number(g.hf) === 2)    // the second half: a missed break must not re-trigger it
      // an end claimed: stamped ONCE (its changed_at is the claim's clock), and cleared when the game plays on
      || (!!g.claim !== (Number(p.hf) === END_CLAIM));
    if (changed) {
      // ... and only while the row is still the "before" this refresh read
      // (same race as GOAL_INS_IF: a slower overlapping refresh must not
      // write its stale picture over the one that already moved on)
      stmts.push(env.DB.prepare("/*ls_upsert*/ INSERT INTO live_state (game_id, c, h, a, hs, as_, live, min, gt, hf, goals, " +
        "first_seen, seen_at, changed_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(game_id) DO UPDATE SET " +
        "c=excluded.c, h=excluded.h, a=excluded.a, hs=excluded.hs, as_=excluded.as_, live=excluded.live, min=excluded.min, " +
        "gt=excluded.gt, hf=excluded.hf, goals=excluded.goals, seen_at=excluded.seen_at, changed_at=excluded.changed_at " +
        "WHERE live_state.changed_at IS ?")
        .bind(g.id, g.c, g.h, g.a, g.hs, g.as, g.live ? 1 : 0, g.min || "", g.gt || 0, g.claim ? END_CLAIM : (g.hf || 0), goalsJson, now, now, now,
              p && p.changed_at != null ? Number(p.changed_at) : null));
      upserts += 1;
    }
    // an UNCHANGED game is no longer written at all - it is listed in the
    // snapshot below, which is one row for the whole refresh instead of one
    // per game (the 2026-09-15 quota wall)
  }
  // The snapshot IS the answer /live.json serves: one row, written once per
  // refresh, read once per request (see storeRead). `ids` stays for the
  // report queue and for anything that only needs to know what was listed.
  // A game whose detail was not fetched THIS refresh (the DETAIL_CAP covers
  // the live games first; a just-ended one drops out a minute later on a busy
  // evening) keeps the scorer list the store already holds, as long as the
  // score it was read against is still the score: a list that added up to
  // 2-1 is still the 2-1 list. A moved score gets no stale list - half the
  // picture is worse than none (2026-11-05: the user refreshed the page and
  // the Conference League scorers had vanished until the next build).
  //
  // The list must ADD UP to the score it is served with, side by side - not
  // merely sit in a row whose score matches (2026-11-07): when the score moves
  // and the fresh detail has no usable list (a goal with no scorer yet), the
  // state row keeps the OLD list for the goal log's diffing while taking the
  // NEW score. Ceramica 3-2 Abu Qir was served with its 2-2 list - two home
  // scorers under a 3. A list that does not count to the score is not shown.
  const addsUp = (l, g) => l.filter(x => x.s === "h").length === g.hs
                        && l.filter(x => x.s === "a").length === g.as;
  const keptGoals = (g) => {
    const p = prev[g.id];
    if (!p || !p.goals) return null;
    try { const l = JSON.parse(p.goals); return Array.isArray(l) && l.length && addsUp(l, g) ? l : null; }
    catch (e) { return null; }
  };
  const payload = fresh.games.filter(g => g.id).map(g => {
    const goals = (g.goals && g.goals.length) ? g.goals : (g.goals == null ? keptGoals(g) : null);
    return {
      id: g.id, h: g.h, a: g.a, hs: g.hs, as: g.as, live: !!g.live,
      min: g.min || "", gt: g.gt || 0, hf: g.hf || 0, c: g.c || 0, d: g.d || "",
      ...(g.live && g.ps > 0 ? { ps: g.ps } : {}),
      ...(g.ph != null && g.pa != null ? { ph: g.ph, pa: g.pa } : {}),
      ...(goals ? { goals } : {}),
    };
  });
  stmts.push(env.DB.prepare(META_SET).bind("snapshot", JSON.stringify({
    ts: now, src: fresh.src, dt: fresh.dt,
    ids: payload.map(g => g.id), games: payload,
  })));
  stmts.push(env.DB.prepare("/*ls_purge*/ DELETE FROM live_state WHERE changed_at < ?")
    .bind(now - STATE_KEEP_MS));
  const res = [];
  for (let i = 0; i < stmts.length; i += 40) res.push(...(await env.DB.batch(stmts.slice(i, i + 40)) || []));   // D1 batch cap
  // a goal is posted only if ITS row was really written: the conditional
  // insert above reports 0 changes when an overlapping refresh got there
  // first (that refresh posted it), or when the seq already existed
  const applied = (i) => { const r = res[i]; return !(r && r.meta && r.meta.changes === 0); };
  return { upserts, events, ended, posts: posts.filter(x => x.at == null || applied(x.at)), cancels, fixes, restores, hts, ends, kos, shs };
}

// One refresh: upstream -> store. A failed upstream read changes nothing (the
// store keeps serving what it last confirmed, until LIVE_TTL ages it out).
let refreshing = null;
async function refreshLive(env) {
  if (refreshing) return refreshing;          // collapse concurrent triggers in this isolate
  refreshing = (async () => {
    const now = Date.now();
    const fresh = await liveScoresData();
    if (!fresh.ok) {
      await env.DB.prepare(META_SET).bind("last_fail", String(now)).run();
      return { ok: false };
    }
    const r = await storeApply(env, fresh, now);
    let fb = null;
    const fbDispatch = env.GH_TOKEN ? (inputs) => dispatchWorkflow(env, "fb-post.yml", inputs) : null;
    try { fb = await livePosts(env, r, fbDispatch); }     // after the batch: the store is the truth first
    catch (e) { console.log("live posts failed:", e && e.message); }
    if (env.FB_PAGE_TOKEN) {
      // a cancelled goal is written on its post only once confirmed (2026-12-06)
      try { const cc = await cancelConfirms(env, now); if (cc.edited) console.log("cancel confirms:", JSON.stringify(cc)); }
      catch (e) { console.log("cancel confirms failed:", e && e.message); }
    }
    if (fbDispatch && env.FB_PAGE_TOKEN) {
      // goal cards the runner never posted: the text, from the edge
      try { const gf = await goalFallbacks(env, now); if (gf.posted) console.log("goal fallbacks:", JSON.stringify(gf)); }
      catch (e) { console.log("goal fallbacks failed:", e && e.message); }
    }
    return { ok: true, upserts: r.upserts, events: r.events, ended: r.ended, n: fresh.games.length,
             fb, upcoming: fresh.upcoming || [] };
  })().finally(() => { refreshing = null; });
  return refreshing;
}

/* One tick of the report queue, called by the one-minute cron after the live
 * refresh. Closes rows whose report exists, dispatches at most ONE run per
 * tick (match-article.yml serialises runs anyway, and one match at a time is
 * how the writer works), and purges what it no longer needs. */
async function dueReports(env, now) {
  const out = { due: 0, closed: 0, dispatched: 0, gaveup: 0 };
  const rows = await env.DB.prepare(
    "/*rq_due*/ SELECT * FROM report_queue WHERE done_at IS NULL AND due_at <= ? " +
    "ORDER BY due_at LIMIT 5").bind(now).all();
  const list = rows.results || [];
  out.due = list.length;
  for (const r of list) {
    // already written (by this queue, by a fixed slot, or by hand)?
    const got = await env.DB.prepare(
      "/*rq_have*/ SELECT article_id FROM articles WHERE match_id = ? AND kind = 'report' LIMIT 1")
      .bind(String(r.game_id)).first();
    if (got) { await closeReport(env, r.game_id, now, "written"); out.closed += 1; continue; }
    if ((r.tries || 0) >= REPORT_TRIES) {
      await closeReport(env, r.game_id, now, "gave up - left to the fixed slots");
      out.gaveup += 1; continue;
    }
    if (out.dispatched) continue;                 // one dispatch per tick
    const cnt = await env.DB.prepare(
      "/*rq_today*/ SELECT COUNT(*) AS n FROM articles WHERE kind = 'report' AND pub_date = ?")
      .bind(cairoDate(now)).first();
    if (cnt && Number(cnt.n) >= REPORT_DAILY_CAP && !homeScope({ c: r.c, h: r.h, a: r.a })) {
      console.log("report queue: daily cap reached, not dispatching");
      continue;                                   // a home side further down the list still goes
    }
    if (!env.GH_TOKEN) { console.log("report queue: no GH_TOKEN"); break; }
    const ok = await dispatchWorkflow(env, "match-article.yml", { kind: "report" });
    await env.DB.prepare(
      "/*rq_try*/ UPDATE report_queue SET tries = tries + 1, due_at = ? WHERE game_id = ?")
      .bind(now + REPORT_RETRY_MS, r.game_id).run();
    if (ok) out.dispatched += 1;
  }
  await env.DB.prepare("/*rq_purge*/ DELETE FROM report_queue WHERE ended_at < ?")
    .bind(now - REPORT_KEEP_MS).run();
  return out;
}

async function closeReport(env, gameId, now, why) {
  await env.DB.prepare(
    "/*rq_done*/ UPDATE report_queue SET done_at = ?, done_why = ? WHERE game_id = ?")
    .bind(now, why, gameId).run();
}

// /live.json from the store: instant when warm, background-refreshed when
// due, synchronous (the old path) only when cold or stale.
async function liveFromStore(env, ctx) {
  await ensureStore(env);
  const now = Date.now();
  let { games, last, rr } = await storeRead(env, now);
  const age = last ? (now - last) / 1000 : Infinity;
  if (age > LIVE_TTL_SEC) {
    // cold start or a stale store: fetch now, then serve what landed
    const r = await refreshLive(env);
    if (!r.ok && !games.length) return liveResponse({ games: [], ok: false, src: "store-cold" });
    let rr2;
    ({ games, last, rr: rr2 } = await storeRead(env, Date.now()));
    return liveResponse({ games, ok: true, src: "store-fresh" }, { age: 0, rr: rr + rr2 });
  }
  if (age > REFRESH_SEC && ctx && ctx.waitUntil) ctx.waitUntil(refreshLive(env));
  return liveResponse({ games, ok: true, src: "store" }, { age: Math.round(age), rr });
}

/* ==========================================================================
 * /admin/api — the admin page's door to D1.
 *
 * A browser cannot talk to D1: access is through a Worker binding (or an
 * account-wide API token, which would then be sitting in localStorage on a
 * laptop). So the Worker that already serves this site holds the binding and
 * exposes the few operations the admin page needs.
 *
 * FAIL CLOSED. Every route needs the x-admin-token header to match the
 * ADMIN_TOKEN Worker secret, and when that secret is not set the routes
 * answer 503 rather than being open. Cloudflare Access can be layered in
 * front later for a second factor; trusting its Cf-Access-* headers without
 * verifying the JWT would be security theatre, so that is deliberately not
 * done here.
 *
 * Writes go through the SAME rules as article_put.py: the id is allocated
 * inside the INSERT, and the unique index on (match_id, kind) refuses a
 * duplicate match piece.
 * ======================================================================== */

const ADMIN_ORIGINS = ["http://localhost:8123", "http://127.0.0.1:8123",
                       "https://elgoon.com", "https://yallascore.site"];

function corsHeaders(request) {
  const origin = request.headers.get("Origin") || "";
  const allow = ADMIN_ORIGINS.includes(origin) ? origin : ADMIN_ORIGINS[0];
  return {
    "Access-Control-Allow-Origin": allow,
    "Access-Control-Allow-Methods": "GET, POST, PUT, OPTIONS",
    "Access-Control-Allow-Headers": "content-type, x-admin-token",
    "Access-Control-Max-Age": "86400",
    "Vary": "Origin",
  };
}

function jsonReply(request, body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      ...corsHeaders(request),
    },
  });
}

/* the json shape the admin page and data/articles.json both use */
const ART_FIELDS = ["title", "summary", "body", "author", "pub_date", "pub_ts",
                    "match_id", "kind", "image_url", "image_credit", "fb_post",
                    "updated_ts", "upgraded_ts"];

function words(html) {
  return (String(html || "").replace(/<[^>]+>/g, " ").trim().split(/\s+/)
          .filter(Boolean)).length;
}

/* official-post embeds (2026-09-13): the same host rule as store.embed_platform */
const EMBED_HOSTS = { "x.com": "x", "twitter.com": "x", "mobile.twitter.com": "x",
                      "instagram.com": "instagram", "facebook.com": "facebook",
                      "m.facebook.com": "facebook", "fb.watch": "facebook" };
function embedPlatform(u) {
  try {
    const h = new URL(String(u || ""));
    if (h.protocol !== "https:" || !h.pathname || h.pathname === "/") return null;
    return EMBED_HOSTS[h.hostname.toLowerCase().replace(/^www\./, "")] || null;
  } catch (e) { return null; }
}
let embedsReady = false;
async function ensureEmbeds(env) {
  if (embedsReady) return;
  await env.DB.prepare("CREATE TABLE IF NOT EXISTS article_embeds (article_id TEXT NOT NULL, " +
    "seq INTEGER NOT NULL, url TEXT NOT NULL, platform TEXT, PRIMARY KEY (article_id, seq))").run();
  embedsReady = true;
}
function badEmbeds(rec) {
  if (!("embeds" in rec)) return null;
  if (!Array.isArray(rec.embeds)) return "embeds must be a list of URLs";
  const bad = rec.embeds.filter(u => !embedPlatform(u));
  return bad.length ? `not an X/Instagram/Facebook post URL: ${bad[0]}` : null;
}

async function articleRow(env, id) {
  const a = await env.DB.prepare(
    "SELECT article_id, title, summary, body, author, pub_date, pub_ts, " +
    "match_id, kind, image_url, image_credit, fb_post, updated_ts, " +
    "upgraded_ts, words, thin FROM articles WHERE article_id = ?"
  ).bind(String(id)).first();
  if (!a) return null;
  await ensureEmbeds(env);
  const kids = await env.DB.batch([
    env.DB.prepare("SELECT name, url, note FROM article_sources WHERE article_id = ? ORDER BY seq").bind(String(id)),
    env.DB.prepare("SELECT q, a FROM article_faq WHERE article_id = ? ORDER BY seq").bind(String(id)),
    env.DB.prepare("SELECT url FROM article_embeds WHERE article_id = ? ORDER BY seq").bind(String(id)),
  ]);
  a.sources = kids[0].results || [];
  a.faq = kids[1].results || [];
  a.embeds = (kids[2].results || []).map(r => r.url);
  return a;
}

async function writeChildren(env, id, sources, faq, embeds) {
  const stmts = [
    env.DB.prepare("DELETE FROM article_sources WHERE article_id = ?").bind(id),
    env.DB.prepare("DELETE FROM article_faq WHERE article_id = ?").bind(id),
  ];
  if (embeds !== undefined) {
    await ensureEmbeds(env);
    stmts.push(env.DB.prepare("DELETE FROM article_embeds WHERE article_id = ?").bind(id));
    (embeds || []).filter(embedPlatform).forEach((u, i) => stmts.push(env.DB.prepare(
      "INSERT INTO article_embeds (article_id, seq, url, platform) VALUES (?, ?, ?, ?)"
    ).bind(id, i, u, embedPlatform(u))));
  }
  (sources || []).forEach((x, i) => stmts.push(env.DB.prepare(
    "INSERT INTO article_sources (article_id, seq, name, url, note) VALUES (?, ?, ?, ?, ?)"
  ).bind(id, i, x.name || null, x.url || null, x.note || null)));
  (faq || []).forEach((x, i) => stmts.push(env.DB.prepare(
    "INSERT INTO article_faq (article_id, seq, q, a) VALUES (?, ?, ?, ?)"
  ).bind(id, i, x.q || null, x.a || null)));
  await env.DB.batch(stmts);
}

/* the one-row change marker the BUILD reads before pulling every article
 * table (store.articles_sig on the python side, which bumps it the same way
 * from article_put.py). Every admin write replaces it, so a build whose
 * committed export still matches can skip the full pull. */
async function bumpArticlesSig(env) {
  await ensureStore(env);   // live_meta lives in the live store's schema
  await env.DB.prepare(META_SET).bind("articles_sig", crypto.randomUUID()).run();
}

/* ask GitHub to rebuild: writing to D1 makes the article EXIST, but the site
 * is static HTML - it only appears once publish.yml has rebuilt the pages.
 * reason=article marks the run uncancellable (it carries new content). */
async function dispatchWorkflow(env, workflow, inputs) {
  const r = await fetch(
    `https://api.github.com/repos/mostafa20182019/yalla-score-site/actions/workflows/${workflow}/dispatches`,
    {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${env.GH_TOKEN}`,
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "yalla-score-worker",
      },
      body: JSON.stringify(inputs ? { ref: "main", inputs } : { ref: "main" }),
    }
  );
  const ok = r.status === 204 || r.ok;
  console.log("workflow dispatch:", workflow, r.status, ok ? "OK" : await r.text());
  return ok;
}

async function dispatchPublish(env) {
  if (!env.GH_TOKEN) return "no GH_TOKEN - publish not triggered";
  const ok = await dispatchWorkflow(env, "publish.yml", { reason: "article" });
  return ok ? "publish dispatched" : "publish dispatch failed";
}

async function adminApi(request, env, url) {
  if (request.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: corsHeaders(request) });
  }
  if (!env.DB) {
    return jsonReply(request, { error: "D1 binding missing on the Worker" }, 503);
  }
  if (!env.ADMIN_TOKEN) {
    return jsonReply(request, {
      error: "ADMIN_TOKEN is not set on the Worker - the admin API is closed",
    }, 503);
  }
  if (request.headers.get("x-admin-token") !== env.ADMIN_TOKEN) {
    return jsonReply(request, { error: "bad or missing x-admin-token" }, 401);
  }

  const parts = url.pathname.replace(/^\/admin\/api\/?/, "").split("/");

  // GET /admin/api/articles — the list, WITHOUT bodies (403 bodies is ~800KB
  // and the list only shows titles)
  if (request.method === "GET" && parts[0] === "articles") {
    const { results } = await env.DB.prepare(
      "SELECT article_id, title, pub_date, pub_ts, author, image_url, kind, " +
      "match_id, words, thin, has_sources, has_faq, upgraded_ts FROM articles " +
      "ORDER BY CAST(article_id AS INTEGER) DESC"
    ).all();
    return jsonReply(request, { items: results || [] });
  }

  // GET /admin/api/article/<id> — the full record, for the edit form
  if (request.method === "GET" && parts[0] === "article" && parts[1]) {
    const a = await articleRow(env, parts[1]);
    return a ? jsonReply(request, a)
             : jsonReply(request, { error: "no such article" }, 404);
  }

  // POST /admin/api/article — publish a new one
  // kinds (2026-10-07): preview/report belong to a match; "analysis" is an
  // editor analysis for /insights («التحليلات») and needs no match.
  function badKind(rec) {
    const k = rec.kind || null;
    if (k && !["preview", "report", "analysis"].includes(k)) return "kind must be preview, report or analysis";
    if ((k === "preview" || k === "report") && !rec.match_id) return "a preview/report needs its match_id";
    if (rec.match_id && !k) return "a match_id needs a kind";
    return null;
  }
  if (request.method === "POST" && parts[0] === "article") {
    let rec;
    try { rec = await request.json(); }
    catch (e) { return jsonReply(request, { error: "body is not json" }, 400); }
    for (const f of ["title", "summary", "body", "author", "pub_date"]) {
      if (!String(rec[f] || "").trim()) {
        return jsonReply(request, { error: `missing ${f}` }, 400);
      }
    }
    const bk = badKind(rec);
    if (bk) return jsonReply(request, { error: bk }, 400);
    const be = badEmbeds(rec);
    if (be) return jsonReply(request, { error: be }, 400);
    const w = words(rec.body);
    const cols = ART_FIELDS.concat(["words", "thin", "has_sources", "has_faq"]);
    const vals = ART_FIELDS.map(f => (rec[f] === undefined || rec[f] === "" ? null : rec[f]))
      .concat([w, w < 300 ? 1 : 0,
               (rec.sources || []).length ? 1 : 0, (rec.faq || []).length ? 1 : 0]);
    let row;
    try {
      // the id is allocated INSIDE the statement, so two saves at the same
      // moment cannot be handed the same one
      row = await env.DB.prepare(
        "INSERT INTO articles (article_id, " + cols.join(", ") + ", as_of) " +
        "SELECT CAST(COALESCE(MAX(CAST(article_id AS INTEGER)), 0) + 1 AS TEXT), " +
        cols.map(() => "?").join(", ") + ", date('now') FROM articles " +
        "RETURNING article_id"
      ).bind(...vals).first();
    } catch (e) {
      const m = String(e);
      if (/UNIQUE|constraint/i.test(m)) {
        return jsonReply(request, {
          error: "that match already has a piece of this kind",
        }, 409);
      }
      return jsonReply(request, { error: m }, 500);
    }
    const id = String(row.article_id);
    await writeChildren(env, id, rec.sources, rec.faq, rec.embeds || []);
    await bumpArticlesSig(env);   // before the dispatch, so that build sees it
    return jsonReply(request, {
      article_id: id, words: w, thin: w < 300,
      publish: await dispatchPublish(env),
    }, 201);
  }

  // PUT /admin/api/article/<id> — edit an existing one. Only the fields in the
  // body are touched, so a partial save cannot blank a column it never sent.
  if (request.method === "PUT" && parts[0] === "article" && parts[1]) {
    const id = String(parts[1]);
    let rec;
    try { rec = await request.json(); }
    catch (e) { return jsonReply(request, { error: "body is not json" }, 400); }
    const exists = await env.DB.prepare(
      "SELECT article_id FROM articles WHERE article_id = ?").bind(id).first();
    if (!exists) return jsonReply(request, { error: "no such article" }, 404);

    const be2 = badEmbeds(rec);
    if (be2) return jsonReply(request, { error: be2 }, 400);
    if ("kind" in rec && rec.kind && rec.kind !== "analysis") {
      // the admin form only ever switches news <-> analysis; a match piece's
      // kind is owned by the match-article pipeline (its unique index)
      return jsonReply(request, { error: "only kind=analysis (or empty) can be set here" }, 400);
    }
    const sets = [], vals = [];
    for (const f of ART_FIELDS) {
      if (f in rec) { sets.push(`${f} = ?`); vals.push(rec[f] === "" ? null : rec[f]); }
    }
    let w = null;
    if ("body" in rec) {
      w = words(rec.body);
      sets.push("words = ?", "thin = ?");
      vals.push(w, w < 300 ? 1 : 0);
    }
    if ("sources" in rec) { sets.push("has_sources = ?"); vals.push((rec.sources || []).length ? 1 : 0); }
    if ("faq" in rec) { sets.push("has_faq = ?"); vals.push((rec.faq || []).length ? 1 : 0); }
    if (sets.length) {
      try {
        await env.DB.prepare(
          `UPDATE articles SET ${sets.join(", ")} WHERE article_id = ?`
        ).bind(...vals, id).run();
      } catch (e) {
        const m = String(e);
        if (/UNIQUE|constraint/i.test(m)) {
          return jsonReply(request, {
            error: "that match already has a piece of this kind",
          }, 409);
        }
        return jsonReply(request, { error: m }, 500);
      }
    }
    if ("sources" in rec || "faq" in rec || "embeds" in rec) {
      // sources/faq are always rewritten together (as before); embeds only
      // when the request carries the key, so a text-only edit keeps them
      await writeChildren(env, id, rec.sources, rec.faq, "embeds" in rec ? rec.embeds : undefined);
    }
    await bumpArticlesSig(env);   // before the dispatch, so that build sees it
    return jsonReply(request, {
      article_id: id, words: w, publish: await dispatchPublish(env),
    });
  }

  return jsonReply(request, { error: `no route for ${request.method} ${url.pathname}` }, 404);
}

// The match-article slots, on the Cairo clock. Exported for the test.
// 10:00 and 15:00 added 2026-10-07 (previews now cover the featured clubs).
const MATCH_SLOTS = ["10:00", "13:00", "15:00", "17:00", "20:00", "23:30"];
const REWRITTEN_NEWS_ON = false;
// the one slot of the six that still runs: a data article and nothing else
export const DATA_ARTICLE_HOUR_UTC = 11;
const MATCH_CRONS = new Set(["0 7,8,9,10,12,13,14,16,17 * * *", "30 19,20 * * *"]);
/* /pi/a/<image version>/<athlete id> and /pi/c/<country id> (2026-12-03): a
 * squad's player photos and flags, served from OUR domain.
 *
 * The team card first asked the feed's image store straight from the reader's
 * browser. On the owner's office PC the security software stops that host
 * (an «untrusted certificate» page instead of every photo), and any filter
 * that knows a scores site does the same - while a file from elgoon.com
 * always arrives. Thousands of photos are not copied into the build either:
 * the Worker fetches one the first time somebody opens that squad and the
 * edge keeps it for a month. Only numbers are accepted, only an image is
 * passed on; a failure is a short-lived 404, never an error page. */
const PI_TTL = 30 * 24 * 3600;
export function playerImageUrl(pathname) {
  const m = pathname.match(/^\/pi\/(a)\/(\d{1,6})\/(\d{1,9})$/) || pathname.match(/^\/pi\/(c)\/(\d{1,6})$/);
  if (!m) return null;
  const base = "https://imagecache.365scores.com/image/upload/f_png,";
  if (m[1] === "c") return `${base}w_20,h_20,c_limit,q_auto:eco,dpr_2,d_Countries:Round:default.png/Countries/Round/${m[2]}`;
  const v = m[2] === "0" ? "" : `v${m[2]}/`;
  return `${base}w_44,h_44,c_limit,q_auto:eco,dpr_2,d_Athletes:default.png/${v}Athletes/${m[3]}`;
}
async function playerImage(request, url, ctx) {
  const src = playerImageUrl(url.pathname);
  const miss = () => new Response("", { status: 404, headers: { "cache-control": "public, max-age=300" } });
  if (!src || request.method !== "GET") return miss();
  const key = new Request("https://elgoon.com" + url.pathname);
  const cache = typeof caches !== "undefined" && caches.default;
  try {
    const hit = cache && await cache.match(key);
    if (hit) return hit;
    const r = await fetch(src, { cf: { cacheTtl: PI_TTL, cacheEverything: true } });
    const type = r.headers.get("content-type") || "";
    if (!r.ok || !type.startsWith("image/")) return miss();
    const out = new Response(r.body, { headers: {
      "content-type": type, "cache-control": `public, max-age=${PI_TTL}, immutable`, "x-content-type-options": "nosniff" } });
    if (cache && ctx && ctx.waitUntil) ctx.waitUntil(cache.put(key, out.clone()));
    return out;
  } catch (e) { return miss(); }
}

/* /data/bundle (2026-09-24, step 3): the site's working data - the gzip bundle
 * data_store.py pushes into Workers KV after every publish run - for the
 * machines that hold no Cloudflare token: the user's laptop (the Oracle copy
 * loads from it), the secret-less test job and a local checkout. Read-only,
 * public (it is the same football data the pages show), edge-cached for 60 s
 * so a burst of pulls costs one KV read. 404 until the first push. */
async function dataBundle(env, ctx) {
  if (!env.DATA) return new Response("no data store bound", { status: 404 });
  const cache = caches.default;
  const key = new Request("https://elgoon.com/data/bundle");
  const hit = await cache.match(key);
  if (hit) return hit;
  const blob = await env.DATA.get("bundle-v1", "arrayBuffer");
  if (!blob) return new Response("the data store is empty", { status: 404 });
  const res = new Response(blob, {
    headers: {
      "content-type": "application/octet-stream",
      "cache-control": "public, max-age=0, s-maxage=60",
    },
  });
  if (ctx && ctx.waitUntil) ctx.waitUntil(cache.put(key, res.clone()));
  return res;
}

export function matchSlotCairo(date) {
  const hm = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Africa/Cairo", hour: "2-digit", minute: "2-digit", hour12: false,
  }).format(date).replace(/^24/, "00");
  return MATCH_SLOTS.includes(hm) ? hm : null;
}

// A missing file must not be remembered for a week. root-extras/_headers gives
// /media/* a 7-day Cache-Control (crests 30 days), and Workers static assets put
// that header on the 404 too, so Cloudflare cached a "not found" for a photo
// that the next deploy brought (2026-10-18: article 847's crest image, built one
// commit before the file was pushed, stayed a 404 at the edge after it arrived).
// Any error answer leaves with no-store: the page's onerror placeholder covers
// the moment, and the first request after the deploy sees the file.
function assetResponse(res, url) {
  // SEO review 2026-11-12: the assets' html_handling answers /a/1.html and
  // /matches/ with a TEMPORARY 307 to the extensionless URL - every old
  // .html link then reads to Google as "may come back". Same target, 301.
  if (res.status === 307 || res.status === 308) {
    const loc = res.headers.get("location") || "";
    if (loc.startsWith("/") && !loc.startsWith("//")) {
      const target = loc + (url && url.search && !loc.includes("?") ? url.search : "");
      return new Response(null, { status: 301,
        headers: { location: target, "cache-control": "public, max-age=3600" } });
    }
  }
  if (res.status < 400) return res;
  const out = new Response(res.body, res);
  out.headers.set("cache-control", "no-store");
  return out;
}

// «كام واحد ضغط؟» (2026-11-25): POST /e/<name> adds one to that button's
// number for the day (UTC) - a name from the list below, nothing about the
// reader. GET /e/stats.json reads the last 30 days. A day's number stops at
// EVENT_CAP, so a flood of requests cannot spend the store's write budget
// (the conflict clause's WHERE leaves the row untouched past the cap).
// 2026-12-03: shot_share / shot_dl (what a reader DID with an image - shot_img
// only says one was drawn) and match_img (the match page's own image)
const EVENTS = ["pick_open", "pick_img", "table_img", "result_img", "shot_img", "shot_share", "shot_dl", "match_img", "club_img"];
const EVENT_CAP = 2000;
// «which post brought the visit?» (2026-12-03, link_tag.py): a link in a
// Facebook caption carries ?f=<kind>, an image shared from the site ?s=img.
// The visit is counted under `f:<kind>` in the same table (/e/stats.json shows
// it) and the page is served as it is. Only the names below are counted - a
// stranger's ?f=anything is one bounded row, «f:other» - and each name stops
// at EVENT_CAP a day, as every counter here does.
export const VISIT_KINDS = ["fb", "art", "card", "goal", "ht", "sh", "ko", "ft", "xi", "reel", "img", "cal", "app",
  "cup-round-done", "league-half", "on-this-day", "coach-left", "club-form", "club-streak", "match-facts",
  "match-after", "night-number", "round-scenario", "sudan-corner", "goon-question", "round-movers",
  "abroad-week", "round-result", "goal-clock", "club-month-clock", "club-fixtures-month"];
export function visitKind(url) {
  const f = url.searchParams.get("f"), s = url.searchParams.get("s");
  if (f) return "f:" + (VISIT_KINDS.includes(f) ? f : "other");
  return s === "img" ? "f:img" : "";
}
async function countVisit(env, name) {
  if (!env.DB || !name) return;
  try {
    await env.DB.prepare("/*ev_add*/ INSERT INTO ui_events (day, name, n) VALUES (?, ?, 1) " +
      "ON CONFLICT (day, name) DO UPDATE SET n = n + 1 WHERE n < ?")
      .bind(new Date().toISOString().slice(0, 10), name, EVENT_CAP).run();
  } catch (e) { /* a count is never worth an error page */ }
}

let eventsReady = false;
async function countEvent(request, env, url) {
  const none = () => new Response(null, { status: 204, headers: { "cache-control": "no-store" } });
  if (!env.DB) return none();
  try {
    if (!eventsReady) {
      await env.DB.prepare("CREATE TABLE IF NOT EXISTS ui_events (day TEXT NOT NULL, name TEXT NOT NULL, " +
        "n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, name))").run();
      eventsReady = true;
    }
    if (url.pathname === "/e/stats.json" && request.method === "GET") {
      const r = await env.DB.prepare("/*ev_read*/ SELECT day, name, n FROM ui_events WHERE day >= ? ORDER BY day DESC, name")
        .bind(new Date(Date.now() - 30 * 864e5).toISOString().slice(0, 10)).all();
      return new Response(JSON.stringify({ events: r.results || [] }),
        { headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex" } });
    }
    const name = url.pathname.slice(3);
    if (request.method !== "POST" || !EVENTS.includes(name)) return none();
    await env.DB.prepare("/*ev_add*/ INSERT INTO ui_events (day, name, n) VALUES (?, ?, 1) " +
      "ON CONFLICT (day, name) DO UPDATE SET n = n + 1 WHERE n < ?")
      .bind(new Date().toISOString().slice(0, 10), name, EVENT_CAP).run();
  } catch (e) { /* a count is never worth an error page */ }
  return none();
}

// «من يفوز؟» (2026-12-03, item 57): the readers' vote on a match page.
// GET /vote/<match id> reads the three numbers; POST /vote/<match id>/<h|d|a>
// adds one. Nothing about the reader is stored - one vote a browser is the
// page's own rule (vote_js.html), so the numbers are «for fun» and the page
// says so. A day's votes over the whole site stop at VOTE_CAP: the day's
// counter (ui_events, name «vote») is raised FIRST and a vote is written only
// when it moved, so a flood costs at most 2 x VOTE_CAP writes a day.
export const VOTE_CAP = 3000;
let votesReady = false;
export async function handleVote(request, env, url) {
  const json = (o, status = 200) => new Response(JSON.stringify(o), { status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex" } });
  const m = url.pathname.match(/^\/vote\/(\d{1,12})(?:\/([hda]))?$/);
  if (!m) return json({ ok: false }, 404);
  if (!env.DB) return json({ ok: false }, 503);
  const id = Number(m[1]), pick = m[2] || "";
  try {
    if (!votesReady) {
      await env.DB.prepare("CREATE TABLE IF NOT EXISTS match_votes (match_id INTEGER NOT NULL, pick TEXT NOT NULL, " +
        "n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (match_id, pick))").run();
      await env.DB.prepare("CREATE TABLE IF NOT EXISTS ui_events (day TEXT NOT NULL, name TEXT NOT NULL, " +
        "n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, name))").run();
      votesReady = true;
    }
    let added = false;
    if (request.method === "POST") {
      const origin = request.headers.get("origin");
      if (!pick || (origin && origin !== "https://elgoon.com")) return json({ ok: false }, 400);
      const cap = await env.DB.prepare("/*vote_day*/ INSERT INTO ui_events (day, name, n) VALUES (?, 'vote', 1) " +
        "ON CONFLICT (day, name) DO UPDATE SET n = n + 1 WHERE n < ?")
        .bind(new Date().toISOString().slice(0, 10), VOTE_CAP).run();
      if (cap && cap.meta && cap.meta.changes > 0) {
        await env.DB.prepare("/*vote_add*/ INSERT INTO match_votes (match_id, pick, n) VALUES (?, ?, 1) " +
          "ON CONFLICT (match_id, pick) DO UPDATE SET n = n + 1").bind(id, pick).run();
        added = true;
      }
    } else if (request.method !== "GET" || pick) {
      return json({ ok: false }, 400);
    }
    const r = await env.DB.prepare("/*vote_read*/ SELECT pick, n FROM match_votes WHERE match_id = ?").bind(id).all();
    const c = { h: 0, d: 0, a: 0 };
    for (const row of r.results || []) if (row.pick in c) c[row.pick] = Number(row.n) || 0;
    return json({ ok: true, c, added });
  } catch (e) {
    return json({ ok: false }, 503);
  }
}

// «توقعاتي على كل متصفحاتي» (user, 2026-12-08: «دخلت الموقع من جوجل كروم وحطيت
// توقعاتي، وبعد كده دخلت من لينك الفيس بوك مبلاقيش توقعاتي»). A page cannot
// know the phone: every browser keeps its own storage, and Facebook opens
// links in a browser of its own. So the picks (the calculator's and the
// «من يفوز؟» vote's localStorage keys) are ALSO kept here, under a random id
// the browser makes for itself, and two browsers are joined into one group:
//   POST /sync          {id, items}       this browser's keys in, the group's keys out
//   POST /sync/ticket   {id}              a one-use ticket (10 min) the jump from an
//                                         app's browser to the phone's carries (?sl=)
//   POST /sync/code     {id}              a one-use 6-letter code (15 min), typed by hand
//   POST /sync/join     {id, tok, items}  ticket or code -> the two groups become one
// items = {storage key: [value, changed at (ms)]}; the newer value of a key
// wins. Nothing about the reader is stored: no name, no address, no IP - an
// id is 32 random hex digits and means nothing outside this table.
// The day's writes stop at SYNC_CAP (counted first, like the vote), wrong
// codes at SYNC_BAD_CAP; a store that is down or full answers ok:false and
// the browser keeps what it has - the picks are never lost by a failure here.
export const SYNC_CAP = 8000, SYNC_BAD_CAP = 1500, SYNC_MAX_KEYS = 80, SYNC_MAX_VAL = 4000, SYNC_MAX_BODY = 48000;
export const SYNC_TICKET_MS = 10 * 60 * 1000, SYNC_CODE_MS = 15 * 60 * 1000;
const SYNC_KEY = /^elgoon(Calc|Vote):[A-Za-z0-9:_-]{1,48}$/, SYNC_ID = /^[a-f0-9]{32}$/;
const SYNC_ALPHA = "ABCDEFGHJKMNPQRSTUVWXYZ23456789";   // no I L O 0 1: a code is read off one screen and typed on another
let syncReady = false;

const syncHex = (n) => { const b = new Uint8Array(n); crypto.getRandomValues(b); return [...b].map(x => x.toString(16).padStart(2, "0")).join(""); };
const syncCode = () => { const b = new Uint8Array(6); crypto.getRandomValues(b); return [...b].map(x => SYNC_ALPHA[x % SYNC_ALPHA.length]).join(""); };

// only what the pages themselves write: known keys, short string values, a sane time
export function syncClean(items, now) {
  const out = {};
  if (!items || typeof items !== "object" || Array.isArray(items)) return out;
  let n = 0;
  for (const k of Object.keys(items)) {
    const v = items[k];
    if (!SYNC_KEY.test(k) || !Array.isArray(v) || typeof v[0] !== "string" || v[0].length > SYNC_MAX_VAL) continue;
    const t = Math.trunc(Number(v[1]));
    if (!(t > 0)) continue;
    out[k] = [v[0], Math.min(t, now + 60000)];
    if (++n >= SYNC_MAX_KEYS) break;
  }
  return out;
}

// the newer value of each key; [merged, did `base` change]
export function syncMerge(base, add) {
  const out = { ...base };
  let changed = false;
  for (const k of Object.keys(add)) {
    const cur = out[k];
    if (!cur || add[k][1] > cur[1]) {
      if (!cur || cur[0] !== add[k][0] || cur[1] !== add[k][1]) changed = true;
      out[k] = add[k];
    }
  }
  const ks = Object.keys(out);
  if (ks.length > SYNC_MAX_KEYS) {            // the oldest keys go first
    ks.sort((a, b) => out[b][1] - out[a][1]).slice(SYNC_MAX_KEYS).forEach(k => { delete out[k]; });
    changed = true;
  }
  return [out, changed];
}

export async function handleSync(request, env, url) {
  const json = (o, status = 200) => new Response(JSON.stringify(o), { status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex" } });
  const m = url.pathname.match(/^\/sync(?:\/(ticket|code|join))?$/);
  if (!m) return json({ ok: false }, 404);
  const origin = request.headers.get("origin");
  if (request.method !== "POST" || (origin && origin !== "https://elgoon.com")) return json({ ok: false }, 400);
  if (!env.DB) return json({ ok: false }, 503);
  const act = m[1] || "";
  let body;
  try {
    const raw = await request.text();
    if (raw.length > SYNC_MAX_BODY) return json({ ok: false }, 413);
    body = JSON.parse(raw);
  } catch (e) { return json({ ok: false }, 400); }
  const id = body && typeof body.id === "string" ? body.id : "";
  if (!SYNC_ID.test(id)) return json({ ok: false }, 400);
  const now = Date.now(), day = new Date(now).toISOString().slice(0, 10);
  const DB = env.DB;
  // a write is allowed only while the day's counter still moves
  const mayWrite = async (name, cap) => {
    const r = await DB.prepare("/*sync_day*/ INSERT INTO ui_events (day, name, n) VALUES (?, ?, 1) " +
      "ON CONFLICT (day, name) DO UPDATE SET n = n + 1 WHERE n < ?").bind(day, name, cap).run();
    return !!(r && r.meta && r.meta.changes > 0);
  };
  const group = async (g) => {
    const r = await DB.prepare("/*sync_grp*/ SELECT data FROM sync_grp WHERE grp = ?").bind(g).first();
    if (!r) return null;
    try { return syncClean(JSON.parse(r.data || "{}"), now + 864e8); } catch (e) { return {}; }
  };
  const devGroup = async () => {
    const r = await DB.prepare("/*sync_dev*/ SELECT grp FROM sync_dev WHERE id = ?").bind(id).first();
    return r ? r.grp : "";
  };
  const count = async (g) => {
    const r = await DB.prepare("/*sync_n*/ SELECT COUNT(*) AS n FROM sync_dev WHERE grp = ?").bind(g).first();
    return r ? Number(r.n) || 0 : 0;
  };
  // this browser's group, made on its first write (never for a browser with nothing to keep)
  const ensure = async () => {
    let g = await devGroup();
    if (g) return g;
    if (!(await mayWrite("sync", SYNC_CAP))) return "";
    g = syncHex(16);
    await DB.batch([
      DB.prepare("/*sync_new_grp*/ INSERT INTO sync_grp (grp, data, at) VALUES (?, '{}', ?)").bind(g, now),
      DB.prepare("/*sync_new_dev*/ INSERT INTO sync_dev (id, grp, at) VALUES (?, ?, ?)").bind(id, g, now),
    ]);
    return g;
  };
  try {
    if (!syncReady) {
      await DB.batch([
        DB.prepare("CREATE TABLE IF NOT EXISTS sync_dev (id TEXT PRIMARY KEY, grp TEXT NOT NULL, at INTEGER)"),
        DB.prepare("CREATE INDEX IF NOT EXISTS sync_dev_grp ON sync_dev (grp)"),
        DB.prepare("CREATE TABLE IF NOT EXISTS sync_grp (grp TEXT PRIMARY KEY, data TEXT NOT NULL, at INTEGER)"),
        DB.prepare("CREATE TABLE IF NOT EXISTS sync_tok (tok TEXT PRIMARY KEY, grp TEXT NOT NULL, exp INTEGER NOT NULL)"),
        DB.prepare("CREATE TABLE IF NOT EXISTS ui_events (day TEXT NOT NULL, name TEXT NOT NULL, " +
          "n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, name))"),
      ]);
      syncReady = true;
    }
    const items = syncClean(body.items, now);

    if (act === "ticket" || act === "code") {
      const g = await ensure();
      if (!g || !(await mayWrite("sync", SYNC_CAP))) return json({ ok: false, why: "busy" }, 503);
      const tok = act === "ticket" ? syncHex(12) : syncCode();
      // a code that exists (one chance in 887 million a live code) is simply refused: ask again
      const r = await DB.batch([
        DB.prepare("/*sync_tok_old*/ DELETE FROM sync_tok WHERE exp < ?").bind(now),
        DB.prepare("/*sync_tok_new*/ INSERT OR IGNORE INTO sync_tok (tok, grp, exp) VALUES (?, ?, ?)")
          .bind(tok, g, now + (act === "ticket" ? SYNC_TICKET_MS : SYNC_CODE_MS)),
      ]);
      if (!(r && r[1] && r[1].meta && r[1].meta.changes > 0)) return json({ ok: false, why: "busy" }, 503);
      return json(act === "ticket" ? { ok: true, tok } : { ok: true, code: tok });
    }

    if (act === "join") {
      const tok = typeof body.tok === "string" ? body.tok.trim() : "";
      const isTicket = /^[a-f0-9]{24}$/.test(tok), code = tok.toUpperCase();
      if (!isTicket && !/^[A-Z2-9]{6}$/.test(code)) return json({ ok: false, why: "bad" }, 400);
      const row = await DB.prepare("/*sync_tok*/ SELECT grp, exp FROM sync_tok WHERE tok = ?").bind(isTicket ? tok : code).first();
      if (!row || Number(row.exp) < now) {
        await mayWrite("sync_bad", SYNC_BAD_CAP);        // counted; past the cap every code is refused
        return json({ ok: false, why: "bad" }, 404);
      }
      const bad = await DB.prepare("/*sync_badn*/ SELECT n FROM ui_events WHERE day = ? AND name = 'sync_bad'").bind(day).first();
      if (!isTicket && bad && Number(bad.n) >= SYNC_BAD_CAP) return json({ ok: false, why: "busy" }, 503);
      if (!(await mayWrite("sync", SYNC_CAP))) return json({ ok: false, why: "busy" }, 503);
      const gA = row.grp, gB = await devGroup();
      const a = (await group(gA)) || {};
      let merged = a;
      if (gB && gB !== gA) merged = syncMerge(merged, (await group(gB)) || {})[0];
      merged = syncMerge(merged, items)[0];
      const st = [
        DB.prepare("/*sync_tok_used*/ DELETE FROM sync_tok WHERE tok = ?").bind(isTicket ? tok : code),
        DB.prepare("/*sync_put*/ INSERT INTO sync_grp (grp, data, at) VALUES (?, ?, ?) " +
          "ON CONFLICT (grp) DO UPDATE SET data = excluded.data, at = excluded.at").bind(gA, JSON.stringify(merged), now),
      ];
      if (gB && gB !== gA) {
        st.push(DB.prepare("/*sync_move*/ UPDATE sync_dev SET grp = ? WHERE grp = ?").bind(gA, gB));
        st.push(DB.prepare("/*sync_drop*/ DELETE FROM sync_grp WHERE grp = ?").bind(gB));
      } else if (!gB) {
        st.push(DB.prepare("/*sync_new_dev*/ INSERT INTO sync_dev (id, grp, at) VALUES (?, ?, ?)").bind(id, gA, now));
      }
      await DB.batch(st);
      return json({ ok: true, items: merged, n: await count(gA) });
    }

    // plain sync: a browser the store has never seen and that brings nothing is not written
    let g = await devGroup();
    if (!g) {
      if (!Object.keys(items).length) return json({ ok: true, items: {}, n: 0 });
      g = await ensure();
      if (!g) return json({ ok: false, why: "busy" }, 503);
    }
    const [merged, changed] = syncMerge((await group(g)) || {}, items);
    if (changed) {
      if (!(await mayWrite("sync", SYNC_CAP))) return json({ ok: false, why: "busy" }, 503);
      await DB.prepare("/*sync_put*/ INSERT INTO sync_grp (grp, data, at) VALUES (?, ?, ?) " +
        "ON CONFLICT (grp) DO UPDATE SET data = excluded.data, at = excluded.at").bind(g, JSON.stringify(merged), now).run();
    }
    return json({ ok: true, items: merged, n: await count(g) });
  } catch (e) {
    return json({ ok: false }, 503);
  }
}

export default {
  async fetch(request, env, ctx) {
    // Permanent redirect from any non-canonical host — the legacy
    // *.workers.dev URL and the www. variant — to the bare custom domain.
    // One canonical URL keeps old links working and avoids duplicate
    // content in Google after the 2026-08-03 domain move.
    const url = new URL(request.url);
    const canonical = "elgoon.com";
    // 2026-10-18: the SCHEME is part of the canonical too. http://elgoon.com/
    // answered 200 (Cloudflare's "Always Use HTTPS" was never switched on for
    // the Worker's custom domain), so Bing kept the previous owner's http root
    // as a second, excluded copy of the site. http or www -> one 301 to https
    // on the bare host (two hops would cost the old links a second redirect).
    if (url.hostname !== canonical || url.protocol !== "https:") {
      url.hostname = canonical;
      url.protocol = "https:";
      return Response.redirect(url.toString(), 301);
    }
    // 2026-11-17 (user: «Yes, redirect it»): /matches is an older page than the
    // «المباريات» tab, which IS the home page - old links and posts landed on
    // it. The page itself goes to /, permanently. ONLY the page: the home page
    // fetches its day and league fragments from /matches/d/... and /matches/l/...
    if (url.pathname === "/matches" || url.pathname === "/matches/" || url.pathname === "/matches.html") {
      return new Response(null, { status: 301,
        headers: { location: "/" + url.search, "cache-control": "public, max-age=3600" } });
    }
    if (url.pathname === "/admin/api" || url.pathname.startsWith("/admin/api/")) {
      return adminApi(request, env, url);
    }
    if (url.pathname === "/push/subscribe" || url.pathname === "/push/unsubscribe") {
      return pushApi(request, env, url);          // web push (push.js)
    }
    if (url.pathname === "/health") {
      return healthResponse(env, ctx);
    }
    if (url.pathname.startsWith("/vote/")) {
      return handleVote(request, env, url);
    }
    if (url.pathname === "/sync" || url.pathname.startsWith("/sync/")) {
      return handleSync(request, env, url);        // the reader's picks on all his browsers (2026-12-08)
    }
    if (url.pathname.startsWith("/e/")) {
      return countEvent(request, env, url);
    }
    if (url.pathname === "/data/bundle") {
      return dataBundle(env, ctx);
    }
    if (url.pathname.startsWith("/pi/")) {
      return playerImage(request, url, ctx);
    }
    const evPath = url.pathname.match(/^\/live\/ev\/(\d{1,12})\.json$/);
    if (evPath) {
      // edge-cached 20 s per game on the bare path (the page adds a ?b=
      // bucket against the browser cache, like /live.json); a failure is
      // never cached, and the page keeps the list it already shows
      const cache = caches.default;
      const key = new Request(`https://elgoon.com/live/ev/${evPath[1]}.json`);
      const hit = await cache.match(key);
      if (hit) return hit;
      const ev = await gameEvents(evPath[1]);
      if (ev) {
        const cur = ev._mo; delete ev._mo;
        const mo = await moments(env, cache, Number(evPath[1]), cur);
        if (mo.length) ev.mo = mo;
      }
      const res = new Response(JSON.stringify(ev ? { ok: true, ts: Date.now(), ...ev } : { ok: false }), {
        headers: { "content-type": "application/json; charset=utf-8",
                   "cache-control": ev ? "public, max-age=10, s-maxage=20" : "no-store",
                   "x-robots-tag": "noindex" } });
      if (ev) ctx.waitUntil(cache.put(key, res.clone()));
      return res;
    }
    if (url.pathname === "/live.json") {
      const cache = caches.default;
      const key = new Request("https://elgoon.com/live.json");
      const hit = await cache.match(key);
      if (hit) return hit;
      // the D1-backed store when the binding exists; the direct upstream
      // read otherwise (local dev without D1, and the pre-store tests).
      // A store that throws must not become a 500 on every page that polls
      // this endpoint: on 2026-09-15 the D1 daily write quota ran out and
      // /live.json answered HTTP 500 instead of dashes. Fall back to reading
      // upstream directly, then to fail-empty.
      let res;
      try {
        res = env.DB ? await liveFromStore(env, ctx) : await liveScores();
      } catch (e) {
        console.log("live store unavailable:", e && e.message);
        try {
          res = await liveScores();
        } catch (e2) {
          res = liveResponse({ games: [], ok: false, src: "store-down" });
        }
      }
      if ((res.headers.get("cache-control") || "").includes("s-maxage")) {
        ctx.waitUntil(cache.put(key, res.clone()));
      }
      return res;
    }
    // Search Console's HTML-file verification fetches /google<token>.html by
    // that exact name, and the assets' html_handling answers it with a 307 to
    // the extensionless path (2026-11-06: Publisher Center refused the domain
    // verification, and the file token it wanted was redirected). Serve the
    // file's body at its own name, 200.
    if (/^\/google[0-9a-f]{16}\.html$/.test(url.pathname)) {
      const bare = new Request(url.origin + url.pathname.replace(/\.html$/, ""), request);
      const res = await env.ASSETS.fetch(bare);
      if (res.status === 200) {
        return new Response(res.body, { status: 200, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } });
      }
    }
    // a marked visit is counted, then the page is served exactly as unmarked
    if (request.method === "GET" && url.search) {
      const vk = visitKind(url);
      if (vk && ctx && ctx.waitUntil) ctx.waitUntil(countVisit(env, vk));
    }
    return assetResponse(await env.ASSETS.fetch(request), url);
  },

  async scheduled(event, env, ctx) {
    // cron 5: keep the live store warm when nobody is polling, so the first
    // visitor of a quiet evening is served from memory too. One upstream
    // list read a minute; needs no GitHub token.
    if (event.cron === "* * * * *") {
      if (!env.DB) return;
      let r = { ok: false };
      try {
        await ensureStore(env);
        r = await refreshLive(env);
      } catch (e) {          // a quota wall or an unreachable D1 skips a beat
        console.log("live store refresh failed:", e && e.message);
        // keep the LAST failure where /health can show it (2026-10-18: the
        // store went quiet for two hours and the only trace was a log line
        // nobody can read from outside); one small write per failing minute
        try {
          await env.DB.prepare(META_SET).bind("last_error",
            JSON.stringify({ ts: Date.now(), msg: String(e && e.message || e).slice(0, 300) })).run();
        } catch (e2) { /* the store may be the thing that is down */ }
        return;
      }
      console.log("live store refresh:", JSON.stringify({ ...r, upcoming: (r.upcoming || []).length }));
      // the official XI, 45-80 minutes before an Egyptian-scope kick-off (liveposts.js)
      try {
        const lp = await lineupPosts(env, r.upcoming || [], Date.now(), S365_HEADERS,
                                     env.GH_TOKEN ? (inputs) => dispatchWorkflow(env, "fb-post.yml", inputs) : null);
        if (lp.due) console.log("xi posts:", JSON.stringify(lp));
      } catch (e) {
        console.log("xi posts failed:", e && e.message);
      }
      // and the matches that ended: the report queue (see THE REPORT QUEUE)
      try {
        const q = await dueReports(env, Date.now());
        if (q.due) console.log("report queue:", JSON.stringify(q));
      } catch (e) {
        console.log("report queue failed:", e && e.message);   // never break the live refresh
      }
      return;
    }
    // cron 1 (the 15-minute refresh) also runs the watchdog. In waitUntil and
    // behind its own catch: a watchdog failure must never cost a dispatch.
    if (event.cron === "1,16,31,46 * * * *" && env.DB && env.ASSETS && ctx && ctx.waitUntil) {
      ctx.waitUntil(watchdog(env).catch(e => console.log("watchdog failed:", e && e.message)));
    }
    if (!env.GH_TOKEN) {
      console.log("GH_TOKEN secret not set yet; skipping workflow dispatch");
      return;
    }
    // four crons share this handler — event.cron says which one fired (each
    // string must equal its line in wrangler.toml [triggers] EXACTLY):
    //   cron 2          -> daily-article.yml
    //   cron 3 / cron 4 -> match-article.yml, but only when the CAIRO clock is
    //                      on one of the four slots (the crons list both the
    //                      summer and the winter UTC hour of every slot)
    //   anything else   -> publish.yml (the 15-minute refresh)
    let workflow = "publish.yml";
    // The free plan allows five cron strings and all five are taken, so two
    // daily jobs ride on existing firings (2026-10-22, user: more spotlight on
    // the global clubs' results):
    //   22:16 UTC (00:16 / 01:16 Cairo) -> fb-post.yml daycard=results, the
    //   night's results card AND the news-from-the-data posts (story_events.py,
    //   2026-11-08: a cup round done, a league's first half, «في مثل هذا
    //   اليوم») - the workflow runs both; Monday 06:00 UTC -> round-article.yml for a
    //   European league's completed round (competition=auto-europe), beside
    //   the daily article that hour.
    const when = new Date(event.scheduledTime || Date.now());
    // ... and again at 22:46 (2026-11-20): the 22:16 run of 19 Nov died in
    // its first step and nothing asked a second time, so the night had no
    // results card and no reel. Every piece of that run goes out once through
    // the store, so the second firing posts only what the first did not.
    if (event.cron === "1,16,31,46 * * * *" && when.getUTCHours() === 22
        && (when.getUTCMinutes() === 16 || when.getUTCMinutes() === 46)) {
      await dispatchWorkflow(env, "fb-post.yml", { daycard: "results" });
    }
    // 07:01 UTC (09:01 / 10:01 Cairo) -> fb-post.yml daycard=today: the
    // MORNING card, today's fixtures with kick-off times and channels (user,
    // 2026-11-19 - a fixed appointment every day, the results card's twin).
    // Rides the same 15-minute firing: no sixth cron string.
    if (event.cron === "1,16,31,46 * * * *" && when.getUTCHours() === 7 && when.getUTCMinutes() === 1) {
      await dispatchWorkflow(env, "fb-post.yml", { daycard: "today" });
    }
    if (event.cron === "0 6,8,11,14,17,19 * * *" && when.getUTCDay() === 1 && when.getUTCHours() === 6) {
      await dispatchWorkflow(env, "round-article.yml", { competition: "auto-europe" });
    }
    if (event.cron === "0 6,8,11,14,17,19 * * *") {
      // 2026-11-26 (user: «نوقف الاخبار المنقولة كلها»): the news rewritten
      // from other outlets came late and repeated what every site had. The
      // site's own line is what its data says - results, fixtures, tables,
      // head-to-heads, runs - so these six slots dispatch nothing. One word
      // brings them back; the workflow itself still runs by hand.
      if (!REWRITTEN_NEWS_ON) {
        // ... and with them went the DATA article (data_brief.py), which only
        // ever ran inside those slots when no outlet story qualified: none
        // since 26 November, 37 «موعد» / «نتيجة» pieces in a row. It is ours
        // alone and needs no outlet, so ONE slot a day asks for it and nothing
        // else (2026-12-03): 11:00 UTC = 13:00 / 14:00 Cairo. mode=data makes
        // the run skip the news search entirely.
        if (when.getUTCHours() === DATA_ARTICLE_HOUR_UTC) {
          await dispatchWorkflow(env, "daily-article.yml", { mode: "data" });
          return;
        }
        console.log("daily-article slot: rewritten news is switched off");
        return;
      }
      workflow = "daily-article.yml";
    } else if (MATCH_CRONS.has(event.cron)) {
      const slot = matchSlotCairo(new Date(event.scheduledTime || Date.now()));
      if (!slot) {
        console.log("match-article cron fired off-slot (DST twin) - skipping");
        return;
      }
      workflow = "match-article.yml";
    }
    // 204 = accepted; anything else is logged for debugging (visible in
    // Cloudflare dashboard -> Worker -> Logs).
    await dispatchWorkflow(env, workflow, null);
  },
};
