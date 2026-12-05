/**
 * Play contributions (20261205000000_play_contributions.sql), against the real API.
 *
 * Proves: nothing is stored without a current consent from someone 13+; a
 * guest's anonymous user can contribute and can do nothing else; recordings
 * are checked on the way in; nobody reads the tables directly; an online game
 * is usable only once both players sent it; withdrawing deletes everything;
 * deleting an account cascades. The budget and consent-version checks change
 * `contrib_private.config`, so they run only against a local stack.
 */
import { env, open } from "./connect.mjs";
import { sweepStaleTestUsers } from "./sweep.mjs";

const e = env();
const API = e.SUPABASE_URL, PUB = e.SUPABASE_PUBLISHABLE_KEY, S = e.SUPABASE_SECRET_KEY;
const LOCAL = !!e.SUPABASE_DB_URL;
const h = { apikey: S, Authorization: `Bearer ${S}`, "content-type": "application/json" };
const stamp = Date.now();
await sweepStaleTestUsers("contributetest", "contrib_");
let failures = 0;
const check = (what, got, want) => {
  const ok = JSON.stringify(got) === JSON.stringify(want);
  if (!ok) failures++;
  console.log(`  ${ok ? "ok  " : "FAIL"} ${what}: ${JSON.stringify(got)}` + (ok ? "" : ` (expected ${JSON.stringify(want)})`));
};
const made = [];

async function account(tag, named = true) {
  const email = `contrib_${tag}_${stamp}@example.com`, password = `Contrib_${stamp}_${tag}!A`;
  const u = await (await fetch(`${API}/auth/v1/admin/users`, {
    method: "POST", headers: h, body: JSON.stringify({ email, password, email_confirm: true }),
  })).json();
  made.push(u.id);
  const t = await (await fetch(`${API}/auth/v1/token?grant_type=password`, {
    method: "POST", headers: { apikey: S, "content-type": "application/json" }, body: JSON.stringify({ email, password }),
  })).json();
  if (named) await rpc({ token: t.access_token }, "claim_username", { new_username: `ctb${tag}${stamp % 100000}` });
  return { id: u.id, token: t.access_token };
}

/** An anonymous user, as `contributorClient().auth.signInAnonymously` makes one (the secret key passes Turnstile). */
async function guest() {
  const r = await (await fetch(`${API}/auth/v1/signup`, {
    method: "POST", headers: { apikey: S, "content-type": "application/json" }, body: JSON.stringify({}),
  })).json();
  if (!r.access_token) throw new Error(`anonymous sign-in refused: ${JSON.stringify(r)}`);
  made.push(r.user.id);
  return { id: r.user.id, token: r.access_token };
}

const as = (who) => ({ apikey: PUB, ...(who ? { Authorization: `Bearer ${who.token}` } : {}) });
const rpc = (who, fn, args = {}) => fetch(`${API}/rest/v1/rpc/${fn}`, {
  method: "POST", headers: { ...as(who), "content-type": "application/json" }, body: JSON.stringify(args),
});
const code = async (r) => (r.ok ? "ok" : (await r.json()).code);

const inputs = Buffer.from(Array.from({ length: 300 }, (_, i) => i % 64)).toString("base64");
const local = { kind: "local", engine: "test", mode: "adventure", num: 1, frames: 300, inputs, outcome: "died", final_hash: "abc" };
const pair = "a".repeat(63) + String(stamp % 10);
const online = { kind: "online", engine: "test", mode: "puzzle", num: 3, frames: 300, inputs, commands: [[10, 1, 0, 0]],
                 outcome: "won", pair_key: pair };
const consent = (who, age = true, version = 1) =>
  rpc(who, "give_contribution_consent", { p_version: version, p_local_players: 2, p_age_13: age });

const db = await open({ quiet: true });
try {
  const g = await guest();
  const a = await account("a");
  const nameless = await account("n", false);

  console.log("nothing without consent");
  check("a guest with no consent is refused", await code(await rpc(g, "contribute_play", { p: local })), "42501");
  check("signed out entirely is refused", await code(await rpc(null, "contribute_play", { p: local })), "42501");
  check("consent without being 13+ is refused", await code(await consent(g, false)), "22023");
  check("consent to an old text is refused", await code(await consent(g, true, 0)), "22023");
  check("an account that has not finished signing up cannot consent", await code(await consent(nameless)), "42501");

  console.log("a guest contributes");
  check("a guest consents", await code(await consent(g)), "ok");
  check("and sends a Local Play recording", await code(await rpc(g, "contribute_play", { p: local })), "ok");
  const status = (await (await rpc(g, "contribution_status")).json())[0];
  check("its status counts it, with the consent it gave", [status.recordings, status.consent_version, status.local_players], [1, 1, 2]);
  const stored = (await db.query("select players, consent, pair_key from public.play_contributions where user_id = $1", [g.id])).rows;
  check("stored with the player count from the consent", stored, [{ players: 2, consent: 1, pair_key: null }]);

  console.log("recordings are checked");
  for (const [what, bad] of [["an unknown mode", { mode: "bonus" }], ["zero frames", { frames: 0 }],
    ["inputs that are not base64", { inputs: "not base64!" }], ["an unknown outcome", { outcome: "rage" }],
    ["an online game with no pair key", { kind: "online" }]]) {
    check(`${what} is refused`, (await rpc(g, "contribute_play", { p: { ...local, ...bad } })).ok, false);
  }

  console.log("a guest can do nothing else");
  check("not read the table directly", (await (await fetch(`${API}/rest/v1/play_contributions?select=id`, { headers: as(g) })).json()).code, "42501");
  check("not read consents directly", (await (await fetch(`${API}/rest/v1/contribution_consents?select=user_id`, { headers: as(g) })).json()).code, "42501");
  check("not file a support ticket", (await rpc(g, "submit_ticket", { message: "hello there, anonymous", paths: [] })).ok, false);
  check("not claim a username", (await rpc(g, "claim_username", { new_username: `anon${stamp % 100000}` })).ok, false);

  console.log("an online game counts once both players sent it");
  check("the guest sends its copy", await code(await rpc(g, "contribute_play", { p: online })), "ok");
  const usable = async () => (await db.query(
    "select count(*)::int as n from contrib_private.play_contributions_usable where pair_key = $1", [pair])).rows[0].n;
  check("one copy is not usable", await usable(), 0);
  check("the account consents and sends the other copy", [await code(await consent(a)), await code(await rpc(a, "contribute_play", { p: online }))], ["ok", "ok"]);
  check("now both copies are usable", await usable(), 2);

  if (LOCAL) {
    console.log("budgets and consent versions (local stack only)");
    await db.query("update contrib_private.config set per_user_daily = 2");
    try {
      check("the per-day budget refuses the next one", await code(await rpc(g, "contribute_play", { p: local })), "53400");
    } finally { await db.query("update contrib_private.config set per_user_daily = 300"); }
    await db.query("update contrib_private.config set consent_version = 2");
    try {
      check("a new consent text stops recording until asked again", await code(await rpc(a, "contribute_play", { p: local })), "42501");
      check("and the new text can be agreed to", await code(await consent(a, true, 2)), "ok");
    } finally { await db.query("update contrib_private.config set consent_version = 1"); }
  }

  console.log("taking it back");
  const gone = await rpc(g, "withdraw_contributions");
  check("withdrawing deletes the guest's two recordings", await gone.json(), 2);
  check("and its consent", (await db.query("select count(*)::int n from public.contribution_consents where user_id = $1", [g.id])).rows[0].n, 0);
  check("so it records nothing more", await code(await rpc(g, "contribute_play", { p: local })), "42501");
  await fetch(`${API}/auth/v1/admin/users/${a.id}`, { method: "DELETE", headers: h });
  check("deleting an account deletes its recordings", (await db.query(
    "select count(*)::int n from public.play_contributions where user_id = $1", [a.id])).rows[0].n, 0);
} catch (err) {
  failures++;
  console.log("  FAIL " + err.message);
} finally {
  for (const id of made) await fetch(`${API}/auth/v1/admin/users/${id}`, { method: "DELETE", headers: h });
  await db.end();
}
console.log("\n" + (failures === 0 ? "CONTRIBUTE PASSED" : `CONTRIBUTE FAILED (${failures})`));
process.exit(failures === 0 ? 0 : 1);
