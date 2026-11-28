"""Manage the GOG "IgnoreAltTab" compatibility database for Etherlords.

Why: the GOG installer registers a custom Application Compatibility database
(`GOG.com Etherlords`, file `%WINDIR%/AppPatch/CustomSDB/<guid>.sdb`) that
applies the `IgnoreAltTab` shim to every `Etherlords.exe` (matched by file name
and company).  The shim is implemented by `AcGenral.dll`, which installs a
global `WH_KEYBOARD_LL` hook in the game process; the kernel handles shell
hotkeys after the low-level hook chain, so while the game process is alive
Alt+Tab, Win, Ctrl+Esc and Alt+Esc are swallowed — even if the game window is
borderless and even when it is minimised.  Alt+Space and Alt+F4 are unaffected
(the game handles those in its own window procedure).

Removing the database restores the hotkeys.  The game still runs borderless,
survives switching away and back, and keeps the foreground behaviour.

The read-only `--status` mode needs no elevation.  `--uninstall` and
`--restore` write to HKLM and `%WINDIR%\\AppPatch` and need an elevated shell.
The restore artifact is committed as `patches/compat/GOG-Etherlords-IgnoreAltTab.sdb`.

Registry access goes through `reg.exe`: the project runs on Cygwin Python,
which has no `winreg` module.

Usage (from the repository root):
  python3 tools/install/compat_ignorealttab.py --status
  python3 tools/install/compat_ignorealttab.py --uninstall     (admin)
  python3 tools/install/compat_ignorealttab.py --restore       (admin)
"""

import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402

DESCRIPTION = "GOG.com Etherlords"
SDB_REL = ("patches", "compat", "GOG-Etherlords-IgnoreAltTab.sdb")
SDB_SHA256 = "229624dc735353948c5952de908b980ab68b97705f166d6639ef6c885d5620ba"
KEY = r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\InstalledSDB"
# `reg query /s` prints the hive in its long form
KEY_LONG = "hkey_local_machine\\software\\microsoft\\windows nt\\currentversion\\appcompatflags\\installedsdb\\"


def sdb_artifact():
    return Path(paths.project_root()) / Path(*SDB_REL)


def is_admin():
    """True when the token has an elevated mandatory level (High/System).

    Cygwin Python has no `ctypes.windll`, so this reads the integrity SIDs from
    `whoami /groups`, which is locale independent.
    """
    r = subprocess.run([str(Path(os.environ.get("SystemRoot", r"C:\Windows"))
                            / "System32" / "whoami.exe"), "/groups"],
                       capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        return False
    return "S-1-16-12288" in r.stdout or "S-1-16-16384" in r.stdout


def _run(args):
    return subprocess.run(args, capture_output=True, text=True, errors="replace")


def installed_entries():
    """[(subkey, database_path, description)] from HKLM InstalledSDB."""
    r = _run(["reg", "query", KEY, "/s"])
    if r.returncode != 0:
        return []
    entries, cur = [], None
    for line in r.stdout.splitlines():
        s = line.strip()
        if s.lower().startswith(KEY_LONG):
            cur = {"key": s[len(KEY_LONG):], "path": "", "desc": ""}
            entries.append(cur)
        elif cur is not None and s.startswith("DatabasePath"):
            cur["path"] = s.split(None, 2)[-1].strip()
        elif cur is not None and s.startswith("DatabaseDescription"):
            cur["desc"] = s.split(None, 2)[-1].strip()
    return [(e["key"], e["path"], e["desc"]) for e in entries]


def ours(entries):
    return [e for e in entries if (e[2] or "").strip().lower() == DESCRIPTION.lower()]


def sdbinst(sdb, uninstall=False):
    """Run sdbinst on `sdb`; must run with the DB folder as cwd.

    sdbinst silently does nothing for absolute Cygwin/POSIX paths, while a
    bare file name with the right working directory works, so the tool always
    changes into the database folder first.
    """
    p = Path(sdb)
    exe = Path(os.environ.get("SystemRoot", "C:\\Windows")) / "System32" / "sdbinst.exe"
    args = [str(exe)] + (["-u"] if uninstall else []) + [p.name]
    return subprocess.run(args, cwd=str(p.parent), capture_output=True, text=True,
                          errors="replace", input="Y\n")


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 16), b""):
            h.update(block)
    return h.hexdigest()


def print_status():
    mine = ours(installed_entries())
    print("compat db: %s" % DESCRIPTION)
    print("  registry: %s" % KEY)
    if mine:
        print("  state: INSTALLED (IgnoreAltTab shim is active)")
        for key, path, _desc in mine:
            print("    entry: %s" % key)
            print("    file : %s (exists: %s)" % (path or "?", Path(path).exists() if path else "?"))
        print("  effect: Alt+Tab, Win, Ctrl+Esc, Alt+Esc do nothing while the game runs")
        print("  fix   : python3 tools/install/compat_ignorealttab.py --uninstall (admin)")
    else:
        print("  state: absent (shell hotkeys work while the game runs)")
        print("  note: the DB matches Etherlords.exe by name, so it also covers copies")
        print("        in scratch/ and other install paths")
    art = sdb_artifact()
    if art.exists():
        ok = "ok" if sha256_of(art) == SDB_SHA256 else "MISMATCH"
        print("  artifact: %s (sha256 %s)" % (art, ok))
    else:
        print("  artifact: MISSING %s" % art)
    return 0


def do_uninstall():
    mine = ours(installed_entries())
    if not mine:
        print("nothing to remove: compat db %r is not installed" % DESCRIPTION)
        return 0
    for key, path, _desc in mine:
        if path and Path(path).exists():
            r = sdbinst(path, uninstall=True)
            print("sdbinst -u %s -> rc=%d" % (path, r.returncode))
        else:
            print("database file is missing, removing the registry entry only: %s" % key)
            _run(["reg", "delete", KEY + "\\" + key, "/f"])
    if ours(installed_entries()):
        print("FAILED: compat db is still registered")
        return 1
    print("removed: Alt+Tab / Win work again while the game runs")
    return 0


def do_restore():
    art = sdb_artifact()
    if not art.exists():
        print("artifact missing: %s" % art)
        return 1
    digest = sha256_of(art)
    if digest != SDB_SHA256:
        print("artifact sha256 mismatch: %s" % digest)
        return 1
    if ours(installed_entries()):
        print("already installed; nothing to do")
        return 0
    r = sdbinst(art)
    print("sdbinst %s -> rc=%d" % (art, r.returncode))
    if not ours(installed_entries()):
        print("FAILED: compat db was not registered")
        return 1
    print("restored: the IgnoreAltTab shim is active again")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--status", action="store_true",
                    help="показать, стоит ли IgnoreAltTab (без прав администратора)")
    ap.add_argument("--uninstall", action="store_true",
                    help="снять GOG-базу совместимости (нужен админ)")
    ap.add_argument("--restore", action="store_true",
                    help="вернуть базу из patches/compat (нужен админ)")
    args = ap.parse_args(argv)

    if not (args.status or args.uninstall or args.restore):
        ap.print_help()
        return 0
    if args.status:
        return print_status()
    if not is_admin():
        print("this mode writes to HKLM and %WINDIR%\\AppPatch and needs an elevated shell;")
        print("run it from an administrator console, or use --status (read-only)")
        return 2
    if args.uninstall:
        return do_uninstall()
    return do_restore()


if __name__ == "__main__":
    sys.exit(main())
