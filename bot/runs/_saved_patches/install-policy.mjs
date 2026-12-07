/** app/scripts/install-policy.mjs: refuses the untrained test model and a wrong schema, installs and pins a trained one. No browser. */
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const MODELS = fileURLToPath(new URL("../public/models/", import.meta.url));
const SCRIPT = fileURLToPath(new URL("../scripts/install-policy.mjs", import.meta.url));
const PIN = "91b4bb89893c881a";
const tmp = mkdtempSync(join(tmpdir(), "install-policy-"));

/** An export dir holding the test model with its manifest edited by `edit`. */
function exportDir(name, edit) {
  const dir = join(tmp, name);
  mkdirSync(dir);
  copyFileSync(join(MODELS, `${PIN}.onnx`), join(dir, `${PIN}.onnx`));
  const manifest = JSON.parse(readFileSync(join(MODELS, `${PIN}.json`), "utf8"));
  writeFileSync(join(dir, `${PIN}.json`), JSON.stringify(edit(manifest), null, 2));
  return dir;
}
const out = join(tmp, "models");
const policy = join(tmp, "policy.ts");
writeFileSync(policy, `/** pin */\nexport const POLICY = "0000000000000000";\nconst x = 1;\n`);
const install = (dir) => spawnSync(process.execPath, [SCRIPT, dir, "--models", out, "--policy", policy], { encoding: "utf8" });

try {
  {
    const r = install(exportDir("untrained", (m) => m));
    assert.equal(r.status, 1, "the untrained test model is refused");
    assert.match(r.stderr, /untrained/);
  }
  {
    const r = install(exportDir("schema", ({ untrained, note, ...m }) => ({ ...m, obs_schema: 9 })));
    assert.equal(r.status, 1, "an older observation schema is refused");
    assert.match(r.stderr, /obs_schema is 9/);
  }
  {
    const r = install(exportDir("tampered", ({ untrained, note, ...m }) => ({ ...m, sha256: PIN + "0".repeat(48) })));
    assert.equal(r.status, 1, "a model whose hash is not the manifest's is refused");
    assert.match(r.stderr, /sha256/);
  }
  assert.ok(!existsSync(out), "a refused model writes nothing");
  assert.match(readFileSync(policy, "utf8"), /POLICY = "0000000000000000"/, "and leaves the pin alone");
  {
    const r = install(exportDir("trained", ({ untrained, note, ...m }) => m));
    assert.equal(r.status, 0, r.stderr);
    assert.deepEqual(readFileSync(join(out, `${PIN}.onnx`)), readFileSync(join(MODELS, `${PIN}.onnx`)), "the model is copied");
    assert.equal(JSON.parse(readFileSync(join(out, `${PIN}.json`), "utf8")).untrained, undefined, "with its manifest");
    assert.equal(readFileSync(policy, "utf8"), `/** pin */\nexport const POLICY = "${PIN}";\nconst x = 1;\n`, "and POLICY is pinned to it");
  }
  console.log("install-policy: ok (untrained, schema and hash refused; trained installed and pinned)");
} finally {
  rmSync(tmp, { recursive: true, force: true });
}
