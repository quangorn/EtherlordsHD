"""Install or remove the dgVoodoo2 wrapper in the game install.

The wrapper files come from a dgVoodoo2 release archive kept in the cache
(`cache/dgvoodoo/sdk`, the unpacked release). The canonical config is
`patches/config/dgVoodoo.conf` (author file, committed).

Nothing is written without an explicit --install / --uninstall. Before writing
it checks that the game is not running, and backs up every file it replaces or
removes into `backup/dgvoodoo_YYYYmmdd_HHMMSS/`.

Usage (from the repository root):
  python3 tools/install/dgvoodoo.py --status
  python3 tools/install/dgvoodoo.py --install --res 3840x2160
  python3 tools/install/dgvoodoo.py --install --res 1920x1080 --fullscreen 0
  python3 tools/install/dgvoodoo.py --uninstall
"""

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402

WRAPPER_FILES = ("DDraw.dll", "D3DImm.dll")
CONF_NAME = "dgVoodoo.conf"
SDK_REL = ("cache", "dgvoodoo", "sdk")
CONF_SOURCE = ("patches", "config", CONF_NAME)
TAG = "dgvoodoo"


def sdk_dir():
    return Path(paths.project_root()) / Path(*SDK_REL)


def conf_source():
    return Path(paths.project_root()) / Path(*CONF_SOURCE)


def game_running():
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Etherlords.exe"],
                             capture_output=True)
        return b"Etherlords.exe" in (out.stdout or b"")
    except OSError:
        return False


def backup_dir():
    stamp = time.strftime("%Y%m%d_%H%M%S")
    d = Path(paths.project_root()) / "backup" / ("%s_%s" % (TAG, stamp))
    d.mkdir(parents=True, exist_ok=False)
    return d


def read_settings(path):
    raw = path.read_bytes()
    return raw.decode("cp1251")


def set_ini_value(text, key, value):
    lines = text.replace("\r\n", "\n").split("\n")
    pat = key + "="
    changed = False
    for i, line in enumerate(lines):
        if line.startswith(pat):
            lines[i] = "%s=%s" % (key, value)
            changed = True
    if not changed:
        lines.append("%s=%s" % (key, value))
    return "\n".join(lines).replace("\n", "\r\n")


def status():
    game = Path(paths.install_dir())
    print("install: %s" % paths.norm(game))
    for name in WRAPPER_FILES + (CONF_NAME,):
        p = game / name
        state = "есть" if p.is_file() else "нет"
        extra = ""
        if p.is_file() and name.endswith(".dll"):
            try:
                info = subprocess.run(
                    ["powershell", "-NoProfile", "-Command",
                     "(Get-Item '%s').VersionInfo.ProductVersion" % paths.win_path(p)],
                    capture_output=True)
                extra = " v%s" % (info.stdout or b"").decode("ascii", "ignore").strip()
            except OSError:
                pass
        print("  %-14s %s%s" % (name, state, extra))
    src = sdk_dir()
    print("sdk    : %s%s" % (paths.norm(src), "" if src.is_dir() else "  (не распакован)"))
    print("конфиг : %s" % paths.norm(conf_source()))
    print("игра   : %s" % ("запущена" if game_running() else "не запущена"))
    return 0


def install(args):
    if game_running():
        raise SystemExit("Etherlords.exe запущен — закройте игру перед установкой")
    src = sdk_dir()
    if not src.is_dir():
        raise SystemExit("нет распакованного dgVoodoo в %s\n"
                         "распакуйте архив релиза: 7z x dgVoodoo2_87_6.zip -ocache/dgvoodoo/sdk"
                         % paths.norm(src))
    conf = conf_source()
    if not conf.is_file():
        raise SystemExit("нет канонического конфига: %s" % paths.norm(conf))
    game = Path(paths.install_dir())
    x86 = src / "MS" / "x86"
    missing = [n for n in WRAPPER_FILES if not (x86 / n).is_file()]
    if missing:
        raise SystemExit("в SDK нет файлов: %s" % ", ".join(missing))

    bak = backup_dir()
    for name in WRAPPER_FILES + (CONF_NAME,):
        target = game / name
        if target.is_file():
            shutil.copy2(target, bak / name)
            print("backup: %s" % paths.norm(bak / name))

    for name in WRAPPER_FILES:
        shutil.copy2(x86 / name, game / name)
        print("install: %s" % paths.norm(game / name))
    shutil.copy2(conf, game / CONF_NAME)
    print("install: %s" % paths.norm(game / CONF_NAME))

    if args.res or args.fullscreen is not None:
        ini = game / "settings.ini"
        text = read_settings(ini)
        if args.res:
            text = set_ini_value(text, "VideoResolution", args.res)
        if args.fullscreen is not None:
            text = set_ini_value(text, "FullScreen", str(args.fullscreen))
        ini.write_bytes(text.encode("cp1251"))
        print("settings.ini: VideoResolution=%s FullScreen=%s"
              % (args.res or "-", args.fullscreen if args.fullscreen is not None else "-"))
    print("\nготово; бэкап: %s" % paths.norm(bak))
    return 0


def uninstall(args):
    if game_running():
        raise SystemExit("Etherlords.exe запущен — закройте игру перед удалением")
    game = Path(paths.install_dir())
    bak = backup_dir()
    removed = 0
    for name in WRAPPER_FILES + (CONF_NAME,):
        target = game / name
        if target.is_file():
            shutil.copy2(target, bak / name)
            target.unlink()
            print("removed: %s (копия в %s)" % (paths.norm(target), paths.norm(bak)))
            removed += 1
    if not removed:
        print("обвязки в установке нет")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--status", action="store_true", help="показать состояние обвязки")
    ap.add_argument("--install", action="store_true", help="поставить DLL и канонический конфиг")
    ap.add_argument("--uninstall", action="store_true", help="убрать DLL и конфиг (с бэкапом)")
    ap.add_argument("--res", help="VideoResolution в settings.ini, например 3840x2160")
    ap.add_argument("--fullscreen", type=int, choices=(0, 1), help="FullScreen в settings.ini")
    args = ap.parse_args(argv)
    if args.install:
        return install(args)
    if args.uninstall:
        return uninstall(args)
    return status()


if __name__ == "__main__":
    raise SystemExit(main())
