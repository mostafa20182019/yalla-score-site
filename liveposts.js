/* Live Facebook posts from the edge (growth plan weeks 2-3, 2026-10-08).
 *
 * The one thing Egyptian football pages are followed for is being FIRST with
 * the lineup, the goal and the score. The live store already learns a goal
 * within seconds of 365scores (worker.js storeApply diffs every refresh), so
 * the post is written here, at the edge, the moment the diff lands - not
 * minutes later from a GitHub runner.
 *
 *   - «⚽ هدف!»      one post per goal the store DISCOVERED while the match
 *                    was live (a goal already on the board when a match is
 *                    first seen is never posted: we cannot vouch for when it
 *                    fell - the «never show possibly-wrong live data» rule)
 *   - VAR reversal   the goal's own post is EDITED, never left standing
 *   - «📋 التشكيل»   once per match, 45-80 minutes before kick-off, when the
 *                    detail carries eleven named starters on each side. Since
 *                    2026-10-17 it is a PICTURE: the Worker cannot draw, so
 *                    it takes the "xi" lock and dispatches fb-post.yml with
 *                    xi=<game>; fb_post.py --xi draws the pitch (lineup_card
 *                    .py) and posts it. No GH_TOKEN, a failed dispatch, or a
 *                    runner that has not posted within XI_FALLBACK_MS = the
 *                    text post from here, as before
 *
 * Scope (user, 2026-10-17: «تابع نتائج الفرق المميزة ونزّل بوستات لما يتم
 * إحراز أهداف أو انتهاء الشوط الأول أو انتهاء المباراة») = EVERY curated club:
 * الأهلي / الزمالك / بيراميدز in the Egyptian league (552) and the CAF
 * Champions League (624), the national team «مصر» in the AFCON qualifiers
 * (588) - matched EXACTLY, because «مصر» is a substring of «المصري» (the Port
 * Said club) -, طرابزون سبور in the Turkish league and the Europa League, and
 * the seven European clubs in any competition we follow. CURATED_LIVE here
 * is the ONE list; worker.js imports it for the report queue too.
 *
 *   - «⏸️ نهاية الشوط الأول»  once, the refresh that first sees the break
 *   - «▶️ انطلق الشوط الثاني»  once, the refresh that first sees period 2 in
 *                             play after the break (2026-11-22)
 *   - «🏁 انتهت المباراة»      once, the refresh that sees live -> ended,
 *                             with the scorers the store logged
 *
 * Dedup is the same lock the Python side uses: an INSERT on fb_posted's
 * PRIMARY KEY (kind, ref_id) - kinds "goal" (ref "<game>:<seq>"), "xi",
 * "ht" and "ft" (ref "<game>"). Two refreshes racing cannot both post.
 *
 * Photo = our matchup card when the site has drawn it for that match
 * (media/matchup-<id>-preview.jpg, checked through the ASSETS binding, no
 * network); else a plain text post. Needs the Worker secret FB_PAGE_TOKEN
 * (the same page token the GitHub workflows hold); without it everything
 * here is a no-op that logs once per tick.
 */

const FB_GRAPH = "https://graph.facebook.com/v23.0";
const SITE = "https://elgoon.com";
export const XI_MIN_MS = 45 * 60 * 1000;    // post the XI when kick-off is
export const XI_MAX_MS = 80 * 60 * 1000;    // 45..80 minutes away
export const XI_FALLBACK_MS = 12 * 60 * 1000;   // a dispatched card not posted by then -> the text
export const XI_POS_WAIT_MS = 10 * 60 * 1000;   // eleven names but no field positions yet: wait for
                                                // them until this close to XI_MIN_MS (2026-10-20: the
                                                // Petrol Assiut x Zamalek XI went out the minute the
                                                // names appeared, before the feed placed Zamalek's)
// a VAR check or a feed slip takes a goal back for a refresh or two: «أُلغي»
// is written on the post only when the goal is still gone this long after
// (user, 2026-12-06, طرابزون سبور 24')
export const CANCEL_CONFIRM_MS = 3 * 60 * 1000;
export const GOAL_FALLBACK_MS = 4 * 60 * 1000;  // a goal card not posted by then -> the text (a goal cannot wait 12)

const COMP_AR = {
  552: "الدوري المصري", 624: "دوري أبطال أفريقيا", 627: "كأس الكونفدرالية الأفريقية", 588: "تصفيات كأس أمم أفريقيا",
  7: "الدوري الإنجليزي", 11: "الدوري الإسباني", 17: "الدوري الإيطالي", 25: "الدوري الألماني",
  35: "الدوري الفرنسي", 78: "الدوري التركي", 649: "الدوري السعودي",
  572: "دوري أبطال أوروبا", 573: "الدوري الأوروبي", 7016: "دوري الأمم الأوروبية",
  7685: "دوري المؤتمر الأوروبي", 557: "الدوري المغربي", 560: "الدوري الجزائري",
  554: "الدوري التونسي", 559: "الدوري الليبي",
  6822: "الدوري العراقي", 564: "الدوري السوري", 5481: "الدوري السوداني",
  553: "كأس مصر", 7808: "كأس عاصمة مصر",
  623: "دوري أبطال آسيا", 5501: "كأس الملك السعودي",
};

// The curated clubs as 365scores spells them (the live feed is langId=27, so
// every name is Arabic - NOT the football-data names in matches.json).
// الأهلي is also a Saudi club and a Dubai club, so the Egyptian three count
// only in the Egyptian league (552) and the CAF Champions League (624);
// «مصر» only exactly (it is a substring of «المصري»); comps null = anywhere.
const EGY_LIVE_COMPS = [552, 624, 627, 553, 7808];   // league, CAF CL, CAF Confederation Cup, Egypt Cup, Capital Cup (2026-11-03)
const KSA_LIVE_COMPS = [649, 5501, 623];   // Saudi league, King's Cup, AFC Champions League Elite
export const CURATED_LIVE = [
  // exact (2026-10-17): «الأهلي طرابلس» plays the same Confederation Cup
  // goals: true (user 2026-11-20, «اعمل 5»): the sides whose GOALS get a card
  // home: true (2026-12-03) = match_brief.HOME_SLUGS: a report of these sides is
  // never held back by the day's cap (worker.js dueReports)
  { t: "الأهلي", comps: EGY_LIVE_COMPS, exact: true, goals: true, home: true },
  { t: "الزمالك", comps: EGY_LIVE_COMPS, exact: true, goals: true, home: true },
  { t: "بيراميدز", comps: EGY_LIVE_COMPS, exact: true, goals: true, home: true },
  { t: "مصر", comps: [588], exact: true, goals: true, home: true },
  { t: "طرابزون سبور", comps: [78, 573], goals: true },
  // Al Hilal Omdurman (user 2026-11-13): the feed's own full name, exact, in the CAF Champions League
  { t: "الهلال السوداني", comps: [624], exact: true, goals: true, home: true },
  // the two Saudi clubs (user 2026-12-28: «ضفلى الهلال السعودى والنصر السعودى
  // للفرق المميزة»): the feed's bare names, exact, in the Saudi league, the
  // King's Cup and the AFC Champions League ONLY - Libya's league has a
  // «الهلال» and an «النصر» of its own, and the Sudanese side is «الهلال السوداني»
  { t: "الهلال", comps: KSA_LIVE_COMPS, exact: true, goals: true },
  { t: "النصر", comps: KSA_LIVE_COMPS, exact: true, goals: true },
  { t: "ريال مدريد", comps: null, goals: true },
  { t: "برشلونة", comps: null, goals: true },
  { t: "مانشستر يونايتد", comps: null, goals: true },
  { t: "مانشستر سيتي", comps: null, goals: true },
  { t: "أرسنال", comps: null, goals: true },
  { t: "ليفربول", comps: null, goals: true },
  { t: "تشيلسي", comps: null, goals: true },
];
// same normalisation match_brief._norm uses, so آرسنال matches أرسنال
export const arNorm = (x) => (x || "").replace(/[أإآ]/g, "ا").replace(/ة/g, "ه").replace(/ى/g, "ي").trim();

export function curatedLive(g, list = CURATED_LIVE) {
  const c = Number(g.c || 0);
  return list.some(s => (!s.comps || s.comps.includes(c)) && (s.exact
    ? [arNorm(g.h), arNorm(g.a)].includes(arNorm(s.t))
    : (arNorm(g.h) + "|" + arNorm(g.a)).includes(arNorm(s.t))));
}
export const postScope = (g) => curatedLive(g);
// A GOAL card: the clubs flagged goals: true. From 2026-11-20 to 11-22 that
// was the Egyptian and Sudanese sides only (social review: a European night
// put 10-15 goal cards on the page - 18 of the 58 posts of 8 November); the
// user brought them back for every curated club on 2026-11-22 («ليه مبقاش
// ينزل بوستات مع الأهداف؟» -> «Bring them back»). Narrowing again = drop
// the flag on that club's line.
export const goalScope = (g) => curatedLive(g, CURATED_LIVE.filter(s => s.goals));
// our home sides: the ones whose match report the day's cap never holds back
export const homeScope = (g) => curatedLive(g, CURATED_LIVE.filter(s => s.home));

// letters and digits only, one underscore between the words - the same rule
// as site_lib/text.hashtag: «سيسكا - صوفيا» is #سيسكا_صوفيا, not #سيسكا_-_صوفيا
const tag = (name) => "#" + (name || "").trim().replace(/[^\p{L}\p{N}]+/gu, "_").replace(/^_+|_+$/g, "");
// «الأهلي 1 - 0 الزمالك» with SPACES: a glued «1-0» is one LTR run and shows
// the away score next to the home name in an RTL line (the .tl lesson)
const scoreLine = (g) => `${g.h} ${g.hs} - ${g.as} ${g.a}`;
// «63» / «45+2» - anything else (the break label «استراحة», 2026-10-24) is no minute
// «الهدف الغي» / «هدف ملغي» / «إلغاء الهدف» / «مراجعة الفيديو» / VAR - whole
// words only, so a real name (الغامدي) never matches; fetch_data.is_status_text
export const STATUS_TEXT = /(^|\s)(ملغ[يى]|ملغاة?|ألغي|أُلغي|الغي|إلغاء|الغاء|يلغى|مراجعة)(\s|$)|(^|\s)VAR(\s|$)/i;
export const isStatusText = (s) => typeof s === "string" && STATUS_TEXT.test(s.trim());

export const isMinute = (m) => /^\d+(\+\d+)?['′]?$/.test(String(m || ""));

// WHOSE goal, first (user 2026-12-26, on a notification «هدف! هال سيتي 1 - 1
// ليفربول»: «عشان يبقى واضح ده هدف لفريق ايه» - a notification and a caption
// are plain text, no second font): «⚽ هدف لهال سيتي!», then the score on its
// own line. «ل» joins the name; before «ال» it is «لل» («للأهلي»). A goal
// whose side the feed did not give keeps the old one-line head.
export const forTeam = (name) => { const n = (name || "").trim(); return n.startsWith("ال") ? "لل" + n.slice(2) : "ل" + n; };
export function goalHead(g, ev) {
  const side = ev && (ev.s === "h" ? g.h : ev.s === "a" ? g.a : "");
  return side ? [`⚽ هدف ${forTeam(side)}!`, scoreLine(g)] : [`⚽ هدف! ${scoreLine(g)}`];
}
export function goalMessage(g, ev) {
  const lines = goalHead(g, ev);
  const who = [];
  if (ev && ev.p) who.push(ev.p);
  if (ev && isMinute(ev.m)) who.push(`الدقيقة ${ev.m}`);
  if (ev && ev.t === "ج") who.push("ركلة جزاء");
  if (ev && ev.t === "عكسية") who.push("هدف عكسي");
  if (who.length) lines.push("🥅 " + who.join(" · "));
  lines.push(`${COMP_AR[g.c] || ""} · كل أحداث المباراة دقيقة بدقيقة: ${SITE}/m/${g.id}?f=goal`.replace(/^ · /, ""));
  lines.push(`#الجون ${tag(g.h)} ${tag(g.a)}`);
  return lines.join("\n");
}

// the caption of a goal post whose scorer the feed corrected (the edit-only
// path; with the runner the post is replaced by a new card)
export function fixMessage(g, ev, old) {
  return `✏️ تصحيح: سجّل الهدف ${ev.p} وليس ${old.p}\n` + goalMessage(g, ev);
}

// the scorers as one line per side. `goals` = [{s, p, m, t}] - the store's
// own goal log (live_goals, cancelled rows left out), read by goalsLogged();
// a game object's own list may be missing on an ended game, the log is not
export function scorerLines(g, goals) {
  const by = { h: [], a: [] };
  for (const ev of goals || g.goals || []) {
    if (!ev || !ev.p) continue;
    const t = ev.t === "ج" ? " (ض.ج)" : ev.t === "عكسية" ? " (هدف عكسي)" : "";
    (by[ev.s] || by.h).push(isMinute(ev.m) ? `${ev.p} ${ev.m}'${t}` : `${ev.p}${t}`);
  }
  const out = [];
  if (by.h.length) out.push(`${g.h}: ${by.h.join("، ")}`);
  if (by.a.length) out.push(`${g.a}: ${by.a.join("، ")}`);
  return out;
}

export function htMessage(g, goals) {
  return [`⏸️ نهاية الشوط الأول: ${scoreLine(g)}`, ...scorerLines(g, goals),
          `${COMP_AR[g.c] || ""} · ما حدث في الشوط الأول دقيقة بدقيقة: ${SITE}/m/${g.id}?f=ht`.replace(/^ · /, ""),
          `#الجون ${tag(g.h)} ${tag(g.a)}`].join("\n");
}

export function shMessage(g, goals) {
  return [`▶️ انطلق الشوط الثاني: ${scoreLine(g)}`, ...scorerLines(g, goals),
          `${COMP_AR[g.c] || ""} · المباراة لحظة بلحظة: ${SITE}/m/${g.id}?f=sh`.replace(/^ · /, ""),
          `#الجون ${tag(g.h)} ${tag(g.a)}`].join("\n");
}

export function koMessage(g) {
  return [`🔔 انطلقت المباراة: ${g.h} × ${g.a}`,
          `${COMP_AR[g.c] || ""} · المباراة لحظة بلحظة: ${SITE}/m/${g.id}?f=ko`.replace(/^ · /, ""),
          `#الجون ${tag(g.h)} ${tag(g.a)}`].join("\n");
}

// «فاز X بركلات الترجيح 4-3» when the live feed gave the shoot-out's score
// (g.ph / g.pa, home / away - worker.js); "" for a match settled in play.
// The same sentence as fb_post.pens_line: the card and the text say one thing.
export const pensLine = (g) => (Number.isInteger(g.ph) && Number.isInteger(g.pa) && g.ph !== g.pa
  ? `🥅 فاز ${g.ph > g.pa ? g.h : g.a} بركلات الترجيح ${Math.max(g.ph, g.pa)}-${Math.min(g.ph, g.pa)}` : "");

export function ftMessage(g, goals) {
  return [`🏁 انتهت المباراة: ${scoreLine(g)}`, ...(pensLine(g) ? [pensLine(g)] : []), ...scorerLines(g, goals),
          `${COMP_AR[g.c] || ""} · تفاصيل المباراة والهدافون: ${SITE}/m/${g.id}?f=ft`.replace(/^ · /, ""),
          `#الجون ${tag(g.h)} ${tag(g.a)}`].join("\n");
}

export function xiMessage(g, xi) {
  const side = (name, s) => [`▪️ ${name}${s.f ? ` (${s.f})` : ""}:`, s.xi.join("، ")];
  return [`📋 التشكيل الرسمي: ${g.h} × ${g.a}`, COMP_AR[g.c] || "",
          ...side(g.h, xi.h), ...side(g.a, xi.a),
          `المباراة لحظة بلحظة: ${SITE}/m/${g.id}?f=xi`,
          `#الجون ${tag(g.h)} ${tag(g.a)}`].filter(Boolean).join("\n");
}

/* ------------------------------------------------------------ the lock */
const FB_CLAIM = "/*fb_claim*/ INSERT OR IGNORE INTO fb_posted (kind, ref_id, title, claimed_at) VALUES (?,?,?,?)";
const FB_REC = "/*fb_rec*/ UPDATE fb_posted SET post_id = ?, posted_at = ? WHERE kind = ? AND ref_id = ?";
const FB_FIND = "/*fb_find*/ SELECT post_id FROM fb_posted WHERE kind = ? AND ref_id = ?";
const FB_ROW = "/*fb_row*/ SELECT post_id, claimed_at FROM fb_posted WHERE kind = ? AND ref_id = ?";
const FB_STALE = "/*fb_stale*/ SELECT ref_id, title, claimed_at FROM fb_posted WHERE kind = ? AND post_id IS NULL AND claimed_at < ? AND claimed_at > ?";
// THE FALLBACK'S LOCK (audit 2026-11-20): two refreshes that both found the
// same stale claim both published it - the select and the record had nothing
// between them (two concurrent calls gave two posts for one goal). Whoever is
// about to publish an open claim first MOVES its claimed_at, and only while
// it is still the value just read: one UPDATE changes the row, every other
// caller's changes nothing and stands down. fb_post.py takes the same lock
// before it draws (store.take), so a card finishing at the four-minute mark
// and the text fallback can no longer both go out.
const FB_TAKE = "/*fb_take*/ UPDATE fb_posted SET claimed_at = ? WHERE kind = ? AND ref_id = ? AND post_id IS NULL AND claimed_at = ?";
const FB_RETITLE = "/*fb_retitle*/ UPDATE fb_posted SET title = ? WHERE kind = ? AND ref_id = ? AND post_id IS NULL";
const FB_FORGET = "/*fb_forget*/ DELETE FROM fb_posted WHERE kind = ? AND ref_id = ?";
const FB_DROP = "/*fb_drop*/ DELETE FROM fb_posted WHERE kind = ? AND ref_id = ? AND post_id IS NULL";
const LG_LIST = "/*lg_list*/ SELECT side, player, minute, tag FROM live_goals WHERE game_id = ? AND cancelled = 0 ORDER BY seq";
const LG_ROW = "/*lg_row*/ SELECT cancelled FROM live_goals WHERE game_id = ? AND seq = ?";
const LG_CANCELLED = "/*lg_cancelled*/ SELECT seq FROM live_goals WHERE game_id = ? AND side = ? AND cancelled = 1 " +
  "AND (? = '' OR COALESCE(player,'') = ?) AND (? = '' OR COALESCE(minute,'') = ?) ORDER BY cancelled_at DESC, seq DESC LIMIT 1";

async function goalsLogged(env, gid) {
  try {
    const r = await env.DB.prepare(LG_LIST).bind(gid).all();
    // the same (side, scorer, minute) twice is a logging slip, never two
    // goals - a whistle post or card names each goal once (2026-10-17)
    const seen = new Set(), out = [];
    for (const x of r.results || []) {
      const ev = { s: x.side, p: x.player || "", m: x.minute || "", t: x.tag || "" };
      const k = ev.p ? `${ev.s}|${ev.p}|${ev.m}` : null;
      if (k) { if (seen.has(k)) continue; seen.add(k); }
      out.push(ev);
    }
    return out;
  } catch (e) { return null; }
}
async function claim(env, kind, ref, title) {
  const r = await env.DB.prepare(FB_CLAIM).bind(kind, ref, title, Math.floor(Date.now() / 1000)).run();
  return !!(r && r.meta && r.meta.changes);
}
async function record(env, kind, ref, postId) {
  await env.DB.prepare(FB_REC).bind(postId, Math.floor(Date.now() / 1000), kind, ref).run();
}
async function drop(env, kind, ref) {
  await env.DB.prepare(FB_DROP).bind(kind, ref).run();
}
// true = this caller owns the open claim now (see FB_TAKE)
async function take(env, kind, ref, claimedAt) {
  const was = Number(claimedAt || 0);
  const r = await env.DB.prepare(FB_TAKE)
    .bind(Math.max(Math.floor(Date.now() / 1000), was + 1), kind, ref, was).run();
  return !!(r && r.meta && r.meta.changes === 1);
}
async function fbRow(env, kind, ref) {
  const r = await env.DB.prepare(FB_ROW).bind(kind, ref).first();
  return r ? { post_id: r.post_id ? String(r.post_id) : null, claimed_at: Number(r.claimed_at || 0) } : null;
}
async function findPost(env, kind, ref) {
  const r = await env.DB.prepare(FB_FIND).bind(kind, ref).first();
  return r && r.post_id ? String(r.post_id) : null;
}

/* ----------------------------------------------------------- Facebook */
// The reader's spelling of a club, not the feed's (site_lib/clubs.py
// DISPLAY_SPELLINGS + shown(), user 2026-12-03): the last step before a text
// leaves for Facebook, the hashtag form too. Nothing that pairs a name with
// the feed calls it.
export const DISPLAY_SPELLINGS = { "جلطة سراي": "غلطة سراي" };
export function shown(text) {
  let s = String(text == null ? "" : text);
  for (const [feed, disp] of Object.entries(DISPLAY_SPELLINGS)) {
    s = s.split(feed).join(disp).split(feed.replace(/ /g, "_")).join(disp.replace(/ /g, "_"));
  }
  return s;
}
async function graph(env, path, params) {
  params = { ...params };
  for (const k of ["message", "caption"]) if (typeof params[k] === "string") params[k] = shown(params[k]);
  const body = new URLSearchParams({ ...params, access_token: env.FB_PAGE_TOKEN });
  const r = await fetch(`${FB_GRAPH}/${path}`, {
    method: "POST", body,
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
  });
  if (!r.ok) { console.log("facebook", path, r.status, (await r.text()).slice(0, 200)); return null; }
  return r.json();
}

// our card for this match, if the site has drawn it (no network: the ASSETS
// binding answers from the deployed dist/)
export async function cardUrl(env, gid) {
  const url = `${SITE}/media/matchup-${gid}-preview.jpg`;
  try {
    if (!env.ASSETS) return null;
    const r = await env.ASSETS.fetch(new Request(url, { method: "HEAD" }));
    return r.ok ? url : null;
  } catch (e) { return null; }
}

async function publish(env, message, photo) {
  if (photo) {
    const j = await graph(env, "me/photos", { url: photo, caption: message });
    if (j && (j.post_id || j.id)) return String(j.post_id || j.id);
  }
  const j = await graph(env, "me/feed", { message });
  return j && j.id ? String(j.id) : null;
}

/* ------------------------------------------------------- goals + VAR */
// Goal cards (2026-10-17, user: «صورة زي دي مع الهدف»): the Worker cannot
// draw, so with a dispatcher it claims the goal (the title column keeps the
// WHOLE text) and starts fb-post.yml goal=<json>; fb_post.py --goal draws
// goal_card.py and posts within a minute or two. goalFallbacks() posts the
// text itself for any goal claim the runner has not finished within
// GOAL_FALLBACK_MS, so a goal is never lost to a slow or failed run.
export async function goalFallbacks(env, now) {
  // goals, half-time and full-time alike: a dispatched card the runner has
  // not posted within GOAL_FALLBACK_MS goes out as the text kept in the claim
  const out = { posted: 0 };
  const since = Math.floor((now - 6 * 3600 * 1000) / 1000);      // never dig up old claims
  const until = Math.floor((now - GOAL_FALLBACK_MS) / 1000);
  for (const kind of ["goal", "ht", "ft", "ko", "sh"]) {
    let rows = [];
    try { rows = (await env.DB.prepare(FB_STALE).bind(kind, until, since).all()).results || []; }
    catch (e) { continue; }
    for (const row of rows) {
      if (!row.title || !row.title.includes("\n")) continue;    // a claim from the old text path: nothing to resend
      const [gid, seq] = String(row.ref_id).split(":");
      if (kind === "goal") {
        // a goal the store has since taken back (the score went down again)
        // is not resent four minutes later as if it stood: 2026-10-24 the
        // text fallback announced a 2-1 the list had shown for one refresh
        let lg = null;
        try { lg = await env.DB.prepare(LG_ROW).bind(Number(gid), Number(seq)).first(); } catch (e) { lg = null; }
        if (lg && Number(lg.cancelled)) { await drop(env, kind, String(row.ref_id)); continue; }
      }
      let mine = false;
      try { mine = await take(env, kind, String(row.ref_id), row.claimed_at); } catch (e) { mine = false; }
      if (!mine) continue;        // another refresh, or the runner, took it first
      const pid = await publish(env, row.title, await cardUrl(env, gid));
      if (pid) { await record(env, kind, String(row.ref_id), pid); out.posted += 1; }
    }
  }
  return out;
}

// runs every refresh with a page token, with or without the runner
export async function cancelConfirms(env, now) {
  const out = { edited: 0 };
  // the confirmed cancellations: a goal STILL cancelled CANCEL_CONFIRM_MS after
  // the score fell has its post edited with the text the claim kept; one the
  // feed gave back meanwhile (the row is open again) is forgotten
  let pend = [];
  try { pend = (await env.DB.prepare(FB_STALE).bind("goalcancel", Math.floor((now - CANCEL_CONFIRM_MS) / 1000), Math.floor((now - 6 * 3600 * 1000) / 1000)).all()).results || []; }
  catch (e) { pend = []; }
  for (const row of pend) {
    const [gid, seq] = String(row.ref_id).split(":");
    let lg = null;
    try { lg = await env.DB.prepare(LG_ROW).bind(Number(gid), Number(seq)).first(); } catch (e) { continue; }
    if (!lg || !Number(lg.cancelled)) { await drop(env, "goalcancel", String(row.ref_id)); continue; }
    let mine = false;
    try { mine = await take(env, "goalcancel", String(row.ref_id), row.claimed_at); } catch (e) { mine = false; }
    if (!mine) continue;
    const pid = await findPost(env, "goal", String(row.ref_id));
    if (!pid) { await drop(env, "goalcancel", String(row.ref_id)); continue; }
    const j = await graph(env, pid, { message: row.title });
    if (j) { await record(env, "goalcancel", String(row.ref_id), pid); out.edited += 1; }
  }
  return out;
}

// r = storeApply's result: posts [{g, seq, ev}], cancels [{g, ev}], hts, ends;
// `dispatch(inputs)` = worker.js's fb-post.yml dispatcher (null = no GH_TOKEN)
export async function livePosts(env, r, dispatch = null) {
  const out = { posted: 0, edited: 0, skipped: 0, dispatched: 0 };
  const posts = (r && r.posts || []).filter(x => goalScope(x.g));
  const cancels = (r && r.cancels || []).filter(x => goalScope(x.g));
  const fixes = (r && r.fixes || []).filter(x => goalScope(x.g));
  const hts = (r && r.hts || []).filter(x => postScope(x.g));
  const ends = (r && r.ends || []).filter(x => postScope(x.g));
  const kos = (r && r.kos || []).filter(x => postScope(x.g));
  const shs = (r && r.shs || []).filter(x => postScope(x.g));
  if (!posts.length && !cancels.length && !fixes.length && !(r && r.restores || []).length && !hts.length && !ends.length && !kos.length && !shs.length) return out;
  if (!env.FB_PAGE_TOKEN) { console.log("live posts: no FB_PAGE_TOKEN -", posts.length + hts.length + ends.length, "post(s) not posted"); return out; }
  for (const { g, seq, ev } of posts) {
    // no scorer, no goal post (user, 2026-10-24): the Worker holds nameless
    // goals until a detail names them, and this is the edge's own refusal
    // ...nor one whose «scorer» is a status (2026-12-06: «الهدف الغي»)
    if (!ev || !ev.p || isStatusText(ev.p)) { out.skipped += 1; continue; }
    const ref = `${g.id}:${seq}`;
    const msg = goalMessage(g, ev);
    // the claim keeps the whole text: goalFallbacks() resends it if the card never comes
    if (!(await claim(env, "goal", ref, dispatch ? msg : msg.split("\n")[0]))) { out.skipped += 1; continue; }
    if (dispatch) {
      let ok = false;
      try {
        ok = await dispatch({ goal: JSON.stringify({ g: { id: g.id, c: g.c, h: g.h, a: g.a, hs: g.hs, as: g.as }, seq, ev }) });
      } catch (e) { ok = false; }
      if (ok) { out.dispatched += 1; continue; }  // the runner draws, posts and records
    }
    const pid = await publish(env, msg, await cardUrl(env, g.id));
    if (pid) { await record(env, "goal", ref, pid); out.posted += 1; }
    else await drop(env, "goal", ref);            // a later refresh may not retry (the diff is gone) - the lock must not stay
  }
  for (const { g, ev } of cancels) {
    const row = await env.DB.prepare(LG_CANCELLED)
      .bind(g.id, ev.s, ev.p || "", ev.p || "", ev.m || "", ev.m || "").first();
    if (!row) continue;
    const pid = await findPost(env, "goal", `${g.id}:${row.seq}`);
    if (!pid) continue;
    // a goal the detail named and then dropped was reviewed; a nameless one
    // (the score-only path) only went back down - say that, not «VAR»
    const head = ev.p ? "❌ أُلغي الهدف بعد مراجعة الفيديو (VAR)" : "❌ الهدف لم يُحتسب - تراجعت النتيجة";
    const msg = `${head}\n` + "كان: " + goalMessage(g, ev).replace(/^⚽ هدف! /, "").replace(/^⚽ هدف [^\n]*!\n/, "");
    // NOT edited now (user, 2026-12-06: طرابزون سبور 24' read «أُلغي» and
    // then stood): the edit waits CANCEL_CONFIRM_MS in a claim that keeps its
    // text; goalFallbacks() makes it only if the goal is still cancelled then
    await claim(env, "goalcancel", `${g.id}:${row.seq}`, msg);
  }
  // a cancelled goal the feed gave back (worker.js restores): a pending
  // cancellation is simply dropped; one already on the post is undone
  for (const { g, seq, ev } of (r && r.restores || []).filter(x => goalScope(x.g))) {
    const ref = `${g.id}:${seq}`;
    const crow = await fbRow(env, "goalcancel", ref);
    if (!crow) continue;
    if (!crow.post_id) { await drop(env, "goalcancel", ref); continue; }
    const pid = await findPost(env, "goal", ref);
    if (pid) {
      const j = await graph(env, pid, { message: "✅ الهدف قائم بعد المراجعة\n" + goalMessage(g, ev) });
      if (j) out.edited += 1;
    }
    await env.DB.prepare(FB_FORGET).bind("goalcancel", ref).run();   // a later cancellation is announced again
  }
  // THE SCORER CORRECTED (worker.js storeApply, 2026-12-06): the feed gave a
  // posted goal to another player. With the runner: it draws the card again
  // under the right name, posts it, deletes the wrong post, and the push
  // replaces the wrong notification (same tag). Without one: the caption is
  // edited - the card keeps the old name, but the text says which is right.
  // A claim per (goal, new scorer) keeps two overlapping refreshes to one fix.
  for (const { g, seq, ev, old } of fixes) {
    const ref = `${g.id}:${seq}`;
    const row = await fbRow(env, "goal", ref);
    if (!row) continue;                                   // never posted: nothing is wrong anywhere
    const msg = goalMessage(g, ev);
    if (!row.post_id) {
      // claimed, not yet out: the text fallback publishes what the claim
      // holds, so it must hold the right name (the runner reads the feed itself)
      try { await env.DB.prepare(FB_RETITLE).bind(dispatch ? msg : msg.split("\n")[0], "goal", ref).run(); } catch (e) { /* the fallback keeps its text */ }
      continue;
    }
    if (!(await claim(env, "goalfix", `${ref}:${arNorm(ev.p)}`, msg.split("\n")[0]))) { out.skipped += 1; continue; }
    if (dispatch) {
      let ok = false;
      try {
        ok = await dispatch({ goal: JSON.stringify({ g: { id: g.id, c: g.c, h: g.h, a: g.a, hs: g.hs, as: g.as }, seq, ev,
                                                     fix: { pid: row.post_id, old: { p: old.p, m: old.m || "" } } }) });
      } catch (e) { ok = false; }
      if (ok) { out.dispatched += 1; continue; }
    }
    const j = await graph(env, row.post_id, { message: fixMessage(g, ev, old) });
    if (j) out.edited += 1;
  }
  // half-time and full-time, after the goals so a 90' goal is announced before
  // the whistle; one post per game per kind (the lock), the card as the photo
  // (the kick-off first: it carries no goals and comes before anything else)
  for (const [kind, list, text] of [["ko", kos, koMessage], ["ht", hts, htMessage], ["sh", shs, shMessage], ["ft", ends, ftMessage]]) {
    for (const { g } of list) {
      const ref = String(g.id);
      const goals = kind === "ko" ? [] : await goalsLogged(env, g.id);
      const msg = text(g, goals);
      // the claim keeps the whole text so goalFallbacks() can resend it
      if (!(await claim(env, kind, ref, dispatch ? msg : msg.split("\n")[0]))) { out.skipped += 1; continue; }
      if (dispatch) {
        let ok = false;
        try {
          ok = await dispatch({ whistle: JSON.stringify({ kind, g: { id: g.id, c: g.c, h: g.h, a: g.a, hs: g.hs, as: g.as,
                                                                 // a tie settled on penalties: the runner's card and caption name the winner
                                                                 ...(kind === "ft" && g.ph != null && g.pa != null ? { ph: g.ph, pa: g.pa } : {}) },
                                                            goals: goals || [] }) });
        } catch (e) { ok = false; }
        if (ok) { out.dispatched += 1; continue; }    // the runner draws, posts and records
      }
      const pid = await publish(env, msg, await cardUrl(env, g.id));
      if (pid) { await record(env, kind, ref, pid); out.posted += 1; }
      else await drop(env, kind, ref);
    }
  }
  return out;
}

/* ---------------------------------------------------------- lineups */
// game/ detail -> {h: {f, xi: [names]}, a: {...}, pos} only when BOTH sides carry
// eleven named starters (mirrors fetch_data's "anything else = broken feed");
// pos = both sides also carry the feed's field positions (the card's layout)
export function parseLineups(game) {
  const members = {};
  for (const m of game.members || []) members[m.id] = (m.name || "").trim();
  const out = { pos: true };
  for (const [side, comp] of [["h", game.homeCompetitor || {}], ["a", game.awayCompetitor || {}]]) {
    const lu = comp.lineups;
    if (!lu || typeof lu !== "object") return null;
    // a PROBABLE eleven is the feed's guess, not the clubs' sheet (2026-12-05:
    // one went out as «التشكيل الرسمي» with a starter who began on the bench)
    if (lu.isProbable) return null;
    const xi = [];
    if (!lu.hasFieldPositions) out.pos = false;
    for (const mm of lu.members || []) {
      if (mm.status !== 1) continue;
      const name = members[mm.id || mm.playerId || mm.athleteId];
      if (name) xi.push(name);
      const yf = mm.yardFormation;
      if (!yf || yf.fieldLine == null || yf.fieldSide == null) out.pos = false;
    }
    if (xi.length !== 11) return null;
    const f = lu.formation;
    out[side] = { f: typeof f === "string" ? f : (f && f.name) || "", xi };
  }
  return out;
}

async function gameLineups(gid, headers) {
  try {
    const r = await fetch(`https://webws.365scores.com/web/game/?appTypeId=5&langId=27&gameId=${gid}`,
      { headers, cf: { cacheTtl: 30, cacheEverything: true } });
    if (!r.ok) return null;
    return parseLineups((await r.json()).game || {});
  } catch (e) { return null; }
}

// upcoming = [{id, c, h, a, start}] from the list (statusGroup 2), every minute.
// `dispatch(inputs)` = worker.js's fb-post.yml dispatcher (null when there is
// no GH_TOKEN): the card path. Returns true when the run was started.
export async function lineupPosts(env, upcoming, now, headers, dispatch = null) {
  const out = { due: 0, posted: 0, waiting: 0, dispatched: 0 };
  const due = (upcoming || []).filter(g => postScope(g) && g.start - now >= XI_MIN_MS && g.start - now <= XI_MAX_MS);
  out.due = due.length;
  if (!due.length) return out;
  if (!env.FB_PAGE_TOKEN) { console.log("xi posts: no FB_PAGE_TOKEN -", due.length, "match(es) not posted"); return out; }
  for (const g of due) {
    const ref = String(g.id);
    const row = await fbRow(env, "xi", ref);
    if (row && row.post_id) continue;                       // already out
    const xi = await gameLineups(g.id, headers);
    if (!xi) { out.waiting += 1; continue; }                // not announced yet: next minute
    // names without field positions: the feed usually places them within
    // minutes - wait for the real layout while the window allows it
    if (!xi.pos && !(row && !row.post_id) && g.start - now > XI_MIN_MS + XI_POS_WAIT_MS) { out.waiting += 1; continue; }
    const msg = xiMessage(g, xi);
    if (row && !row.post_id) {
      // claimed earlier (a dispatched card): give the runner XI_FALLBACK_MS,
      // then post the text ourselves - the page must not miss the line-up
      if (now - row.claimed_at * 1000 < XI_FALLBACK_MS) continue;
      const pid = await publish(env, msg, await cardUrl(env, g.id));
      if (pid) { await record(env, "xi", ref, pid); out.posted += 1; }
      continue;
    }
    if (!(await claim(env, "xi", ref, msg.split("\n")[0]))) continue;
    if (dispatch) {
      let ok = false;
      try { ok = await dispatch({ xi: ref }); } catch (e) { ok = false; }
      if (ok) { out.dispatched += 1; continue; }          // the runner draws + posts + records
    }
    const pid = await publish(env, msg, await cardUrl(env, g.id));
    if (pid) { await record(env, "xi", ref, pid); out.posted += 1; }
    else await drop(env, "xi", ref);
  }
  return out;
}
