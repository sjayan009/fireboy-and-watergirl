"""The navdist field store (engine/src/bot/navstore.ts) changes nothing: the same planes and fields with the store
off, filling a fresh folder, and reading it back in a new process (engine/src/bot/navstoretest.ts)."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "engine" / "dist" / "bot" / "navstoretest.js"
LEVELS = "adventure-1,adventure-5,adventure-9,puzzle-4,speed-6"


def digests(mode: str) -> dict:
    out = subprocess.run(["node", str(SCRIPT), mode, LEVELS], capture_output=True, text=True, timeout=900, check=True)
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_store_changes_nothing(tmp_path):
    off = digests("off")
    fill = digests(str(tmp_path))
    files = list(tmp_path.glob("*.bin"))
    read = digests(str(tmp_path))
    assert files, "the store wrote nothing"
    assert off == fill == read
    assert set(off) == set(LEVELS.split(","))


def test_a_corrupt_file_is_rebuilt_not_trusted(tmp_path):
    off = digests("off")
    digests(str(tmp_path))
    for f in tmp_path.glob("*.bin"):
        f.write_bytes(f.read_bytes()[:-8])  # truncated: the size check refuses it
    assert digests(str(tmp_path)) == off
