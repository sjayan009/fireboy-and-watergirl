/**
 * The field store changes nothing: per level, a digest of both distance planes and of the distance from every
 * standing place in every arrangement reached by flipping each lever and holding each button alone. Run three
 * times (bot/tests/test_navstore.py): store off, store filling a fresh folder, store reading it; all three print
 * the same digests.
 *
 *   node engine/dist/bot/navstoretest.js off|<dir> [level,level]
 */
import { createHash } from "node:crypto";
import { buildLevel } from "./frame.js";
import { setFieldStore } from "./navdist.js";
import { fileStore } from "./navstore.js";

const LEVELS = [...Array.from({ length: 17 }, (_, i) => `adventure-${i + 1}`),
  ...Array.from({ length: 9 }, (_, i) => `puzzle-${i + 1}`), ...Array.from({ length: 6 }, (_, i) => `speed-${i + 1}`)];
const [mode, only] = [process.argv[2], process.argv[3]?.split(",")];
if (mode !== "off") setFieldStore(fileStore(mode));
const out: Record<string, string> = {};
for (const name of only ?? LEVELS) {
  const [m, n] = name.split("-");
  const b = buildLevel(m, Number(n));
  const h = createHash("sha1");
  h.update(new Uint8Array(b.prepared.planes.buffer, b.prepared.planes.byteOffset, b.prepared.planes.byteLength));
  const { levers, buttons } = b.nav.counts;
  const arrs = new Set([b.nav.arrangementOf(0, 0)]);
  for (let i = 0; i < levers; i++) arrs.add(b.nav.arrangementOf(1 << i, 0));
  for (let i = 0; i < buttons; i++) arrs.add(b.nav.arrangementOf(0, 1 << i));
  for (const a of arrs) for (const who of [0, 1] as const) {
    const f = b.nav.field(who, `${a}|0`);
    h.update(new Uint8Array(f.dist.buffer, f.dist.byteOffset, f.dist.byteLength));
    h.update(JSON.stringify(f.next));
  }
  out[name] = h.digest("hex").slice(0, 16);
}
console.log(JSON.stringify(out));
