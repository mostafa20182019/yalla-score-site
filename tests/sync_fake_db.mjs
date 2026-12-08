// the fake D1 of the /sync tests (test_worker_sync.mjs, test_sync_browser.mjs)
// a small D1: the handler's statements, told apart by their /*tag*/
export function fakeDb({ dead = false } = {}) {
  const dev = new Map(), grp = new Map(), tok = new Map(), day = new Map();
  let writes = 0;
  const exec = (q, a) => {
    if (dead) throw new Error("d1 down");
    const tag = (q.match(/\/\*(\w+)\*\//) || [])[1] || "";
    const w = (n = 1) => { writes += n; return { meta: { changes: n } }; };
    switch (tag) {
      case "sync_day": { const k = a[0] + "|" + a[1], n = day.get(k) || 0; if (n >= a[2]) return { meta: { changes: 0 } }; day.set(k, n + 1); return w(); }
      case "sync_badn": return { first: day.has(a[0] + "|sync_bad") ? { n: day.get(a[0] + "|sync_bad") } : null };
      case "sync_grp": return { first: grp.has(a[0]) ? { data: grp.get(a[0]) } : null };
      case "sync_dev": return { first: dev.has(a[0]) ? { grp: dev.get(a[0]) } : null };
      case "sync_n": return { first: { n: [...dev.values()].filter(g => g === a[0]).length } };
      case "sync_new_grp": grp.set(a[0], "{}"); return w();
      case "sync_new_dev": dev.set(a[0], a[1]); return w();
      case "sync_put": grp.set(a[0], a[1]); return w();
      case "sync_tok_old": { let n = 0; for (const [k, v] of tok) if (v.exp < a[0]) { tok.delete(k); n++; } return w(n); }
      case "sync_tok_new": if (tok.has(a[0])) return { meta: { changes: 0 } }; tok.set(a[0], { grp: a[1], exp: a[2] }); return w();
      case "sync_tok": return { first: tok.has(a[0]) ? tok.get(a[0]) : null };
      case "sync_tok_used": tok.delete(a[0]); return w();
      case "sync_move": { let n = 0; for (const [k, g] of dev) if (g === a[1]) { dev.set(k, a[0]); n++; } return w(n); }
      case "sync_drop": grp.delete(a[0]); return w();
      default: return { meta: { changes: 0 } };      // CREATE TABLE / INDEX
    }
  };
  const db = {
    dev, grp, tok, day, get writes() { return writes; },
    prepare(q) {
      const st = { q, args: [], bind(...a) { st.args = a; return st; },
        async run() { return exec(q, st.args); },
        async first() { return exec(q, st.args).first; },
        async all() { return { results: [] }; } };
      return st;
    },
    async batch(list) { return list.map(st => exec(st.q, st.args)); },
  };
  return db;
}

