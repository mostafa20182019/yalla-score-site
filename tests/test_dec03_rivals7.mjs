/* Item 64 of the rival-sites review (2026-12-03): a club's own «فعّل إشعارات …»
 * line - one tap follows the club and subscribes.
 *
 *   node tests/test_dec03_rivals7.mjs        (from the repo root)
 *
 * The two scripts (push_js.html, follow_js.html) are run as the page runs
 * them, against a small fake of the browser: what a tap does in each state
 * is the whole feature, and no real browser here can grant the permission.
 */
import fs from "node:fs";
import vm from "node:vm";

let fails = 0;
const ck = (name, cond, extra = "") => {
  console.log((cond ? "  ok   " : "  FAIL ") + name + (extra && !cond ? `  [${extra}]` : ""));
  if (!cond) fails++;
};
const body = (p) => fs.readFileSync(p, "utf8").replace(/^\s*<script>/, "").replace(/<\/script>\s*$/, "");
const PUSH = body("site_src/snippets/push_js.html").replace("__VAPID_PUBLIC_KEY__", "QUJD");
const FOLLOW = body("site_src/snippets/follow_js.html");

function el(attrs = {}, kids = {}) {
  const cls = new Set((attrs.class || "").split(" ").filter(Boolean));
  const e = {
    attrs: { ...attrs }, hidden: "hidden" in attrs, textContent: attrs.text || "", title: "", id: attrs.id || "", ls: [],
    classList: { toggle(c, on) { on ? cls.add(c) : cls.delete(c); }, contains: (c) => cls.has(c), add: (c) => cls.add(c), remove: (c) => cls.delete(c) },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    querySelector(s) { return kids[s] || null; },
    querySelectorAll() { return []; },
    addEventListener(t, f) { if (t === "click") this.ls.push(f); },
    appendChild() {},
    click() { this.ls.forEach((f) => f({ preventDefault() {} })); },
  };
  return e;
}

/* one page: a club line (or the general one), the header bell, a follow button */
function page({ slug = "zamalek", name = "الزمالك", perm = "default", grant = "granted", subscribed = false,
                store = {}, pv = 0, storage = true, two = false, ua = "Mozilla/5.0 (Linux; Android 14) Chrome/130" } = {}) {
  const lbl = el({ text: slug ? "فعّل إشعارات " + name : "فعّل الإشعارات" });
  const span = el({ text: "🔔 line" });
  const cbtn = el(slug ? { class: "push-btn push-cta-btn", hidden: "", "data-slug": slug, "data-name": name }
                       : { class: "push-btn push-cta-btn", hidden: "" }, { ".push-lbl": lbl });
  const cta = el(slug ? { class: "push-cta", hidden: "", "data-slug": slug, "data-name": name } : { class: "push-cta", hidden: "" },
                 { span, ".push-lbl": lbl, ".push-btn": cbtn });
  if (two) {            /* the match page's bell for two clubs with pages (2027-01-01) */
    cta.classList.add("push-chip");
    cta.setAttribute("data-slug2", "al-ahly"); cta.setAttribute("data-name2", "الأهلي");
  }
  const bell = el({ class: "push-btn head-bell", hidden: "" });
  const fbtn = el({ class: "follow-btn", hidden: "", "data-slug": slug || "zamalek", "data-name": name });
  const toast = el({ class: "push-toast" });
  const posts = [];
  let sub = subscribed ? { endpoint: "https://fcm.googleapis.com/x", toJSON: () => ({ endpoint: "https://fcm.googleapis.com/x" }),
                           unsubscribe: async () => { sub = null; return true; } } : null;
  const reg = { pushManager: { getSubscription: async () => sub,
    subscribe: async () => (sub = { endpoint: "https://fcm.googleapis.com/n", toJSON: () => ({ endpoint: "https://fcm.googleapis.com/n" }), unsubscribe: async () => true }) } };
  const mem = { ...store }, ses = { ys_pv: String(pv) };
  const mk = (m) => ({ getItem: (k) => (k in m ? m[k] : null), setItem: (k, v) => { m[k] = String(v); }, removeItem: (k) => { delete m[k]; } });
  const asked = [];
  const win = {
    PushManager: function () {}, MutationObserver: null,
    matchMedia: () => ({ matches: false }),
    Notification: { permission: perm, requestPermission: async () => { asked.push(1); win.Notification.permission = grant; return grant; } },
  };
  Object.defineProperty(win, "localStorage", { get() { if (!storage) throw new Error("no storage"); return mk(mem); } });
  const ctx = {
    window: win, Notification: win.Notification, matchMedia: win.matchMedia,
    navigator: { userAgent: ua, platform: "Linux", maxTouchPoints: 5,
      serviceWorker: { getRegistration: async () => (sub ? reg : null), register: async () => reg, ready: Promise.resolve(reg) } },
    document: {
      body: el(), documentElement: el(),
      querySelectorAll: (s) => s === ".push-btn" ? [bell, cbtn] : s === ".follow-btn" ? [fbtn] : [],
      querySelector: (s) => s === ".push-cta" ? cta : s === ".push-toast" ? toast : null,
      getElementById: () => null, createElement: () => el(), addEventListener() {},
    },
    location: { search: "", pathname: "/a/1", hash: "", host: "elgoon.com" },
    sessionStorage: mk(ses),
    fetch: async (path, o) => { posts.push([path, JSON.parse(o.body)]); return { ok: true }; },
    atob: (s) => Buffer.from(s, "base64").toString("binary"),
    setTimeout, clearTimeout, Uint8Array, JSON, Promise, String, parseInt, Error,
  };
  Object.defineProperty(ctx, "localStorage", { get() { return win.localStorage; } });
  vm.createContext(ctx);
  vm.runInContext("(function(){try{" + PUSH + "}catch(e){this.__e1=String(e)}}).call(this)", ctx);
  vm.runInContext("(function(){try{" + FOLLOW + "}catch(e){this.__e2=String(e)}}).call(this)", ctx);
  return { cta, cbtn, bell, fbtn, lbl, span, toast, posts, asked, mem, ctx, win };
}
const tick = () => new Promise((r) => setTimeout(r, 30));

console.log("one bell for a match of two clubs with pages (2027-01-01)");
{
  const none = page({ two: true }); await tick();
  ck("neither followed: no bell", none.cta.hidden && !none.ctx.__e1, none.ctx.__e1);
  const second = page({ two: true, store: { elgoonTeam: "al-ahly" } }); await tick();
  ck("only the SECOND club followed: the bell shows and is named after it",
     !second.cta.hidden && second.cbtn.getAttribute("data-slug") === "al-ahly" && second.lbl.textContent === "فعّل إشعارات الأهلي", second.lbl.textContent);
  second.cbtn.click(); await tick();
  ck("... its tap subscribes that club and follows no other",
     second.mem.elgoonTeam === "al-ahly" && second.posts.length === 1 && second.posts[0][1].team === "al-ahly", JSON.stringify(second.posts));
  ck("... then the bell has nothing to add and goes", second.cta.hidden);
  const both = page({ two: true, store: { elgoonTeam: "al-ahly,zamalek" } }); await tick();
  ck("both followed: one bell named after both", !both.cta.hidden && both.lbl.textContent === "فعّل إشعارات الزمالك والأهلي", both.lbl.textContent);
  both.cbtn.click(); await tick();
  ck("... one tap subscribes both", both.posts.length === 1 && both.posts[0][1].team === "al-ahly,zamalek", JSON.stringify(both.posts));
  const on = page({ two: true, store: { elgoonTeam: "al-ahly" }, subscribed: true }); await tick();
  ck("notifications already on: no bell", on.cta.hidden);
}

console.log("64. the club's own notifications line");
{
  const p = page();
  await tick();
  ck("no script error", !p.ctx.__e1 && !p.ctx.__e2, `${p.ctx.__e1} ${p.ctx.__e2}`);
  ck("a first page: the button is ready, the line waits (the second-page rule stands)", p.cta.hidden && !p.cbtn.hidden);
  ck("nothing was asked on load", p.asked.length === 0 && p.posts.length === 0);
  p.fbtn.click();
  ck("following the club shows its line at once", !p.cta.hidden && p.mem.elgoonTeam === "zamalek");
  ck("...and still asks for nothing", p.asked.length === 0 && p.posts.length === 0);
}
{
  const p = page({ pv: 1 });
  await tick();
  ck("a second page: the line shows", !p.cta.hidden);
  p.cbtn.click();
  await tick();
  ck("ONE tap: the club is followed", p.mem.elgoonTeam === "zamalek");
  ck("...the permission is asked once, from the tap", p.asked.length === 1);
  ck("...and the subscription carries the club", p.posts.length === 1 && p.posts[0][0] === "/push/subscribe" && p.posts[0][1].team === "zamalek",
     JSON.stringify(p.posts));
  ck("the button says the club's notifications are on", p.lbl.textContent === "إشعارات الزمالك مفعّلة" && p.cbtn.classList.contains("is-on"));
  ck("the bell is on too", p.bell.classList.contains("is-on"));
  ck("the follow button knows", p.fbtn.textContent.indexOf("إلغاء المتابعة") >= 0);
  const n = p.posts.length;
  p.cbtn.click();
  await tick();
  ck("a second tap on the club's button never switches everything off",
     p.posts.length === n && p.bell.classList.contains("is-on") && p.toast.textContent.indexOf("الجرس") >= 0);
}
{
  const p = page({ pv: 1, grant: "denied" });
  await tick();
  p.cbtn.click();
  await tick();
  ck("permission refused: no subscription, the button stays an ask", p.posts.length === 0 && !p.cbtn.classList.contains("is-on")
     && p.lbl.textContent === "فعّل إشعارات الزمالك");
}
{
  const p = page({ pv: 1, perm: "denied" });
  await tick();
  p.cbtn.click();
  await tick();
  ck("notifications blocked in the browser: nothing is followed, the tap says where to unblock",
     !p.mem.elgoonTeam && p.asked.length === 0 && p.toast.textContent.indexOf("محظورة") >= 0);
}
{
  const p = page({ subscribed: true, store: { elgoonTeam: "al-ahly" } });
  await tick();
  ck("a subscriber who does not follow THIS club: its button is still an ask", !p.cbtn.classList.contains("is-on")
     && p.lbl.textContent === "فعّل إشعارات الزمالك" && p.bell.classList.contains("is-on"));
  p.cbtn.click();
  await tick();
  ck("his tap adds the club to the subscription, with no new prompt",
     p.asked.length === 0 && p.mem.elgoonTeam === "al-ahly,zamalek" && p.posts.some((x) => x[1].team === "al-ahly,zamalek"), JSON.stringify(p.posts));
  ck("...and the button turns on", p.cbtn.classList.contains("is-on"));
}
{
  const p = page({ subscribed: true, store: { elgoonTeam: "zamalek" } });
  await tick();
  ck("a follower with notifications on sees the line on his first page, already on", !p.cta.hidden && p.cbtn.classList.contains("is-on"));
  p.fbtn.click();
  await tick();
  ck("dropping the club turns its button back into an ask", !p.cbtn.classList.contains("is-on") && p.lbl.textContent === "فعّل إشعارات الزمالك");
}
{
  // no limit since 2026-12-06 (user: «عايز اضيف اى عدد من الفرق»): a fifth club is followed like the first
  const p = page({ subscribed: true, store: { elgoonTeam: "a-a,b-b,c-c,d-d" } });
  await tick();
  p.cbtn.click();
  await tick();
  ck("four clubs already: the tap still adds this one, and the subscription carries all five",
     p.mem.elgoonTeam === "a-a,b-b,c-c,d-d,zamalek" && p.posts.some((x) => x[1].team === "a-a,b-b,c-c,d-d,zamalek"), JSON.stringify([p.mem.elgoonTeam, p.posts]));
}
{
  // only the guard (200 slugs - more than every club page) refuses, and says so without a number
  const full = Array.from({ length: 200 }, (_, i) => `c${i}x`).join(",");
  const p = page({ pv: 1, store: { elgoonTeam: full } });
  await tick();
  p.cbtn.click();
  await tick();
  ck("at the guard: the tap says so, follows nothing, asks nothing",
     p.mem.elgoonTeam === full && p.asked.length === 0 && p.posts.length === 0 && p.toast.textContent.indexOf("لا يمكن إضافة") >= 0);
}
{
  const p = page({ pv: 1, storage: false });
  await tick();
  ck("a browser with no storage: the line falls back to the general words", p.span.textContent.indexOf("تابع الأخبار") >= 0
     && p.lbl.textContent === "فعّل الإشعارات", p.span.textContent + " / " + p.lbl.textContent);
  p.cbtn.click();
  await tick();
  ck("...and its tap is the general subscription", p.posts.length === 1 && p.posts[0][1].team === "");
}
{
  const p = page({ slug: "", pv: 1 });
  await tick();
  p.cbtn.click();
  await tick();
  ck("the general line (an article about no club) is as it was", p.posts.length === 1 && p.posts[0][1].team === "" && p.lbl.textContent === "الإشعارات مفعّلة");
  p.cbtn.click();
  await tick();
  ck("...a second tap switches off, as before", p.posts.some((x) => x[0] === "/push/unsubscribe"));
}
{
  const p = page({ pv: 1, ua: "Mozilla/5.0 (Linux; Android 14; wv) FBAN/FB4A FBAV/480" });
  await tick();
  ck("inside Facebook's browser: the way out, never a dead button", !p.cta.hidden && p.cbtn.hidden && p.bell.hidden);
}

console.log(fails ? `\n${fails} FAILED` : "\nALL OK");
process.exit(fails ? 1 : 0);
