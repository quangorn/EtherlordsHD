"""Read-only check of the game install against release/manifest.json.

Three measurements in one report (the model is described in docs/VERIFY.md):

  core      exe / dll / res / tsr / asi — the code and data engines load
  assets    everything else under the game root (maps, campaigns, movies,
            settings, GOG support files)
  mutable   files the game itself rewrites (settings.ini, hall of fame, saves,
            GOG logs) — reported, never a failure

Classification of every manifest entry:
  OK               md5 matches
  MISSING_ALLOWED  absent, path matches release/allowlist.json "missing_allowed"
                   (e.g. intro movies the user removed on purpose)
  MISSING          absent, not allowed — a problem
  MUTABLE          md5 differs, path matches "mutable" — informational
  CHANGED          md5 differs, not mutable — a problem

Files in the install that the manifest does not know:
  EXTRA_ALLOWED    path matches "extra_allowed" — informational
  EXTRA            not allowed — a problem (patch files belong in the allowlist)

Never writes to the game, never fixes anything: it prints the problem and the
7z command that restores a file from your pristine archive.

Usage (from the repository root):
  python3 tools/check_state.py                # all files, full report
  python3 tools/check_state.py --quick        # core tier only (CI)
  python3 tools/check_state.py --untouched    # all, but mutable/extra are info
  python3 tools/check_state.py --verbose      # list every classified file
  python3 tools/check_state.py --json         # machine-readable report
"""

import argparse
import fnmatch
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

CHUNK = 1 << 20
CORE_EXT = {".exe", ".dll", ".res", ".tsr", ".asi"}


def md5_of(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(CHUNK)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def matches_any(rel, patterns):
    for pat in patterns:
        if fnmatch.fnmatchcase(rel, pat):
            return True
    return False


def load_manifest():
    path = Path(paths.release_dir()) / "manifest.json"
    if not path.is_file():
        raise SystemExit("manifest not found: %s\nbuild it: python3 tools/base/make_manifest.py"
                         % paths.norm(path))
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_allowlist():
    path = Path(paths.release_dir()) / "allowlist.json"
    empty = {"missing_allowed": [], "extra_allowed": [], "mutable": []}
    if not path.is_file():
        return empty
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    for key in empty:
        empty[key] = data.get(key) or []
    return empty


def walk_install(root):
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            abs_path = Path(dirpath) / name
            rel = os.path.relpath(abs_path, root).replace(os.sep, "/")
            try:
                out[rel] = abs_path.stat().st_size
            except OSError:
                continue
    return out


def is_core(rel):
    return os.path.splitext(rel)[1].lower() in CORE_EXT


def classify(rel, entry, root, allow, tier):
    """Return (status, detail) for one manifest entry."""
    if tier == "core" and not is_core(rel):
        return "SKIP", ""
    path = Path(root) / rel
    if not path.is_file():
        if matches_any(rel, allow["missing_allowed"]):
            return "MISSING_ALLOWED", ""
        return "MISSING", "файла нет"
    if matches_any(rel, allow["mutable"]):
        return "MUTABLE", ""
    actual = md5_of(path)
    if actual == entry["md5"]:
        return "OK", ""
    return "CHANGED", "md5 %s != %s" % (actual, entry["md5"])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--quick", action="store_true", help="core tier only (exe/dll/res/tsr/asi)")
    ap.add_argument("--untouched", action="store_true",
                    help="full check, mutable/extra files are informational only")
    ap.add_argument("--verbose", action="store_true", help="print every classified file")
    ap.add_argument("--json", action="store_true", help="machine-readable report")
    args = ap.parse_args(argv)

    manifest = load_manifest()
    allow = load_allowlist()
    root = paths.install_dir()
    if not Path(root).is_dir():
        raise SystemExit("install_dir does not exist: %s" % root)
    tier = "core" if args.quick else "all"

    counts = {}
    lines = {"MISSING": [], "CHANGED": [], "EXTRA": []}
    info = {"MISSING_ALLOWED": [], "MUTABLE": [], "EXTRA_ALLOWED": [], "SKIP": []}

    for rel in sorted(manifest["files"]):
        status, detail = classify(rel, manifest["files"][rel], root, allow, tier)
        counts[status] = counts.get(status, 0) + 1
        if status in lines:
            lines[status].append((rel, detail))
        elif status in info:
            info[status].append((rel, detail))
        elif args.verbose:
            info.setdefault("OK", []).append((rel, ""))

    install = walk_install(root)
    for rel in sorted(install):
        if rel in manifest["files"]:
            continue
        if matches_any(rel, allow["extra_allowed"]):
            status = "EXTRA_ALLOWED"
            info[status].append((rel, ""))
        else:
            status = "EXTRA"
            lines[status].append((rel, "нет в манифесте"))
        counts[status] = counts.get(status, 0) + 1

    if args.json:
        report = {
            "install": root,
            "manifest_files": manifest["files_count"],
            "tier": tier,
            "counts": counts,
            "problems": {k: [r for r, _ in v] for k, v in lines.items() if v},
        }
        print(json.dumps(report, ensure_ascii=False, indent=1))
        return 1 if any(lines.values()) else 0

    print("Демиурги: проверка установки")
    print("  install : %s" % root)
    print("  манифест: %d файлов, %d байт" % (manifest["files_count"], manifest["total_size"]))
    print("  ярус    : %s" % ("core" if args.quick else "all"))
    print()
    order = ["OK", "MISSING_ALLOWED", "MUTABLE", "EXTRA_ALLOWED", "SKIP",
             "MISSING", "CHANGED", "EXTRA"]
    for key in order:
        if key in counts:
            print("  %-15s %d" % (key, counts[key]))

    if info and (args.verbose or args.untouched):
        print()
        for key in ("MISSING_ALLOWED", "MUTABLE", "EXTRA_ALLOWED"):
            for rel, detail in info.get(key, []):
                print("  %-15s %s" % (key, rel))

    problems = [k for k in ("MISSING", "CHANGED", "EXTRA") if lines[k]]
    if not problems:
        print("\nOK: расхождений нет")
        return 0

    print("\nПРОБЛЕМЫ:")
    for key in problems:
        for rel, detail in lines[key][:40]:
            print("  %-8s %s%s" % (key, rel, (" (%s)" % detail) if detail else ""))
        if len(lines[key]) > 40:
            print("  ... и ещё %d" % (len(lines[key]) - 40))
    archive = paths.pristine_archive()
    print("\nВосстановление из вашего архива (пример для первого файла):")
    if lines["MISSING"]:
        rel = lines["MISSING"][0][0]
        print('  7z x "%s" "%s" -o"%s" -y' % (paths.win_path(archive), rel, root))
    elif lines["CHANGED"]:
        rel = lines["CHANGED"][0][0]
        print('  7z x "%s" "%s" -o"%s" -y' % (paths.win_path(archive), rel, root))
    print("Если EXTRA — это файл нашего патча, добавьте его в release/allowlist.json"
          " (extra_allowed).")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
