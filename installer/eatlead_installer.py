"""
Eat Lead: The Return of Matt Hazard (Xbox 360) - PC recompilation installer.

Builds the game on the player's own PC from their own disc image:
  1. reads the Xbox 360 ISO (XDVDFS) and extracts the game files, or copies them from a folder the
     player already extracted the disc into
  2. checks default.xex is the right game (title ID 445007EB)
  3. Windows: finds or installs Visual Studio Build Tools (C++, Clang, CMake).
     Linux: pulls the build container (Podman or Docker; see LINUX_BUILD_IMAGE)
  4. unpacks the bundled ReXGlue SDK (or downloads the stock one)
  5. copies in the bundled project files and builds eatlead.exe (Linux: eatlead)
  6. creates a desktop shortcut (Linux: a .desktop entry)

Linux (1 Dec, 0.2.0): the Bourne Conspiracy port's Linux installer, from which this one came.

No game code or data ships with this installer.
Only the Python standard library is used, so it packages with PyInstaller.
"""

import ctypes
import hashlib
import json
import os
import queue
import re
import shlex
import shutil
import struct
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import zipfile
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from launcher_text import tr

APP_NAME = "Eat Lead: The Return of Matt Hazard"
TITLE_ID = 0x445007EB
SDK_VERSION = "0.10.1"
SDK_REPO = "rexglue/rexglue-sdk"
VS_BOOTSTRAPPER = "https://aka.ms/vs/17/release/vs_buildtools.exe"
IS_WINDOWS = os.name == "nt"
IS_LINUX = sys.platform.startswith("linux")
PRESET = "win-amd64-relwithdebinfo" if IS_WINDOWS else "linux-amd64-relwithdebinfo"
EXE_NAME = "eatlead.exe" if IS_WINDOWS else "eatlead"
MIN_FREE_GB = 25


def data_home() -> Path:
    """Where per-user data goes: %LOCALAPPDATA% on Windows, $XDG_DATA_HOME (~/.local/share) on Linux."""
    if IS_WINDOWS:
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")


DEFAULT_DIR = data_home() / "EatLeadPC"
LAUNCHER_EXE_NAME = "EatLead"

# Linux: the game is built inside this container image (Podman, or Docker): the Bourne Conspiracy port's build image
# (its tools/linux/Dockerfile: Steam Runtime 3 "sniper", clang 21, CMake), which the Linux SDK bundle is built in too
# (tools/linux/build_sdk_in_container.sh). The game then runs on the host itself, on any distro with glibc 2.31 or
# newer and on the Steam Deck, and nothing has to be installed on the system but Podman/Docker.
LINUX_BUILD_IMAGE = os.environ.get("EATLEAD_BUILD_IMAGE", "ghcr.io/thegh0sts/tbc-build:sniper-1")

VS_COMPONENTS = [
    "Microsoft.VisualStudio.Workload.VCTools",
    "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
    "Microsoft.VisualStudio.Component.VC.Llvm.Clang",
    "Microsoft.VisualStudio.Component.VC.Llvm.ClangToolset",
    "Microsoft.VisualStudio.Component.VC.CMake.Project",
]
# Required on an existing install for us to reuse it.
VS_REQUIRED = [
    "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
    "Microsoft.VisualStudio.Component.VC.Llvm.Clang",
    "Microsoft.VisualStudio.Component.VC.CMake.Project",
]

NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def host_env(extra=None) -> dict:
    """The environment for programs we start (the game, the build tools), without what PyInstaller's
    one-file program set up for itself: on Linux its LD_LIBRARY_PATH points at its own unpacked libraries,
    which the game or Podman would otherwise load instead of the system's."""
    env = dict(os.environ)
    if IS_LINUX and getattr(sys, "frozen", False):
        orig = env.pop("LD_LIBRARY_PATH_ORIG", None)
        if orig is not None:
            env["LD_LIBRARY_PATH"] = orig
        else:
            env.pop("LD_LIBRARY_PATH", None)
    env.update(extra or {})
    return env


def open_path(path):
    """Opens a file or folder with the system's default program."""
    if IS_WINDOWS:
        os.startfile(str(path))
    else:
        subprocess.Popen(["xdg-open", str(path)], env=host_env(), stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def desktop_dir() -> Path:
    """The desktop folder Windows actually uses: OneDrive can move it out of %USERPROFILE%\\Desktop
    (CSIDL_DESKTOPDIRECTORY). From the 007 port's 0.2.1. Linux: XDG_DESKTOP_DIR from user-dirs.dirs, else ~/Desktop;
    home if there's none (from the Bourne port)."""
    if not IS_WINDOWS:
        d = Path.home() / "Desktop"
        try:
            cfg = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "user-dirs.dirs"
            m = re.search(r'^XDG_DESKTOP_DIR="([^"]+)"', cfg.read_text(encoding="utf-8"), re.M)
            if m:
                d = Path(m.group(1).replace("$HOME", str(Path.home())))
        except OSError:
            pass
        return d if d.is_dir() else Path.home()
    desktop = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf) == 0 and Path(buf.value).is_dir():
            desktop = Path(buf.value)
    except (AttributeError, OSError):
        pass
    return desktop


def shortcut_name() -> str:
    """APP_NAME as a file name: Windows doesn't allow : \\ / * ? " < > | in names
    ("Eat Lead - The Return of Matt Hazard")."""
    name = APP_NAME.replace(": ", " - ")
    return "".join(c for c in name if c not in ':\\/*?"<>|').strip() or "Eat Lead"


def extract_zip(zip_path: Path, dest: Path):
    """Unzips keeping the files' Unix permissions (the SDK's bin/rexglue must stay executable on Linux)."""
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            out = zf.extract(info, dest)
            mode = info.external_attr >> 16
            if not IS_WINDOWS and mode & 0o777:
                os.chmod(out, mode & 0o777)


def linux_distro() -> str:
    """The distro family from /etc/os-release: steamos, debian, fedora, arch, suse or ''."""
    try:
        text = Path("/etc/os-release").read_text(encoding="utf-8").lower()
    except OSError:
        return ""
    ids = " ".join(m.group(1).strip('"') for m in re.finditer(r"^(?:id|id_like)=(.*)$", text, re.M))
    for name, keys in (("steamos", ("steamos",)), ("debian", ("debian", "ubuntu")), ("fedora", ("fedora", "rhel")),
                       ("arch", ("arch",)), ("suse", ("suse",))):
        if any(k in ids for k in keys):
            return name
    return ""


def container_engine():
    """Podman (preferred: rootless, and on SteamOS) or Docker: (path, name), or None."""
    for name in ("podman", "docker"):
        exe = shutil.which(name)
        if exe:
            return exe, name
    return None


class InstallError(Exception):
    """An error with a message meant for the player."""


def resource_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def payload_dir() -> Path:
    return resource_dir() / "payload"


# --------------------------------------------------------------------------
# XDVDFS (Xbox disc filesystem) reader
# --------------------------------------------------------------------------

SECTOR = 2048
XDVDFS_MAGIC = b"MICROSOFT*XBOX*MEDIA"
# Where the game partition starts inside an ISO: plain/rebuilt, XGD2, XGD3, XGD1.
PARTITION_OFFSETS = [0, 0xFD90000, 0x2080000, 0x18300000]


class XisoReader:
    def __init__(self, path: Path):
        self.f = open(path, "rb")
        self.base = None
        for off in PARTITION_OFFSETS:
            self.f.seek(off + 32 * SECTOR)
            if self.f.read(20) == XDVDFS_MAGIC:
                self.base = off
                root_sector, root_size = struct.unpack("<II", self.f.read(8))
                self.root = (root_sector, root_size)
                break
        if self.base is None:
            self.f.close()
            raise InstallError(
                "This doesn't look like an Xbox 360 disc image.\n"
                "Choose the .iso file you made from your game disc.")

    def close(self):
        self.f.close()

    def _read(self, sector: int, size: int) -> bytes:
        self.f.seek(self.base + sector * SECTOR)
        return self.f.read(size)

    def walk(self, sector=None, size=None, prefix=""):
        """Yield (relative_path, is_dir, start_sector, file_size)."""
        if sector is None:
            sector, size = self.root
        if size == 0:
            return
        table = self._read(sector, size)
        seen = set()
        stack = [0]
        out = []
        while stack:
            off = stack.pop()
            if off in seen or off + 14 > len(table):
                continue
            seen.add(off)
            left, right, start, fsize, attr, nlen = struct.unpack_from("<HHIIBB", table, off)
            if left == 0xFFFF and right == 0xFFFF:
                continue  # padding
            name = table[off + 14: off + 14 + nlen].decode("latin-1")
            out.append((name, attr, start, fsize))
            if left:
                stack.append(left * 4)
            if right:
                stack.append(right * 4)
        for name, attr, start, fsize in sorted(out):
            rel = f"{prefix}{name}"
            if attr & 0x10:
                yield rel, True, start, fsize
                yield from self.walk(start, fsize, rel + "/")
            else:
                yield rel, False, start, fsize

    def extract(self, dest: Path, progress, skip=("$SystemUpdate",), only=None):
        """Extract the disc (or, with `only`, just those relative paths) into dest."""
        entries = [e for e in self.walk() if e[0].split("/")[0] not in skip]
        if only is not None:
            entries = [e for e in entries if e[0] in only]
        total = sum(e[3] for e in entries if not e[1]) or 1
        done = 0
        for rel, is_dir, start, size in entries:
            target = dest / rel
            if is_dir:
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            self.f.seek(self.base + start * SECTOR)
            with open(target, "wb") as out:
                left = size
                while left:
                    chunk = self.f.read(min(left, 8 << 20))
                    if not chunk:
                        raise InstallError(tr("The disc image ends early while reading {file}.\n"
                                              "It may be incomplete or damaged.", file=rel))
                    out.write(chunk)
                    left -= len(chunk)
                    done += len(chunk)
                    progress(done / total, rel)
        return len(entries)


class FolderSource:
    """An already-extracted game folder (default.xex, Games\\...), read like XisoReader: walk() lists it,
    extract() copies from it. For players who extracted their disc before (extract-xiso, an older install).
    From the Bourne port (0.3.8)."""

    def __init__(self, path: Path):
        self.path = path

    def close(self):
        pass

    def walk(self):
        """Yield (relative_path, is_dir, None, file_size), parents before their contents."""
        for here, dirs, files in os.walk(self.path):
            dirs.sort()
            rel_dir = Path(here).relative_to(self.path).as_posix()
            prefix = "" if rel_dir == "." else rel_dir + "/"
            for d in dirs:
                yield prefix + d, True, None, 0
            for f in sorted(files):
                yield prefix + f, False, None, (Path(here) / f).stat().st_size

    def extract(self, dest: Path, progress, skip=("$SystemUpdate",), only=None):
        """Copy the folder (or, with `only`, just those relative paths) into dest."""
        entries = [e for e in self.walk() if e[0].split("/")[0] not in skip]
        if only is not None:
            entries = [e for e in entries if e[0] in only]
        total = sum(e[3] for e in entries if not e[1]) or 1
        done = 0
        for rel, is_dir, _start, size in entries:
            target = dest / rel
            if is_dir:
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path / rel, "rb") as src, open(target, "wb") as out:
                while True:
                    chunk = src.read(8 << 20)
                    if not chunk:
                        break
                    out.write(chunk)
                    done += len(chunk)
                    progress(done / total, rel)
            if target.stat().st_size != size:
                raise InstallError(tr("Couldn't copy {file} from the game folder.", file=rel))
        return len(entries)


def game_folder(path: Path):
    """The extracted game folder a chosen path means: the folder itself when it holds default.xex, the folder of a
    chosen default.xex, or the one subfolder holding default.xex (a folder the game was extracted into). None when
    there's none."""
    if path.is_file():
        return path.parent if path.name.lower() == "default.xex" else None
    if not path.is_dir():
        return None
    if (path / "default.xex").is_file():
        return path
    try:
        inner = [d for d in path.iterdir() if d.is_dir() and (d / "default.xex").is_file()]
    except OSError:
        return None
    return inner[0] if len(inner) == 1 else None


def open_source(path: Path):
    """The game's source: a disc image (XisoReader) or an extracted game folder (FolderSource)."""
    folder = game_folder(path)
    if folder is not None:
        return FolderSource(folder)
    return XisoReader(path)


def sdk_codegen(sdk: Path):
    """The SDK's code generator: bin\\rexglue.exe from a Release build (bundles up to el3, the stock SDK), or
    bin\\rexgluerd.exe from the RelWithDebInfo-only builds (el4 on; tools\\sdk-patches\\0016). None if neither.
    Linux: bin/rexglue or bin/rexgluerd."""
    ext = ".exe" if IS_WINDOWS else ""
    for name in ("rexglue", "rexgluerd"):
        exe = sdk / "bin" / (name + ext)
        if exe.is_file():
            return exe
    return None


def xex_title_id(path: Path) -> int:
    with open(path, "rb") as f:
        head = f.read(0x8000)
    if head[:4] != b"XEX2":
        raise InstallError(tr("default.xex on this disc isn't a valid Xbox 360 executable."))
    count = struct.unpack(">I", head[0x14:0x18])[0]
    for i in range(count):
        key, val = struct.unpack(">II", head[24 + i * 8: 32 + i * 8])
        if key == 0x40006:
            return struct.unpack(">I", head[val + 12: val + 16])[0]
    raise InstallError(tr("Couldn't read the title ID from default.xex."))


# --------------------------------------------------------------------------
# Tools: Visual Studio Build Tools, ReXGlue SDK
# --------------------------------------------------------------------------

def vswhere() -> Path:
    return Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / \
        "Microsoft Visual Studio" / "Installer" / "vswhere.exe"


# Visual Studio 2022 (17) and newer: 2019's Clang is too old for the SDK.
VS_VERSIONS = "[17.0,"


def _vswhere_paths(*extra):
    exe = vswhere()
    if not exe.exists():
        return []
    args = [str(exe), "-products", "*", "-version", VS_VERSIONS, "-sort", "-property", "installationPath", *extra]
    try:
        out = subprocess.run(args, capture_output=True, text=True, creationflags=NO_WINDOW).stdout
    except OSError:
        return []
    return [Path(line.strip()) for line in out.splitlines() if line.strip()]


def find_vs():
    # Every instance with all the parts, newest first (-latest would only look at the newest one, and miss a
    # complete Build Tools next to a newer Visual Studio without Clang).
    for path in _vswhere_paths("-requires", *VS_REQUIRED):
        vcvars = path / "VC" / "Auxiliary" / "Build" / "vcvars64.bat"
        if vcvars.exists():
            return vcvars
    return None


def find_vs_incomplete():
    """A Visual Studio 2022+ install (Build Tools, Community, ...) that has the C++ build tools' basics but not
    every part we need: the parts are added to it (setup.exe modify) instead of installing Build Tools beside it.
    Running the Build Tools bootstrapper with --add where Build Tools is already installed doesn't change that
    install, which left people with "finished installing but couldn't be found"."""
    paths = _vswhere_paths()
    with_msvc = set(_vswhere_paths("-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64"))
    for path in paths:
        if path in with_msvc:
            return path
    return paths[0] if paths else None


def http_get(url: str, accept="application/octet-stream") -> urllib.request.addinfourl:
    req = urllib.request.Request(url, headers={"User-Agent": "eatlead-recomp-installer", "Accept": accept})
    return urllib.request.urlopen(req, timeout=60)


def download(url: str, dest: Path, progress):
    with http_get(url) as r:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        with open(dest, "wb") as f:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if total:
                    progress(done / total)


def find_sdk_asset():
    api = f"https://api.github.com/repos/{SDK_REPO}/releases"
    releases = []
    for tag in (f"v{SDK_VERSION}", SDK_VERSION):
        try:
            with http_get(f"{api}/tags/{tag}", "application/vnd.github+json") as r:
                releases = [json.load(r)]
                break
        except Exception:
            continue
    if not releases:
        with http_get(f"{api}?per_page=100", "application/vnd.github+json") as r:
            releases = [x for x in json.load(r) if SDK_VERSION in (x.get("tag_name", "") + x.get("name", ""))]
    for rel in releases:
        for a in rel.get("assets", []):
            n = a["name"].lower()
            system = "win" if IS_WINDOWS else "linux"
            if (n.endswith(".zip") or n.endswith(".tar.gz")) and system in n and ("amd64" in n or "x64" in n):
                return a["browser_download_url"], a["name"]
    raise InstallError(tr("Couldn't find the ReXGlue SDK {version} for Windows on GitHub.", version=SDK_VERSION))


def bundled_sdk():
    """The SDK zip packed into this installer by build_installer.bat, if any: our own build
    with AMD FidelityFX (FSR/CAS) and Skullburglar's performance patches (tools/build_sdk.bat)."""
    folder = payload_dir() / "sdk"
    zips = sorted(folder.glob("*.zip")) if folder.is_dir() else []
    return zips[0] if zips else None


def find_sdk_root(folder: Path):
    for cfg in folder.rglob("rexglue-config.cmake"):
        # .../<root>/lib/cmake/rexglue/rexglue-config.cmake
        return cfg.parents[3]
    for cfg in folder.rglob("rexglueConfig.cmake"):
        return cfg.parents[3]
    return None


# --------------------------------------------------------------------------
# The install job (runs on a worker thread)
# --------------------------------------------------------------------------

def hardware_summary() -> str:
    """The CPU (name, cores, threads) and RAM, for install.log (and the game logs the same at start): a report from
    a slow PC then answers that without asking (from Bourne 0.3.10: its GitHub issue 24, a 4-thread i5-2550K)."""
    name, cores, ram = "unknown", 0, 0.0
    threads = os.cpu_count() or 0
    try:
        if IS_WINDOWS:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                name = str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
            size = ctypes.c_ulong(0)
            kernel32 = ctypes.windll.kernel32
            kernel32.GetLogicalProcessorInformationEx(0, None, ctypes.byref(size))  # 0: RelationProcessorCore
            buf = ctypes.create_string_buffer(size.value)
            if size.value and kernel32.GetLogicalProcessorInformationEx(0, buf, ctypes.byref(size)):
                offset = 0
                while offset + 8 <= size.value:
                    relationship, entry = struct.unpack_from("<II", buf.raw, offset)
                    if entry == 0:
                        break
                    cores += relationship == 0
                    offset += entry

            class MemoryStatus(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                            ("avail", ctypes.c_ulonglong), ("page_total", ctypes.c_ulonglong),
                            ("page_avail", ctypes.c_ulonglong), ("virtual_total", ctypes.c_ulonglong),
                            ("virtual_avail", ctypes.c_ulonglong), ("extended", ctypes.c_ulonglong)]
            status = MemoryStatus()
            status.length = ctypes.sizeof(MemoryStatus)
            if kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                ram = status.total / 2 ** 30
        else:
            pairs, package = set(), ""
            for line in Path("/proc/cpuinfo").read_text(errors="replace").splitlines():
                key, _, value = (part.strip() for part in line.partition(":"))
                if key == "model name" and name == "unknown":
                    name = value
                elif key == "physical id":
                    package = value
                elif key == "core id":
                    pairs.add((package, value))
            cores = len(pairs)
            ram = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 2 ** 30
    except Exception:  # only for the log: never stop an install over it
        pass
    return f"{name}, {cores or '?'} cores, {threads} threads; RAM {ram:.1f} GB"


# The deepest path the Windows build writes under the install location (an object file of the recompiled code),
# beyond the location itself: CMake warns from 250 characters, and a longer path can fail the build (Bourne's GitHub
# issue 24: a location of 125 characters got to 240).
BUILD_PATH_EXTRA = len(r"\project\out\build\win-amd64-relwithdebinfo\CMakeFiles\eatlead_recomp.dir\generated\default"
                       r"\eatlead_recomp.123.cpp.obj")
MAX_BUILD_PATH = 225  # with some margin: the estimate came to 235 for that location, CMake counted 240


def enclosing_install(root: Path):
    """An earlier install or build folder that `root` would be inside (Bourne's GitHub issue 24: an install into
    another install's build folder put the new exe deep inside it, next to the old one), or None. `root` itself
    being an install is a reinstall: fine."""
    parts = [p.lower() for p in root.parts]
    for i in range(len(parts) - 1):
        if parts[i] == "out" and parts[i + 1] == "build":
            return Path(*root.parts[:i])
    for folder in root.parents:
        try:
            if (folder / EXE_NAME).is_file() or ((folder / "install.log").is_file() and (folder / "project").is_dir()):
                return folder
        except OSError:
            continue
    return None


class Installer:
    def __init__(self, iso: Path, root: Path, ui):
        # Missing components (Visual Studio Build Tools, the SDK when it isn't bundled) are always
        # downloaded and installed: the install screen says so before Install is clicked, and
        # Windows asks for administrator permission for the Build Tools itself.
        self.iso, self.root, self.ui = iso, root, ui
        self.game = root / "game"
        self.project = root / "project"
        self.sdk_dir = root / "rexglue-sdk"
        self.log_path = root / "install.log"
        self.exe = self.project / "out" / "build" / PRESET / EXE_NAME

    # helpers ------------------------------------------------------------
    def log(self, msg):
        line = time.strftime("[%H:%M:%S] ") + msg
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        self.ui.put(("log", line))

    def status(self, msg, frac=None):
        self.ui.put(("status", msg, frac))

    def stage(self, start, end):
        return lambda f, *a: self.ui.put(("progress", start + (end - start) * max(0.0, min(1.0, f))))

    def run_logged(self, cmd, progress=None, cwd=None):
        self.log("> " + cmd)
        env = host_env()
        env.pop("REXSDK_DIR", None)
        # Tool folders go first on PATH here, in the environment the command starts with, never as
        # `set "PATH=...;%PATH%"` in the command: cmd expands %PATH% when it reads the whole line,
        # before vcvars64.bat has run, so a second such `set` in the line threw the first away
        # (which is how CMake went missing). vcvars64.bat then adds its own in front.
        if getattr(self, "path_first", None):
            env["PATH"] = os.pathsep.join(self.path_first + [env.get("PATH", "")])
        p = subprocess.Popen(cmd, shell=True, cwd=cwd, env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, errors="replace",
                             creationflags=NO_WINDOW)
        tail = []
        for line in p.stdout:
            line = line.rstrip()
            if not line:
                continue
            self.log(line)
            tail = (tail + [line])[-25:]
            m = re.match(r"\[(\d+)/(\d+)\]", line)
            if m and progress:
                progress(int(m.group(1)) / int(m.group(2)))
        if p.wait() != 0:
            raise InstallError(tr("A build step failed. Click \"Open log\" for details.\n\nLast output:\n{output}",
                                  output="\n".join(tail[-8:])))

    # steps --------------------------------------------------------------
    def check_space(self):
        self.root.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(self.root).free / 1e9
        self.log(f"Free space at install location: {free:.1f} GB")
        if free < MIN_FREE_GB:
            raise InstallError(tr("Not enough free space. The install needs about {needed} GB, and the chosen drive "
                                  "has {free} GB free.", needed=MIN_FREE_GB, free=f"{free:.0f}"))

    # Files the launcher edits (settings live in the packed engine config, and the table of
    # contents records its size and MD5): checked for presence only, never restored from the disc.
    EDITED_FILES = set()  # Eat Lead: the launcher edits none of the game's files

    def verify_game(self, reader):
        """Check the extracted game against the disc: every folder present (empty ones too: a
        missing game\\Engine crashed the game at startup with "Failed to enumerate directory"),
        every file present at the disc's size. Missing folders are created and missing or
        wrong-sized files extracted again; anything still wrong stops the install."""
        self.status(tr("Checking game files..."))
        entries = [e for e in reader.walk() if e[0].split("/")[0] != "$SystemUpdate"]
        bad, made = [], 0
        for rel, is_dir, _start, size in entries:
            target = self.game / rel
            if is_dir:
                if not target.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    made += 1
                    self.log(f"Created missing folder {rel}")
                continue
            if not target.is_file():
                bad.append(rel)
            elif rel.lower() not in self.EDITED_FILES and target.stat().st_size != size:
                bad.append(rel)
        if bad:
            self.log(f"{len(bad)} game file(s) missing or the wrong size, extracting them again: "
                     + ", ".join(bad[:10]) + (" ..." if len(bad) > 10 else ""))
            reader.extract(self.game, lambda frac, name: None, only=set(bad))
            still = [r for r in bad if not (self.game / r).is_file()]
            if still:
                raise InstallError(tr("Some game files couldn't be extracted from the disc image:\n{files}\nThe image "
                                      "may be incomplete or damaged.", files="\n".join(still[:10])))
        files = sum(1 for e in entries if not e[1])
        self.log(f"Game files checked: {files} files, {len(entries) - files} folders"
                 f" ({made} folder(s) created, {len(bad)} file(s) restored)")

    def source_is_install(self) -> bool:
        """Whether the chosen source is the install's own game folder (or inside it): then it must never be
        deleted and extracted again over itself."""
        folder = game_folder(self.iso)
        if folder is None:
            return False
        try:
            folder, game = folder.resolve(), self.game.resolve()
        except OSError:
            return False
        return folder == game or game in folder.parents

    def extract_game(self):
        xex = self.game / "default.xex"
        if xex.exists() and (self.game / "Games").exists():
            try:
                same_game = xex_title_id(xex) == TITLE_ID
            except InstallError:
                same_game = False
            if same_game:
                self.log("Game files already extracted, skipping.")
                if self.source_is_install():
                    return  # the install's own game folder chosen as the source: nothing to compare it with
                reader = open_source(self.iso)
                try:
                    self.verify_game(reader)
                finally:
                    reader.close()
                return
        if self.source_is_install():
            raise InstallError(tr("The chosen game folder is the install's own game folder, and it's incomplete. "
                                  "Choose your disc image or another copy of the game."))
        self.status(tr("Reading your disc image..."))
        reader = open_source(self.iso)
        try:
            names = {e[0].lower() for e in reader.walk() if "/" not in e[0]}
            if "default.xex" not in names:
                raise InstallError(tr("This disc image has no default.xex. Is it an Xbox 360 game disc?"))
            if isinstance(reader, FolderSource) and xex_title_id(reader.path / "default.xex") != TITLE_ID:
                tid = xex_title_id(reader.path / "default.xex")  # check before copying gigabytes
                raise InstallError(tr("This disc image is a different game (title ID {id}).\nThis installer needs Eat "
                                      "Lead: The Return of Matt Hazard (title ID 445007EB).", id=f"{tid:08X}"))
            if self.game.exists():
                shutil.rmtree(self.game)
            copying = isinstance(reader, FolderSource)
            self.status(tr("Copying game files...") if copying else tr("Extracting game files..."))
            prog = self.stage(0.02, 0.30)
            last = [0.0]

            def p(frac, name):
                if frac - last[0] > 0.002:
                    last[0] = frac
                    prog(frac)
                    self.status(tr("Copying game files... {percent}%", percent=f"{frac * 100:.0f}") if copying else
                                tr("Extracting game files... {percent}%", percent=f"{frac * 100:.0f}"))
            n = reader.extract(self.game, p)
            self.log(f"Extracted {n} entries to {self.game}")
            self.verify_game(reader)
        finally:
            reader.close()
        tid = xex_title_id(xex)
        if tid != TITLE_ID:
            raise InstallError(tr("This disc image is a different game (title ID {id}).\nThis installer needs Eat "
                                  "Lead: The Return of Matt Hazard (title ID 445007EB).", id=f"{tid:08X}"))
        self.log("Title ID OK: 445007EB")

    def ensure_vs(self):
        self.status(tr("Looking for C++ build tools..."))
        vcvars = find_vs()
        if vcvars:
            self.log(f"Using build tools: {vcvars}")
            return vcvars
        existing = find_vs_incomplete()
        if existing:
            vcvars = self.complete_vs(existing)
            if vcvars:
                return vcvars
        self.status(tr("Downloading Visual Studio Build Tools installer..."))
        boot = self.root / "vs_buildtools.exe"
        download(VS_BOOTSTRAPPER, boot, self.stage(0.30, 0.31))
        self.status(tr("Installing Visual Studio Build Tools (several GB, this can take 10-30 minutes)..."))
        self.log("Windows will ask for administrator permission.")
        args = ["--quiet", "--wait", "--norestart", "--nocache", "--includeRecommended"]
        for c in VS_COMPONENTS:
            args += ["--add", c]
        ps = ("$p = Start-Process -FilePath '{}' -ArgumentList '{}' -Verb RunAs -Wait -PassThru; exit $p.ExitCode"
              .format(str(boot).replace("'", "''"), " ".join(args)))
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], creationflags=NO_WINDOW)
        self.log(f"Build Tools installer exit code: {r.returncode}")
        if r.returncode not in (0, 3010):
            raise InstallError(tr("Installing Visual Studio Build Tools failed or was cancelled (code {code}).",
                                  code=r.returncode))
        vcvars = find_vs()
        if not vcvars:
            raise InstallError(tr("Build Tools finished installing but couldn't be found. Restart your PC and run "
                                  "the installer again."))
        return vcvars

    def complete_vs(self, path: Path):
        """Adds the missing parts to the Visual Studio install at `path`. None if that didn't work out (the caller
        then installs Build Tools on its own)."""
        setup = vswhere().parent / "setup.exe"
        self.log(f"Visual Studio at {path} is missing parts we need (C++ build tools, Clang, CMake).")
        if not setup.exists():
            self.log("Visual Studio Installer (setup.exe) not found; installing Build Tools instead.")
            return None
        self.status(tr("Adding the missing C++ parts to your Visual Studio (this can take 10-30 minutes)..."))
        self.log("Windows will ask for administrator permission.")
        args = ["modify", "--installPath", f'"{path}"', "--quiet", "--norestart", "--includeRecommended"]
        for c in VS_COMPONENTS:
            args += ["--add", c]
        ps = ("$p = Start-Process -FilePath '{}' -ArgumentList '{}' -Verb RunAs -Wait -PassThru; exit $p.ExitCode"
              .format(str(setup).replace("'", "''"), " ".join(args).replace("'", "''")))
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], creationflags=NO_WINDOW)
        self.log(f"Visual Studio Installer (modify) exit code: {r.returncode}")
        vcvars = find_vs()
        if vcvars:
            self.log(f"Using build tools: {vcvars}")
            return vcvars
        if r.returncode in (0, 3010):
            self.log("The parts were added but the build tools still weren't found; installing Build Tools instead.")
        return None

    def ensure_sdk(self):
        root = find_sdk_root(self.sdk_dir) if self.sdk_dir.exists() else None
        bundled = bundled_sdk()
        if bundled:
            # Use the SDK packed into this installer. An install made with a different SDK
            # (the stock download, or an older bundle) is replaced; the marker file says which.
            marker = self.sdk_dir / ".eatlead-sdk"
            current = marker.read_text(encoding="utf-8").strip() if marker.exists() else ""
            # Also unpacked again when its code generator is missing (an interrupted unpack, or a bundle built
            # without it).
            if root and current == bundled.name and sdk_codegen(root):
                self.log(f"ReXGlue SDK already present: {root} ({bundled.name})")
                return root
            self.status(tr("Unpacking the ReXGlue SDK..."))
            self.log(f"Unpacking bundled SDK {bundled.name}")
            if self.sdk_dir.exists():
                shutil.rmtree(self.sdk_dir)
            self.sdk_dir.mkdir(parents=True)
            extract_zip(bundled, self.sdk_dir)
            marker.write_text(bundled.name, encoding="utf-8")
            root = find_sdk_root(self.sdk_dir)
            if not root:
                raise InstallError(tr("The bundled ReXGlue SDK doesn't have the expected layout."))
            self.log(f"ReXGlue SDK: {root}")
            return root
        if root:
            self.log(f"ReXGlue SDK already present: {root}")
            return root
        self.status(tr("Downloading ReXGlue SDK {version}...", version=SDK_VERSION))
        url, name = find_sdk_asset()
        self.log(f"SDK download: {url}")
        z = self.root / name
        download(url, z, self.stage(0.40, 0.45))
        if name.lower().endswith(".zip"):
            extract_zip(z, self.sdk_dir)
        else:
            import tarfile
            with tarfile.open(z) as tf:
                tf.extractall(self.sdk_dir)
        z.unlink(missing_ok=True)
        root = find_sdk_root(self.sdk_dir)
        if not root:
            raise InstallError(tr("The downloaded ReXGlue SDK doesn't have the expected layout."))
        self.log(f"ReXGlue SDK: {root}")
        return root

    def setup_project(self):
        self.status(tr("Preparing project files..."))
        src = payload_dir() / "project"
        if not src.exists():
            raise InstallError(tr("Installer is missing its project files (payload). Re-download the installer."))
        self.project.mkdir(parents=True, exist_ok=True)
        for item in src.rglob("*"):
            if item.is_file():
                dst = self.project / item.relative_to(src)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, dst)
        # Point the manifest at the extracted game.
        man = self.project / "eatlead_manifest.toml"
        text = man.read_text(encoding="utf-8")
        text = re.sub(r'(?m)^game_root\s*=.*$', 'game_root = "../game"', text)
        text = re.sub(r'(?m)^file_path\s*=.*$', 'file_path = "../game/default.xex"', text)
        man.write_text(text, encoding="utf-8")
        self.log("Project files copied; manifest points at ../game")

    def sources_digest(self):
        """The generated source list (generated/default/sources.cmake), or None before the first code generation."""
        try:
            return hashlib.sha256((self.project / "generated" / "default" / "sources.cmake").read_bytes()).hexdigest()
        except OSError:
            return None

    def cached_compiler(self):
        """The C++ compiler the build folder was configured with (CMakeCache.txt), or None if it wasn't yet."""
        try:
            text = (self.project / "out" / "build" / PRESET / "CMakeCache.txt").read_text(errors="replace")
        except OSError:
            return None
        m = re.search(r"(?m)^CMAKE_CXX_COMPILER:[A-Z]*=(.*)$", text)
        return m.group(1).strip() if m else None

    def fresh_flag(self, cxx) -> str:
        """--fresh only when the build folder was configured with another compiler: its cache would keep that one.
        Otherwise the build is incremental, so an update recompiles only what it changed (until 0.2.0 every update
        rebuilt everything; from Bourne 0.3.10)."""
        cached = self.cached_compiler()
        if cached and cxx and os.path.normcase(os.path.normpath(cached)) != os.path.normcase(os.path.normpath(cxx)):
            self.log(f"The build folder was set up with another compiler ({cached}): configuring it from scratch.")
            return "--fresh "
        return ""

    def codegen_first(self, command: str):
        """The code generation before CMake configures, needed only for the first build: the project adds the
        generated sources to the build only if generated/default/sources.cmake exists. After that the build runs it
        itself (generated/rexglue.cmake, eatlead_codegen), when its inputs changed: running it here too did it twice
        (from Bourne 0.3.10)."""
        before = self.sources_digest()
        if before is None:
            self.status(tr("Recompiling the game code (a few minutes, the bar won't move much)..."))
            self.run_logged(command)
            if self.sources_digest() is None:
                raise InstallError(tr("Code generation finished but produced no sources. Click \"Open log\" for "
                                      "details."))
        else:
            self.log("Generated code already present: the build updates it if needed.")
        return before

    def build_and_retry(self, before, configure, build):
        """Build; if the build's own code generation changed the list of generated files (an update can), configure
        again so CMake sees the new list, and build again."""
        try:
            build()
        except InstallError:
            if before is None or self.sources_digest() == before:
                raise
            self.log("The generated file list changed during the build: configuring again.")
            configure()
            build()
            return
        if before is not None and self.sources_digest() != before:
            self.log("The generated file list changed during the build: configuring again.")
            configure()
            build()

    def build(self, vcvars: Path, sdk: Path):
        prefix = str(sdk).replace("\\", "/")
        # Visual Studio's own Clang (the "C++ Clang tools" component the installer requires),
        # named explicitly: the preset says just "clang", and another Clang earlier on PATH (one
        # seen: a clang 22 from another recompilation tool) fails on the SDK's headers with VS's
        # library ("explicit specialization of undeclared template struct
        # 'clock_time_conversion'"). Its folder goes first on PATH for the linker too.
        llvm = vcvars.parents[2] / "Tools" / "Llvm" / "x64" / "bin"
        compilers = ""
        cxx = None
        path_first = []
        if (llvm / "clang++.exe").exists():
            fwd = str(llvm).replace("\\", "/")
            compilers = f'-DCMAKE_C_COMPILER="{fwd}/clang.exe" -DCMAKE_CXX_COMPILER="{fwd}/clang++.exe" '
            cxx = f"{fwd}/clang++.exe"
            path_first = [str(llvm)]
            self.log(f"Using Clang: {llvm}")
        # CMake and Ninja, found here: Visual Studio's "C++ CMake tools" first, then a CMake on PATH
        # or installed on its own. The build used to find cmake only through a PATH that the
        # Clang `set "PATH=...;%PATH%"` had reset to the one from before vcvars64.bat ran, so it
        # worked only while a CMake was on the system PATH anyway (run_logged now sets PATH).
        vs = vcvars.parents[3]
        cmake_dirs = [vs / "Common7" / "IDE" / "CommonExtensions" / "Microsoft" / "CMake" / "CMake" / "bin"]
        on_path = shutil.which("cmake")
        if on_path:
            cmake_dirs.append(Path(on_path).parent)
        cmake_dirs.append(Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "CMake" / "bin")
        cmake_dir = next((d for d in cmake_dirs if (d / "cmake.exe").exists()), None)
        if not cmake_dir:
            raise InstallError(tr("CMake wasn't found. Open the Visual Studio Installer, click Modify on your Visual "
                                  "Studio, tick \"C++ CMake tools for Windows\" and install, then try again."))
        self.log(f"Using CMake: {cmake_dir}")
        tool_dirs = [str(cmake_dir)]
        ninja_dir = vs / "Common7" / "IDE" / "CommonExtensions" / "Microsoft" / "CMake" / "Ninja"
        if (ninja_dir / "ninja.exe").exists():
            tool_dirs.append(str(ninja_dir))
            self.log(f"Using Ninja: {ninja_dir}")
        self.path_first = path_first + tool_dirs  # Clang first, then CMake and Ninja (run_logged)
        base = f'call "{vcvars}" >nul && cd /d "{self.project}" && '
        rexglue = sdk_codegen(sdk)
        if not rexglue:
            raise InstallError(tr("The ReXGlue SDK is missing bin\\rexglue.exe."))
        self.ui.put(("progress", 0.49))
        before = self.codegen_first(base + f'"{rexglue}" codegen eatlead_manifest.toml')
        self.ui.put(("progress", 0.55))
        fresh = self.fresh_flag(cxx)

        def configure():
            # Always (re)configure, so a build configured before codegen picks up the sources. rexglue_DIR too: a
            # build folder configured earlier keeps its SDK location in its cache, which wins over
            # CMAKE_PREFIX_PATH, so a changed SDK would otherwise be ignored.
            self.status(tr("Configuring the build..."))
            self.run_logged(base + f'cmake {fresh}--preset {PRESET} {compilers}-DCMAKE_PREFIX_PATH="{prefix}" '
                                   f'-Drexglue_DIR="{prefix}/lib/cmake/rexglue"')

        def build():
            self.status(tr("Building the game (compiling: this takes a while)..."))
            prog = self.stage(0.56, 0.98)

            def p(frac):
                prog(frac)
                self.status(tr("Building the game... {percent}%", percent=f"{frac * 100:.0f}"))
            self.run_logged(base + f'cmake --build out\\build\\{PRESET}', p)
        configure()
        fresh = ""  # a second configure (build_and_retry) keeps the cache
        self.build_and_retry(before, configure, build)
        if not self.exe.exists():
            raise InstallError(tr("The build finished but eatlead.exe wasn't produced. Click \"Open log\" for details."))
        self.copy_plugins_and_licences(sdk)

    def copy_plugins_and_licences(self, sdk: Path):
        # The graphics plugin: Skullburglar's native Vulkan renderer, the only one the launcher starts
        # (the SDK is built without Xenos since el4). The game's build
        # copies it from the SDK; this catches a build that didn't.
        name = "rexgpu-nativerd.dll" if IS_WINDOWS else "librexgpu-nativerd.so"
        plugin = self.exe.parent / name
        if not plugin.exists():
            for cand in sdk.rglob(name):
                shutil.copy2(cand, plugin)
                self.log(f"Copied graphics plugin from {cand}")
                break
        if not plugin.exists():
            self.log("The native renderer isn't in this SDK: the game can't start without it. Reinstall to get it.")
        # Third-party licences (Skullburglar's for the native renderer, among others).
        lic = payload_dir() / "licenses"
        if lic.is_dir():
            dest = self.root / "licenses"
            dest.mkdir(parents=True, exist_ok=True)
            for f in lic.glob("*.txt"):
                shutil.copy2(f, dest / f.name)

    # Linux ---------------------------------------------------------------
    def ensure_container(self):
        """Podman or Docker, and the build image pulled. Returns (engine path, engine name)."""
        self.status(tr("Looking for Podman or Docker (the build runs in a container)..."))
        engine = container_engine()
        if not engine:
            distro = linux_distro()
            command = {
                "debian": "sudo apt install podman",
                "fedora": "sudo dnf install podman",
                "arch": "sudo pacman -S podman",
                "suse": "sudo zypper install podman",
            }.get(distro, "")
            if distro == "steamos":
                raise InstallError(tr("Podman wasn't found. SteamOS 3.5 and newer include it: update SteamOS "
                                      "(Settings, System), then run the installer again."))
            raise InstallError(tr("The game is built in a container, and neither Podman nor Docker was found.\n"
                                  "Install Podman with your package manager{command}, then run the installer again.",
                                  command=f" ({command})" if command else ""))
        exe, name = engine
        self.log(f"Container engine: {exe}")
        self.status(tr("Downloading the build container (about 2 GB, first install only)..."))
        self.run_logged(f"{shlex.quote(exe)} pull {shlex.quote(LINUX_BUILD_IMAGE)}")
        return engine

    def container_command(self, engine, command: str) -> str:
        """`command` (a shell command) in the build container, with the install folder mounted at the same path,
        run as this user so the files it makes are ours."""
        exe, name = engine
        root = str(self.root.resolve())
        args = [exe, "run", "--rm", "-v", f"{root}:{root}", "-w", str(self.project.resolve()),
                "-e", "HOME=/tmp", "--security-opt", "label=disable"]
        if name == "podman":
            args += ["--userns=keep-id"]
        else:
            args += ["--user", f"{os.getuid()}:{os.getgid()}"]
        args += [LINUX_BUILD_IMAGE, "bash", "-c", command]
        return " ".join(shlex.quote(a) for a in args)

    def build_linux(self, engine, sdk: Path):
        prefix = str(sdk.resolve())
        rexglue = sdk_codegen(sdk)
        if not rexglue:
            raise InstallError(tr("The ReXGlue SDK is missing bin\\rexglue.exe."))
        q = shlex.quote
        self.ui.put(("progress", 0.49))
        before = self.codegen_first(self.container_command(engine,
                                                           f"{q(str(rexglue.resolve()))} codegen eatlead_manifest.toml"))
        self.ui.put(("progress", 0.55))
        # The cache records the compiler as the path CMake found for "clang++" in the image.
        cached = self.cached_compiler()
        fresh = "--fresh " if cached and Path(cached).name not in ("clang++",) else ""
        if fresh:
            self.log(f"The build folder was set up with another compiler ({cached}): configuring it from scratch.")

        def configure():
            # The image's clang / clang++ wrappers (gcc-14's C++ headers, libstdc++ linked statically, lld), as the
            # SDK bundle was built with; the preset names clang-20, which the image doesn't have.
            self.status(tr("Configuring the build..."))
            self.run_logged(self.container_command(
                engine, f"cmake {fresh}--preset {PRESET} -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ "
                        f"-DCMAKE_PREFIX_PATH={q(prefix)} -Drexglue_DIR={q(prefix + '/lib/cmake/rexglue')}"))

        def build():
            self.status(tr("Building the game (compiling: this takes a while)..."))
            prog = self.stage(0.56, 0.98)

            def p(frac):
                prog(frac)
                self.status(tr("Building the game... {percent}%", percent=f"{frac * 100:.0f}"))
            self.run_logged(self.container_command(engine, f"cmake --build out/build/{PRESET}"), p)
        configure()
        fresh = ""
        self.build_and_retry(before, configure, build)
        if not self.exe.exists():
            raise InstallError(tr("The build finished but eatlead.exe wasn't produced. Click \"Open log\" for details."))
        # Shared libraries the game loads from beside itself ($ORIGIN): the build copies them; this catches one
        # that didn't.
        for lib in (sdk / "lib").glob("librexruntime*.so*"):
            if not (self.exe.parent / lib.name).exists():
                shutil.copy2(lib, self.exe.parent / lib.name)
                self.log(f"Copied {lib.name} from the SDK")
        self.copy_plugins_and_licences(sdk)

    def make_launchers_linux(self):
        sh = self.root / "Play.sh"
        q = shlex.quote
        sh.write_text("#!/bin/sh\n"
                      f"cd {q(str(self.exe.parent))} && exec {q(str(self.exe))} --game_data_root {q(str(self.game))} "
                      f"--gpu_plugin {default_plugin(self.exe)} --log_file {q(str(self.root / 'game.log'))} \"$@\"\n",
                      encoding="utf-8")
        sh.chmod(0o755)
        icon = self.root / "icon.png"
        for name in ("icon.png", "icon.ico"):
            if (resource_dir() / name).exists():
                icon = self.root / name
                shutil.copy2(resource_dir() / name, icon)
                break
        info = {"root": str(self.root), "exe": str(self.exe), "game": str(self.game)}
        LAUNCHER_HOME.mkdir(parents=True, exist_ok=True)
        (LAUNCHER_HOME / "launcher.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
        # The packaged launcher keeps a copy next to the game, and the menu entry starts it (settings are applied
        # every time); run from source, the entry starts the game directly.
        target = sh
        if getattr(sys, "frozen", False):
            launcher = self.root / LAUNCHER_EXE_NAME
            try:
                if Path(sys.executable).resolve() != launcher.resolve():
                    shutil.copy2(sys.executable, launcher)
                launcher.chmod(0o755)
                target = launcher
            except OSError as e:
                self.log(f"Couldn't copy the launcher next to the game: {e}")
        entry = ("[Desktop Entry]\nType=Application\n"
                 f"Name={APP_NAME}\n"
                 "Comment=Xbox 360 recompilation (built from your own disc)\n"
                 f"Exec={q(str(target))}\n"
                 f"Path={self.root}\n"
                 + (f"Icon={icon}\n" if icon.exists() else "")
                 + "Terminal=false\nCategories=Game;ActionGame;Shooter;\n")
        apps = data_home() / "applications"
        for folder in (apps, desktop_dir()):
            try:
                folder.mkdir(parents=True, exist_ok=True)
                path = folder / "eat-lead.desktop"
                path.write_text(entry, encoding="utf-8")
                path.chmod(0o755)
            except OSError as e:
                self.log(f"Couldn't write {folder}/eat-lead.desktop: {e}")
        self.log("Menu entry and desktop shortcut created.")

    def make_launchers(self):
        bat = self.root / "Play.bat"
        bat.write_text(
            "@echo off\r\n"
            f'start "" /d "{self.exe.parent}" "{self.exe}" --game_data_root "{self.game}" '
            f'--gpu_plugin {default_plugin(self.exe)} --log_file "{self.root / "game.log"}"\r\n', encoding="utf-8")
        icon = self.root / "icon.ico"
        src_icon = resource_dir() / "icon.ico"
        if src_icon.exists():
            shutil.copy2(src_icon, icon)
        # Remember the install so the launcher can find it.
        info = {"root": str(self.root), "exe": str(self.exe), "game": str(self.game)}
        LAUNCHER_HOME.mkdir(parents=True, exist_ok=True)
        (LAUNCHER_HOME / "launcher.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
        # When running as the packaged launcher, keep a copy next to the game and point the shortcut at it,
        # so settings are applied every time. Otherwise the shortcut starts the game directly.
        target, args, wd = self.exe, f'--game_data_root "{self.game}" --gpu_plugin {default_plugin(self.exe)}', self.exe.parent
        if getattr(sys, "frozen", False):
            launcher = self.root / f"{LAUNCHER_EXE_NAME}.exe"
            try:
                if Path(sys.executable).resolve() != launcher.resolve():
                    shutil.copy2(sys.executable, launcher)
                target, args, wd = launcher, "", self.root
            except OSError as e:
                self.log(f"Couldn't copy the launcher next to the game: {e}")
        # The desktop folder Windows actually uses (OneDrive can move it out of %USERPROFILE%\Desktop).
        desktop = desktop_dir()
        # No ':' in a file name: "Eat Lead: The Return of Matt Hazard.lnk" made an empty file "Eat Lead" with the
        # shortcut hidden in an NTFS stream (0.1.1 and earlier: it wouldn't open and had no icon). Remove that
        # leftover if it's ours.
        base, _, stream = APP_NAME.partition(":")
        old = desktop / base
        try:
            if stream and old.is_file() and old.stat().st_size == 0 and os.path.exists(f"{old}:{stream}.lnk"):
                old.unlink()
                self.log(f"Removed the broken shortcut left by an earlier install: {old}")
        except OSError:
            pass
        lnk = desktop / f"{shortcut_name()}.lnk"
        q = lambda p: str(p).replace("'", "''")
        ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}');"
              "$s.TargetPath='{exe}';$s.Arguments='{args}';"
              "$s.WorkingDirectory='{wd}';{icon}$s.Save()").format(
            lnk=q(lnk), exe=q(target), args=q(args), wd=q(wd),
            icon=f"$s.IconLocation='{q(icon)},0';" if icon.exists() else
                 (f"$s.IconLocation='{q(target)},0';" if str(target).lower().endswith(".exe") else ""))
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], creationflags=NO_WINDOW)
        if r.returncode == 0 and lnk.is_file():
            self.log(f"Desktop shortcut created: {lnk}")
        else:
            self.log(f"Couldn't create the desktop shortcut ({lnk}).")

    def run(self):
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            kind = "Game folder" if game_folder(self.iso) is not None else "ISO"
            self.log(f"--- Install started. {kind}: {self.iso}  Location: {self.root}")
            self.log(f"PC: {hardware_summary()}")
            self.check_space()
            self.extract_game()
            tools = self.ensure_vs() if IS_WINDOWS else self.ensure_container()
            self.ui.put(("progress", 0.40))
            sdk = self.ensure_sdk()
            self.setup_project()
            self.ui.put(("progress", 0.48))
            if IS_WINDOWS:
                self.build(tools, sdk)
                self.make_launchers()
            else:
                self.build_linux(tools, sdk)
                self.make_launchers_linux()
            self.ui.put(("progress", 1.0))
            self.log("--- Install finished.")
            self.ui.put(("done", str(self.exe), str(self.game)))
        except InstallError as e:
            self.log("ERROR: " + str(e))
            self.ui.put(("error", str(e)))
        except Exception as e:  # unexpected: keep the traceback in the log
            self.log("UNEXPECTED ERROR:\n" + traceback.format_exc())
            self.ui.put(("error", tr("Something unexpected went wrong: {error}\nClick \"Open log\" for details.",
                                     error=e)))


# --------------------------------------------------------------------------
# UI
# --------------------------------------------------------------------------

# The launcher's look (user, 12 Dec: "copy the launcher layout from wwof and create a banner and theme based on the
# attached image"): the colours of the "EAT LEAD: The Return of Matt Hazard RECOMP" artwork, laid out as the WWOF
# launcher's (itself 007's 0.3.0): the artwork across the top (art/header_L.png in the launcher, header_S.png in the
# installer: the logo on the left, Matt in the middle, room on the right; PosterHeader), the settings on a lighter
# card (PANEL) under a row of tabs, and the buttons standing on dark smoke at the bottom (art/ground.png, GroundBar).
# tools/make_launcher_art.py makes the pictures from tools/art/eatlead_recomp.png. The logo's copper letters and
# their near-black outlines, its cream highlights, the grey smoke and the flames (warnings). Headings, tabs and Play in
# Impact (Windows' own; the closest to the logo's block letters). Text on the copper is dark. Without the pictures
# the title is plain text. The launcher imports these, so they're all set here.
BG = "#120a07"            # window: the logo's black-brown outline
PANEL = "#1e1410"         # settings pages
FG = "#f6e6cc"            # text: the logo's cream highlight
DIM = "#a8988b"           # secondary text: warm smoke grey
ACCENT = "#dd8d50"        # buttons, selected options: the logo's copper
ACCENT_HOVER = "#f6b272"  # hover, focus rings, headings: the light copper of the lettering
ON_ACCENT = "#1b0803"     # text on copper (dark, as the logo's outlines; white on copper is hard to read)
FIELD_BG, FIELD_HOVER, BORDER = "#2b201b", "#382a22", "#5a3e2e"
TRACK_OFF = "#3d2e25"     # an off switch, the progress bar's trough
BUTTON_BG, BUTTON_ACTIVE = "#2a1c16", "#3a2a21"  # secondary buttons (Save settings, Quit, Open log)
LOG_BG = "#0a0504"        # install log box
DISABLED_ON_ACCENT = "#7a4526"  # text on a copper button while it is disabled ("Installing...")
UNLIT, UNLIT_HOVER, EDGE = FIELD_BG, FIELD_HOVER, BORDER  # the WWOF layout's names: an unlit control, its border
WARN = "#ff7a1a"          # the flames: something to fix
TAB_OFF = "#1a110d"       # a closed tab: a shade off the background, darker than the card
TAB_OFF_HOVER = "#261a14"
GROUND_TOP, GROUND_BOTTOM = "#3a2216", "#140b07"  # art/ground.png's gradient, for widgets standing on it
ON_GROUND = FG            # text and outlines on the ground
ON_GROUND_DIM = "#cdb8a6" # quieter text on the ground
GROUND_OFF = "#4d3427"    # a button on the ground that can't be pressed yet
KNOB = FG                 # a slider's knob outline
TROUGH = TRACK_OFF        # a slider's trough
TITLE_TEXT = "EAT LEAD: THE RETURN OF MATT HAZARD"
TITLE_FONT = ("Impact", 26)
HEAD_FONT = "Impact"


LAUNCHER_HOME = DEFAULT_DIR.parent / "EatLeadPC"


def start_game(args, cwd, extra_env=None):
    """Start the game fully separate from this (PyInstaller one-file) program.

    A one-file exe unpacks itself into a temporary _MEI folder and points the Windows DLL
    search path and a few environment variables at it. Child processes inherit those, so
    the game could load DLLs from that folder and keep it locked; when the launcher then
    closed, Windows showed "Failed to remove temporary directory". Clear all of that first.
    """
    env = host_env(extra_env)
    mei = getattr(sys, "_MEIPASS", None)
    if mei:
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        for k in ("TCL_LIBRARY", "TK_LIBRARY", "_MEIPASS2", "_PYI_APPLICATION_HOME_DIR",
                  "_PYI_ARCHIVE_FILE", "_PYI_PARENT_PROCESS_LEVEL", "_PYI_SPLASH_IPC"):
            env.pop(k, None)
        env["PATH"] = os.pathsep.join(p for p in env.get("PATH", "").split(os.pathsep)
                                      if p and not p.lower().startswith(mei.lower()))
    flags = 0
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetDllDirectoryW(None)
        except Exception:
            pass
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    return subprocess.Popen(args, cwd=str(cwd), env=env, creationflags=flags, close_fds=True,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=not IS_WINDOWS)


def default_plugin(exe) -> str:
    """The native renderer when its plugin is next to eatlead.exe (Linux: librexgpu-native*.so next to eatlead), else
    ReXGlue's Xenos (which the SDK hasn't been built with since el4: the game then can't draw)."""
    pattern = "rexgpu-native*.dll" if IS_WINDOWS else "librexgpu-native*.so"
    return "native" if any(Path(exe).parent.glob(pattern)) else "xenos"


def install_info_path() -> Path:
    """Where the launcher remembers the install (always in %LOCALAPPDATA%)."""
    return LAUNCHER_HOME / "launcher.json"


def dark_title_bar(window):
    """Windows: a black title bar with the launcher's text colour (from the WWOF launcher). Dark mode
    (DWMWA_USE_IMMERSIVE_DARK_MODE, 20; 19 on Windows 10 before 20H1) works from Windows 10 1809; the exact colours
    (caption 35, text 36, border 34) from Windows 11 and are ignored before. Does nothing elsewhere or if DWM refuses."""
    if not IS_WINDOWS:
        return
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
        dwm = ctypes.windll.dwmapi

        def put(attribute, value):
            v = ctypes.c_int(value)
            return dwm.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(v), ctypes.sizeof(v)) == 0

        if not put(20, 1):
            put(19, 1)

        def colorref(hex_colour):  # "#rrggbb" -> 0x00bbggrr
            r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
            return r | (g << 8) | (b << 16)

        put(35, 0x000000)  # caption: black
        put(36, colorref(FG))  # title text
        put(34, 0x000000)  # border
    except (AttributeError, OSError, tk.TclError, ValueError):
        pass


_ART = {}


def art(name):
    """A picture from art/ (tools/make_launcher_art.py), loaded once; None when it's missing or Tk can't read it."""
    if name not in _ART:
        try:
            _ART[name] = tk.PhotoImage(file=str(resource_dir() / "art" / name))
        except (tk.TclError, RuntimeError):
            _ART[name] = None
    return _ART[name]


def ground_colour(y, height):
    """The ground's colour at height y of a GroundBar (its gradient), for widgets standing on it: Tk widgets can't be
    see-through, so they take the colour behind them."""
    t = max(0.0, min(1.0, y / max(1, height - 1)))
    a = [int(GROUND_TOP[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(GROUND_BOTTOM[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{int(x + (y2 - x) * t):02x}" for x, y2 in zip(a, b))


class PosterHeader(tk.Canvas):
    """The top of the launcher and installer (the WWOF launcher's): the artwork (art/header_<size>.png: the logo on
    the left, Matt in the middle). size "L" in the launcher, "S" in the installer. The space at the right is the
    caller's (put() / text_right()): the launcher's language buttons, update notice, PLAY and version, the installer's
    language and slogan. Without the picture: the title as text."""

    def __init__(self, parent, size="L", height=None):
        picture = art(f"header_{size}.png")
        height = height or (picture.height() if picture else (170 if size == "L" else 150))
        super().__init__(parent, height=height, bg=BG, highlightthickness=0, bd=0)
        if picture:
            self.create_image(0, 0, image=picture, anchor="nw")
        else:
            self.create_text(40 if size == "L" else 34, 36, text=TITLE_TEXT, anchor="nw", font=TITLE_FONT,
                             fill=ACCENT)

    def put(self, widget, x, y, anchor="ne"):
        """A widget in the header; x from the right edge when anchor is on the right (ne, e, se)."""
        item = self.create_window(0, y, window=widget, anchor=anchor)
        right = anchor.endswith("e")

        def move(_e=None):
            self.coords(item, self.winfo_width() - x if right else x, y)
        self.bind("<Configure>", move, add="+")
        move()
        return item

    def text_right(self, x, y, **kw):
        """Text at x from the right edge; it follows the edge when the window is resized."""
        item = self.create_text(max(0, self.winfo_width() - x), y, anchor=kw.pop("anchor", "ne"), **kw)
        self.bind("<Configure>", lambda e: self.coords(item, e.width - x, y), add="+")
        return item


class GroundBar(tk.Canvas):
    """The bottom of the launcher and installer: dark smoke (art/ground.png), the buttons standing on it.
    add(widget, side, row): left-hand widgets go left to right, right-hand ones right to left; rows are the lines of
    the bar. Widgets take the ground's colour behind them (bg_at). From the WWOF launcher."""

    PAD = 34

    def __init__(self, parent, height=108, rows=(38, 84)):
        super().__init__(parent, height=height, bg=GROUND_BOTTOM, highlightthickness=0, bd=0)
        self.rows = rows
        self.items = []  # (item, widget, side, row, gap)
        ground = art("ground.png")
        if ground:
            self.create_image(0, 0, image=ground, anchor="nw")
        else:
            self.configure(bg=GROUND_TOP)
        self.bind("<Configure>", lambda _e: self.layout())

    def bg_at(self, row):
        ground = art("ground.png")
        return ground_colour(self.rows[row], ground.height() if ground else int(self["height"]))

    def add(self, widget, side="left", row=0, gap=10):
        item = self.create_window(0, self.rows[row], window=widget, anchor="w" if side == "left" else "e")
        self.items.append((item, widget, side, row, gap))
        self.after_idle(self.layout)
        return item

    def add_text(self, side="left", row=1, gap=10, **kw):
        """Text standing on the ground (no box around it). Returns the item; change it with itemconfigure."""
        item = self.create_text(0, self.rows[row], anchor="w" if side == "left" else "e", **kw)
        self.items.append((item, None, side, row, gap))
        self.after_idle(self.layout)
        return item

    def layout(self):
        width = self.winfo_width()
        if width <= 1:
            return
        x = {(side, row): (self.PAD if side == "left" else width - self.PAD) for _, _, side, row, _ in self.items}
        for item, widget, side, row, gap in self.items:
            if widget is not None:
                w = widget.winfo_reqwidth()
            else:
                box = self.bbox(item)
                w = box[2] - box[0] if box else 0
            key = (side, row)
            self.coords(item, x[key], self.rows[row])
            x[key] += (w + gap) if side == "left" else -(w + gap)

    def row_width(self, side, row):
        """How wide the widgets and text on one side of a row are, with their gaps."""
        total = 0
        for item, widget, s_, r, gap in self.items:
            if s_ == side and r == row:
                if widget is not None:
                    total += widget.winfo_reqwidth() + gap
                else:
                    box = self.bbox(item)
                    total += (box[2] - box[0] if box else 0) + gap
        return total


def ground_button(bar, text, cmd, outline=True, **kw):
    """A plain button standing on the ground: cream text on the ground's colour, a thin outline."""
    on = bar.bg_at(kw.pop("row", 0))
    opts = dict(text=text, command=cmd, font=("Segoe UI", 11), bd=0, padx=14, pady=6, fg=ON_GROUND, bg=on,
                activebackground=GROUND_TOP, activeforeground=ON_GROUND, disabledforeground=GROUND_OFF,
                cursor="hand2")
    if outline:
        opts.update(highlightthickness=1, highlightbackground=ON_GROUND_DIM)
    opts.update(kw)
    return tk.Button(bar, **opts)


class SlimScrollbar(tk.Canvas):
    """A vertical scroll bar in the launcher's style (the WWOF launcher's): a thin brown thumb on the panel's colour,
    lighter under the mouse, copper while dragged; no arrows. Drop-in for ttk.Scrollbar: command=widget.yview, and
    the widget's yscrollcommand=bar.set. A click on the track pages up or down."""

    WIDTH = 12

    def __init__(self, parent, command, bg):
        super().__init__(parent, width=self.WIDTH, bg=bg, highlightthickness=0, bd=0)
        self.command, self.first, self.last = command, 0.0, 1.0
        self.hover, self.dragging = False, None
        self.thumb = self.create_rectangle(0, 0, 0, 0, width=0)
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", self._release)

    def set(self, first, last):
        self.first, self.last = float(first), float(last)
        self.draw()

    def draw(self):
        height = max(1, self.winfo_height())
        top = int(self.first * height)
        bottom = max(top + 24, int(self.last * height)) if self.last - self.first < 1 else height
        colour = ACCENT if self.dragging is not None else "#7d5843" if self.hover else EDGE
        self.coords(self.thumb, 3, top + 2, self.WIDTH - 3, min(height, bottom) - 2)
        self.itemconfigure(self.thumb, fill=colour)

    def _hover(self, on):
        self.hover = on
        self.draw()

    def _press(self, event):
        height = max(1, self.winfo_height())
        y = event.y / height
        if self.first <= y <= self.last:
            self.dragging = y - self.first
        else:
            self.command("scroll", -1 if y < self.first else 1, "pages")
        self.draw()

    def _drag(self, event):
        if self.dragging is not None:
            self.command("moveto", event.y / max(1, self.winfo_height()) - self.dragging)

    def _release(self, _):
        self.dragging = None
        self.draw()


def flat_button(parent, bg, text, cmd):
    """The launcher's plain button (the WWOF launcher's): dark, thin brown border, copper focus outline."""
    holder = tk.Frame(parent, bg=EDGE, padx=1, pady=1, highlightthickness=1, highlightbackground=bg,
                      highlightcolor=ACCENT_HOVER, takefocus=1)
    face = tk.Label(holder, text=text, font=("Segoe UI", 9), bg=UNLIT, fg=FG, padx=12, pady=3, cursor="hand2")
    face.pack(fill="x")
    face.bind("<Enter>", lambda _: face.config(bg=UNLIT_HOVER))
    face.bind("<Leave>", lambda _: face.config(bg=UNLIT))
    face.bind("<ButtonRelease-1>", lambda _: (cmd(), "break")[1])
    for key in ("<space>", "<Return>"):
        holder.bind(key, lambda _: (cmd(), "break")[1])
    return holder


def setup_style(widget):
    style = ttk.Style(widget)
    style.theme_use("clam")
    style.configure("Bar.Horizontal.TProgressbar", troughcolor=TRACK_OFF, background=ACCENT,
                    bordercolor=BG, lightcolor=ACCENT, darkcolor=ACCENT)
    # Scroll bars (settings pages, saves, achievements) in the theme's colours rather than clam's grey.
    style.configure("Vertical.TScrollbar", background=FIELD_HOVER, troughcolor=PANEL, bordercolor=PANEL,
                    lightcolor=FIELD_HOVER, darkcolor=FIELD_HOVER, arrowcolor=DIM, gripcount=0)
    style.map("Vertical.TScrollbar", background=[("active", BORDER), ("pressed", ACCENT)])


class InstallView(tk.Frame):
    """The install screen. on_installed(exe, game, root) is called after a successful install."""

    def __init__(self, master, on_installed=None, on_back=None, default_dir=None, iso=""):
        super().__init__(master, bg=BG)
        self.on_installed, self.on_back = on_installed, on_back
        self.q = queue.Queue()
        self.worker = None
        self.exe = self.game = None

        # The WWOF launcher's layout (user, 12 Dec): the artwork at the top, the slogan in the space at the right
        # (no launcher language picker since 12 Dec 16:36: the installer follows Windows' language); the steps on a card (PANEL); the buttons on the ground at the bottom.
        head = PosterHeader(self, "S")
        head.pack(fill="x")
        head.text_right(32, 112, text=tr("Your disc. One installer. Ready to play."), font=("Segoe UI", 11),
                        fill=DIM, anchor="se", width=230, justify="right")

        # The buttons stand on the ground. Packed ahead of the steps: when the install details make them taller than
        # the window, the steps give way, not the ground. Back on the left; Open log and Install on the right.
        btns = self.btns = GroundBar(self, height=96, rows=(44,))
        btns.pack(side="bottom", fill="x")
        self.go_btn = tk.Button(btns, text=tr("Install").upper(), command=self.start, font=(HEAD_FONT, 15),
                                bg=ACCENT, fg=ON_ACCENT, activebackground=ACCENT_HOVER, activeforeground=ON_ACCENT,
                                disabledforeground=DISABLED_ON_ACCENT, bd=0, padx=26, pady=4, cursor="hand2")
        btns.add(self.go_btn, side="right", gap=0)
        btns.add(ground_button(btns, tr("Open log"), self.open_log), side="right")
        if on_back:
            self.back_btn = ground_button(btns, tr("Back"), on_back, padx=16)
            btns.add(self.back_btn)

        card = self.card = tk.Frame(self, bg=PANEL, padx=22, pady=10)
        card.pack(fill="both", expand=True, padx=(34, 32), pady=(12, 12))
        pad = dict(padx=0)

        self.iso_var = tk.StringVar(value=iso)
        self.dir_var = tk.StringVar(value=str(default_dir or DEFAULT_DIR))
        self._row(tr("1  Choose your game disc image (or an extracted game folder)"), self.iso_var, tr("Choose ISO..."),
                  self.pick_iso, tr("Folder..."), self.pick_folder)
        self._row(tr("2  Install location"), self.dir_var, tr("Change..."), self.pick_dir)

        if IS_WINDOWS:
            note = tr("The installer reads your ISO and builds the game on this PC. If this PC doesn't "
                      "have Microsoft's C++ build tools yet, it downloads and installs them first "
                      "(Visual Studio Build Tools, several GB; Windows asks for administrator "
                      "permission), so the first install can take a while.")
        else:
            note = tr("The installer reads your ISO and builds the game on this PC, inside a container (Podman or "
                      "Docker), so nothing else needs installing. The first install downloads the build container "
                      "(about 2 GB) and can take a while. The Linux version is an experimental beta.")
        tk.Label(card, text=note, font=("Segoe UI", 9), fg=DIM, bg=PANEL, wraplength=840,
                 justify="left").pack(anchor="w", pady=(14, 4), **pad)

        self.status_var = tk.StringVar(value=tr("Choose your ISO (or game folder), then click Install."))
        tk.Label(card, textvariable=self.status_var, font=("Segoe UI", 11, "bold"), fg=FG, bg=PANEL,
                 wraplength=840, justify="left").pack(anchor="w", pady=(12, 6), **pad)
        self.bar = ttk.Progressbar(card, style="Bar.Horizontal.TProgressbar", maximum=1.0)
        self.bar.pack(fill="x", **pad)

        self.details_open = False
        self.det_btn = tk.Label(card, text=tr("+ Installation details"), font=("Segoe UI", 9), fg=ACCENT_HOVER,
                                bg=PANEL, cursor="hand2", anchor="w")
        self.det_btn.pack(fill="x", pady=(8, 0))
        self.det_btn.bind("<Button-1>", lambda _: self.toggle_details())
        self.details = tk.Text(card, height=10, bg=LOG_BG, fg=DIM, font=("Consolas", 9), bd=0,
                               wrap="none", state="disabled")

        self.after(100, self.poll)

    def busy(self):
        return bool(self.worker and self.worker.is_alive())

    def _go(self, state, text):
        """The Install button's state and text (in capitals, as on the ground); the ground lays itself out again, as
        the button's width changes with its text."""
        self.go_btn.config(state=state, text=text.upper())
        self.btns.after_idle(self.btns.layout)

    def _row(self, label, var, btn, cmd, btn2=None, cmd2=None):
        """A step on the card: its name, then the path (typed or picked) and its buttons."""
        tk.Label(self.card, text=label, font=("Segoe UI", 11, "bold"), fg=FG, bg=PANEL
                 ).pack(anchor="w", pady=(12, 4))
        f = tk.Frame(self.card, bg=PANEL)
        f.pack(fill="x")
        tk.Entry(f, textvariable=var, font=("Segoe UI", 10), relief="flat", bd=4, bg=UNLIT, fg=FG,
                 insertbackground=FG, highlightthickness=1, highlightbackground=EDGE,
                 highlightcolor=ACCENT_HOVER).pack(side="left", fill="x", expand=True)
        flat_button(f, PANEL, btn, cmd).pack(side="left", padx=(12, 0))
        if btn2:
            flat_button(f, PANEL, btn2, cmd2).pack(side="left", padx=(6, 0))

    def pick_iso(self):
        p = filedialog.askopenfilename(title=tr("Choose your game disc image"),
                                       filetypes=[(tr("Disc images"), "*.iso"), (tr("All files"), "*.*")])
        if p:
            self.iso_var.set(p)

    def pick_folder(self):
        p = filedialog.askdirectory(title=tr("Choose the folder you extracted the game into (it has default.xex)"))
        if p:
            self.iso_var.set(str(Path(p)))

    def pick_dir(self):
        p = filedialog.askdirectory(title=tr("Choose install location"))
        if p:
            self.dir_var.set(str(Path(p) / "EatLeadPC"))

    def toggle_details(self):
        self.details_open = not self.details_open
        if self.details_open:
            self.details.pack(fill="both", expand=True, pady=(6, 0))
            self.det_btn.config(text=tr("- Installation details"))
        else:
            self.details.pack_forget()
            self.det_btn.config(text=tr("+ Installation details"))

    def open_log(self):
        log = Path(self.dir_var.get()) / "install.log"
        if log.exists():
            open_path(log)
        else:
            messagebox.showinfo(tr("Log"), tr("There's no install log yet."))

    def start(self):
        if self.exe:
            if self.on_installed:
                return self.on_installed(self.exe, self.game, self.root_dir)
            return start_game([self.exe, "--game_data_root", self.game, "--gpu_plugin", default_plugin(self.exe)],
                              Path(self.exe).parent)
        iso = Path(self.iso_var.get().strip('" '))
        if iso.is_dir() and game_folder(iso) is None:
            messagebox.showerror(tr("Choose ISO"), tr("This folder has no default.xex. Choose the folder you "
                                                      "extracted the game disc into (it has default.xex and "
                                                      "Games), or your .iso file."))
            return
        if not iso.is_file() and not iso.is_dir():
            messagebox.showerror(tr("Choose ISO"), tr("Choose your game's .iso file (or extracted game folder) "
                                                      "first."))
            return
        root = Path(self.dir_var.get().strip('" '))
        bad = sorted(set(str(root)) & set("[]*?;#$%!&^`~'"))
        if bad or not str(root).isascii():
            messagebox.showerror(
                tr("Install location"),
                tr("Please choose an install location without these characters: {characters}\n\nThe build tools "
                   "treat them as special characters and the build fails.\nFor example: {folder}",
                   characters=" ".join(bad) if bad else tr("non-English letters"), folder=DEFAULT_DIR))
            return
        outer = enclosing_install(root)
        if outer is not None and not messagebox.askyesno(
                tr("Install location"),
                tr("This location is inside another install or build folder:\n{outer}\n\nThe game would be built "
                   "in a folder deep inside it, easy to mix up with the one already there. Install into a new, empty "
                   "folder instead, for example {folder}.\n\nInstall here anyway?", outer=outer, folder=DEFAULT_DIR)):
            return
        if IS_WINDOWS and len(str(root)) + BUILD_PATH_EXTRA > MAX_BUILD_PATH and not messagebox.askyesno(
                tr("Install location"),
                tr("This location's path is long ({length} characters). The build makes folders deep inside it, and "
                   "paths that long can make it fail. A shorter location is safer, for example {folder}.\n\nInstall "
                   "here anyway?", length=len(str(root)), folder=DEFAULT_DIR)):
            return
        self.root_dir = root
        self._go(state="disabled", text=tr("Installing..."))
        if self.on_back:
            self.back_btn.config(state="disabled")
        self.bar["value"] = 0
        self.worker = threading.Thread(target=Installer(iso, root, self.q).run,
                                       daemon=True)
        self.worker.start()

    def poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                kind = msg[0]
                if kind == "log":
                    self.details.config(state="normal")
                    self.details.insert("end", msg[1] + "\n")
                    lines = int(self.details.index("end-1c").split(".")[0])
                    if lines > 3000:
                        self.details.delete("1.0", f"{lines - 3000}.0")
                    self.details.see("end")
                    self.details.config(state="disabled")
                elif kind == "status":
                    self.status_var.set(msg[1])
                elif kind == "progress":
                    self.bar["value"] = msg[1]
                elif kind == "done":
                    self.exe, self.game = msg[1], msg[2]
                    self.status_var.set(tr("Installed! A desktop shortcut was created."))
                    self._go(state="normal", text=tr("Continue") if self.on_installed else tr("Play"))
                    if self.on_back:
                        self.back_btn.config(state="normal")
                elif kind == "error":
                    self.status_var.set(tr("Install stopped. See the message, or click \"Open log\"."))
                    self._go(state="normal", text=tr("Install"))
                    if self.on_back:
                        self.back_btn.config(state="normal")
                    messagebox.showerror(tr("Install stopped"), msg[1])
        except queue.Empty:
            pass
        self.after(100, self.poll)


def make_root(title):
    root = tk.Tk()
    root.title(title)
    root.configure(bg=BG)
    icon = resource_dir() / "icon.ico"
    png = resource_dir() / "icon.png"
    try:
        if IS_WINDOWS and icon.exists():
            root.iconbitmap(default=str(icon))
        elif png.exists():
            root.iconphoto(True, tk.PhotoImage(file=str(png)))
    except tk.TclError:
        pass
    setup_style(root)
    dark_title_bar(root)
    # Windows 10 paints the bar only on the next frame change: once more when the window first shows.
    root.bind("<Map>", lambda e: (dark_title_bar(root), root.unbind("<Map>")) if e.widget is root else None, add="+")
    return root


if __name__ == "__main__":
    r = make_root(f"{APP_NAME} - Install & Play")
    r.geometry("980x720")
    v = InstallView(r)
    v.pack(fill="both", expand=True)
    r.mainloop()
