// «تابع فريقك» for EVERY club page (user, 2026-12-26: followed Brighton,
// Everton and Tottenham, they scored, nothing came - «ابنى إشعارات الهدف
// والنهاية لكل الأندية»). Until now a goal or a final whistle reached a
// club's followers only through the Facebook card of the twelve curated
// clubs (push_team.py sent after the card was posted). The other club pages
// have no card - so here the Worker sends the SAME dispatch with po: 1
// («push only»): fb-post.yml skips fb_post.py for it and push_team.py sends
// without asking for a card.
//
// Only when it can matter: the game is outside the curated scope (those keep
// their own path, untouched), a club page plays in it, and at least one
// browser follows that club (push_subs.team). No follower = no dispatch, so
// the runner is not started for the hundreds of goals nobody asked for.
import { PUSH_CLUBS } from "./push_clubs.js";
import { goalScope, postScope, isStatusText } from "./liveposts.js";

const CLAIM = "/*fb_claim*/ INSERT OR IGNORE INTO fb_posted (kind, ref_id, title, claimed_at) VALUES (?,?,?,?)";
const DROP = "/*fb_drop*/ DELETE FROM fb_posted WHERE kind = ? AND ref_id = ? AND post_id IS NULL";
const FOLLOWED = "/*push_followed*/ SELECT DISTINCT team FROM push_subs WHERE team IS NOT NULL AND team != ''";
export const FOLLOW_CACHE_MS = 5 * 60 * 1000;
export const KIND_GOAL = "goal-push", KIND_FT = "ft-push";

let cache = { at: 0, slugs: new Set() };
export function resetFollowCache() { cache = { at: 0, slugs: new Set() }; }

// the slugs somebody follows; read at most once in FOLLOW_CACHE_MS
export async function followedSlugs(env, now = Date.now()) {
  if (cache.at && now - cache.at < FOLLOW_CACHE_MS) return cache.slugs;
  const slugs = new Set();
  try {
    const rows = (await env.DB.prepare(FOLLOWED).all()).results || [];
    for (const row of rows) for (const s of String(row.team || "").split(",")) if (s.trim()) slugs.add(s.trim());
  } catch (e) { return cache.slugs; }       // no table yet, or D1 busy: what we knew
  cache = { at: now, slugs };
  return slugs;
}

// the followed club pages whose side plays in this game: an EXACT name (the
// feed spells «الأهلي» and «الأهلي طرابلس») inside the club's own competitions
export function followedIn(g, slugs, clubs = PUSH_CLUBS) {
  const c = Number(g && g.c || 0), sides = [String(g && g.h || "").trim(), String(g && g.a || "").trim()];
  const out = [];
  for (const slug of slugs) {
    const k = clubs[slug];
    if (k && k.c.includes(c) && k.n.some(n => sides.includes(n))) out.push(slug);
  }
  return out;
}

const slim = (g) => ({ id: g.id, c: g.c, h: g.h, a: g.a, hs: g.hs, as: g.as });

// r = storeApply's result (posts = named goals found live, fts = every game
// that just left «live»); dispatch = worker.js's fb-post.yml dispatcher
export async function followPushes(env, r, dispatch = null, now = Date.now()) {
  const out = { goals: 0, fts: 0, skipped: 0 };
  if (!dispatch || !env || !env.DB) return out;
  const goals = (r && r.posts || []).filter(x => !goalScope(x.g));
  const fts = (r && r.fts || []).filter(x => !postScope(x.g));
  if (!goals.length && !fts.length) return out;
  const slugs = await followedSlugs(env, now);
  if (!slugs.size) return out;
  const send = async (kind, ref, title, inputs) => {
    const c = await env.DB.prepare(CLAIM).bind(kind, ref, title, Math.floor(now / 1000)).run();
    if (!(c && c.meta && c.meta.changes)) { out.skipped += 1; return false; }
    let ok = false;
    try { ok = await dispatch(inputs); } catch (e) { ok = false; }
    if (!ok) await env.DB.prepare(DROP).bind(kind, ref).run();   // a later refresh may try again
    return ok;
  };
  for (const { g, seq, ev } of goals) {
    // no scorer, no goal notification - the page's own rule (2026-10-24)
    if (!ev || !ev.p || isStatusText(ev.p)) continue;
    if (!followedIn(g, slugs).length) continue;
    if (await send(KIND_GOAL, `${g.id}:${seq}`, `${g.h} ${g.hs} - ${g.as} ${g.a}`,
                   { goal: JSON.stringify({ g: slim(g), seq, ev, po: 1 }) })) out.goals += 1;
  }
  for (const { g } of fts) {
    if (!followedIn(g, slugs).length) continue;
    if (await send(KIND_FT, String(g.id), `${g.h} ${g.hs} - ${g.as} ${g.a}`,
                   { whistle: JSON.stringify({ kind: "ft", g: slim(g), goals: [], po: 1 }) })) out.fts += 1;
  }
  return out;
}
