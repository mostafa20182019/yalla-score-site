# -*- coding: utf-8 -*-
r"""Goal and final-whistle notifications for EVERY followed club page
(followpush.js + push_team.py «po», the user 2026-12-26: followed Brighton,
Everton and Tottenham, they scored, nothing came).

    python tests/test_follow_push.py      (from the repo root)

What it guards: the Worker dispatches a push-only goal / final whistle for a
game outside the curated scope when a club page with a follower plays in it -
once, never for a club nobody follows, never for a goal with no scorer, never
for a curated game (its card path stays as it was); the runner sends it
without asking for a Facebook card and posts NOTHING to Facebook; the clubs
file the Worker reads is the one the Python lists produce.
"""
import io
import json
import os
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.getcwd()
sys.path.insert(0, HERE)
for k in ("CF_API_TOKEN", "CF_ACCOUNT_ID", "CF_D1_ID", "VAPID_PRIVATE_KEY"):
    os.environ.pop(k, None)
tmp = tempfile.mkdtemp()
os.environ["D1_SQLITE"] = os.path.join(tmp, "fp.sqlite")

import store                     # noqa: E402
import push_team as T            # noqa: E402

fails = []


def ck(name, cond, extra=""):
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


def rd(p):
    return io.open(os.path.join(HERE, p), encoding="utf-8").read()


store.init_schema()
T.ready = lambda dry: "key"


def reset():
    for t in ("fb_posted", "fb_failed", "push_subs"):
        store.sql(f"DELETE FROM {t}", [])


def sub(ep, team):
    store.sql("INSERT INTO push_subs (endpoint, p256dh, auth, created_at, team) VALUES (?, ?, ?, 0, ?)",
              [ep, "p" * 87, "a" * 22, team])


def fake():
    calls = []

    def s(sb, data, key):
        calls.append((sb["endpoint"], json.loads(data)["title"]))
        return ("ok", 201)
    return s, calls


G = {"id": 4741999, "c": 7, "h": "برايتون", "a": "إيفرتون", "hs": 1, "as": 0}
EV = {"s": "h", "p": "دانى ويلبيك", "m": "34"}

# ---------------------------------------------------------------- the runner
reset(); sub("e-bri", "brighton"); sub("e-eve", "everton,tottenham"); sub("e-ahly", "al-ahly")
s, calls = fake()
T.goal(json.dumps({"g": G, "seq": 1, "ev": EV, "po": 1}), sender=s)
ck("1 a push-only goal reaches both clubs' followers with NO Facebook card on record",
   sorted(c[0] for c in calls) == ["e-bri", "e-eve"] and all(c[1] == "⚽ هدف لبرايتون!" for c in calls), str(calls))
T.goal(json.dumps({"g": G, "seq": 1, "ev": EV, "po": 1}), sender=s)
ck("2 the same goal again sends nothing", len(calls) == 2)
s, calls = fake()
T.goal(json.dumps({"g": G, "seq": 2, "ev": EV}), sender=s)
ck("3 WITHOUT po the old rule stands: no card posted, no notification", calls == [])
T.goal(json.dumps({"g": G, "seq": 3, "ev": {"s": "h", "m": "50"}, "po": 1}), sender=s)
ck("4 a push-only goal with no scorer is not sent", calls == [])
s, calls = fake()
T.whistle(json.dumps({"kind": "ft", "g": dict(G, hs=2, **{"as": 1}), "goals": [], "po": 1}), sender=s)
ck("5 the push-only final whistle carries the score",
   len(calls) == 2 and all("برايتون 2 - 1 إيفرتون" in c[1] for c in calls), str(calls))
s, calls = fake()
T.whistle(json.dumps({"kind": "ko", "g": dict(G, id=4742000), "goals": [], "po": 1}), sender=s)
ck("6 only the final whistle goes without a card (a push-only kick-off is refused)", calls == [])

# ---------------------------------------------------------------- the clubs file
r = subprocess.run([sys.executable, os.path.join(HERE, "tools", "make_push_clubs.py"), "--check"], cwd=HERE)
ck("7 push_clubs.js is what the Python lists produce (run tools/make_push_clubs.py)", r.returncode == 0)

# ---------------------------------------------------------------- the Worker
probe = os.path.join(tmp, "fp.mjs")
mod = lambda f: json.dumps("file:///" + os.path.join(HERE, f).replace("\\", "/"))   # noqa: E731
io.open(probe, "w", encoding="utf-8").write("""
import { followPushes, followedIn, resetFollowCache } from %s;
const out = {};
function db(teams) {
  const fb = new Set(); let reads = 0;
  return { fb, reads: () => reads, prepare(sql) { return { bind(...a) { return {
      async run() {
        if (sql.includes("fb_claim")) { const k = a[0] + "|" + a[1]; if (fb.has(k)) return { meta: { changes: 0 } }; fb.add(k); return { meta: { changes: 1 } }; }
        if (sql.includes("fb_drop")) { fb.delete(a[0] + "|" + a[1]); return { meta: { changes: 1 } }; }
        return { meta: { changes: 0 } }; } }; },
      async all() { reads += 1; return { results: teams.map(t => ({ team: t })) }; } }; } };
}
const G = (id, c, h, a, hs, as) => ({ id, c, h, a, hs, as });
const bri = G(1, 7, "برايتون", "إيفرتون", 1, 0), ahly = G(2, 552, "الأهلي", "بيراميدز", 1, 0), ful = G(3, 7, "فولهام", "بورنموث", 1, 0);
const ev = { s: "h", p: "ويلبيك", m: "34" };
let sent = []; const dispatch = async (i) => { sent.push(i); return true; };
let d = db(["brighton", "everton,tottenham", "al-ahly"]);
const r = { posts: [{ g: bri, seq: 1, ev }, { g: ahly, seq: 1, ev }, { g: ful, seq: 1, ev }, { g: bri, seq: 2, ev: { s: "h", m: "40" } }],
            fts: [{ g: bri }, { g: ahly }, { g: ful }] };
resetFollowCache();
out.first = await followPushes({ DB: d }, r, dispatch, 1e12);
out.sent = sent.map(i => JSON.parse(i.goal || i.whistle));
out.keys = sent.map(i => Object.keys(i)[0]);
out.again = await followPushes({ DB: d }, r, dispatch, 1e12 + 1000);
out.reads = d.reads();
out.sentAfter = sent.length;
resetFollowCache(); sent = [];
out.nobody = await followPushes({ DB: db([]) }, r, dispatch, 1e12);
out.nobodySent = sent.length;
resetFollowCache(); d = db(["brighton"]);
out.failed = await followPushes({ DB: d }, r, async () => false, 1e12);
out.failedLocks = d.fb.size;
out.noDispatch = await followPushes({ DB: d }, r, null, 1e12);
out.other = followedIn(G(9, 649, "الأهلي", "النصر", 1, 0), new Set(["al-ahly"]));
out.same = followedIn(G(9, 552, "الأهلي", "زد", 1, 0), new Set(["al-ahly"]));
console.log(JSON.stringify(out));
""" % mod("followpush.js"))
try:
    r = subprocess.run(["node", probe], capture_output=True, text=True, timeout=60, encoding="utf-8")
    o = json.loads(r.stdout) if r.returncode == 0 else None
    if o is None:
        ck("8 the Worker probe runs", False, r.stderr[-400:])
    else:
        ck("8 one goal and one final whistle are dispatched: the followed, non-curated game only",
           o["first"]["goals"] == 1 and o["first"]["fts"] == 1 and o["keys"] == ["goal", "whistle"]
           and all(x["g"]["id"] == 1 and x["po"] == 1 for x in o["sent"]), json.dumps(o, ensure_ascii=False)[:400])
        ck("9 the final whistle is kind ft", o["sent"][1].get("kind") == "ft")
        ck("10 a second refresh dispatches nothing more and does not read the followers again",
           o["again"]["goals"] == 0 and o["again"]["fts"] == 0 and o["sentAfter"] == 2 and o["reads"] == 1)
        ck("11 nobody follows a club: nothing is dispatched", o["nobodySent"] == 0 and o["nobody"]["goals"] == 0)
        ck("12 a dispatch that failed leaves no lock behind (a later refresh may try again)",
           o["failed"]["goals"] == 0 and o["failedLocks"] == 0)
        ck("13 without a runner nothing is claimed", o["noDispatch"]["goals"] == 0)
        ck("14 the Saudi «الأهلي» is not the followed Egyptian club; the Egyptian league game is",
           o["other"] == [] and o["same"] == ["al-ahly"])
except FileNotFoundError:
    print("  skip 8-14 (no node here)")

# ---------------------------------------------------------------- the wiring
wj, yml = rd("worker.js"), rd(".github/workflows/fb-post.yml")
ck("15 the Worker hands every game that left «live» to followPushes",
   "if (p && p.live && !g.live) fts.push({ g });" in wj and "followPushes(env, r, fbDispatch, now)" in wj and "shs, fts };" in wj)
ck("16 the workflow posts NOTHING to Facebook for a push-only payload",
   yml.count("""*'"po":1'*) rc=0; echo "push only - no Facebook post" | tee /tmp/fb.txt ;;""") == 2
   and yml.index("""*'"po":1'*)""") < yml.index('python fb_post.py --whistle "$WHISTLE"'))
ck("17 the curated clubs' own path is untouched: push-only is sent only outside their scope",
   "filter(x => !goalScope(x.g))" in rd("followpush.js") and "filter(x => !postScope(x.g))" in rd("followpush.js"))

# ---------------------------------------------------------------- whose goal, first
import fb_post as FB             # noqa: E402
HULL = {"id": 5, "c": 7, "h": "هال سيتي", "a": "ليفربول", "hs": 1, "as": 1}
gp = json.loads(T.goal_payload(HULL, {"s": "h", "p": "جون إيغان", "m": "60"}))
ck("18 the notification names the scoring side first, then the score and the scorer (the user's sample, 2026-12-26)",
   gp["title"] == "⚽ هدف لهال سيتي!" and gp["body"] == "هال سيتي 1 - 1 ليفربول · جون إيغان 60'", str(gp))
ck("19 «ل» before «ال» is «لل»; the away side is named when it scores",
   FB.goal_head(dict(HULL, h="الأهلي"), {"s": "h"})[0] == "⚽ هدف للأهلي!"
   and FB.goal_head(HULL, {"s": "a"}) == ["⚽ هدف لليفربول!", "هال سيتي 1 - 1 ليفربول"])
ck("20 a goal with no side keeps the old one-line head", FB.goal_head(HULL, {}) == ["⚽ هدف! هال سيتي 1 - 1 ليفربول"])
cap = FB.goal_caption(HULL, {"s": "h", "p": "جون إيغان", "m": "60"}).split("\n")
ck("21 the Facebook caption: whose goal, the score, the scorer - three lines in that order",
   cap[0] == "⚽ هدف لهال سيتي!" and cap[1] == "هال سيتي 1 - 1 ليفربول" and cap[2] == "🥅 جون إيغان · الدقيقة 60", str(cap[:3]))
fx = json.loads(T.fix_payload(HULL, {"s": "h", "p": "جون إيغان", "m": "60"}))
ck("22 a corrected scorer: the score as the title, the right name under it",
   fx["title"] == "✏️ تصحيح: هال سيتي 1 - 1 ليفربول" and fx["body"] == "🥅 جون إيغان 60'", str(fx))
lj = rd("liveposts.js")
ck("23 the Worker writes the same head, and a cancelled goal's «كان:» line is the score",
   "`⚽ هدف ${forTeam(side)}!`, scoreLine(g)" in lj and '"كان: " + goalMessage(g, ev)' in lj)

print(f"\n{len(fails)} FAILED" if fails else "\nALL OK")
sys.exit(1 if fails else 0)
