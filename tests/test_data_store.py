"""data_store.py (2026-09-24, step 3) - the working data in Workers KV, not git.

    python tests/test_data_store.py   (from the repo root)

The store is only safe if its three rules hold, so they are what this pins:
a failed or incomplete pull never becomes a build input, a job that never
pulled cannot push, and an accumulating archive that shrinks is refused. Plus
the merge that keeps two overlapping runs from dropping each other's additions.
The KV transport is replaced by an in-memory fake; nothing here touches the network.
"""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.getcwd())
sys.stdout.reconfigure(encoding="utf-8")
import data_store as DS  # noqa: E402

fails = []


def ck(name, cond, extra=""):
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{extra}]" if extra else ""))
    if not cond:
        fails.append(name)


# ---- a sandbox data/ dir and an in-memory KV -------------------------------
tmp = tempfile.mkdtemp()
DS.DATA = os.path.join(tmp, "data")
DS.STATE = os.path.join(DS.DATA, ".store_state.json")
os.makedirs(DS.DATA)
KV = {}
DS.remote_get = lambda: DS.unpack(KV["blob"]) if "blob" in KV else (None, {})
DS.remote_put = lambda blob: KV.__setitem__("blob", blob)


def write(name, doc):
    with open(os.path.join(DS.DATA, name), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)


def read(name):
    with open(os.path.join(DS.DATA, name), encoding="utf-8") as f:
        return json.load(f)


def arch(n, frozen_ids=()):
    return {"meta": {}, "results": [{"match_id": str(i), "home_score": 1, "away_score": 0,
                                     "frozen": str(i) in frozen_ids} for i in range(n)]}


def items_doc(n):
    return {"results": [{"items": [{"match_id": i} for i in range(n)]}]}


def seed_files(n_arch=50):
    write("matches.json", items_doc(5))
    write("fixtures.json", {"results": []})
    write("results_archive.json", arch(n_arch))
    write("matches_archive.json", items_doc(40))
    write("match_details.json", items_doc(30))


# 1) pack/unpack is lossless, Arabic included
files = {"matches.json": json.dumps({"x": "الأهلي 2-1 الزمالك"}, ensure_ascii=False).encode("utf-8")}
meta, back = DS.unpack(DS.pack(files, {"ts": 1}))
ck("1 pack -> unpack returns the exact bytes (Arabic too)", back == files and meta == {"ts": 1})

# 2) rule 2: a job that never pulled cannot push; --seed is the explicit first push
seed_files()
rc = DS.push()
ck("2a push without a pull is refused", rc == 2 and "blob" not in KV, rc)
rc = DS.push(seed=True, by="seed")
ck("2b the explicit --seed push fills the empty store", rc == 0 and "blob" in KV, rc)
m, r = DS.unpack(KV["blob"])
ck("2c every STORE_FILE present is in the bundle, nothing else",
   set(r) == {"matches.json", "fixtures.json", "results_archive.json", "matches_archive.json", "match_details.json"})
rc = DS.push(seed=True, by="again")
ck("2d an unchanged push writes nothing", rc == 0 and DS.unpack(KV["blob"])[0]["by"] == "seed")

# 3) pull restores the files and records what it pulled
shutil.rmtree(DS.DATA); os.makedirs(DS.DATA)
rc = DS.pull()
ck("3a pull writes the files back", rc == 0 and len(read("results_archive.json")["results"]) == 50)
ck("3b pull records the state that licenses a later push", os.path.exists(DS.STATE))

# 4) rule 3: a shrinking archive is refused
write("results_archive.json", arch(10))
rc = DS.push()
ck("4a results_archive 50 -> 10 is refused, the store keeps 50",
   rc == 3 and len(json.loads(DS.unpack(KV["blob"])[1]["results_archive.json"])["results"]) == 50, rc)
write("results_archive.json", arch(52))
rc = DS.push()
ck("4b growth is fine", rc == 0 and len(json.loads(DS.unpack(KV["blob"])[1]["results_archive.json"])["results"]) == 52)

# 4c) a WINDOW file (2026-12-09: missing.json 122 -> 90 at midnight blocked
# every Publish run for 13 hours) is merged by key but never refused for shrinking
ck("4c missing.json is a window: merged by key, not held to the shrink rule",
   "missing.json" in DS.ACCUMULATING and "missing.json" in DS.WINDOWS
   and not DS.shrink_problems({"missing.json": json.dumps([{"match_id": i} for i in range(90)]).encode()},
                              {"missing.json": json.dumps([{"match_id": i} for i in range(122)]).encode()})
   and DS.shrink_problems({"match_stats.json": json.dumps([{"match_id": i} for i in range(90)]).encode()},
                          {"match_stats.json": json.dumps([{"match_id": i} for i in range(122)]).encode()}))
ck("4d only a file its writer prunes by date is a window - every real archive keeps the guard",
   DS.WINDOWS == {"missing.json"})

# 5) two overlapping runs: B pulled before A pushed -> archives are MERGED
shutil.rmtree(DS.DATA); os.makedirs(DS.DATA); DS.pull()
state_b = json.load(open(DS.STATE, encoding="utf-8"))
# run A adds match 100 (frozen) and pushes
doc = read("results_archive.json"); doc["results"].append({"match_id": "100", "frozen": True, "home_score": 2, "away_score": 0})
write("results_archive.json", doc); DS.push()
# run B, from the OLD pull, adds match 200 and has match 100 unfrozen
doc = arch(52); doc["results"] += [{"match_id": "200", "frozen": False}, {"match_id": "100", "frozen": False, "home_score": 9}]
write("results_archive.json", doc)
json.dump(state_b, open(DS.STATE, "w", encoding="utf-8"))
rc = DS.push()
got = {e["match_id"]: e for e in json.loads(DS.unpack(KV["blob"])[1]["results_archive.json"])["results"]}
ck("5a both runs' additions survive the overlap", rc == 0 and "100" in got and "200" in got, rc)
ck("5b a frozen result from the other run beats our unfrozen copy",
   got["100"]["frozen"] is True and got["100"]["home_score"] == 2)

# 5c) ...but a DELIBERATE unfreeze (results_archive.unfreeze_early: frozen
# before the final whistle) beats the store's early freeze - without this the
# early 1-0 came back on every push (Zambia - Togo, 2026-11-14) - while a
# freeze made AFTER our unfreeze (another run re-froze it) still wins
_th = json.dumps({"results": [{"match_id": "1", "frozen": True, "frozen_at": "2026-09-29T16:35:50Z", "home_score": 1},
                              {"match_id": "2", "frozen": True, "frozen_at": "2026-11-15T10:00:00Z", "home_score": 2}]}).encode()
_ou = json.dumps({"results": [{"match_id": "1", "frozen": False, "unfrozen_at": "2026-11-15T09:00:00Z", "home_score": 2},
                              {"match_id": "2", "frozen": False, "unfrozen_at": "2026-11-15T09:00:00Z", "home_score": 9}]}).encode()
_m = {e["match_id"]: e for e in json.loads(DS.merge("results_archive.json", _ou, _th))["results"]}
ck("5c a deliberate unfreeze beats the store's earlier (early) freeze",
   _m["1"]["frozen"] is False and _m["1"]["home_score"] == 2)
ck("5d a freeze newer than our unfreeze still wins",
   _m["2"]["frozen"] is True and _m["2"]["home_score"] == 2)

# 6) rule 1: an empty store or a bundle missing the essentials is never pulled
KV.clear()
ck("6a pulling an empty store fails (the workflow stops before building)", DS.pull() == 2)
KV["blob"] = DS.pack({"standings.json": b"{}"}, {"ts": 1})
ck("6b a bundle without matches/fixtures/results_archive is refused", DS.pull() == 2)

# 7) merge() handles the write_items shape too
a = json.dumps(items_doc(3)).encode(); b = json.dumps({"results": [{"items": [{"match_id": 7}]}]}).encode()
merged = json.loads(DS.merge("matches_archive.json", a, b))
ck("7 matches_archive merge unions the write_items shape",
   sorted(e["match_id"] for e in merged["results"][0]["items"]) == [0, 1, 2, 7])

# 8) the wiring: the rules only hold if the workflows and git agree with them
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ign = open(os.path.join(root, ".gitignore"), encoding="utf-8").read().split()
ck("8a every STORE_FILE is gitignored (git can never carry a stale copy back)",
   all(f"data/{n}" in ign for n in DS.STORE_FILES) and "data/.store_state.json" in ign)
wf = open(os.path.join(root, ".github", "workflows", "publish.yml"), encoding="utf-8").read()
i_pull, i_fetch = wf.find("name: Pull the working data"), wf.find("name: Fetch latest content")
pull_block = wf[i_pull:wf.find(chr(10) * 2, i_pull)]      # the step itself, up to its blank line
ck("8b publish pulls BEFORE it fetches, and the pull is not continue-on-error",
   0 < i_pull < i_fetch and "continue-on-error" not in pull_block)
ck("8c publish saves the data (no --seed) and never commits data/ back to git",
   "run: python data_store.py push" + chr(10) in wf and "--seed" not in wf and "git add data/" not in wf)
for n in ("daily-article.yml", "match-article.yml",
          "season-carry.yml", "d1-admin.yml", "tests.yml"):
    ck(f"8d {n} pulls the working data", "python data_store.py pull" in
       open(os.path.join(root, ".github", "workflows", n), encoding="utf-8").read())

shutil.rmtree(tmp, ignore_errors=True)
print(f"\n{len(fails)} FAILED: {fails}" if fails else "\nALL OK")
sys.exit(1 if fails else 0)
