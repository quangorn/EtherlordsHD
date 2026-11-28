"""Build release/manifest.json from the pristine game copy.

The manifest is the reference for `tools/check_state.py`: relative path ->
{size, md5} for every file of the untouched install. The source is your own
pristine archive (config game.pristine_archive), extracted to cache/pristine
and reused while the archive stamp is unchanged.

Usage (from the repository root):
  python3 tools/base/make_manifest.py                # archive from config
  python3 tools/base/make_manifest.py --source DIR   # any extracted tree
  python3 tools/base/make_manifest.py --refresh      # force re-extraction

Read-only with respect to the game: only the cache is written.
"""

import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402

MANIFEST_VERSION = 1
CHUNK = 1 << 20
STAMP_NAME = ".pristine_stamp"


def md5_of(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(CHUNK)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def stamp_text(stamp):
    return "%s|%d|%d\n" % stamp


def extract_archive(archive, target):
    """Extract the pristine archive into cache/pristine, unless the stamp says
    the tree was built from exactly this archive. Returns the target dir."""
    target = Path(target)
    stamp = paths.archive_stamp(archive)
    marker = target / STAMP_NAME
    if target.is_dir() and marker.is_file():
        try:
            if marker.read_text(encoding="utf-8").strip() == stamp_text(stamp).strip():
                return target
        except OSError:
            pass
    if target.is_dir():
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)
    print("extracting %s -> %s" % (paths.norm(archive), paths.norm(target)))
    proc = paths.run7z(["x", "-y", "-o" + paths.win_path(target)], archive)
    if proc is None or proc.returncode != 0:
        err = proc.stderr.decode("utf-8", "replace") if proc else "7z not found"
        raise SystemExit("extraction failed: %s" % err.strip())
    marker.write_text(stamp_text(stamp), encoding="utf-8")
    return target


def build_manifest(tree, title, version, source_note):
    tree = Path(tree)
    files = {}
    total = 0
    for dirpath, dirnames, filenames in os.walk(tree):
        dirnames.sort()
        for name in sorted(filenames):
            if name == STAMP_NAME:
                continue
            abs_path = Path(dirpath) / name
            rel = os.path.relpath(abs_path, tree).replace(os.sep, "/")
            size = abs_path.stat().st_size
            files[rel] = {"size": size, "md5": md5_of(abs_path)}
            total += size
    return {
        "schema": MANIFEST_VERSION,
        "title": title,
        "version": version,
        "source": source_note,
        "files_count": len(files),
        "total_size": total,
        "files": files,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", help="extracted pristine tree (default: config archive)")
    ap.add_argument("--out", default=paths.norm(Path(paths.release_dir()) / "manifest.json"))
    ap.add_argument("--refresh", action="store_true", help="force re-extraction")
    ap.add_argument("--title", default="Демиурги (Etherlords)")
    ap.add_argument("--version", default="GOG 1.07")
    args = ap.parse_args(argv)

    if args.source:
        tree = Path(args.source)
        if not tree.is_dir():
            raise SystemExit("source dir does not exist: %s" % paths.norm(tree))
        note = "dir:%s" % paths.norm(tree)
    else:
        archive = paths.pristine_archive()
        target = Path(paths.cache_dir()) / "pristine"
        if args.refresh:
            marker = target / STAMP_NAME
            if marker.is_file():
                marker.unlink()
        tree = extract_archive(archive, target)
        note = "archive:%s" % paths.norm(archive)

    manifest = build_manifest(tree, args.title, args.version, note)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=1, sort_keys=True)
        fh.write("\n")
    print("manifest: %s files, %d bytes -> %s"
          % (manifest["files_count"], manifest["total_size"], paths.norm(out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
