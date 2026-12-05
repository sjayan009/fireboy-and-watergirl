/**
 * Contributing play: opt-in recordings of how people play, used to train and
 * test the AI partner. The consent screen is `screens/contribute.ts`; the
 * database side is `supabase/migrations/20261205000000_play_contributions.sql`.
 *
 * Nothing is recorded until this browser has said yes, and the yes belongs to
 * whoever gave it: a guest's consent records only while signed out, an
 * account's only while that account is signed in. Recordings wait in a small
 * local queue until they are sent, so a dropped connection loses nothing and
 * a withdrawal takes the queue with it.
 *
 * Supabase is imported only once somebody has opted in: a guest who never
 * does downloads none of it.
 */
import { ENGINE_VERSION } from "@engine/version.js";
import { completedResult, type Replay } from "@engine/verified.js";
import type { LocalAttempt } from "@engine/embed.js";
import type { NetSession } from "@engine/net/session.js";
import type { Ported } from "@engine/ported.js";
import { auth } from "./auth.js";

/** Raise with the consent text; it must match `contrib_private.config.consent_version`. */
export const CONSENT_VERSION = 1;

const KEY = "fbwg.contribute";
const QUEUE = "fbwg.contribute.queue";
const MAX_QUEUE = 40;

export interface Recording {
  kind: "local" | "online";
  engine: string;
  mode: string;
  num: number;
  frames: number;
  inputs: string;
  commands?: [number, number, number, number][];
  outcome: "won" | "died" | "quit";
  final_hash?: string;
  pair_key?: string;
}

interface Consent { version: number; players: 1 | 2; who: string }
interface Queued { who: string; rec: Recording }

function load<T>(key: string, fallback: T): T {
  try { return (JSON.parse(localStorage.getItem(key) ?? "null") as T) ?? fallback; } catch { return fallback; }
}
function save(key: string, value: unknown): void {
  try {
    if (value === null) localStorage.removeItem(key); else localStorage.setItem(key, JSON.stringify(value));
  } catch { /* full or blocked storage: this visit just does not keep it */ }
}

/** Who is playing right now: "guest", or the signed-in account's id. */
function identity(): string {
  const a = auth();
  return a.stage === "in" && a.user ? a.user.id : "guest";
}

/** This browser's consent, if it applies to whoever is playing now. */
export function consent(): Consent | null {
  const c = load<Consent | null>(KEY, null);
  return c && c.version === CONSENT_VERSION && c.who === identity() ? c : null;
}

export const recording = (): boolean => consent() !== null;

async function client() {
  const m = await import("./supabase.js");
  return identity() === "guest" ? m.contributorClient() : m.supabase;
}

/**
 * Say yes. A guest first becomes an anonymous Supabase user, which needs a
 * Turnstile token (Supabase checks it); an account needs none.
 */
export async function giveConsent(players: 1 | 2, captchaToken: () => Promise<string | undefined>): Promise<void> {
  const c = await client();
  if (identity() === "guest") {
    const { data } = await c.auth.getSession();
    if (!data.session) {
      const { error } = await c.auth.signInAnonymously({ options: { captchaToken: await captchaToken() } });
      if (error) throw new Error(error.message);
    }
  }
  const { error } = await c.rpc("give_contribution_consent",
    { p_version: CONSENT_VERSION, p_local_players: players, p_age_13: true });
  if (error) throw new Error(error.message);
  save(KEY, { version: CONSENT_VERSION, players, who: identity() } satisfies Consent);
}

/** Stop, and delete everything sent and still waiting. Returns how many sent recordings were deleted. */
export async function withdraw(): Promise<number> {
  const who = identity();
  const c = await client();
  const { data, error } = await c.rpc("withdraw_contributions");
  if (error) throw new Error(error.message);
  save(KEY, null);
  save(QUEUE, load<Queued[]>(QUEUE, []).filter((q) => q.who !== who));
  if (who === "guest") await c.auth.signOut({ scope: "local" });
  return Number(data ?? 0);
}

/** How many recordings the server holds for whoever is playing, or null if it cannot say. */
export async function sentCount(): Promise<number | null> {
  if (!recording()) return null;
  const { data, error } = await (await client()).rpc("contribution_status");
  const row = (data as { recordings: number }[] | null)?.[0];
  return error || !row ? null : Number(row.recordings);
}

export const waiting = (): number => load<Queued[]>(QUEUE, []).filter((q) => q.who === identity()).length;

/** Queue a recording (only while consent applies) and try to send. */
export function contribute(rec: Recording): void {
  if (!recording()) return;
  const q = load<Queued[]>(QUEUE, []);
  q.push({ who: identity(), rec });
  save(QUEUE, q.slice(-MAX_QUEUE));
  void flush();
}

let flushing = false;

/** Send what is waiting for whoever is playing. Stops at the first refusal and keeps the rest for later. */
export async function flush(): Promise<void> {
  if (flushing || !recording()) return;
  flushing = true;
  try {
    const who = identity();
    for (;;) {
      const q = load<Queued[]>(QUEUE, []);
      const i = q.findIndex((e) => e.who === who);
      if (i < 0) return;
      const { error } = await (await client()).rpc("contribute_play", { p: q[i].rec });
      if (error) {
        // The consent on the server is gone or out of date: ask again rather than keep failing.
        if (error.code === "42501") save(KEY, null);
        return;
      }
      const now = load<Queued[]>(QUEUE, []);
      const j = now.findIndex((e) => e.who === who && e.rec.inputs === q[i].rec.inputs);
      if (j >= 0) now.splice(j, 1);
      save(QUEUE, now);
    }
  } catch {
    // Offline or Supabase unreachable: the queue keeps it for the next attempt.
  } finally {
    flushing = false;
  }
}

export function base64(bytes: Uint8Array): string {
  let s = "";
  for (const b of bytes) s += String.fromCharCode(b);
  return btoa(s);
}

export async function sha256hex(text: string): Promise<string> {
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(h), (b) => b.toString(16).padStart(2, "0")).join("");
}

/** `GameView.onLocalAttempt`: one Local Play attempt. */
export function recordLocal(a: LocalAttempt): void {
  contribute({ kind: "local", engine: ENGINE_VERSION, mode: a.mode, num: a.num, frames: a.inputs.length,
               inputs: base64(a.inputs), outcome: a.outcome, final_hash: a.finalHash });
}

/**
 * Online games, one recording per run (a level from its start to the next
 * start or the end of the match, retries and pauses included as the session's
 * own commands). Fed every confirmed frame; keeps the session's replay as of
 * every half second, because the log is reset by the next level's start, and
 * sends the run when the next one begins or `end` is called.
 *
 * Both players' copies must pair on the server (`pair_key`) to be used: the
 * key is built from what both peers share exactly -- the invite's session id,
 * the run counter, the level and the run's first ten seconds of keys.
 */
export function onlineRecorder() {
  let run: { session: NetSession; serial: number; invite: string; replay: Replay | null; won: boolean } | null = null;
  const end = (): void => {
    const r = run;
    run = null;
    const rep = r?.replay;
    if (!r || !rep || rep.frames < 26) return;
    const head = atob(rep.inputs).slice(0, 260);
    void sha256hex([r.invite, r.serial, rep.mode, rep.num, btoa(head)].join(":")).then((pair_key) =>
      contribute({ kind: "online", engine: rep.engine, mode: rep.mode, num: rep.num, frames: rep.frames,
                   inputs: rep.inputs, commands: rep.commands, outcome: r.won ? "won" : "quit", pair_key }));
  };
  return {
    observe(session: NetSession, frame: number, game: Ported, invite: string): void {
      if (!recording()) return;
      if (run && (run.session !== session || run.serial !== session.runSerial)) end();
      run ??= { session, serial: session.runSerial, invite, replay: null, won: false };
      const done = completedResult(game, frame) !== null;
      if (done && !run.won) run.won = true;
      else if (frame % 13 !== 0) return;
      run.replay = session.replay(frame) ?? run.replay;
    },
    end,
  };
}
