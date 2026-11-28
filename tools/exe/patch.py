"""Anchor-based exe patch registry: locate, check, apply, restore.

A patch file (TOML, one per patch, committed in patches/exe/) lists sites. Each
site is an anchor signature plus an offset into it, the original bytes and the
replacement. Nothing is patched by "bare" address: an anchor must match exactly
once in the target file, and the bytes at anchor+offset must be the recorded
original (patchable) or the recorded replacement (already applied).

Read-only by default: --check never writes. --apply writes to --out (a copy in
scratch/cache); writing into the game is only through tools/install/.

Canonical use from the repo root:

    python3 tools/exe/patch.py --check "D:/Games/Etherlords/Etherlords.exe"
    python3 tools/exe/patch.py --apply no-msgfilter-hook \
        --target <exe> --out scratch/ell_test/Etherlords.exe
    python3 tools/exe/patch.py --restore no-msgfilter-hook --target <file>
"""

import sys
from pathlib import Path
from tomllib import load as _toml_load

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths

REGISTRY = Path(paths.project_root()) / "patches" / "exe"


def hexbytes(s):
    """Hex string (spaces allowed) -> bytes."""
    return bytes.fromhex(s.replace(" ", ""))


def load_patch(patch_id):
    """Read patches/exe/<patch_id>.toml. Returns the dict; raises FileNotFoundError
    with the list of known ids if the file is missing."""
    f = REGISTRY / (patch_id + ".toml")
    if not f.is_file():
        known = sorted(p.stem for p in REGISTRY.glob("*.toml"))
        raise FileNotFoundError(
            "patch '%s' not found in %s\nknown patches: %s"
            % (patch_id, paths.norm(REGISTRY), ", ".join(known) or "(none)")
        )
    with open(f, "rb") as fh:
        data = _toml_load(fh)
    if not data.get("sites"):
        raise KeyError("patch %s has no sites" % patch_id)
    return data


def find_sites(data, blob):
    """Every site of the patch located in blob. Returns a list of
    (patch, anchor_offset_of_site, file_offset, state) where state is
    'patchable' / 'patched' / 'mismatch' / 'anchor_missing' / 'anchor_ambiguous'.
    Every anchor must occur exactly once in the file."""
    out = []
    for site in data["sites"]:
        anchor = hexbytes(site["anchor"])
        orig = hexbytes(site["orig"])
        new = hexbytes(site["new"])
        pos, hits = -1, 0
        start = 0
        while True:
            i = blob.find(anchor, start)
            if i < 0:
                break
            hits += 1
            pos = i
            start = i + 1
        off = pos + site["offset"]
        if hits == 0:
            state = "anchor_missing"
            off = None
        elif hits > 1:
            state = "anchor_ambiguous"
            off = None
        else:
            cur = blob[off:off + len(orig)]
            if cur == orig:
                state = "patchable"
            elif cur == new:
                state = "patched"
            else:
                state = "mismatch"
        out.append({"site": site, "anchor_off": pos, "off": off, "state": state,
                    "hits": hits})
    return out


def check(patch_id, target):
    """Check one patch against a file (read-only). Prints per-site status and the
    exact restore/apply command for any divergence. Returns 0 when every site is
    in one of the two recorded states (patchable or patched)."""
    data = load_patch(patch_id)
    blob = Path(target).read_bytes()
    sites = find_sites(data, blob)
    bad = 0
    for s in sites:
        site = s["site"]
        line = ("site %s: %s" % (site.get("name", "?"), s["state"]))
        if s["off"] is not None:
            line += " at file offset 0x%x (anchor at 0x%x)" % (s["off"], s["anchor_off"])
        print(line)
        if s["state"] == "patchable":
            print("  apply: python3 tools/exe/patch.py --apply %s --target %s --out <file>"
                  % (patch_id, paths.norm(target)))
            bad += 1
        elif s["state"] == "mismatch" or s["state"] in ("anchor_missing", "anchor_ambiguous"):
            print("  expected bytes %s, replacement %s; file is in an unrecorded state"
                  % (site["orig"], site["new"]))
            bad += 1
    return 0 if bad == 0 else 1


def apply_patch(patch_id, target, out, backup=None):
    """Write the patched file to out. Refuses if any site is not patchable."""
    data = load_patch(patch_id)
    blob = bytearray(Path(target).read_bytes())
    sites = find_sites(data, bytes(blob))
    for s in sites:
        if s["state"] != "patchable":
            print("cannot apply %s: site %s is %s"
                  % (patch_id, s["site"].get("name", "?"), s["state"]))
            return 1
    for s in sites:
        site = s["site"]
        blob[s["off"]:s["off"] + len(hexbytes(site["orig"]))] = hexbytes(site["new"])
    p = Path(out)
    if backup and p.is_file():
        b = Path(backup)
        b.mkdir(parents=True, exist_ok=True)
        (b / p.name).write_bytes(Path(target).read_bytes())
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(bytes(blob))
    print("applied %s to %s (%d sites, %d bytes)" % (patch_id, paths.norm(p), len(sites), len(blob)))
    return 0


def restore_patch(patch_id, target):
    """Rewrite the recorded original bytes into target (a copy we own)."""
    data = load_patch(patch_id)
    blob = bytearray(Path(target).read_bytes())
    sites = find_sites(data, bytes(blob))
    for s in sites:
        if s["state"] != "patched":
            print("cannot restore %s: site %s is %s"
                  % (patch_id, s["site"].get("name", "?"), s["state"]))
            return 1
    for s in sites:
        site = s["site"]
        blob[s["off"]:s["off"] + len(hexbytes(site["new"]))] = hexbytes(site["orig"])
    Path(target).write_bytes(bytes(blob))
    print("restored %s in %s" % (patch_id, paths.norm(target)))
    return 0


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description="anchor-based exe patch registry")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--check", metavar="TARGET")
    ap.add_argument("--patch", metavar="ID")
    ap.add_argument("--apply", metavar="ID")
    ap.add_argument("--restore", metavar="ID")
    ap.add_argument("--target", metavar="FILE")
    ap.add_argument("--out", metavar="FILE")
    ap.add_argument("--backup", metavar="DIR")
    args = ap.parse_args(argv)

    if args.list:
        for f in sorted(REGISTRY.glob("*.toml")):
            data = _toml_load(open(f, "rb"))
            print("%-22s %d sites  %s" % (f.stem, len(data.get("sites", [])),
                                           data.get("title", "")))
        return 0
    rc = 0
    if args.check:
        ids = [args.patch] if args.patch else sorted(p.stem for p in REGISTRY.glob("*.toml"))
        for i in ids:
            print("== %s on %s" % (i, paths.norm(args.check)))
            rc = max(rc, check(i, args.check))
    if args.apply:
        if not (args.target and args.out):
            print("--apply needs --target and --out")
            return 2
        rc = max(rc, apply_patch(args.apply, args.target, args.out, args.backup))
    if args.restore:
        if not args.target:
            print("--restore needs --target")
            return 2
        rc = max(rc, restore_patch(args.restore, args.target))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
