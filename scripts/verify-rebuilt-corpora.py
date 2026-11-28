#!/usr/bin/env python3
"""Verify rebuilt corpus content and write a counts manifest for this checkout."""

import gzip
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARCHIVED = ROOT / "reference/corpora.json"
EXPECTED_CONTENT = ROOT / "reference/cleaned-content-sha256.json"
OUTPUT = ROOT / "data/interim/rebuilt-corpora.json"


def checksum(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    manifest = json.loads(ARCHIVED.read_text())
    expected = json.loads(EXPECTED_CONTENT.read_text())
    paths = {entry["path"] for entry in manifest["entries"]}
    if paths != set(expected):
        raise ValueError("Corpus manifest and content hashes cover different files")

    rebuilt = {}
    for relative in sorted(paths):
        path = (ROOT / relative).resolve()
        if not path.is_relative_to(ROOT / "data/raw"):
            raise ValueError(f"Invalid corpus path: {relative}")
        with gzip.open(path, "rb") as stream:
            if checksum(stream) != expected[relative]:
                raise ValueError(f"Cleaned corpus content does not match: {relative}")
        with path.open("rb") as stream:
            rebuilt[relative] = checksum(stream)
    for entry in manifest["entries"]:
        entry["sha256"] = rebuilt[entry["path"]]
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    temporary = OUTPUT.with_suffix(".tmp")
    temporary.write_text(json.dumps(manifest, indent=2) + "\n")
    temporary.replace(OUTPUT)
    print(f"Verified {len(paths)} rebuilt corpus files. Counts manifest: {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
