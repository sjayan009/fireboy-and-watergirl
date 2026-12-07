/**
 * The file store for navdist's finished fields (NavDistance FieldStore), Node only.
 *
 * One file per level, character and arrangement under <dir>/<version>/, where <version> hashes the compiled map
 * code (navdist.js, nav.js, scripted.js, navcompile.js) and ENGINE_VERSION: any change to how fields are built starts
 * a new folder, so a stale field is never read. <dir> is FBWG_NAV_CACHE, else bot/cache/nav in the repo (git-ignored).
 * Writes go to a temporary name and are renamed into place, so processes sharing the folder never read half a
 * file. Layout: int32 places, int32 edges m; int32 from,to x m; float64 cost x m; float64 dist x places.
 */
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { ENGINE_VERSION } from "../version.js";
import { type FieldStore, setFieldStore } from "./navdist.js";

const HERE = dirname(fileURLToPath(import.meta.url));

/** The folder fields go to for this build of the map code and engine. */
export function storeDir(base = process.env.FBWG_NAV_CACHE ?? join(HERE, "..", "..", "..", "bot", "cache", "nav")): string {
  const h = createHash("sha1").update(ENGINE_VERSION);
  for (const f of ["navdist.js", "nav.js", "scripted.js", "navcompile.js"]) h.update(readFileSync(join(HERE, f)));
  return join(base, h.digest("hex").slice(0, 16));
}

export function fileStore(dir = storeDir()): FieldStore {
  mkdirSync(dir, { recursive: true });
  const path = (key: string): string => join(dir, `${createHash("sha1").update(key).digest("hex")}.bin`);
  return {
    get(key) {
      let buf: Buffer;
      try { buf = readFileSync(path(key)); } catch { return undefined; }
      const a = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);  // own, aligned copy
      const [nodes, m] = new Int32Array(a, 0, 2);
      if (a.byteLength !== 8 + 16 * m + 8 * nodes) return undefined;
      return { nodes, edges: new Int32Array(a, 8, 2 * m), costs: new Float64Array(a, 8 + 8 * m, m),
        dist: new Float64Array(a, 8 + 16 * m, nodes) };
    },
    put(key, nodes, edges, costs, dist) {
      const m = costs.length;
      const out = new Uint8Array(8 + 16 * m + 8 * nodes);
      new Int32Array(out.buffer, 0, 2).set([nodes, m]);
      new Int32Array(out.buffer, 8, 2 * m).set(edges);
      new Float64Array(out.buffer, 8 + 8 * m, m).set(costs);
      new Float64Array(out.buffer, 8 + 16 * m, nodes).set(dist);
      const p = path(key), tmp = `${p}.${process.pid}.tmp`;
      try {
        writeFileSync(tmp, out);
        renameSync(tmp, p);
      } catch { /* another process holds or wrote it: the field is still right in memory */ }
    },
  };
}

/** Use the file store in this process (env server, tools); FBWG_NAV_CACHE=off disables it. */
export function useFileStore(): void {
  if (process.env.FBWG_NAV_CACHE !== "off") setFieldStore(fileStore());
}
