"""
Eat Lead: The Return of Matt Hazard - PC launcher.

Shows the installer if the game isn't installed yet; otherwise a settings screen and a Play button.
On Play it writes its settings into eatlead.toml (the runtime's settings file next to eatlead.exe) and starts
eatlead.exe with the native renderer's environment settings. None of the game's files are changed.

Settings are saved in %LOCALAPPDATA%\\EatLeadPC\\settings.json.
Adapted from the Bourne Conspiracy port's launcher (thegh0sts/bourne-conspiracy-x360-recomp).
"""

import json
import mmap
import os
import re
import subprocess
import threading
import time
import urllib.request
import webbrowser
import zipfile
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import launcher_text
import xex_achievements
from launcher_text import tr, tr_label
from eatlead_installer import (ACCENT, APP_NAME, BG, DIM, EXE_NAME, FG, IS_WINDOWS, LAUNCHER_HOME, InstallView,
                               data_home, desktop_dir, install_info_path, make_root, open_path, start_game)

VERSION = "0.2.1"
# The last launcher version that changed the game itself: installs built before it are asked to rebuild.
GAME_VERSION = "0.2.1"
RELEASES_API = "https://api.github.com/repos/thegh0sts/EAT-LEAD-X360-PORT/releases/latest"
RELEASES_URL = "https://github.com/thegh0sts/EAT-LEAD-X360-PORT/releases/latest"
SETTINGS_PATH = LAUNCHER_HOME / "settings.json"
PANEL = "#1c1e24"
ACCENT_HOVER = "#d08a2e"
# The settings' controls (button groups, drop-downs, buttons), in this launcher's colours.
ON_ACCENT = "white"
FIELD_BG, FIELD_HOVER, BORDER = "#2a2d35", "#353a43", "#4a505a"

TABS = ("Game files", "Display", "Graphics", "Audio", "Controls", "Saves", "Achievements", "Credits")
# The game's languages (Games\<lang> on the disc) -> XLanguage ids (--user_language).
LANGUAGES = {"English": 1, "German": 3, "French": 4, "Spanish": 5, "Italian": 6}

RESOLUTIONS = ["Original (720p)", "1080p", "1440p", "4K"]
RES_FLAG = {"1080p": "1080p", "1440p": "1440p", "4K": "4k"}
RES_SIZE = {"Original (720p)": (1280, 720), "1080p": (1920, 1080), "1440p": (2560, 1440), "4K": (3840, 2160)}
# Render resolution: the size the native renderer draws at (BOTS_GFX_RENDER_SCALE); the game itself draws 1280x720.
# 1.5x (1920x1080) was taken out on 19 Nov (the main menu's model in green and orange stripes, a cutscene all cyan)
# and is back since 30 Nov: the cyan was native patch 0127's tile-resolve bug (at every scale), and the menu and that
# cutscene look right at 1.5x with it.
SCALES = ["1280×720 (original)", "1920×1080", "2560×1440", "3840×2160 (demanding)"]
SCALE_FACTOR = {SCALES[0]: 1, SCALES[1]: 1.5, SCALES[2]: 2, SCALES[3]: 3}
# "FXAA (strong)" was dropped (30 Nov): a saved choice of it becomes the default, FXAA (load_settings).
# SMAA 1x (native 0121, BOTS_GFX_SMAA): smoother edges than no AA without FXAA's blur (from 007, 1 Dec).
AA = ["Off", "SMAA", "FXAA"]
TEXTURE_FILTERING = ["Game's own", "Anisotropic 4x", "Anisotropic 8x", "Anisotropic 16x"]
ANISOTROPY = {TEXTURE_FILTERING[1]: 4, TEXTURE_FILTERING[2]: 8, TEXTURE_FILTERING[3]: 16}
# Only 30 and 60: the engine steps a fixed time per frame and has a 60 FPS mode of its own (src/fps_unlock.cpp);
# other rates would run the game at rate / 30 speed.
FPS = ["30 (original)", "60"]
FPS_RATE = {FPS[0]: 30, FPS[1]: 60}
FPS_COUNTER = ["Off", "FPS", "Detailed (frame times, GPU, CPU, memory)"]
PAD_PROMPTS = ["Auto", "PlayStation only", "Xbox only"]
# Render threads (Graphics tab, from the 007 port): 1 = the renderer alone (original), 2 = plus the draw-recording thread
# (native patch 0093, BOTS_GFX_RECORD_THREAD), 3 = plus the texture worker (native patch 0099, BOTS_GFX_WORKER). Each
# includes the ones before it. Auto (default) picks by the PC's logical processors: the game itself keeps several busy.
RENDER_THREADS = ["Auto", "1 (original)", "2", "3"]
# Audio buffer: how many of the game's audio frames (256 samples, 5.3 ms) the runtime queues ahead of the sound
# device (audio_maxqframes, 4-64; the runtime's default 8). More rides out CPU hitches that otherwise run the queue
# dry (crackling, gaps: "SDLCallback: no frames queued" in the log), at the cost of a little delay. (From Bourne.)
AUDIO_BUFFER = ["Normal", "Large", "Largest"]
AUDIO_FRAMES = {"Normal": 8, "Large": 16, "Largest": 32}


def auto_render_threads():
    n = os.cpu_count() or 4
    return 3 if n >= 8 else 2 if n >= 4 else 1


def render_thread_count(value):
    if value == "Auto" or value not in RENDER_THREADS:
        return auto_render_threads()
    return 1 if value == RENDER_THREADS[1] else int(value)
PAD_PROMPTS_FLAG = {"Auto": "auto", "PlayStation only": "playstation", "Xbox only": "xbox"}

DEFAULTS = {
    "fullscreen": True,
    "resolution": "1080p",
    "render_scale": SCALES[2],  # 2x
    "aa": "FXAA",
    "texture_filtering": "Anisotropic 16x",
    "render_threads": "Auto",
    "audio_buffer": "Normal",
    "brightness": 100,
    "fps": "60",
    "fps_counter": "Off",
    "hide_achievements": False,
    "language": "English",
    "deadzone": 0,
    "vibration_strength": 100,
    "pad_prompts": "Auto",
    "close_on_play": True,
    # The renderer's status lines every 10 seconds instead of every minute (BOTS_GFX_STATS_FRAMES).
    "detailed_logs": False,
    # The launcher's own language (launcher_text.py): "same" as the game's, or en / de / fr / es / it.
    "launcher_language": "same",
}


# --------------------------------------------------------------------------
# Settings and the install
# --------------------------------------------------------------------------

def version_key(tag):
    """'v0.1.0-1' -> (0, 1, 0, 1): numbers to compare; anything else in the tag counts as 0."""
    tag = tag.strip().lstrip("vV")
    main, _, build = tag.partition("-")
    nums = []
    for part in main.split("."):
        digits = "".join(c for c in part if c.isdigit())
        nums.append(int(digits) if digits else 0)
    nums += [0] * (3 - len(nums))
    digits = "".join(c for c in build if c.isdigit())
    return tuple(nums[:3]) + (int(digits) if digits else 0,)


# The launcher in a GitHub release: the Windows exe, or the Linux build (installer/build_installer.sh).
LAUNCHER_ASSET = "EatLead.exe" if IS_WINDOWS else "EatLead-linux-x86_64"


def latest_release(timeout=5):
    """(tag, page URL, the launcher's download URL for this system or None) of the newest GitHub release, or None."""
    req = urllib.request.Request(RELEASES_API, headers={"Accept": "application/vnd.github+json",
                                                        "User-Agent": f"EatLeadPC-launcher/{VERSION}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        exe = next((a.get("browser_download_url") for a in data.get("assets", [])
                    if a.get("name", "").lower() == LAUNCHER_ASSET.lower()), None)
        return data["tag_name"], data.get("html_url") or RELEASES_URL, exe
    except Exception:  # offline, rate-limited, no release yet: no update notice, nothing else
        return None


def download_file(url, dest, progress, timeout=30):
    """Downloads url to dest (via a .part file), calling progress(fraction or None)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": f"EatLeadPC-launcher/{VERSION}"})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(part, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            progress(done / total if total else None)
    part.replace(dest)


def load_settings():
    s = dict(DEFAULTS)
    try:
        s.update(json.loads(SETTINGS_PATH.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    for key, values in (("resolution", RESOLUTIONS), ("render_scale", SCALES), ("aa", AA),
                        ("texture_filtering", TEXTURE_FILTERING), ("fps", FPS), ("fps_counter", FPS_COUNTER),
                        ("pad_prompts", PAD_PROMPTS), ("language", list(LANGUAGES)),
                        ("render_threads", RENDER_THREADS), ("audio_buffer", AUDIO_BUFFER)):
        if s.get(key) not in values:
            s[key] = DEFAULTS[key]
    for key, lo, hi in (("brightness", 50, 200), ("deadzone", 0, 40), ("vibration_strength", 0, 100)):
        try:
            s[key] = min(hi, max(lo, int(s[key])))
        except (TypeError, ValueError):
            s[key] = DEFAULTS[key]
    return s


def save_settings(s):
    LAUNCHER_HOME.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(json.dumps(s, indent=2), encoding="utf-8")


def load_install():
    try:
        info = json.loads(install_info_path().read_text(encoding="utf-8"))
        if Path(info["exe"]).is_file() and (Path(info["game"]) / "default.xex").is_file():
            return info
    except (OSError, ValueError, KeyError):
        pass
    return None


def save_install(exe, game, root=None):
    """Remembers the install, and that this launcher's version built it ("version")."""
    LAUNCHER_HOME.mkdir(parents=True, exist_ok=True)
    info = {"exe": str(exe), "game": str(game), "root": str(root or Path(exe).parent), "version": VERSION}
    install_info_path().write_text(json.dumps(info, indent=2), encoding="utf-8")
    return info


def built_version(info):
    return (info or {}).get("version") or "0.0.0"


# --------------------------------------------------------------------------
# The game's user data: saves, achievements, logs
# --------------------------------------------------------------------------

def documents_dir():
    """The Documents folder (FOLDERID_Documents), or None."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD), ("d4", ctypes.c_ubyte * 8)]

    docs = GUID(0xFDD39AD0, 0x238F, 0x46AF, (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
    out = ctypes.c_wchar_p()
    try:
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(docs), 0, None, ctypes.byref(out)) != 0:
            return None
        return Path(out.value)
    except (OSError, AttributeError):
        return None
    finally:
        if out:
            ctypes.windll.ole32.CoTaskMemFree(out)


def logs_dir(info) -> Path:
    return Path(info.get("root") or Path(info["exe"]).parent)


def user_data_dir(info) -> Path:
    """Where the game keeps its saves and achievements: a user_data_root set in eatlead.toml, else the
    runtime's default, Documents\\eatlead (Linux: $XDG_DATA_HOME/eatlead, as in the Bourne port)."""
    exe = Path(info["exe"])
    try:
        m = re.search(r'^\s*user_data_root\s*=\s*["\']([^"\']+)["\']', (exe.parent / "eatlead.toml").read_text(
            encoding="utf-8", errors="replace"), re.M)
        if m:
            return Path(m.group(1))
    except OSError:
        pass
    if not IS_WINDOWS:
        return data_home() / "eatlead"  # the runtime's default on Linux
    docs = documents_dir() or Path.home() / "Documents"
    return docs / "eatlead"


def backup_saves(info) -> Path:
    """Zips the game's user data, leaving out caches and older backups, to <user data>\\backups."""
    root = user_data_dir(info)
    if not root.is_dir():
        raise OSError(f"{root} doesn't exist yet: start the game once first")
    out = root / "backups" / time.strftime("saves-%Y%m%d-%H%M%S.zip")
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path in root.rglob("*"):
            rel = path.relative_to(root)
            if rel.parts and rel.parts[0] in ("cache", "backups"):
                continue
            if path.is_file():
                z.write(path, rel)
    return out


def save_display_name(header: Path):
    """A save's name: XCONTENT_DATA's display name (UTF-16BE, at offset 8) in the runtime's <name>.header."""
    try:
        data = header.read_bytes()[8:8 + 256]
        name = data.decode("utf-16-be", errors="ignore").split("\0", 1)[0].strip()
        return name or None
    except OSError:
        return None


def list_saves(root: Path):
    """The game's saved games: <user data>\\<profile>\\<title id>\\00000001\\<file name>\\, newest first."""
    saves = []
    if not root.is_dir():
        return saves
    for folder in root.glob("*/*/00000001/*"):
        if not folder.is_dir():
            continue
        files = [f for f in folder.rglob("*") if f.is_file()]
        modified = max([f.stat().st_mtime for f in files] or [folder.stat().st_mtime])
        header = folder.parent.parent / "Headers" / "00000001" / (folder.name + ".header")
        saves.append({"path": folder, "name": save_display_name(header) or folder.name, "modified": modified,
                      "size": sum(f.stat().st_size for f in files)})
    return sorted(saves, key=lambda s: s["modified"], reverse=True)


def load_achievements(info, language=1):
    """The game's achievements (src/achievement_list.cpp writes the list on every start, xex_achievements.py on
    the launcher's first opening) with their unlock times, or None before either."""
    folder = user_data_dir(info) / "achievements"
    lists = sorted(folder.glob("*-list.json")) if folder.is_dir() else []
    if not lists:
        return None
    data = json.loads(lists[0].read_text(encoding="utf-8"))
    unlocked = {}
    try:
        text = (folder / f"{data.get('title_id', '')}.toml").read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"\[unlocked\.(\d+)\]\s*filetime\s*=\s*(\d+)", text):
            unlocked[int(m.group(1))] = int(m.group(2))
    except OSError:
        pass
    for a in data.get("achievements", []):
        ft = unlocked.get(int(a["id"]))
        a["unlocked"] = None if ft is None else time.localtime(max(0, (ft - 116444736000000000) // 10_000_000))
        a["icon_path"] = folder / a["icon"] if a.get("icon") else None
        for key, plural in (("name", "names"), ("description", "descriptions"),
                            ("locked_description", "locked_descriptions")):
            texts = a.get(plural) or {}
            a[key] = texts.get(str(language)) or texts.get("1") or a.get(key, "")
    return data["achievements"]


def rotate_game_log(log: Path):
    """Start each game session with a fresh game.log: the runtime appends to its log file, so it grew with every
    session. The last session's log is kept as game.previous.log. (From the Bourne port, 0.3.8.)"""
    try:
        if log.is_file():
            os.replace(log, log.with_name("game.previous.log"))
    except OSError:
        pass  # in use or read-only: the game appends to it as before


def save_crash_report(info) -> Path:
    """Zip the game logs, the newest crash files, eatlead.toml and the launcher settings onto the desktop."""
    root = logs_dir(info)
    exe_logs = Path(info["exe"]).parent / "logs"
    files = [p for p in (root / "game.log", root / "game.previous.log", root / "install.log",
                         Path(info["exe"]).parent / "eatlead.toml", SETTINGS_PATH, install_info_path()) if p.is_file()]
    crash = sorted(exe_logs.glob("crash-*.*"), key=lambda p: p.stat().st_mtime, reverse=True) if exe_logs.is_dir() else []
    if crash:
        stem = crash[0].stem  # crash-<pid>: the newest crash's .txt and .dmp
        files += [p for p in crash if p.stem == stem]
    desktop = desktop_dir()
    if not desktop.is_dir():
        desktop = Path.home()
    out = desktop / f"EatLead-report-{time.strftime('%Y%m%d-%H%M%S')}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.name)
    return out


# --------------------------------------------------------------------------
# Starting the game
# --------------------------------------------------------------------------

def window_size(s, screen):
    """Window size for windowed mode: the output size, shrunk (keeping its shape) to fit 85% of the screen."""
    w, h = RES_SIZE.get(s["resolution"], (1280, 720))
    if screen:
        sw, sh = int(screen[0] * 0.85), int(screen[1] * 0.85)
        k = min(1.0, sw / w, sh / h)
        if k < 1.0:
            w, h = int(w * k) // 2 * 2, int(h * k) // 2 * 2
    return w, h


def game_args(s, screen=None):
    """The command-line flags the launcher passes. Only the renderer: every setting the launcher owns goes into
    eatlead.toml instead (game_cvars, sync_game_toml), because the command line outranks eatlead.toml in the runtime,
    so with flags a hand edit of eatlead.toml always looked ignored. (From the Bourne port, 0.3.8.)"""
    return ["--gpu_plugin", "native"]


def game_cvars(s, screen=None) -> dict:
    """The runtime settings (cvars) the launcher owns, with explicit values, defaults included, so a setting
    turned back to its default here also replaces an older value in eatlead.toml."""
    c = {}
    # Always explicit: the runtime's own default is fullscreen.
    c["fullscreen"] = bool(s["fullscreen"])
    # --resolution (a preset) also sizes the window: used full screen only; otherwise the game's output size and
    # the window size are set separately.
    c["resolution"] = RES_FLAG[s["resolution"]] if s["fullscreen"] and s["resolution"] in RES_FLAG else ""
    if not s["fullscreen"] and s["resolution"] in RES_SIZE:
        c["video_mode_width"], c["video_mode_height"] = RES_SIZE[s["resolution"]]
    else:
        c["video_mode_width"], c["video_mode_height"] = 1280, 720  # the runtime's defaults
    c["window_width"], c["window_height"] = (0, 0) if s["fullscreen"] else window_size(s, screen)
    # The guest vblank imitation off: eatlead.exe's own limiter holds the frame rate (src/frame_pacing.cpp),
    # and at 60 the engine's own 60 FPS step is switched on (src/fps_unlock.cpp).
    c["vsync"] = False
    c["frame_rate"] = FPS_RATE[s["fps"]]
    counter = s.get("fps_counter", "Off")
    c["show_fps"] = counter != "Off"
    c["show_fps_detail"] = counter.startswith("Detailed")
    c["achievement_popups"] = not s.get("hide_achievements")
    c["brightness"] = int(s.get("brightness", 100)) / 100  # the native renderer's last pass
    c["user_language"] = LANGUAGES.get(s.get("language"), 1)
    c["audio_maxqframes"] = AUDIO_FRAMES.get(s.get("audio_buffer"), 8)
    # Controls: an extra dead zone on both sticks (the SDK's, as a fraction; 0 leaves the game's own), the
    # rumble strength (src/vibration.cpp; at 0 the runtime's own switch too), the button prompts
    # (src/pad_prompts.cpp) and B on the main menu (src/menu_quit.cpp, always on).
    deadzone = int(s.get("deadzone", 0)) / 100
    c["left_stick_deadzone_percentage"] = deadzone
    c["right_stick_deadzone_percentage"] = deadzone
    strength = int(s.get("vibration_strength", 100))
    c["vibration_strength"] = strength
    c["vibration"] = strength > 0
    c["pad_prompts"] = PAD_PROMPTS_FLAG.get(s.get("pad_prompts"), "auto")
    c["menu_b_quit"] = True  # no longer a launcher setting (30 Nov); a hand edit of eatlead.toml still turns it off
    return c


def toml_literal(value) -> str:
    """A value as eatlead.toml writes it: true/false, whole numbers, decimals with a point, quoted strings."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        text = f"{value:.6g}"
        return text if any(ch in text for ch in ".en") else text + ".0"
    return json.dumps(str(value))


_TOML_LINE = re.compile(r'^\s*([A-Za-z0-9_]+)\s*=\s*(.*?)\s*$')


def _toml_value(text: str):
    """The value of a top-level `name = value` line (what the runtime's settings save writes), or None."""
    text = text.strip()
    if text.startswith('"'):
        try:
            return json.JSONDecoder().raw_decode(text)[0]
        except ValueError:
            return None
    if text.startswith("'"):
        end = text.find("'", 1)
        return text[1:end] if end > 0 else None
    text = text.split("#", 1)[0].strip()
    if text in ("true", "false"):
        return text == "true"
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return None


# A TOML basic string's escapes, matched in order: group 1 is a backslash starting none of them (\T in D:\The_...).
_TOML_ESCAPE = re.compile(r'\\(?:[btnfr"\\]|u[0-9A-Fa-f]{4}|U[0-9A-Fa-f]{8})|(\\)')


def repair_toml_line(line: str):
    """A `name = "..."` line with invalid escapes, rewritten with the string escaped, or None if the line is fine.
    The game's debug menu saved Windows paths unescaped (log_file = "D:\\Games\\...", SDK patch 0017 fixes that), so
    the whole eatlead.toml failed to parse and the game ignored every setting in it (found in the Bourne port: its
    GitHub issue 24)."""
    line_match = _TOML_LINE.match(line)
    if not line_match or line.lstrip().startswith("#"):
        return None
    text = line_match.group(2)
    if len(text) < 2 or not text.startswith('"') or text.startswith('"""'):
        return None
    end = text.rfind('"')
    if end <= 0 or not any(m.group(1) for m in _TOML_ESCAPE.finditer(text[1:end])):
        return None
    return f"{line_match.group(1)} = {toml_literal(text[1:end])}" + (" " + text[end + 1:].strip() if text[end + 1:].strip() else "")


# The release eatlead.exe was built as: src/version_log.cpp keeps "EATLEAD_EXE_VERSION=<release>" in the exe (from
# 0.2.1). Used to warn when eatlead.exe isn't the build this install made (from Bourne 0.3.10, GitHub issue 24 there:
# an old exe copied from another install into the folder the new launcher started).
EXE_VERSION_MARKER = b"EATLEAD_EXE_VERSION="
FIRST_MARKED_VERSION = "0.2.1"


def exe_version(exe: Path):
    """The release in eatlead.exe's version marker, or None (no marker: built before 0.2.1, or unreadable)."""
    try:
        with open(exe, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
            at = m.find(EXE_VERSION_MARKER)
            if at < 0:
                return None
            start = at + len(EXE_VERSION_MARKER)
            end = m.find(b"\0", start, start + 32)
            text = m[start:end if end > 0 else start + 32].decode("ascii", "replace")
            return text if text and all(c.isalnum() or c in ".-" for c in text) else None
    except (OSError, ValueError):
        return None


def exe_mismatch(info):
    """(found, expected) when eatlead.exe isn't the build this install recorded: its marker names another release,
    or it has none though the install was built with a launcher whose builds have one. None when it matches or can't
    be told."""
    expected = built_version(info)
    exe = Path((info or {}).get("exe", ""))
    if not exe.is_file():
        return None
    found = exe_version(exe)
    if found is None:  # no marker: only a mismatch if this install's build should have one
        return (None, expected) if version_key(expected) >= version_key(FIRST_MARKED_VERSION) else None
    return None if version_key(found)[:3] == version_key(expected)[:3] else (found, expected)


# Which runtime settings (eatlead.toml) each launcher setting sets: a launcher setting touched since the last Play
# (TOUCHED) has its runtime settings written at Play, even if it was set back to the same value (clicking a setting
# is the way to make the game use it again after the debug menu changed it), and a runtime setting kept from
# eatlead.toml is shown under the launcher setting it belongs to. (From Bourne 0.3.10.)
_DISPLAY_CVARS = ("fullscreen", "resolution", "video_mode_width", "video_mode_height", "window_width", "window_height")
LAUNCHER_CVARS = {
    "fullscreen": _DISPLAY_CVARS,
    "resolution": _DISPLAY_CVARS,
    "fps": ("frame_rate",),
    "fps_counter": ("show_fps", "show_fps_detail"),
    "hide_achievements": ("achievement_popups",),
    "brightness": ("brightness",),
    "language": ("user_language",),
    "audio_buffer": ("audio_maxqframes",),
    "deadzone": ("left_stick_deadzone_percentage", "right_stick_deadzone_percentage"),
    "vibration_strength": ("vibration", "vibration_strength"),
    "pad_prompts": ("pad_prompts",),
}
# Launcher settings touched since the last Play (module level: kept when the window is drawn again in another
# language), and whether "Use the launcher's settings" asked for all of them to be written at the next Play.
TOUCHED = set()
FORCE_ALL = {"on": False}


def touched_cvars(keys) -> set:
    return {name for key in keys for name in LAUNCHER_CVARS.get(key, ())}


# Runtime settings set together by one launcher setting: a change to any of them counts as a change to all (so
# switching the FPS counter from Detailed to FPS also writes show_fps, which a debug-menu save may have left out).
CVAR_GROUPS = [
    ("show_fps", "show_fps_detail"),
    ("left_stick_deadzone_percentage", "right_stick_deadzone_percentage"),
    ("vibration", "vibration_strength"),
    _DISPLAY_CVARS,
]


def sync_game_toml(path: Path, wanted: dict, state: dict, force=(), write=True):
    """Put the launcher's settings into eatlead.toml, the runtime's settings file next to eatlead.exe, which it
    reads at start. The most recent change wins:
    - a setting changed in eatlead.toml since the last sync (by hand, or from the debug menu) is kept, and stays
      kept at later syncs, until the launcher's own setting for it is changed;
    - a setting changed in the launcher since the last sync is written, with the others in its CVAR_GROUPS group,
      and so are the settings in `force` (touched in the launcher, or all with "Use the launcher's settings");
    - a setting missing from the file is written if the launcher's setting changed since the last sync, or the
      file is new; otherwise it was removed from the file since the last sync, and stays out (the debug menu's
      save leaves out settings at their defaults, so a setting changed back to its default there is missing:
      re-adding it would undo that change).
    Everything else in the file is kept as it is. (From Bourne 0.3.8 and 0.3.10.)

    `state` (settings key "toml_written") is the last sync's {"launcher": what the launcher wanted, "file": what
    the file then held}, as TOML literals (a setting left out of the file has no "file" entry). Returns (new state,
    kept, defaulted): `kept` names the settings whose value in eatlead.toml isn't the launcher's, `defaulted` the ones
    left out of it (the game's default; mostly settings at their default anyway, as the debug menu leaves out every
    one: the launcher shows only how many). With write=False the file isn't changed (what Play would do, for the
    settings tabs' notes)."""
    last_launcher, last_file = (state or {}).get("launcher", {}), (state or {}).get("file", {})
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
        existed = True
    except FileNotFoundError:
        lines, existed = [], False
    table = next((i for i, line in enumerate(lines) if line.lstrip().startswith("[")), len(lines))
    for i in range(len(lines)):  # tables too: one bad line anywhere fails the whole file
        fixed = repair_toml_line(lines[i])
        if fixed is not None:
            lines[i] = fixed
    found = {}
    for i in range(table):
        m = _TOML_LINE.match(lines[i])
        if m and not lines[i].lstrip().startswith("#"):
            found[m.group(1)] = (i, _toml_value(m.group(2)))
    new_launcher, new_file, kept, added, defaulted = {}, {}, [], [], []
    changed = {name for name, value in wanted.items()
               if name not in last_launcher or toml_literal(value) != last_launcher[name]} | set(force)
    for group in CVAR_GROUPS:
        if changed & set(group):
            changed |= set(group)
    for name, value in wanted.items():
        want = toml_literal(value)
        new_launcher[name] = want
        launcher_changed = name in changed
        if name not in found and existed and not launcher_changed:
            defaulted.append(name)  # removed from eatlead.toml since the last sync (at its default in the debug menu)
            continue
        if name not in found or found[name][1] is None:
            if name in found:
                lines[found[name][0]] = f"{name} = {want}"
            else:
                added.append(f"{name} = {want}")
            new_file[name] = want
            continue
        index, current = found[name]
        have = toml_literal(current)
        if launcher_changed or have == want:
            if have != want:
                lines[index] = f"{name} = {want}"
            new_file[name] = want
        else:
            new_file[name] = have  # changed in eatlead.toml (now or before), not in the launcher since: keep it
            kept.append(name)
    if added:
        head = lines[:table]
        if not head:
            head = ["# Runtime settings. The launcher writes its own settings here; a setting changed here is kept",
                    "# until it's changed again in the launcher."]
        lines = head + added + lines[table:]
    if write:
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"launcher": new_launcher, "file": new_file}, kept, defaulted


def game_env(s):
    """The native renderer's settings, read from the environment: render resolution, FXAA / SMAA, texture filtering.
    (eatlead.exe sets BOTS_GFX_DEPTH_BIAS_SCALE itself, src/gpu_preload.cpp.)"""
    env = {}
    k = SCALE_FACTOR.get(s.get("render_scale"), 1)
    env["BOTS_GFX_RENDER_SCALE"] = f"{k:g}"
    # Always set, so a value left in the environment can't override the launcher.
    env["BOTS_GFX_FXAA"] = "1" if s.get("aa") == "FXAA" else "0"
    env["BOTS_GFX_SMAA"] = "1" if s.get("aa") == "SMAA" else "0"
    aniso = ANISOTROPY.get(s.get("texture_filtering"), 0)
    if aniso:
        env["BOTS_GFX_FORCE_ANISO"] = str(aniso)
    # Render threads: the draw-recording thread (0093) and the texture worker (0099). Always set, so a value left in
    # the environment can't override the launcher.
    threads = render_thread_count(s.get("render_threads"))
    env["BOTS_GFX_RECORD_THREAD"] = "1" if threads >= 2 else "0"
    env["BOTS_GFX_WORKER"] = "1" if threads >= 3 else "0"
    # The renderer's status lines (native-plugin/patches/0122): every 600 frames (10 s at 60 FPS) with Detailed
    # logs, else every 3600 (a minute). They were most of a long session's log.
    env["BOTS_GFX_STATS_FRAMES"] = "600" if s.get("detailed_logs") else "3600"
    return env


# --------------------------------------------------------------------------
# UI
# --------------------------------------------------------------------------

def link_button(parent, text, cmd):
    """A small brass button: the launcher's secondary actions (Open logs, ...)."""
    return tk.Button(parent, text=text, command=cmd, font=("Segoe UI", 9), fg=ON_ACCENT, bg=ACCENT,
                     activebackground=ACCENT_HOVER, activeforeground=ON_ACCENT, bd=0, padx=10, pady=3, cursor="hand2")


# The settings layout follows the 007 launcher's (thegh0sts/007-QOS-X360-PORT, 27 Nov), in this launcher's colours:
# each setting's name with its note under it on the left, its control in the right-hand third (button groups,
# drop-downs, sliders and button stacks, all as wide as the column, so they line up).

def two_columns(box):
    """A settings page's grid: names and notes in the left two thirds, the controls in the right third."""
    box.columnconfigure(0, weight=2, uniform="settings")
    box.columnconfigure(1, weight=1, uniform="settings")


def wrapping(label):
    """Wrap the label's text at whatever width its grid cell gives it (the left column), so long lines go on to the
    next line instead of widening the column."""
    label.configure(anchor="w", justify="left", wraplength=470)
    label.bind("<Configure>", lambda e: label.configure(wraplength=max(120, e.width - 2)))
    return label


def note(box, row, text):
    """A small grey explanation of a setting. Right after a setting (row - 1 is its row) it goes in the setting's own
    cell under its name, so the name and the note share one grid row and the control sits centred beside both;
    anywhere else it gets a row of its own in the left column."""
    cell = getattr(box, "setting_cells", {}).get(row - 1)
    label = wrapping(tk.Label(cell or box, text=tr(text), font=("Segoe UI", 8), fg=DIM, bg=PANEL))
    if cell:
        label.pack(fill="x", pady=(1, 0))
    else:
        label.grid(row=row, column=0, sticky="ew", pady=(0, 4), padx=(0, 16))
    return label


def setting_name(box, row, text):
    """A setting's name in the left column, wrapped like the notes: in a cell of its own that its note joins.
    Returns the cell (hidden with the control when the setting doesn't apply)."""
    cell = tk.Frame(box, bg=PANEL)
    cell.grid(row=row, column=0, sticky="ew", pady=(5, 5), padx=(0, 16))
    if not hasattr(box, "setting_cells"):
        box.setting_cells = {}
    box.setting_cells[row] = cell
    wrapping(tk.Label(cell, text=tr(text), font=("Segoe UI", 10), fg=FG, bg=PANEL)).pack(fill="x")
    return cell


def dropdown(parent, bg, labels, current, choose, width=None):
    """A drop-down in the toggle-button-group style: a dark field with a thin grey border, the chosen label and an
    arrow; a click opens the list. current() gives the chosen index, choose(i) picks one. Up/Down change it and
    Space/Return open the list when it has focus. width: in characters; without it the field takes the width its
    layout gives it. The returned frame's refresh() shows a change made elsewhere."""
    holder = tk.Frame(parent, bg=BORDER, padx=1, pady=1, highlightthickness=1, highlightbackground=bg,
                      highlightcolor=ACCENT_HOVER, takefocus=1)
    face = tk.Label(holder, font=("Segoe UI", 9), bg=FIELD_BG, fg=FG, anchor="w", padx=8, pady=2, cursor="hand2",
                    width=width or 1)
    arrow = tk.Label(holder, text="▾", font=("Segoe UI", 9), bg=FIELD_BG, fg=DIM, padx=8, pady=2, cursor="hand2")
    face.pack(side="left", fill="x", expand=True)
    arrow.pack(side="right")

    def refresh():
        i = current()
        face.config(text=labels[i] if 0 <= i < len(labels) else "")

    def pick(i):
        if 0 <= i < len(labels) and i != current():
            choose(i)
        if holder.winfo_exists():
            refresh()

    def open_list(_=None):
        """The list: a borderless window as wide as the field, just below it (above it when it wouldn't fit on the
        screen), the current choice lit. A click picks; a click outside or Escape closes it; Up/Down/Return work."""
        holder.focus_set()
        popup = tk.Toplevel(holder)
        popup.overrideredirect(True)
        popup.attributes("-topmost", True)
        frame = tk.Frame(popup, bg=BORDER, padx=1, pady=1)
        frame.pack(fill="both", expand=True)
        rows, lit_row = [], [current()]

        def paint():
            for j, row in enumerate(rows):
                on = j == lit_row[0]
                row.config(bg=ACCENT if on else FIELD_BG, fg=ON_ACCENT if on else FG)

        def close(_=None):
            if popup.winfo_exists():
                popup.grab_release()
                popup.destroy()
            if holder.winfo_exists():
                holder.focus_set()
            return "break"

        def choose_row(j):
            close()
            pick(j)
            return "break"

        for j, label in enumerate(labels):
            row = tk.Label(frame, text=label, font=("Segoe UI", 9), anchor="w", padx=8, pady=3, cursor="hand2")
            row.pack(fill="x")
            row.bind("<Enter>", lambda _, j=j: (lit_row.__setitem__(0, j), paint()))
            row.bind("<ButtonRelease-1>", lambda _, j=j: choose_row(j))
            rows.append(row)
        paint()

        def outside(event):
            inside = popup.winfo_containing(event.x_root, event.y_root)
            if inside is None or inside.winfo_toplevel() is not popup:
                close()

        def move(step):
            lit_row[0] = max(0, min(len(rows) - 1, lit_row[0] + step))
            paint()
            return "break"

        popup.bind("<Button-1>", outside)
        popup.bind("<Escape>", close)
        popup.bind("<Up>", lambda _: move(-1))
        popup.bind("<Down>", lambda _: move(1))
        popup.bind("<Return>", lambda _: choose_row(lit_row[0]))
        popup.update_idletasks()
        w = max(holder.winfo_width(), popup.winfo_reqwidth())
        h = popup.winfo_reqheight()
        x, y = holder.winfo_rootx(), holder.winfo_rooty() + holder.winfo_height()
        if y + h > holder.winfo_screenheight():
            y = holder.winfo_rooty() - h
        popup.geometry(f"{w}x{h}+{x}+{y}")
        popup.grab_set()
        popup.focus_set()
        return "break"

    for w in (face, arrow):
        w.bind("<Button-1>", open_list)
        w.bind("<Enter>", lambda _: (face.config(bg=FIELD_HOVER), arrow.config(bg=FIELD_HOVER)))
        w.bind("<Leave>", lambda _: (face.config(bg=FIELD_BG), arrow.config(bg=FIELD_BG)))
    holder.bind("<space>", open_list)
    holder.bind("<Return>", open_list)
    holder.bind("<Up>", lambda _: (pick(current() - 1), "break")[1])
    holder.bind("<Down>", lambda _: (pick(current() + 1), "break")[1])
    holder.refresh = refresh

    def set_labels(new):
        labels[:] = list(new)
        refresh()
    holder.set_labels = set_labels
    refresh()
    return holder


def button_group(parent, bg, labels, current, choose, var, per_row=5, width=1):
    """A toggle button group: joined buttons, one per label, the current one lit, sharing the control column
    equally; more than per_row wrap to another row. current() gives the lit button's index, choose(i) picks one;
    redrawn whenever var changes. Click a button, or Left/Right when the group has focus (Space moves to the next
    one). The returned frame's set_labels(labels) replaces the buttons (lists that change with other settings).
    width: each button's width in characters, for a group that isn't in a settings grid (the header)."""
    holder = tk.Frame(parent, bg=BORDER, padx=1, pady=1, highlightthickness=1, highlightbackground=bg,
                      highlightcolor=ACCENT_HOVER, takefocus=1)
    buttons = []

    def draw(*_):
        lit = current()
        for i, b in enumerate(buttons):
            b.config(bg=ACCENT if i == lit else FIELD_BG, fg=ON_ACCENT if i == lit else DIM)

    def pick(i):
        if buttons:
            choose(max(0, min(len(buttons) - 1, i)))
        holder.focus_set()
        return "break"

    def hover(i, entering):
        if i != current():
            buttons[i].config(bg=FIELD_HOVER if entering else FIELD_BG)

    def set_labels(new):
        for b in buttons:
            b.destroy()
        buttons.clear()
        new = list(new)
        cols = min(per_row, len(new)) or 1
        for c in range(per_row):
            holder.columnconfigure(c, weight=1 if c < cols else 0, uniform="buttons" if c < cols else "")
        for i, label in enumerate(new):
            row, col = divmod(i, cols)
            # the last button of a short last row takes the rest of the row
            span = cols - col if i == len(new) - 1 else 1
            b = tk.Label(holder, text=label, font=("Segoe UI", 9), width=width, pady=2, cursor="hand2")
            b.grid(row=row, column=col, columnspan=span, sticky="nsew", padx=(1 if col else 0, 0),
                   pady=(1 if row else 0, 0))
            b.bind("<Button-1>", lambda _, i=i: pick(i))
            b.bind("<Enter>", lambda _, i=i: hover(i, True))
            b.bind("<Leave>", lambda _, i=i: hover(i, False))
            buttons.append(b)
        draw()

    holder.bind("<Left>", lambda _: pick(current() - 1))
    holder.bind("<Right>", lambda _: pick(current() + 1))
    holder.bind("<space>", lambda _: pick((current() + 1) % max(1, len(buttons))))
    holder.set_labels = set_labels
    holder.refresh = draw
    var.trace_add("write", draw)
    set_labels(labels)
    return holder


def slide_switch(parent, v, bg):
    """An on/off slide switch for the BooleanVar v, on background bg: "Close launcher when the game starts" in the
    bottom bar, where a button group has no room. Click it, or Space when it has focus."""
    switch = tk.Canvas(parent, width=44, height=22, bg=bg, highlightthickness=1, highlightbackground=bg,
                       highlightcolor=ACCENT_HOVER, cursor="hand2", takefocus=1)

    def draw(*_):
        on = bool(v.get())
        track = ACCENT if on else "#3a3f46"
        switch.delete("all")
        switch.create_oval(1, 1, 21, 21, fill=track, outline=track)
        switch.create_oval(23, 1, 43, 21, fill=track, outline=track)
        switch.create_rectangle(11, 1, 33, 21, fill=track, outline=track)
        x = 25 if on else 4
        switch.create_oval(x, 4, x + 15, 19, fill=FG, outline="")

    def flip(_=None):
        v.set(not v.get())
        return "break"

    switch.bind("<Button-1>", flip)
    switch.bind("<space>", flip)
    v.trace_add("write", draw)
    draw()
    return switch



# Button texts for the settings shown as button groups: shorter than the saved values (which stay as they were,
# so existing settings keep working). Translated with tr_label.
CHOICE_LABELS = {
    "resolution": {RESOLUTIONS[0]: "720p", RESOLUTIONS[1]: "1080p", RESOLUTIONS[2]: "1440p", RESOLUTIONS[3]: "4K"},
    "render_scale": {SCALES[0]: "720p", SCALES[1]: "1080p", SCALES[2]: "1440p", SCALES[3]: "2160p"},
    "aa": {AA[0]: "Off", AA[1]: "SMAA", AA[2]: "FXAA"},
    "render_threads": {RENDER_THREADS[1]: "1"},
    "language": {"English": "EN", "German": "DE", "French": "FR", "Spanish": "ES", "Italian": "IT"},
    "fps": {FPS[0]: "30", FPS[1]: "60"},
    "fps_counter": {FPS_COUNTER[0]: "Off", FPS_COUNTER[1]: "FPS", FPS_COUNTER[2]: "Detailed"},
    "texture_filtering": {TEXTURE_FILTERING[0]: "Original", TEXTURE_FILTERING[1]: "4x", TEXTURE_FILTERING[2]: "8x",
                          TEXTURE_FILTERING[3]: "16x"},
    "pad_prompts": {PAD_PROMPTS[0]: "Auto", PAD_PROMPTS[1]: "PlayStation", PAD_PROMPTS[2]: "Xbox"},
}

# The Credits tab: (name, what it gave the port, website or None), as in the README's Credits. Names aren't
# translated; the texts are.
CREDITS = [
    ("ReXGlue SDK", "The recompiler and runtime that turn the Xbox 360 game into a PC program, built from the Xenia "
                    "emulator.", "https://github.com/rexglue/rexglue-sdk"),
    ("Skullburglar", "By nlwstein: the native Vulkan renderer, SDK patches, crash reporting and the leak scanner. BSD "
                     "3-Clause licence.", "https://github.com/nlwstein/skullburglar"),
    ("Xenia", "The Xbox 360 emulator the SDK's runtime comes from.", "https://xenia.jp"),
    ("The Bourne Conspiracy recompilation", "Shared tooling, and the launcher this one is adapted from.",
     "https://github.com/thegh0sts/bourne-conspiracy-x360-recomp"),
]


class SettingsView(tk.Frame):
    def __init__(self, master, info, on_reinstall, on_locate, on_language=None, settings=None, saved=None):
        super().__init__(master, bg=BG)
        self.info = info
        self.s = dict(settings) if settings else load_settings()
        self.on_language = on_language
        self.vars, self.combos, self.combo_values, self.combo_labels = {}, {}, {}, {}
        self.name_cells = {}  # each setting's name cell, for the "set in eatlead.toml" notes under it
        self.override_labels = {}
        # The window has a fixed size, so each tab scrolls when its settings don't fit. The wheel scrolls the tab
        # that's showing, wherever the pointer is in it.
        self.scrollers = {}
        self.bind_all("<MouseWheel>", self._wheel)

        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", padx=28, pady=(20, 4))
        tk.Label(head, text="EAT LEAD", font=("Impact", 26), fg=ACCENT_HOVER, bg=BG).pack(side="left")
        tk.Label(head, text="The Return of Matt Hazard", font=("Segoe UI", 11), fg=DIM, bg=BG
                 ).pack(side="left", anchor="s", padx=(12, 0), pady=(0, 6))
        # The launcher's language: Game (the same as the game's) | EN | DE | FR | ES | IT.
        choices = ["same"] + list(launcher_text.LANGUAGE_CODES)
        names = [tr("Game")] + [c.upper() for c in launcher_text.LANGUAGE_CODES]
        current = self.s.get("launcher_language", "same")
        self.vars["launcher_language"] = tk.StringVar(value=current if current in choices else "same")
        button_group(head, BG, names, lambda: choices.index(self.vars["launcher_language"].get()),
                     lambda i: self._launcher_language(choices[i]), self.vars["launcher_language"],
                     per_row=len(names), width=5).pack(side="right", anchor="s")
        tk.Label(head, text=tr("Launcher language"), font=("Segoe UI", 9), fg=DIM, bg=BG
                 ).pack(side="right", anchor="s", padx=(16, 6), pady=(0, 2))
        tk.Label(head, text=tr("Launcher {version}", version=VERSION), font=("Segoe UI", 9), fg=DIM, bg=BG
                 ).pack(side="right", anchor="s", pady=(0, 2))
        if launcher_text.language() != "en":
            tk.Label(self, text=tr("Translated by AI, not yet checked by native speakers."), font=("Segoe UI", 8),
                     fg=DIM, bg=BG).pack(anchor="e", padx=28)
        self.update_line = tk.Frame(self, bg=BG)
        self.update_line.pack(fill="x", padx=28)
        self.needs_rebuild = version_key(built_version(info)) < version_key(GAME_VERSION)
        if self.needs_rebuild:
            self._banner(tr("Your game was built with {built}; this launcher is {version}. Reinstall to rebuild the "
                            "game with this version's changes.", built=built_version(info), version=VERSION),
                         tr("Reinstall now"), on_reinstall)
        # eatlead.exe isn't the build this install made, e.g. copied in from an older install (Bourne's GitHub
        # issue 24).
        self.exe_mismatch = None if self.needs_rebuild else exe_mismatch(info)
        if self.exe_mismatch:
            found, expected = self.exe_mismatch
            self._banner(tr("eatlead.exe isn't the game this install built: it's {found}, the install is {expected}. "
                            "It may have been copied from another install. Reinstall to rebuild it.",
                            found=found or tr("an older build"), expected=expected),
                         tr("Reinstall now"), on_reinstall)
        self._update_shown = False
        self.check_updates(manual=False)
        self.check_achievements()

        body = tk.Frame(self, bg=BG)
        nav = tk.Frame(body, bg=BG, width=180)
        nav.pack(side="left", fill="y")  # level with the page
        nav.pack_propagate(False)
        self.pages_frame = tk.Frame(body, bg=PANEL)
        self.pages_frame.pack(side="left", fill="both", expand=True)
        self.pages, self.tab_buttons = {}, {}
        for name in TABS:
            b = tk.Button(nav, text=tr(name), anchor="w", font=("Segoe UI", 11, "bold"), bd=0, padx=16, pady=9,
                          cursor="hand2", command=lambda n=name: self.show_tab(n))
            b.pack(fill="x", pady=(0, 2))
            self.tab_buttons[name] = b

        # Game files: what each thing is on the left, its buttons on the right.
        box = self._page("Game files")
        setting_name(box, 0, "Install location")
        note(box, 1, str(info['game']))
        self._button_stack(box, 0, [(tr("Reinstall from a disc image..."), on_reinstall),
                                    (tr("Use a different install..."), on_locate)], pady=(2, 18))
        setting_name(box, 2, "Help")
        note(box, 3, "If the game crashes or misbehaves: the logs show what happened, and a crash report gathers them "
                     "into one file to send with a bug report.")
        self._button_stack(box, 2, [(tr("Open logs"), self.open_logs),
                                    (tr("Save crash report"), self.crash_report),
                                    (tr("Check for updates"), lambda: self.check_updates(manual=True))])
        self._toggle(box, 4, "detailed_logs", "Detailed logs")
        note(box, 5, "The renderer's status lines every 10 seconds instead of every minute. Turn on when a developer "
                     "asks for logs. Each start begins a new log; the one before is kept as game.previous.log.")
        setting_name(box, 6, "Game settings file (eatlead.toml)")
        note(box, 7, "A setting changed in eatlead.toml or in the game's debug menu is kept until you change it here; "
                     "the setting shows a note while it is. This puts all of the launcher's settings back into it at "
                     "the next Play.")
        self._button_stack(box, 6, [(tr("Use the launcher's settings"), self.use_launcher_settings)])

        box = self._page("Display")
        self._toggle(box, 0, "fullscreen", "Fullscreen")
        self._choice(box, 1, "resolution", "Output resolution", RESOLUTIONS)
        note(box, 2, "The size of the picture on your screen.")
        self._choice(box, 3, "render_scale", "Render resolution (sharper, slower)", SCALES)
        note(box, 4, "The game draws at 1280×720; this is the resolution the native renderer draws it at. Higher is "
                     "sharper and slower.")
        self._choice(box, 5, "aa", "Anti-aliasing", AA)
        self._choice(box, 6, "fps", "Frame rate", FPS)
        note(box, 7, "60 uses the game's own 60 FPS mode, so it runs at normal speed.")
        self._choice(box, 8, "fps_counter", "FPS counter", FPS_COUNTER)
        self._toggle(box, 9, "hide_achievements", "Achievement pop-ups", invert=True)

        box = self._page("Graphics")
        self._slider(box, 0, "brightness", "Brightness (%)", 50, 200, 5)
        note(box, 1, "Black and white stay as they are.")
        self._choice(box, 2, "texture_filtering", "Texture filtering", TEXTURE_FILTERING)
        note(box, 3, "Keeps floors and walls sharp at an angle. The HUD and text keep the game's own filtering.")
        self._choice(box, 4, "render_threads", "Render threads", RENDER_THREADS)
        note(box, 5, tr("2 records the drawing on a second thread: faster in busy scenes. 3 also copies textures on "
                        "a third thread, for fewer hitches when areas load. Auto picks {n} on this PC. Go back to 1 "
                        "if the picture flickers or objects go missing.", n=auto_render_threads()))

        box = self._page("Audio")
        self._choice(box, 0, "language", "Game language", list(LANGUAGES))
        note(box, 1, "The game's voices, subtitles and text. The achievement names follow it too.")
        # The achievements' names follow the game's language: rebuilt when it changes. With the launcher's
        # language "Same as game", the whole launcher follows it too.
        self.vars["language"].trace_add("write", lambda *_: self._game_language_changed())
        self._choice(box, 2, "audio_buffer", "Audio buffer", AUDIO_BUFFER)
        note(box, 3, "Raise if the sound crackles or cuts out: the game gets more time to prepare its sound. Each "
                     "step adds a little delay (Normal about 40 ms, Large 85 ms, Largest 170 ms).")

        box = self._page("Controls")
        self._choice(box, 0, "pad_prompts", "Button prompts", PAD_PROMPTS)
        note(box, 1, "Xbox-style and PlayStation controllers, with the game's own button layout. Auto shows "
                     "PlayStation buttons while a DualShock or DualSense is connected, Xbox buttons otherwise.")
        self._slider(box, 2, "deadzone", "Extra stick dead zone (%)", 0, 40, 1)
        note(box, 3, "On top of the game's own; raise it if the camera or Matt drifts on his own. 0: the game's alone.")
        self._slider(box, 4, "vibration_strength", "Controller vibration (%, 0 = off)", 0, 100, 5)

        box = self._page("Saves", scroll=False)
        line = tk.Frame(box, bg=PANEL)
        line.grid(row=0, column=0, columnspan=2, sticky="w")
        self._link(line, tr("Open saves folder"), self.open_saves).pack(side="left")
        self._link(line, tr("Back up saves"), self.backup_saves).pack(side="left", padx=8)
        self._link(line, tr("Refresh"), self.refresh_saves).pack(side="left")
        self.saves_label = tk.Label(box, text="", font=("Segoe UI", 9), fg=DIM, bg=PANEL, anchor="w", justify="left",
                                    wraplength=600)
        self.saves_label.grid(row=1, column=0, columnspan=2, sticky="w", pady=(10, 6))
        style = ttk.Style(self)
        style.configure("Saves.Treeview", background=BG, fieldbackground=BG, foreground=FG, rowheight=24,
                        borderwidth=0)
        style.configure("Saves.Treeview.Heading", font=("Segoe UI", 9, "bold"))
        tree_box = tk.Frame(self.pages["Saves"], bg=PANEL)
        tree_box.pack(fill="both", expand=True, pady=(4, 0))
        self.saves_tree = ttk.Treeview(tree_box, style="Saves.Treeview", show="headings",
                                       columns=("name", "modified", "size", "folder"))
        for col, text, width in (("name", "Save", 220), ("modified", "Last saved", 150), ("size", "Size", 70),
                                 ("folder", "Folder", 160)):
            self.saves_tree.heading(col, text=tr(text, "column"), anchor="w")
            self.saves_tree.column(col, width=width, anchor="w", stretch=col == "name")
        bar = ttk.Scrollbar(tree_box, orient="vertical", command=self.saves_tree.yview)
        self.saves_tree.configure(yscrollcommand=bar.set)
        self.saves_tree.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        self.saves_tree.bind("<Double-1>", lambda e: self.open_save_folder())

        self._page("Achievements", scroll=False)
        self.achievements_box = tk.Frame(self.pages["Achievements"], bg=PANEL)
        self.achievements_box.pack(fill="both", expand=True)

        # Credits: what the port is built on, as in the README's Credits, laid out like the settings: what it is on
        # the left, its website on the right.
        box = self._page("Credits")
        row = 0
        for title, text, url in CREDITS:
            setting_name(box, row, title)
            note(box, row + 1, text)
            if url:
                self._button_stack(box, row, [(tr("Website"), lambda u=url: webbrowser.open(u))])
            row += 2
        note(box, row, "Eat Lead: The Return of Matt Hazard is a trademark of its owners. This project is not "
                       "affiliated with or endorsed by its publisher, its developer or Microsoft.")
        # Game files when the launcher opens; the same tab when it's drawn again (a launcher language change).
        self.show_tab(self.s.get("tab") if settings and self.s.get("tab") in TABS else "Game files")

        foot = tk.Frame(self, bg=BG)
        foot.pack(side="bottom", fill="x", padx=28, pady=18)
        tk.Button(foot, text=tr("Play"), width=16, command=self.play, font=("Segoe UI", 13, "bold"), bg=ACCENT,
                  fg=ON_ACCENT, activebackground=ACCENT_HOVER, activeforeground=ON_ACCENT, bd=0, pady=8
                  ).pack(side="left")
        tk.Button(foot, text=tr("Save settings"), width=13, command=self.save, font=("Segoe UI", 12), bd=0, pady=8,
                  fg=ACCENT_HOVER, bg="#22252d", activebackground="#2c3039", activeforeground=ACCENT_HOVER,
                  highlightthickness=1, highlightbackground=ACCENT).pack(side="left", padx=(10, 0))
        tk.Button(foot, text=tr("Quit"), width=10, command=self.quit_launcher, font=("Segoe UI", 12),
                  bd=0, pady=8).pack(side="left", padx=10)
        tk.Button(foot, text=tr("Defaults"), width=10, command=self.reset, font=("Segoe UI", 11),
                  bd=0, pady=6).pack(side="right")
        v = self.vars["close_on_play"] = tk.BooleanVar(value=self.s["close_on_play"])
        slide_switch(foot, v, BG).pack(side="right", padx=(6, 10))
        tk.Label(foot, text=tr("Close launcher when the game starts"), font=("Segoe UI", 9), fg=DIM, bg=BG
                 ).pack(side="right")

        self.status = tk.StringVar(value=tr("Settings are saved with Save settings, or when you press Play."))
        tk.Label(self, textvariable=self.status, font=("Segoe UI", 9), fg=DIM, bg=BG, wraplength=700,
                 justify="left").pack(side="bottom", anchor="w", padx=28)
        body.pack(fill="both", expand=True, padx=28, pady=(14, 4))
        # A launcher setting clicked is written at the next Play, even if set back to the same value (TOUCHED). Added
        # after the window is built, so only the player's own changes (and what they cause) count. The notes are
        # redrawn when the launcher comes back to the front (the game's debug menu may have saved meanwhile).
        for key, var in self.vars.items():
            if key in LAUNCHER_CVARS:
                var.trace_add("write", lambda *_, k=key: self._touched(k))
        self._override_pending = False
        self.refresh_overrides()
        top = self.winfo_toplevel()
        top.bind("<FocusIn>", lambda e: self.refresh_overrides() if e.widget is top else None, add="+")
        self.saved = saved if saved is not None else self._snapshot()

    def _banner(self, text, button=None, cmd=None):
        """A red box under the header for something the player should fix (rebuild, the wrong eatlead.exe)."""
        box = tk.Frame(self, bg=ACCENT)
        box.pack(fill="x", padx=28, pady=(6, 2))
        tk.Label(box, text=text, font=("Segoe UI", 10, "bold"), fg=ON_ACCENT, bg=ACCENT, wraplength=700,
                 justify="left").pack(side="left", padx=10, pady=8)
        if button:
            tk.Button(box, text=button, command=cmd, font=("Segoe UI", 10, "bold"), bd=0, padx=10, pady=4
                      ).pack(side="right", padx=10)

    def _touched(self, key):
        TOUCHED.add(key)
        if not self._override_pending:  # once per burst of changes (one click can set several settings)
            self._override_pending = True
            self.after_idle(self.refresh_overrides)

    def _toml_preview(self):
        """What Play would do to eatlead.toml now: (kept names, the file's values)."""
        s = dict(self.collect())
        screen = (self.winfo_screenwidth(), self.winfo_screenheight())
        wanted = game_cvars(s, screen)
        force = set(wanted) if FORCE_ALL["on"] else touched_cvars(TOUCHED)
        state, kept, _ = sync_game_toml(Path(self.info["exe"]).parent / "eatlead.toml", wanted,
                                        s.get("toml_written") or {}, force, write=False)
        return kept, state["file"]

    def refresh_overrides(self):
        """Under each launcher setting that eatlead.toml overrides (a value kept from there), a note with the value
        the game will use (Bourne's GitHub issue 24: Frame rate showed 30 but the toml's frame_rate = 60 was used)."""
        self._override_pending = False
        if not self.winfo_exists():  # redrawn in another language since this was scheduled
            return
        try:
            kept, values = self._toml_preview()
        except (OSError, KeyError, ValueError):
            kept, values = [], {}
        for key, cell in self.name_cells.items():
            names = [n for n in LAUNCHER_CVARS.get(key, ()) if n in kept]
            label = self.override_labels.get(key)
            if not names:
                if label:
                    label.pack_forget()
                continue
            text = tr("Set in eatlead.toml, which the game uses: {values}. Click this setting to use the launcher's "
                      "value again.", values=", ".join(f"{n} = {values.get(n, '?')}" for n in names))
            if label is None:
                label = self.override_labels[key] = wrapping(tk.Label(cell, font=("Segoe UI", 8, "bold"), fg=ACCENT,
                                                                      bg=PANEL))
            label.configure(text=text)
            label.pack(fill="x", pady=(1, 0))

    def use_launcher_settings(self):
        FORCE_ALL["on"] = True
        self.refresh_overrides()
        self.status.set(tr("At the next Play, all of the launcher's settings go into eatlead.toml, replacing settings "
                           "changed there or in the game's debug menu."))

    # widgets ------------------------------------------------------------
    def _page(self, title, scroll=True):
        """A tab's page. With scroll, its settings sit in a canvas with a scroll bar that shows when they don't fit;
        without (Saves, Achievements), the page lays out its own scrolling list."""
        if not scroll:
            page = tk.Frame(self.pages_frame, bg=PANEL, padx=22, pady=18)
            page.place(relx=0, rely=0, relwidth=1, relheight=1)
            box = tk.Frame(page, bg=PANEL)
            box.pack(fill="x")
            box.columnconfigure(1, weight=1)
            self.pages[title] = page
            return box
        page = tk.Frame(self.pages_frame, bg=PANEL)
        page.place(relx=0, rely=0, relwidth=1, relheight=1)
        canvas = tk.Canvas(page, bg=PANEL, highlightthickness=0, bd=0)
        bar = ttk.Scrollbar(page, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg=PANEL, padx=22, pady=18)
        window = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side="left", fill="both", expand=True)

        def fit(_=None):
            canvas.configure(scrollregion=(0, 0, inner.winfo_reqwidth(), inner.winfo_reqheight()))
            if inner.winfo_reqheight() > canvas.winfo_height() > 1:
                if not bar.winfo_ismapped():
                    bar.pack(side="right", fill="y", before=canvas)
            else:
                if bar.winfo_ismapped():
                    bar.pack_forget()
                canvas.yview_moveto(0)

        inner.bind("<Configure>", fit)
        canvas.bind("<Configure>", lambda e: (canvas.itemconfigure(window, width=e.width), fit()))
        box = tk.Frame(inner, bg=PANEL)
        box.pack(fill="x")
        two_columns(box)
        self.pages[title] = page
        self.scrollers[title] = canvas
        return box

    def _wheel(self, event):
        canvas = self.scrollers.get(self.s.get("tab"))
        try:
            if canvas is None or not canvas.winfo_exists():
                return
            first, last = canvas.yview()
            if first > 0 or last < 1:
                canvas.yview_scroll(-1 * (event.delta // 120 or (1 if event.delta > 0 else -1)), "units")
        except tk.TclError:  # a view the launcher has already swapped out
            pass

    def _subheading(self, box, row, text):
        tk.Label(box, text=tr(text), font=("Segoe UI", 9, "bold"), fg=DIM, bg=PANEL
                 ).grid(row=row, column=0, columnspan=2, sticky="w", pady=(14, 4))

    def show_tab(self, name):
        self.pages[name].tkraise()
        if name == "Saves":
            self.refresh_saves()
        elif name == "Achievements":
            self.refresh_achievements()
        for n, b in self.tab_buttons.items():
            on = n == name
            b.configure(bg=PANEL if on else BG, fg=ACCENT_HOVER if on else DIM, activebackground=PANEL,
                        activeforeground=FG)
        self.s["tab"] = name

    def _link(self, parent, text, cmd):
        return link_button(parent, text, cmd)

    def _button(self, parent, bg, text, cmd):
        """A button in the toggle-button-group style (an unlit button of a group): dark, thin grey border, focus
        outline. Click, or Space/Return when it has focus."""
        holder = tk.Frame(parent, bg=BORDER, padx=1, pady=1, highlightthickness=1, highlightbackground=bg,
                          highlightcolor=ACCENT_HOVER, takefocus=1)
        face = tk.Label(holder, text=text, font=("Segoe UI", 9), bg=FIELD_BG, fg=FG, width=1, pady=2,
                        cursor="hand2")
        face.pack(fill="x")
        face.bind("<Enter>", lambda _: face.config(bg=FIELD_HOVER))
        face.bind("<Leave>", lambda _: face.config(bg=FIELD_BG))
        face.bind("<ButtonRelease-1>", lambda _: (cmd(), "break")[1])
        for key in ("<space>", "<Return>"):
            holder.bind(key, lambda _: (cmd(), "break")[1])
        return holder

    def _button_stack(self, box, row, buttons, pady=2):
        """The right-hand column of a row: one or more buttons, one under another, as wide as the column."""
        stack = tk.Frame(box, bg=PANEL)
        stack.grid(row=row, column=1, sticky="ew", pady=pady)
        for i, (text, cmd) in enumerate(buttons):
            self._button(stack, PANEL, text, cmd).pack(fill="x", pady=(0 if i == 0 else 4, 0))
        return stack

    def _toggle(self, box, row, key, text, invert=False):
        """An on/off setting: its name on the left, an Enabled | Disabled button group on the right. invert: the
        setting is stored the other way round (hide_achievements under "Achievement pop-ups")."""
        v = self.vars[key] = tk.BooleanVar(value=bool(self.s[key]))
        self.name_cells[key] = setting_name(box, row, text)
        button_group(box, PANEL, [tr("Enabled"), tr("Disabled")], lambda: 0 if bool(v.get()) != invert else 1,
                     lambda i: v.set((i == 0) != invert), v).grid(row=row, column=1, sticky="ew", pady=2)

    def _choice(self, box, row, key, text, values):
        """A settings row choosing one of a few values with a toggle button group: the buttons show the short names
        in CHOICE_LABELS (translated); the variable holds the value itself, so the settings file doesn't change."""
        values = list(values)
        v = self.vars[key] = tk.StringVar(value=self.s[key] if self.s[key] in values else DEFAULTS[key])
        labels = CHOICE_LABELS.get(key, {})
        cell = self.name_cells[key] = setting_name(box, row, text)
        group = button_group(box, PANEL, [tr_label(labels.get(x, x)) for x in values],
                             lambda: values.index(v.get()) if v.get() in values else -1,
                             lambda i: v.set(values[i]), v)
        group.grid(row=row, column=1, sticky="ew", pady=2)
        self.combos[key], self.combo_labels[key], self.combo_values[key] = group, cell, values

    def _combo(self, box, row, key, text, values):
        """A settings row with a drop-down (lists too long for buttons), styled and sized like the button groups."""
        values = list(values)
        v = self.vars[key] = tk.StringVar(value=self.s[key] if self.s[key] in values else DEFAULTS[key])
        cell = self.name_cells[key] = setting_name(box, row, text)
        combo = dropdown(box, PANEL, [tr_label(x) for x in values],
                         lambda: values.index(v.get()) if v.get() in values else 0,
                         lambda i: v.set(values[i]))
        combo.grid(row=row, column=1, sticky="ew", pady=2)
        self.combos[key], self.combo_labels[key], self.combo_values[key] = combo, cell, values
        v.trace_add("write", lambda *_: combo.refresh())

    def _slider(self, box, row, key, text, lo, hi, step):
        """A settings row with a slider as wide as the control column."""
        v = self.vars[key] = tk.IntVar(value=int(self.s[key]))
        self.name_cells[key] = setting_name(box, row, text)
        tk.Scale(box, variable=v, from_=lo, to=hi, resolution=step, orient="horizontal", length=120,
                 bg=PANEL, fg=FG, troughcolor=FIELD_BG, highlightthickness=0, bd=0, activebackground=ACCENT
                 ).grid(row=row, column=1, sticky="ew")

    def _launcher_language(self, choice):
        """A launcher language picked: saved at once on its own, then the launcher is drawn again in it."""
        self.vars["launcher_language"].set(choice)
        try:
            stored = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            stored = dict(DEFAULTS)
        stored["launcher_language"] = choice
        try:
            save_settings(stored)
        except OSError:
            pass
        saved = json.loads(self.saved)
        saved["launcher_language"] = choice
        self.saved = json.dumps(saved, sort_keys=True, default=str)
        if self.on_language:
            self.after_idle(self.on_language, self.collect(), self.saved)

    def _game_language_changed(self):
        if self.vars["launcher_language"].get() == "same" and self.on_language \
                and launcher_text.resolve("same", self.vars["language"].get()) != launcher_text.language():
            self.after_idle(self.on_language, self.collect(), self.saved)
        elif hasattr(self, "achievements_box"):
            self.refresh_achievements()

    # actions --------------------------------------------------------------
    def collect(self):
        for k, v in self.vars.items():
            self.s[k] = v.get()
        return self.s

    def reset(self):
        for k, v in self.vars.items():
            if k != "launcher_language":
                v.set(DEFAULTS[k])

    def check_achievements(self):
        """No achievement list yet: read it from default.xex (xex_achievements.py) in the background, so the
        Achievements tab doesn't wait for the game's first start."""
        folder = user_data_dir(self.info) / "achievements"
        try:
            lists = sorted(folder.glob("*-list.json")) if folder.is_dir() else []
            current = bool(lists) and all("names" in a for a in
                                          json.loads(lists[0].read_text(encoding="utf-8")).get("achievements", []))
        except (OSError, ValueError, AttributeError):
            current = False
        xex = Path(self.info["game"]) / "default.xex"
        if current or not xex.is_file():
            return
        result = {}

        def work():
            try:
                result["path"] = xex_achievements.export(xex, user_data_dir(self.info))
            except Exception as e:
                result["error"] = e
            result["done"] = True

        threading.Thread(target=work, daemon=True).start()
        self.after(300, self._poll_achievements, result, 100)

    def _poll_achievements(self, result, tries):
        try:
            if not self.winfo_exists():
                return
            if not result.get("done"):
                if tries > 0:
                    self.after(300, self._poll_achievements, result, tries - 1)
                return
            if result.get("path"):
                self.refresh_achievements()
        except tk.TclError:
            pass

    def check_updates(self, manual):
        result = {}
        threading.Thread(target=lambda: result.update(found=latest_release(), done=True), daemon=True).start()
        if manual:
            self.status.set(tr("Checking for updates..."))
        self.after(300, self._poll_update, result, manual, 40)

    def _poll_update(self, result, manual, tries):
        try:
            if not self.winfo_exists():
                return
            if not result.get("done"):
                if tries > 0:
                    self.after(300, self._poll_update, result, manual, tries - 1)
                elif manual:
                    self.status.set(tr("Couldn't reach GitHub to check for updates."))
                return
            found = result.get("found")
            if found and version_key(found[0]) > version_key(VERSION):
                self._show_update(*found)
                if manual:
                    self.status.set(tr("Version {version} is out: \"Download and update\" above.",
                                       version=found[0].lstrip('vV')))
            elif manual:
                self.status.set(tr("You have the latest version ({version}).", version=VERSION) if found
                                else tr("Couldn't reach GitHub to check for updates."))
        except tk.TclError:
            pass

    def _show_update(self, tag, url, exe_url=None):
        if self._update_shown:
            return
        self._update_shown = True
        version = tag.lstrip("vV")
        tk.Label(self.update_line, text=tr("Update available: {version} (you have {current}).", version=version,
                                           current=VERSION),
                 font=("Segoe UI", 10, "bold"), fg=ACCENT_HOVER, bg=BG).pack(side="left")
        if exe_url:
            tk.Button(self.update_line, text=tr("Download and update"), font=("Segoe UI", 10, "bold"), bd=0, padx=8,
                      command=lambda: self.download_update(version, exe_url)).pack(side="left", padx=10)
        self._link(self.update_line, tr("What's new"), lambda: webbrowser.open(url)).pack(side="left")

    def download_update(self, version, exe_url):
        dest = LAUNCHER_HOME / "updates" / (f"EatLead-{version}.exe" if IS_WINDOWS else f"EatLead-{version}")
        state = {"frac": None, "done": False, "error": None}

        def work():
            try:
                download_file(exe_url, dest, lambda f: state.update(frac=f))
            except Exception as e:
                state["error"] = e
            state["done"] = True

        def poll():
            try:
                if not self.winfo_exists():
                    return
            except tk.TclError:
                return
            if not state["done"]:
                f = state["frac"]
                self.status.set(tr("Downloading {version}...", version=version) +
                                (f" {int(f * 100)}%" if f is not None else ""))
                self.after(250, poll)
                return
            if state["error"]:
                self.status.set(tr("Download failed ({error}). Use \"What's new\" to download it yourself.",
                                   error=state['error']))
                return
            self.status.set(tr("Downloaded {version} to {folder}.", version=version, folder=dest.parent))
            if messagebox.askyesno(tr("Update"), tr("{version} is downloaded.\n\nStart it now? This launcher closes, "
                                                    "and the new one asks you to reinstall the game (pick your disc "
                                                    "image) so the game is rebuilt with the update.",
                                                    version=version)):
                try:
                    if not IS_WINDOWS:
                        dest.chmod(0o755)
                    start_game([str(dest)], dest.parent)
                except OSError as e:
                    messagebox.showerror(tr("Update"), tr("Couldn't start {file}: {error}", file=dest, error=e))
                    return
                self.winfo_toplevel().destroy()

        threading.Thread(target=work, daemon=True).start()
        self.status.set(tr("Downloading {version}...", version=version))
        self.after(250, poll)

    def open_logs(self):
        folder = logs_dir(self.info)
        try:
            open_path(str(folder))
        except OSError as e:
            messagebox.showerror(tr("Open logs"), tr("Couldn't open {folder}: {error}", folder=folder, error=e))

    def open_saves(self):
        folder = user_data_dir(self.info)
        try:
            folder.mkdir(parents=True, exist_ok=True)
            open_path(str(folder))
        except OSError as e:
            messagebox.showerror(tr("Saves"), tr("Couldn't open {folder}: {error}", folder=folder, error=e))

    def backup_saves(self):
        try:
            out = backup_saves(self.info)
        except (OSError, zipfile.BadZipFile) as e:
            messagebox.showerror(tr("Back up saves"), tr("Couldn't back up the saves: {error}", error=e))
            return
        messagebox.showinfo(tr("Back up saves"), tr("Saved {file} to {folder}.\n\nTo restore it, close the game and "
                                                    "unzip it into {saves folder}, replacing the files there.")
                            .replace("{file}", out.name).replace("{folder}", str(out.parent))
                            .replace("{saves folder}", str(out.parent.parent)))
        try:
            open_path(str(out.parent))
        except OSError:
            pass

    def refresh_saves(self):
        root = user_data_dir(self.info)
        self.saves_tree.delete(*self.saves_tree.get_children())
        self.save_paths = {}
        saves = list_saves(root)
        for i, save in enumerate(saves):
            iid = str(i)
            self.save_paths[iid] = save["path"]
            self.saves_tree.insert("", "end", iid=iid, values=(
                save["name"], self._date(time.localtime(save["modified"])) +
                time.strftime("  %H:%M", time.localtime(save["modified"])),
                tr("{n} KB", n=f"{save['size'] / 1024:.0f}"), save["path"].name))
        where = tr("Saves folder: {folder}", folder=root)
        count = (tr("{n} saved game. ", n=1) if len(saves) == 1 else tr("{n} saved games. ", n=len(saves))) if saves \
            else tr("No saved games yet. ")
        self.saves_label.configure(text=count + where + "\n" + tr("Double-click a save to open its folder."))

    @staticmethod
    def _date(t):
        months = tr("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec").split()
        return f"{t.tm_mday} {months[t.tm_mon - 1]} {t.tm_year}"

    def open_save_folder(self):
        sel = self.saves_tree.selection()
        if sel and sel[0] in self.save_paths:
            try:
                open_path(str(self.save_paths[sel[0]]))
            except OSError as e:
                messagebox.showerror(tr("Saves"), tr("Couldn't open the folder: {error}", error=e))

    def refresh_achievements(self):
        box = self.achievements_box
        for child in box.winfo_children():
            child.destroy()
        try:
            items = load_achievements(self.info, LANGUAGES.get(self.vars["language"].get(), 1))
        except (OSError, ValueError, KeyError) as e:
            tk.Label(box, text=tr("Couldn't read the achievements: {error}", error=e), font=("Segoe UI", 10), fg=FG,
                     bg=PANEL).pack(anchor="w")
            return
        if not items:
            tk.Label(box, text=tr("Start the game once (to the title screen) and its achievements appear here."),
                     font=("Segoe UI", 10), fg=FG, bg=PANEL).pack(anchor="w")
            return
        got = [a for a in items if a["unlocked"]]
        score = sum(int(a["gamerscore"]) for a in got)
        total = sum(int(a["gamerscore"]) for a in items)
        tk.Label(box, text=tr("{got} of {total} unlocked    {score} of {max} G", got=len(got), total=len(items),
                              score=score, max=total), font=("Segoe UI", 11, "bold"),
                 fg=FG, bg=PANEL, anchor="w").pack(fill="x", pady=(0, 8))
        outer = tk.Frame(box, bg=PANEL)
        outer.pack(fill="both", expand=True)
        canvas = tk.Canvas(outer, bg=PANEL, highlightthickness=0)
        bar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        rows = tk.Frame(canvas, bg=PANEL)
        rows.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        window = canvas.create_window((0, 0), window=rows, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window, width=e.width))
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        scroll = lambda e: canvas.yview_scroll(-1 * (e.delta // 120), "units")
        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", scroll))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))
        self.achievement_images = []
        items = sorted(got, key=lambda a: time.mktime(a["unlocked"]), reverse=True) + \
            [a for a in items if not a["unlocked"]]
        for a in items:
            bg = BG if a["unlocked"] else PANEL
            row = tk.Frame(rows, bg=bg, padx=8, pady=6)
            row.pack(fill="x", pady=2)
            icon = None
            if a.get("icon_path") and a["icon_path"].is_file():
                try:
                    icon = tk.PhotoImage(file=str(a["icon_path"]))
                    if icon.width() >= 64:
                        icon = icon.subsample(max(1, icon.width() // 48))
                    self.achievement_images.append(icon)
                except tk.TclError:
                    icon = None
            holder = tk.Frame(row, bg=bg, width=48, height=48)
            holder.grid(row=0, column=0, rowspan=2, padx=(0, 10))
            holder.grid_propagate(False)
            if icon:
                tk.Label(holder, image=icon, bg=bg).place(relx=0.5, rely=0.5, anchor="center")
            dim = not a["unlocked"]
            tk.Label(row, text=a["name"], font=("Segoe UI", 10, "bold"), fg=DIM if dim else FG, bg=bg,
                     anchor="w").grid(row=0, column=1, sticky="w")
            desc = a["description"] if a["unlocked"] or not a.get("locked_description") else a["locked_description"]
            tk.Label(row, text=desc, font=("Segoe UI", 9), fg=DIM, bg=bg, anchor="w", justify="left",
                     wraplength=420).grid(row=1, column=1, sticky="w")
            when = tr("Unlocked {date}", date=self._date(a["unlocked"])) if a["unlocked"] else tr("Locked")
            tk.Label(row, text=f"{a['gamerscore']} G", font=("Segoe UI", 10, "bold"),
                     fg=ACCENT_HOVER if a["unlocked"] else DIM, bg=bg).grid(row=0, column=2, sticky="e", padx=(10, 0))
            tk.Label(row, text=when, font=("Segoe UI", 8), fg=DIM, bg=bg).grid(row=1, column=2, sticky="e", padx=(10, 0))
            row.columnconfigure(1, weight=1)

    def crash_report(self):
        try:
            out = save_crash_report(self.info)
        except OSError as e:
            messagebox.showerror(tr("Crash report"), tr("Couldn't save the report: {error}", error=e))
            return
        messagebox.showinfo(tr("Crash report"), tr("Saved {file} to {folder}.\n\nAttach it when you report a problem. "
                                                   "It contains the game log, your launcher settings and any crash "
                                                   "dump (no game files).", file=out.name, folder=out.parent))

    def save(self):
        """Saves the settings without starting the game (Play saves them too)."""
        save_settings(self.collect())
        self.saved = self._snapshot()
        self.status.set(tr("Settings saved."))

    def _snapshot(self) -> str:
        return json.dumps({k: v for k, v in self.collect().items() if k != "tab"}, sort_keys=True, default=str)

    def unsaved(self) -> bool:
        return self._snapshot() != getattr(self, "saved", None)

    def confirm_close(self) -> bool:
        if not self.unsaved():
            return True
        answer = messagebox.askyesnocancel(tr("Quit"), tr("Save your changed settings before quitting?"))
        if answer is None:
            return False
        if answer:
            self.save()
        return True

    def quit_launcher(self):
        if self.confirm_close():
            self.winfo_toplevel().destroy()

    def play(self):
        if self.needs_rebuild and not messagebox.askyesno(
                tr("Play"), tr("The game hasn't been rebuilt for {version} yet, so this version's changes aren't "
                               "in it, and its new settings may not work.\n\nPlay anyway? (Reinstall now to rebuild "
                               "it.)", version=VERSION)):
            return
        if self.exe_mismatch and not messagebox.askyesno(
                tr("Play"), tr("eatlead.exe isn't the game this install built, so settings and fixes may not "
                               "match.\n\nPlay anyway? (Reinstall now to rebuild it.)")):
            return
        s = self.collect()
        save_settings(s)
        self.saved = self._snapshot()
        exe, game = Path(self.info["exe"]), Path(self.info["game"])
        if not any(exe.parent.glob("rexgpu-native*.dll" if IS_WINDOWS else "librexgpu-native*.so")):
            messagebox.showerror(tr("Play"), tr("The native renderer (rexgpu-native) isn't next to eatlead.exe. "
                                                "Reinstall to rebuild the game."))
            return
        log = logs_dir(self.info) / "game.log"
        rotate_game_log(log)
        screen = (self.winfo_screenwidth(), self.winfo_screenheight())
        wanted = game_cvars(s, screen)
        force = set(wanted) if FORCE_ALL["on"] else touched_cvars(TOUCHED)
        try:
            s["toml_written"], kept, defaulted = sync_game_toml(exe.parent / "eatlead.toml", wanted,
                                                                s.get("toml_written") or {}, force)
        except OSError as e:
            messagebox.showerror(tr("Play"), tr("Couldn't write the game's settings file, eatlead.toml ({error}). Is "
                                                "the game already running?", error=e))
            return
        TOUCHED.clear()
        FORCE_ALL["on"] = False
        save_settings(s)
        self.saved = self._snapshot()
        self.refresh_overrides()
        args = [str(exe), "--game_data_root", str(game)] + game_args(s, screen) + ["--log_file", str(log)]
        try:
            # The working folder is the exe's: the renderer finds its images there (hints\, prompts\).
            start_game(args, exe.parent, game_env(s))
        except OSError as e:
            messagebox.showerror(tr("Play"), tr("Couldn't start the game: {error}", error=e))
            return
        self.status.set(tr("Game started.") + (" " + tr("From eatlead.toml: {names}", names=", ".join(kept))
                                                if kept else "")
                        + (" " + tr("{count} at the game's defaults (left out of eatlead.toml).", count=len(defaulted))
                           if defaulted else ""))
        if s["close_on_play"]:
            self.after(800, self.winfo_toplevel().destroy)


class Launcher:
    def __init__(self):
        self.root = make_root(APP_NAME)
        height = min(720, self.root.winfo_screenheight() - 80)
        self.root.geometry(f"980x{height}")
        self.root.minsize(900, 640)
        self.view = None
        s = load_settings()
        launcher_text.set_language(launcher_text.resolve(s.get("launcher_language", "same"),
                                                         s.get("language") if load_install() else None))
        info = load_install()
        if info:
            self.show_settings(info)
        else:
            self.show_install(first_time=True)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _swap(self, view):
        if self.view:
            self.view.destroy()
        self.view = view
        view.pack(fill="both", expand=True)

    def show_settings(self, info, settings=None, saved=None):
        self._swap(SettingsView(self.root, info, on_reinstall=lambda: self.show_install(), on_locate=self.locate,
                                on_language=lambda s, done: self._relabel(info, s, done), settings=settings,
                                saved=saved))

    def _relabel(self, info, s, saved):
        launcher_text.set_language(launcher_text.resolve(s.get("launcher_language", "same"), s.get("language")))
        self.show_settings(info, settings=s, saved=saved)

    def show_install(self, first_time=False, iso="", folder=None):
        info = load_install()
        default = Path(info["root"]) if info and info.get("root") else None
        back = None if first_time else (lambda: self.show_settings(load_install()))
        view = InstallView(self.root, on_installed=self.installed, on_back=back, default_dir=default,
                           on_language=lambda choice, iso, folder: self._relabel_install(first_time, choice, iso,
                                                                                         folder),
                           language_choice=load_settings().get("launcher_language", "same"), iso=iso)
        if folder:
            view.dir_var.set(folder)
        if first_time:
            link_button(view, tr("Already installed? Locate eatlead.exe..."), self.locate
                        ).pack(anchor="w", padx=28, pady=(8, 0))
        self._swap(view)

    def _relabel_install(self, first_time, choice, iso, folder):
        s = load_settings()
        s["launcher_language"] = choice
        try:
            save_settings(s)
        except OSError:
            pass
        info = load_install()
        launcher_text.set_language(launcher_text.resolve(choice, s.get("language") if info else None))
        self.show_install(first_time, iso=iso, folder=folder)

    def installed(self, exe, game, root):
        self.show_settings(save_install(exe, game, root))

    def locate(self):
        exe = filedialog.askopenfilename(title=tr("Locate eatlead.exe"),
                                         filetypes=[("eatlead.exe", "eatlead.exe"), (tr("Programs"), "*.exe")]
                                         if IS_WINDOWS else [(EXE_NAME, EXE_NAME), (tr("All files"), "*")])
        if not exe:
            return
        game = filedialog.askdirectory(title=tr("Choose the extracted game folder (the one with default.xex)"))
        if not game:
            return
        if not (Path(game) / "default.xex").is_file():
            messagebox.showerror(tr("Locate"), tr("That folder doesn't contain default.xex."))
            return
        self.show_settings(save_install(exe, game))

    def on_close(self):
        if isinstance(self.view, SettingsView) and not self.view.confirm_close():
            return
        if isinstance(self.view, InstallView) and self.view.busy():
            if not messagebox.askyesno(tr("Install running"), tr("An install is still running. Quit anyway?\nRunning "
                                                                 "the launcher again will pick up where it left off.")):
                return
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    Launcher().run()
