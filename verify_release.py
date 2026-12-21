"""Verify the file inventory and recorded hashes of an approved release directory.

This is an integrity check, not authentication, a privacy audit, scientific validation,
or evidence of owner approval. It does not download, publish or modify anything.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\Z")
HASH = re.compile(r"[a-f0-9]{64}\Z")
VERSION = re.compile(r"v\d{4}\.\d{2}\.\d{2}\.\d+\Z")
TABLES = {"targets.csv", "observations.csv", "signals.csv", "holdout.csv",
          "localization.csv", "controls.csv", "novelty.csv"}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)

def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def checked_file(root, relative):
    require(isinstance(relative, str) and "\\" not in relative, "invalid path")
    p = PurePosixPath(relative)
    require(not p.is_absolute() and p.as_posix() == relative and
            all(TOKEN.fullmatch(part) for part in p.parts), "unsafe path")
    f = root / relative
    require(f.is_file() and not any(x.is_symlink() for x in (f, *f.parents) if x == root or root in x.parents),
            "not a regular file")
    return f

def check_hash(root, rel, value):
    require(isinstance(value, str) and HASH.fullmatch(value), "invalid SHA-256")
    f = checked_file(root, rel)
    require(sha(f) == value, "hash mismatch: " + rel)
    return f

def verify(root):
    root = Path(root)
    require(not root.is_symlink() and root.is_dir(), "expected a release directory")
    root = root.resolve()
    manifest = read_json(checked_file(root, "release.json"))
    require(set(manifest) == {"version", "runs", "supplements"} and
            isinstance(manifest["version"], str) and VERSION.fullmatch(manifest["version"]),
            "invalid release manifest")
    require(root.name == manifest["version"], "version/directory mismatch")
    require(isinstance(manifest["runs"], list) and manifest["runs"], "no run packages")
    require(isinstance(manifest["supplements"], list), "invalid supplements")
    expected = {"release.json"}
    run_ids = set()
    for entry in manifest["runs"]:
        require(set(entry) == {"run_id", "manifest_sha256"}, "invalid run entry")
        run = entry["run_id"]
        require(isinstance(run, str) and TOKEN.fullmatch(run) and run not in run_ids,
                "invalid or duplicate run ID")
        run_ids.add(run)
        base = "runs/" + run + "/"
        mpath = base + "manifest.json"
        pm = read_json(check_hash(root, mpath, entry["manifest_sha256"]))
        expected.add(mpath)
        require(set(pm) == {"schema_version", "run_id", "review_status", "files"} and
                pm["schema_version"] == 1 and pm["run_id"] == run and
                pm["review_status"] == "unreviewed" and isinstance(pm["files"], dict) and
                "run.json" in pm["files"] and set(pm["files"]) <= TABLES | {"run.json"},
                "invalid package manifest")
        for name, rec in pm["files"].items():
            rel = base + name
            f = check_hash(root, rel, rec["sha256"])
            require(f.stat().st_size == rec["bytes"], "size mismatch: " + rel)
            if name.endswith(".csv"):
                with f.open(newline="", encoding="utf-8") as stream:
                    rows = csv.reader(stream, strict=True)
                    require(bool(next(rows, [])), "missing CSV header: " + rel)
                    require(sum(1 for _ in rows) == rec["rows"], "row count mismatch: " + rel)
            expected.add(rel)
        meta = read_json(checked_file(root, base + "run.json"))
        require(meta["schema_version"] == 1 and meta["run_id"] == run, "run metadata mismatch")
    for entry in manifest["supplements"]:
        require(set(entry) == {"path", "sha256"}, "invalid supplement entry")
        rel = entry["path"]
        require(isinstance(rel, str) and rel not in expected and not rel.startswith("runs/"),
                "duplicate or reserved supplement path")
        check_hash(root, rel, entry["sha256"])
        expected.add(rel)
    require("README.md" in expected, "release notes missing from checked inventory")
    observed = set()
    for item in root.rglob("*"):
        require(not item.is_symlink(), "symlink in release")
        if item.is_file():
            observed.add(item.relative_to(root).as_posix())
        else:
            require(item.is_dir(), "non-regular entry in release")
    require(expected == observed, "missing or undeclared release files")
    return manifest["version"], len(run_ids), len(expected)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory")
    args = parser.parse_args()
    try:
        version, runs, files = verify(args.directory)
    except (OSError, ValueError, TypeError, KeyError, csv.Error) as exc:
        parser.exit(1, f"Verification failed: {exc}\n")
    print(f"{version}: {runs} run package(s), {files} inventoried files: integrity verified.")

if __name__ == "__main__":
    main()
