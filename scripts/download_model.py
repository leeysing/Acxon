"""Download the VoxCPM2 voice model (Apache-2.0, ~4.6 GB) from Hugging Face and verify every file.

The revision is pinned, so every install gets the exact same weights. Safe to run again:
files that are already complete are not downloaded twice.
"""
import hashlib
import json
import os
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ.setdefault("HF_HOME", str(ROOT / "cache" / "huggingface"))

from huggingface_hub import snapshot_download  # noqa: E402

REPO, REV = "openbmb/VoxCPM2", "7936080b41163874f38610f46f438e2c0757f9fd"
dest = ROOT / "models" / "VoxCPM2"

snapshot_download(REPO, revision=REV, local_dir=dest)
tree = json.load(urllib.request.urlopen(f"https://huggingface.co/api/models/{REPO}/tree/{REV}?recursive=true"))
bad = 0
for entry in tree:
    if entry["type"] != "file" or "lfs" not in entry:
        continue
    digest = hashlib.sha256()
    with open(dest / entry["path"], "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 22), b""):
            digest.update(chunk)
    ok = digest.hexdigest() == entry["lfs"]["oid"]
    bad += not ok
    print(entry["path"], round(entry["size"] / 2**20, 1), "MB", "OK" if ok else "MISMATCH")
print("files failing verification:", bad)
sys.exit(1 if bad else 0)
