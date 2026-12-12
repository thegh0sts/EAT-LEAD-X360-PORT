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
from tkinter import font as tkfont

import launcher_text
import xex_achievements
from launcher_text import tr, tr_label
from eatlead_installer import (ACCENT, ACCENT_HOVER, APP_NAME, BG, DIM, EDGE, EXE_NAME, FG, HEAD_FONT,
                               IS_WINDOWS, KNOB, LAUNCHER_HOME, ON_ACCENT, ON_GROUND, ON_GROUND_DIM, PANEL, TAB_OFF,
                               TAB_OFF_HOVER, TRACK_OFF, TROUGH, UNLIT, UNLIT_HOVER, WARN, GroundBar, InstallView,
                               PosterHeader, SlimScrollbar, data_home, desktop_dir, flat_button, ground_button,
                               install_info_path, make_root, open_path, start_game)

VERSION = "0.2.1"
# The last launcher version that changed the game itself: installs built before it are asked to rebuild.
GAME_VERSION = "0.2.1"
RELEASES_API = "https://api.github.com/repos/thegh0sts/EAT-LEAD-X360-PORT/releases/latest"
RELEASES_URL = "https://github.com/thegh0sts/EAT-LEAD-X360-PORT/releases/latest"
SETTINGS_PATH = LAUNCHER_HOME / "settings.json"
# Colours: the theme in eatlead_installer.py (from the "Eat Lead Recomp" artwork).

TABS = ("Game setup", "Display", "Graphics", "Audio", "Controls", "Saves", "Achievements", "Credits")
# The game's languages (Games\<lang> on the disc) -> XLanguage ids (--user_language).
LANGUAGES = {"English": 1, "German": 3, "French": 4, "Spanish": 5, "Italian": 6}


def game_language():
    """The game's language: Windows' display language when the disc has it, else English (no launcher setting since
    12 Dec, user: as the console followed its dashboard's language)."""
    code = launcher_text.system_language()
    for name, c in launcher_text.GAME_LANGUAGE_CODE.items():
        if c == code and name in LANGUAGES:
            return name
    return "English"


# Display mode, one selector (from WWOF, 12 Dec; a Fullscreen switch until then): Fullscreen switches the display
# itself to the output resolution (the SDK's fullscreen_exclusive); Borderless covers the screen with a window at the
# desktop's own display mode (fast Alt+Tab; what "Fullscreen" was until 12 Dec); Windowed is a window sized to the
# output resolution (shrunk to fit the screen).
DISPLAY_MODES = ["Fullscreen", "Borderless", "Windowed"]
# How the picture is scaled to the window (the runtime presenter's --present_effect): AMD FidelityFX FSR 1 (EASU
# upscaling + RCAS sharpening) or CAS (sharpening). Spatial only: FSR 2/3 need motion vectors, which the native
# renderer doesn't make. FSR 1 and CAS don't need the FidelityFX DLL (SDK patch 0018 delay-loads it for FSR 2/3).
UPSCALING = ["Bilinear (original)", "AMD FSR 1", "AMD CAS (sharpen only)"]
UPSCALING_EFFECT = {UPSCALING[1]: "fsr", UPSCALING[2]: "cas"}
# Speaker setup, dialogue boost and mute in the background (src/audio_options.cpp, from WWOF / 007, 12 Dec): Auto as
# Windows' speaker setup, else the SDK's stereo fold (tools/sdk-patches/0023); Headphones with the rear channels
# quieter.
SPEAKERS = ["Auto", "Stereo", "Headphones"]
SPEAKERS_CVAR = {"Auto": "auto", "Stereo": "stereo", "Headphones": "headphones"}


def monitor_count():
    """How many screens Windows has (SM_CMONITORS); 1 elsewhere or if it can't tell."""
    try:
        import ctypes
        return max(1, int(ctypes.windll.user32.GetSystemMetrics(80)))
    except (AttributeError, OSError, ValueError):
        return 1


_GPUS = None


def vulkan_gpus():
    """The graphics cards' names in Vulkan's order: the SDK's vulkan_device index is a position in this list. Asked
    of the Vulkan loader (vulkan-1.dll / libvulkan.so.1) through ctypes, once; [] if there's no Vulkan. (WWOF's.)"""
    global _GPUS
    if _GPUS is not None:
        return _GPUS
    _GPUS = []
    try:
        import ctypes

        class InstanceInfo(ctypes.Structure):  # VkInstanceCreateInfo
            _fields_ = [("sType", ctypes.c_int), ("pNext", ctypes.c_void_p), ("flags", ctypes.c_uint32),
                        ("pApplicationInfo", ctypes.c_void_p), ("enabledLayerCount", ctypes.c_uint32),
                        ("ppEnabledLayerNames", ctypes.c_void_p), ("enabledExtensionCount", ctypes.c_uint32),
                        ("ppEnabledExtensionNames", ctypes.c_void_p)]
        vk = ctypes.WinDLL("vulkan-1.dll") if IS_WINDOWS else ctypes.CDLL("libvulkan.so.1")
        vk.vkCreateInstance.restype = ctypes.c_int
        vk.vkCreateInstance.argtypes = [ctypes.POINTER(InstanceInfo), ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
        vk.vkEnumeratePhysicalDevices.restype = ctypes.c_int
        vk.vkEnumeratePhysicalDevices.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p]
        vk.vkGetPhysicalDeviceProperties.restype = None
        vk.vkGetPhysicalDeviceProperties.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        vk.vkDestroyInstance.restype = None
        vk.vkDestroyInstance.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        info = InstanceInfo(sType=1)  # VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, no application info or extensions
        instance = ctypes.c_void_p()
        if vk.vkCreateInstance(ctypes.byref(info), None, ctypes.byref(instance)) != 0:
            return _GPUS
        try:
            count = ctypes.c_uint32(0)
            vk.vkEnumeratePhysicalDevices(instance, ctypes.byref(count), None)
            devices = (ctypes.c_void_p * count.value)()
            vk.vkEnumeratePhysicalDevices(instance, ctypes.byref(count), devices)
            for i in range(count.value):
                props = ctypes.create_string_buffer(4096)  # VkPhysicalDeviceProperties is 824 bytes
                vk.vkGetPhysicalDeviceProperties(devices[i], props)
                # deviceName: char[256] after apiVersion, driverVersion, vendorID, deviceID, deviceType.
                _GPUS.append(props.raw[20:276].split(b"\0", 1)[0].decode("utf-8", "replace").strip())
        finally:
            vk.vkDestroyInstance(instance, None)
    except (OSError, AttributeError, ValueError, TypeError):
        pass
    return _GPUS


def gpu_index(name):
    """The vulkan_device for a card saved by name (names survive a card being added or removed; indices don't):
    -1 (the SDK's pick: a dedicated card first) for Auto or a card that isn't there now."""
    gpus = vulkan_gpus() if name and name != "Auto" else []
    return gpus.index(name) if name in gpus else -1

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
# (native patch 0093, BOTS_GFX_RECORD_THREAD), 3 = plus the texture worker (native patch 0099, BOTS_GFX_WORKER), 4 =
# plus the upload worker (native patch 0103, BOTS_GFX_UPLOAD_WORKER; from WWOF, 12 Dec). Each includes the ones before
# it. Auto (default) picks by the PC's logical processors: the game itself keeps several busy.
RENDER_THREADS = ["Auto", "1 (original)", "2", "3", "4"]
# Audio buffer: how many of the game's audio frames (256 samples, 5.3 ms) the runtime queues ahead of the sound
# device (audio_maxqframes, 4-64; the runtime's default 8). More rides out CPU hitches that otherwise run the queue
# dry (crackling, gaps: "SDLCallback: no frames queued" in the log), at the cost of a little delay. (From Bourne.)
AUDIO_BUFFER = ["Normal", "Large", "Largest"]
# Field of view (Display tab, src/fov.cpp): the game cameras' angle times fov_scale; aiming zooms keep their
# proportion. The game's own angle is across the screen's width (75 degrees is its built-in fallback).
FOV = ["Original", "+10%", "+20%", "+30%", "+40%"]
FOV_SCALE = {"Original": 1.0, "+10%": 1.1, "+20%": 1.2, "+30%": 1.3, "+40%": 1.4}
# Aiming zoom (Display tab, src/fov.cpp aim_zoom): how strongly the game's scripted zoom-ins (aiming included)
# narrow the view, as a share of the game's own magnification. Off = no zoom.
AIM_ZOOM = ["Off", "Half", "Original", "Stronger"]
AIM_ZOOM_VALUE = {"Off": 0.0, "Half": 0.5, "Original": 1.0, "Stronger": 1.5}
AUDIO_FRAMES = {"Normal": 8, "Large": 16, "Largest": 32}


def auto_render_threads():
    n = os.cpu_count() or 4
    return 4 if n >= 12 else 3 if n >= 8 else 2 if n >= 4 else 1


def render_thread_count(value):
    if value == "Auto" or value not in RENDER_THREADS:
        return auto_render_threads()
    return 1 if value == RENDER_THREADS[1] else int(value)
PAD_PROMPTS_FLAG = {"Auto": "auto", "PlayStation only": "playstation", "Xbox only": "xbox"}

DEFAULTS = {
    "display_mode": "Borderless",  # what the Fullscreen switch did until 12 Dec
    "monitor": "0",   # the SDK's monitor, as text (a choice's value): "0" the main screen, "2" the second...
    "gpu": "Auto",    # a card's name from vulkan_gpus(), or Auto
    "upscaling": UPSCALING[0],
    "speakers": "Auto",
    "dialogue_boost": False,
    "background_mute": True,
    "resolution": "1080p",
    "render_scale": SCALES[2],  # 2x
    "aa": "FXAA",
    "texture_filtering": "Anisotropic 16x",
    "render_threads": "Auto",
    "audio_buffer": "Normal",
    "brightness": 100,
    "fps": "60",
    "fov": "Original",
    "aim_zoom": "Original",
    "fps_counter": "Off",
    "hide_achievements": False,
    "deadzone": 0,
    "vibration_strength": 100,
    "pad_prompts": "Auto",
    "close_on_play": True,
    # The renderer's status lines every 10 seconds instead of every minute (BOTS_GFX_STATS_FRAMES).
    "detailed_logs": False,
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
        saved = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        s.update(saved)
        if "display_mode" not in saved:  # before 12 Dec: a Fullscreen switch (on = borderless)
            s["display_mode"] = "Windowed" if saved.get("fullscreen") is False else "Borderless"
    except (OSError, ValueError, AttributeError):
        pass
    for old in ("fullscreen", "language", "launcher_language"):  # settings the launcher no longer has (12 Dec)
        s.pop(old, None)
    for key, values in (("resolution", RESOLUTIONS), ("render_scale", SCALES), ("aa", AA),
                        ("texture_filtering", TEXTURE_FILTERING), ("fps", FPS), ("fps_counter", FPS_COUNTER),
                        ("pad_prompts", PAD_PROMPTS), ("display_mode", DISPLAY_MODES), ("upscaling", UPSCALING),
                        ("speakers", SPEAKERS),
                        ("render_threads", RENDER_THREADS), ("audio_buffer", AUDIO_BUFFER), ("fov", FOV),
                        ("aim_zoom", AIM_ZOOM)):
        if s.get(key) not in values:
            s[key] = DEFAULTS[key]
    if not isinstance(s.get("gpu"), str):
        s["gpu"] = "Auto"
    for key, lo, hi in (("brightness", 50, 200), ("deadzone", 0, 40), ("vibration_strength", 0, 100),
                        ("monitor", 0, 16)):
        try:
            s[key] = min(hi, max(lo, int(s[key])))
        except (TypeError, ValueError):
            s[key] = DEFAULTS[key]
    s["monitor"] = str(s["monitor"])  # a choice: compared as text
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
    full = s.get("display_mode") != "Windowed"
    c["fullscreen"] = full
    # --resolution (a preset) also sizes the window: used full screen only; otherwise the game's output size and
    # the window size are set separately.
    c["resolution"] = RES_FLAG[s["resolution"]] if full and s["resolution"] in RES_FLAG else ""
    if not full and s["resolution"] in RES_SIZE:
        c["video_mode_width"], c["video_mode_height"] = RES_SIZE[s["resolution"]]
    else:
        c["video_mode_width"], c["video_mode_height"] = 1280, 720  # the runtime's defaults
    c["window_width"], c["window_height"] = (0, 0) if full else window_size(s, screen)
    # The SDK's own display settings (from WWOF, 12 Dec): exclusive fullscreen, the screen, the graphics card.
    c["fullscreen_exclusive"] = s.get("display_mode") == "Fullscreen"
    c["monitor"] = int(s.get("monitor", 0))
    c["vulkan_device"] = gpu_index(s.get("gpu"))
    # FSR / CAS: the Windows SDK only (the Linux one is built without FidelityFX).
    c["present_effect"] = UPSCALING_EFFECT.get(s.get("upscaling"), "bilinear") if IS_WINDOWS else "bilinear"
    # The guest vblank imitation off: eatlead.exe's own limiter holds the frame rate (src/frame_pacing.cpp),
    # and at 60 the engine's own 60 FPS step is switched on (src/fps_unlock.cpp).
    c["vsync"] = False
    c["frame_rate"] = FPS_RATE[s["fps"]]
    c["fov_scale"] = FOV_SCALE.get(s.get("fov"), 1.0)
    c["aim_zoom"] = AIM_ZOOM_VALUE.get(s.get("aim_zoom"), 1.0)
    counter = s.get("fps_counter", "Off")
    c["show_fps"] = counter != "Off"
    c["show_fps_detail"] = counter.startswith("Detailed")
    c["achievement_popups"] = not s.get("hide_achievements")
    c["brightness"] = int(s.get("brightness", 100)) / 100  # the native renderer's last pass
    c["user_language"] = LANGUAGES[game_language()]
    c["audio_maxqframes"] = AUDIO_FRAMES.get(s.get("audio_buffer"), 8)
    c["speakers"] = SPEAKERS_CVAR.get(s.get("speakers"), "auto")
    c["dialogue_boost"] = bool(s.get("dialogue_boost"))
    c["background_mute"] = bool(s.get("background_mute", True))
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
_DISPLAY_CVARS = ("fullscreen", "resolution", "video_mode_width", "video_mode_height", "window_width", "window_height",
                  "fullscreen_exclusive")
LAUNCHER_CVARS = {
    "display_mode": _DISPLAY_CVARS,
    "resolution": _DISPLAY_CVARS,
    "monitor": ("monitor",),
    "gpu": ("vulkan_device",),
    "upscaling": ("present_effect",),
    "speakers": ("speakers",),
    "dialogue_boost": ("dialogue_boost",),
    "background_mute": ("background_mute",),
    "fps": ("frame_rate",),
    "fov": ("fov_scale",),
    "aim_zoom": ("aim_zoom",),
    "fps_counter": ("show_fps", "show_fps_detail"),
    "hide_achievements": ("achievement_popups",),
    "brightness": ("brightness",),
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
    env["BOTS_GFX_UPLOAD_WORKER"] = "1" if threads >= 4 else "0"
    # The renderer's status lines (native-plugin/patches/0122): every 600 frames (10 s at 60 FPS) with Detailed
    # logs, else every 3600 (a minute). They were most of a long session's log.
    env["BOTS_GFX_STATS_FRAMES"] = "600" if s.get("detailed_logs") else "3600"
    return env


# --------------------------------------------------------------------------
# UI
# --------------------------------------------------------------------------

def link_button(parent, text, cmd):
    """A small copper button: the launcher's secondary actions (Website, ...)."""
    return tk.Button(parent, text=text, command=cmd, font=("Segoe UI", 9), fg=ON_ACCENT, bg=ACCENT,
                     activebackground=ACCENT_HOVER, activeforeground=ON_ACCENT, bd=0, padx=10, pady=3, cursor="hand2")


def text_link(parent, text, cmd, bg=PANEL, font=("Segoe UI", 9, "underline")):
    """A link in the text: light copper, underlined, the hand cursor."""
    label = tk.Label(parent, text=text, font=font, fg=ACCENT_HOVER, bg=bg, cursor="hand2")
    label.bind("<Button-1>", lambda _e: cmd())
    return label


# The layout is the WWOF launcher's (user, 12 Dec; itself 007's 0.3.0): the artwork across the top with PLAY in it,
# a row of tabs above a lighter card, each page in two columns of groups (names right-aligned in capitals, copper
# group headings, the control beside each name), the descriptions in one line at the bottom of the page for the
# setting under the mouse, and the buttons on the ground at the bottom.

class RoundedTab(tk.Canvas):
    """A tab in the row above the page: its name on a shape with the top corners rounded and the bottom square, so
    the open tab joins the page under it. Drawn on a canvas (a tk.Button can't round its corners); redrawn when it's
    opened or closed. As wide as its name. Names in capitals, in HEAD_FONT; the open one in copper."""

    RADIUS = 8

    def __init__(self, parent, text, command, font=(HEAD_FONT, 13), padx=14, pady=5):
        self.font = tkfont.Font(parent, font=font)
        text = text.upper()
        height = self.font.metrics("linespace") + 2 * pady
        width = self.font.measure(text) + 2 * padx
        super().__init__(parent, height=height, width=width, bg=BG, highlightthickness=0, bd=0, cursor="hand2")
        self.text, self.padx, self.command = text, padx, command
        self.on, self.hover = False, False
        self.bind("<Configure>", lambda _e: self.draw())
        self.bind("<Enter>", lambda _e: self._set_hover(True))
        self.bind("<Leave>", lambda _e: self._set_hover(False))
        self.bind("<Button-1>", lambda _e: self.command())

    def _set_hover(self, hover):
        self.hover = hover
        self.draw()

    def set_open(self, on):
        self.on = on
        self.draw()

    def draw(self):
        self.delete("all")
        w, h, r = self.winfo_width(), int(self["height"]), self.RADIUS
        if w <= 1:
            return
        # Every tab a shape: the open one in the card's colour, joined to it; the others a shade off the
        # background, stopping short of the card.
        fill = PANEL if self.on else (TAB_OFF_HOVER if self.hover else TAB_OFF)
        bottom = h if self.on else h - 4
        d = 2 * r
        self.create_oval(0, 0, d, d, fill=fill, outline=fill)
        self.create_oval(w - d - 1, 0, w - 1, d, fill=fill, outline=fill)
        self.create_rectangle(r, 0, w - r - 1, r, fill=fill, outline=fill)
        self.create_rectangle(0, r, w, bottom, fill=fill, outline=fill)
        if self.on:  # the logo's copper rule along the open tab's top
            self.create_rectangle(r, 0, w - r - 1, 1, fill=ACCENT, outline=ACCENT)
        colour = ACCENT if self.on else (FG if self.hover else DIM)
        self.create_text(w // 2, bottom // 2 + (0 if self.on else 2), text=self.text, anchor="center",
                         font=self.font, fill=colour)


def wrapping(label):
    """Wrap the label's text at whatever width its grid cell gives it, so long lines go on to the next line instead
    of widening the column."""
    label.configure(anchor="w", justify="left", wraplength=470)
    label.bind("<Configure>", lambda e: label.configure(wraplength=max(120, e.width - 2)))
    return label


# Each column of a page is a grid of name (right-aligned, capitals) and control; the descriptions go in one line at
# the bottom of the page, for the setting the mouse is over or that has the keyboard (compact boxes, made by
# SettingsView._page).
LABEL_WIDTH = 150


def compact(box):
    return getattr(box, "compact", False)


def make_compact(box, hint):
    """box laid out as one column of a page: hint(name, text) shows a description at the bottom."""
    box.compact = True
    box.hint = hint
    box.columnconfigure(0, minsize=LABEL_WIDTH + 14, weight=0)
    box.columnconfigure(1, weight=1)
    return box


def bind_hint(widget, show):
    """show() when the mouse goes over widget or anything in it, or one of them gets the keyboard."""
    widget.bind("<Enter>", lambda _e: show(), add="+")
    widget.bind("<FocusIn>", lambda _e: show(), add="+")
    for child in widget.winfo_children():
        bind_hint(child, show)


def note(box, row, text):
    """The explanation of the setting in the row above (row - 1): it becomes that row's description in the page's
    bottom line, shown while the mouse is over the setting. One with no row above (a page's opening remark) stays on
    the page, in light copper across the column."""
    targets = box.grid_slaves(row=row - 1) if row > 0 else []
    if targets:
        names = getattr(box, "setting_names", {})
        above = [r for r in names if r <= row - 1]
        name = names[max(above)] if above else ""  # a row of buttons takes the setting above's name
        for widget in targets:
            bind_hint(widget, lambda n=name, t=tr(text): box.hint(n, t))
        return None
    label = wrapping(tk.Label(box, text=tr(text), font=("Segoe UI", 9, "bold"), fg=ACCENT_HOVER, bg=PANEL))
    label.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(0, 8))
    return label


def remark(box, row, text):
    """Text on the page itself, across a column (not a description in the bottom line)."""
    label = wrapping(tk.Label(box, text=tr(text), font=("Segoe UI", 9), fg=DIM, bg=PANEL))
    label.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(8, 0))
    return label


def setting_name(box, row, text):
    """A setting's name, right-aligned against its control, in capitals, in a cell of its own (where a "set in
    eatlead.toml" note goes under it)."""
    if not hasattr(box, "setting_cells"):
        box.setting_cells = {}
        box.setting_names = {}
    cell = tk.Frame(box, bg=PANEL)
    box.setting_cells[row] = cell
    box.setting_names[row] = tr(text)
    cell.grid(row=row, column=0, sticky="e", pady=4, padx=(0, 14))
    label = tk.Label(cell, text=tr(text).upper(), font=("Segoe UI", 8, "bold"), fg=FG, bg=PANEL,
                     wraplength=LABEL_WIDTH, justify="right", anchor="e")
    label.pack(anchor="e")
    return label


def dropdown(parent, bg, labels, current, choose, width=None):
    """A drop-down in the toggle-button-group style: a dark field with a thin grey border, the chosen label and an
    arrow; a click opens the list. current() gives the chosen index, choose(i) picks one. Up/Down change it and
    Space/Return open the list when it has focus. width: in characters; without it the field takes the width its
    layout gives it. The returned frame's refresh() shows a change made elsewhere."""
    holder = tk.Frame(parent, bg=EDGE, padx=1, pady=1, highlightthickness=1, highlightbackground=bg,
                      highlightcolor=ACCENT_HOVER, takefocus=1)
    face = tk.Label(holder, font=("Segoe UI", 9), bg=UNLIT, fg=FG, anchor="w", padx=8, pady=2, cursor="hand2",
                    width=width or 1)
    arrow = tk.Label(holder, text="▾", font=("Segoe UI", 9), bg=UNLIT, fg=DIM, padx=8, pady=2, cursor="hand2")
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
        frame = tk.Frame(popup, bg=EDGE, padx=1, pady=1)
        frame.pack(fill="both", expand=True)
        rows, lit_row = [], [current()]

        def paint():
            for j, row in enumerate(rows):
                on = j == lit_row[0]
                row.config(bg=ACCENT if on else UNLIT, fg=ON_ACCENT if on else FG)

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
        w.bind("<Enter>", lambda _: (face.config(bg=UNLIT_HOVER), arrow.config(bg=UNLIT_HOVER)))
        w.bind("<Leave>", lambda _: (face.config(bg=UNLIT), arrow.config(bg=UNLIT)))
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



# Button texts for the settings shown as button groups: shorter than the saved values (which stay as they were,
# so existing settings keep working). Translated with tr_label.
CHOICE_LABELS = {
    "resolution": {RESOLUTIONS[0]: "720p", RESOLUTIONS[1]: "1080p", RESOLUTIONS[2]: "1440p", RESOLUTIONS[3]: "4K"},
    "render_scale": {SCALES[0]: "720p", SCALES[1]: "1080p", SCALES[2]: "1440p", SCALES[3]: "2160p"},
    "aa": {AA[0]: "Off", AA[1]: "SMAA", AA[2]: "FXAA"},
    "render_threads": {RENDER_THREADS[1]: "1"},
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
    ("AMD FidelityFX", "FSR 1 upscaling and CAS sharpening.", "https://gpuopen.com"),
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

        # The WWOF launcher's layout (user, 12 Dec): the artwork at the top, with the update notice, PLAY and the
        # launcher's version in the space at the right. No launcher language selector (user, 12 Dec 16:36: removed):
        # the launcher follows the game's language (Audio > Game language).
        head = self.head = PosterHeader(self, "L")
        head.pack(fill="x")
        self.head_top = 40
        # PLAY in the space at the right, the update notice just above it (its details on the Game setup tab), the
        # launcher's version under it.
        self.update_item = head.text_right(36, self.head_top - 2, text="", font=("Segoe UI", 8, "bold"),
                                           fill=ACCENT_HOVER)
        head.tag_bind(self.update_item, "<Button-1>", lambda _e: self.show_tab("Game setup"))
        head.tag_bind(self.update_item, "<Enter>", lambda _e: head.configure(cursor="hand2"))
        head.tag_bind(self.update_item, "<Leave>", lambda _e: head.configure(cursor=""))
        # Sized to the text (padx), not a fixed width: the translations are longer.
        play = tk.Button(head, text=tr("Play").upper(), command=self.play, font=(HEAD_FONT, 20), bg=ACCENT, padx=42,
                         fg=ON_ACCENT, activebackground=ACCENT_HOVER, activeforeground=ON_ACCENT, bd=0, pady=0,
                         cursor="hand2")
        head.put(play, 36, self.head_top + 14)
        head.update_idletasks()
        head.text_right(36, self.head_top + 22 + play.winfo_reqheight(),
                        text=tr("Launcher {version}", version=VERSION).upper(), font=("Segoe UI", 8), fill=DIM)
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

        body = tk.Frame(self, bg=BG)
        # The tabs in a row above the page.
        nav = tk.Frame(body, bg=BG)
        nav.pack(side="top", fill="x")
        self.pages_frame = tk.Frame(body, bg=PANEL)
        self.pages_frame.pack(side="top", fill="both", expand=True)
        self.pages, self.tab_buttons = {}, {}
        # All in one row at the window's width (904 px inside the margins): the longer translations get less space
        # around the names, then a smaller size.
        room = 900
        for size, padx in ((13, 16), (13, 11), (12, 8), (11, 6)):
            font = tkfont.Font(self, font=(HEAD_FONT, size))
            if sum(font.measure(tr(n).upper()) + 2 * padx + 2 for n in TABS) <= room:
                break
        for name in TABS:
            b = RoundedTab(nav, tr(name), lambda n=name: self.show_tab(n), font=(HEAD_FONT, size), padx=padx)
            b.pack(side="left", anchor="s", padx=(0, 2))
            self.tab_buttons[name] = b

        # Each page's box is its left column, box.right its right one; a note describes the row above it in the
        # page's bottom line.
        box = self._page("Game setup")  # "Game files" until 12 Dec (user renamed it)
        right = box.right
        self._subheading(box, 0, "Install")
        setting_name(box, 1, "Install location")
        tk.Label(box, text=str(info['game']), font=("Segoe UI", 9), fg=DIM, bg=PANEL, wraplength=230,
                 justify="left", anchor="w").grid(row=1, column=1, sticky="ew", pady=4)
        self._button_stack(box, 2, [(tr("Reinstall from a disc image..."), on_reinstall),
                                    (tr("Use a different install..."), on_locate)])
        self._subheading(box, 3, "Help")
        self._button_stack(box, 4, [(tr("Open logs"), self.open_logs), (tr("Save crash report"), self.crash_report)])
        note(box, 5, "If the game crashes or misbehaves: the logs show what happened, and a crash report gathers them "
                     "into one file to send with a bug report.")
        self._toggle(box, 6, "detailed_logs", "Detailed logs")
        note(box, 7, "The renderer's status lines every 10 seconds instead of every minute. Turn on when a developer "
                     "asks for logs. Each start begins a new log; the one before is kept as game.previous.log.")
        self._subheading(right, 0, "Game")
        # Achievement pop-ups here since 12 Dec (user; was Display > Overlays).
        self._toggle(right, 1, "hide_achievements", "Achievement pop-ups", invert=True)
        setting_name(right, 2, "Game settings file (eatlead.toml)")
        self._button_stack(right, 2, [(tr("Use the launcher's settings"), self.use_launcher_settings)])
        note(right, 3, "A setting changed in eatlead.toml or in the game's debug menu is kept until you change it "
                       "here; the setting shows a note while it is. This puts all of the launcher's settings back "
                       "into it at the next Play.")
        # Check for updates in a section of its own, with the version it would replace.
        self._subheading(right, 4, "Updates")
        tk.Label(right, text=tr("Launcher {version}", version=VERSION).upper(), font=("Segoe UI", 8, "bold"), fg=FG,
                 bg=PANEL).grid(row=5, column=0, sticky="e", padx=(0, 14), pady=4)
        self._button_stack(right, 5, [(tr("Check for updates"), lambda: self.check_updates(manual=True))])
        # An update's details: the new version, Download and update, What's new; the header's notice opens this tab.
        self.update_row = tk.Frame(right, bg=PANEL)
        self.update_row.grid(row=6, column=1, sticky="ew", pady=(2, 0))

        box = self._page("Display")
        right = box.right
        self._subheading(box, 0, "Window")
        # One selector for the display mode (from WWOF, 12 Dec; a Fullscreen switch until then), and the screen.
        self._choice(box, 1, "display_mode", "Display mode", DISPLAY_MODES)
        note(box, 2, "Fullscreen switches your screen to the output resolution: the screen may go black for a moment "
                     "at the start and on Alt+Tab. Borderless covers the screen and keeps your desktop's resolution: "
                     "quick to Alt+Tab out of. Windowed plays in a window the size of the output resolution.")
        row = 3
        screens = monitor_count()
        saved_screen = int(self.s.get("monitor", "0"))
        if screens > 1 or saved_screen > 1:
            values = ["0"] + [str(n) for n in range(2, max(screens, saved_screen) + 1)]
            labels = [tr("Main")] + [tr("Screen {n}", n=n) for n in values[1:]]
            self._choice(box, row, "monitor", "Screen", values, labels)
            note(box, row + 1, "The screen the game opens on, in Windows' order (Settings > System > Display "
                               "numbers them).")
            row += 2
        self._choice(box, row, "resolution", "Output resolution", RESOLUTIONS)
        note(box, row + 1, "The size of the picture on your screen.")
        self._subheading(box, row + 2, "Overlays")
        self._choice(box, row + 3, "fps_counter", "FPS counter", FPS_COUNTER)
        self._subheading(right, 0, "Picture")
        self._choice(right, 1, "render_scale", "Render resolution (sharper, slower)", SCALES)
        note(right, 2, "The game draws at 1280×720; this is the resolution the native renderer draws it at. Higher "
                       "is sharper and slower.")
        self._choice(right, 3, "aa", "Anti-aliasing", AA)
        if IS_WINDOWS:  # the Linux SDK is built without FidelityFX (tools/linux/build_sdk_in_container.sh)
            self._choice(right, 4, "upscaling", "Upscaling", UPSCALING, ["Bilinear", "FSR 1", "CAS"])
            note(right, 5, "How the picture is scaled to your screen. FSR 1 upscales with sharper edges than "
                           "bilinear: best with a render resolution below the output (e.g. 1440p on a 4K screen).")
        self._choice(right, 6, "fov", "Field of view", FOV)
        note(right, 7, "How much of the world the camera shows around Matt. Aiming still zooms in by the same "
                       "amount.")
        self._choice(right, 8, "aim_zoom", "Aiming zoom", AIM_ZOOM)
        note(right, 9, "How far the view zooms in when you aim. Off: no zoom. Zooms the game makes in cutscenes may "
                       "follow it too.")
        self._subheading(right, 10, "Frame rate")
        self._choice(right, 11, "fps", "Frame rate", FPS)
        note(right, 12, "60 uses the game's own 60 FPS mode, so it runs at normal speed.")

        box = self._page("Graphics")
        right = box.right
        self._subheading(box, 0, "Picture")
        self._slider(box, 1, "brightness", "Brightness (%)", 50, 200, 5)
        note(box, 2, "Black and white stay as they are.")
        self._choice(box, 3, "texture_filtering", "Texture filtering", TEXTURE_FILTERING)
        note(box, 4, "Keeps floors and walls sharp at an angle. The HUD and text keep the game's own filtering.")
        self._subheading(right, 0, "Performance")
        self._choice(right, 1, "render_threads", "Render threads", RENDER_THREADS)
        note(right, 2, tr("2 records the drawing on a second thread: faster in busy scenes. 3 also copies textures on "
                          "a third thread, for fewer hitches when areas load. 4 also copies the game's changing data "
                          "on a fourth. Auto picks {n} on this PC. Go back to 1 if the picture flickers or objects go "
                          "missing.", n=auto_render_threads()))
        # The graphics card (from WWOF, 12 Dec; the SDK's vulkan_device), saved by name. Shown whenever Vulkan lists a
        # card, or a card was picked before.
        gpus = vulkan_gpus()
        if gpus or self.s.get("gpu", "Auto") != "Auto":
            values = ["Auto"] + [g for g in gpus if g]
            if self.s.get("gpu") not in values:
                values.append(self.s["gpu"])  # a card that isn't there now: kept, and Auto is used
            short = [tr("Auto")] + [g if len(g) <= 30 else g[:29] + "…" for g in values[1:]]
            self._choice(right, 3, "gpu", "Graphics card", values, short)
            note(right, 4, "Auto uses a dedicated graphics card before a built-in one. Pick one if the game starts on "
                           "the wrong card (laptops with two).")

        box = self._page("Audio")
        right = box.right
        # No game language setting since 12 Dec (user): the game follows Windows' language (game_language()), as the
        # console followed its dashboard's. Laid out as WWOF's.
        self._subheading(box, 0, "Output")
        self._choice(box, 1, "speakers", "Speaker setup", SPEAKERS)
        note(box, 2, "Auto follows Windows: 5.1 when your sound device is set up for surround, otherwise stereo. "
                     "Stereo always mixes down to two speakers. Headphones does the same with the sounds from "
                     "behind you quieter.")
        self._choice(box, 3, "audio_buffer", "Audio buffer", AUDIO_BUFFER)
        note(box, 4, "Raise if the sound crackles or cuts out: the game gets more time to prepare its sound. Each "
                     "step adds a little delay (Normal about 40 ms, Large 85 ms, Largest 170 ms).")
        self._subheading(right, 0, "Mix")
        self._toggle(right, 1, "dialogue_boost", "Dialogue boost")
        note(right, 2, "Speech clearer over gunfire and music: voices stay as loud, everything else goes a little "
                       "quieter.")
        self._toggle(right, 3, "background_mute", "Mute in the background")
        note(right, 4, "No sound while you're in another window (Alt+Tab); it comes back when you return to the game.")

        box = self._page("Controls")
        right = box.right
        self._subheading(box, 0, "Input")
        self._choice(box, 1, "pad_prompts", "Button prompts", PAD_PROMPTS)
        note(box, 2, "Xbox-style and PlayStation controllers, with the game's own button layout. Auto shows "
                     "PlayStation buttons while a DualShock or DualSense is connected, Xbox buttons otherwise.")
        self._subheading(right, 0, "Controller")
        self._slider(right, 1, "deadzone", "Extra stick dead zone (%)", 0, 40, 1)
        note(right, 2, "On top of the game's own; raise it if the camera or Matt drifts on his own. 0: the game's "
                       "alone.")
        self._slider(right, 3, "vibration_strength", "Controller vibration (%, 0 = off)", 0, 100, 5)

        # A copper heading, the summary on the left with the buttons beside it on the right, then the saves as a
        # plain striped table with copper column headings.
        box = self._page("Saves", scroll=False)
        box.columnconfigure(0, weight=1)
        tk.Label(box, text=tr("Saves").upper(), font=(HEAD_FONT, 16), fg=ACCENT, bg=PANEL).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.saves_label = wrapping(tk.Label(box, text="", font=("Segoe UI", 9), fg=DIM, bg=PANEL))
        self.saves_label.grid(row=1, column=0, sticky="ew", padx=(0, 16))
        row = tk.Frame(box, bg=PANEL)
        row.grid(row=1, column=1, sticky="e")
        for i, (text, cmd) in enumerate(((tr("Open saves folder"), self.open_saves),
                                         (tr("Back up saves"), self.backup_saves),
                                         (tr("Refresh"), self.refresh_saves))):
            flat_button(row, PANEL, text, cmd).pack(side="left", padx=(0 if i == 0 else 8, 0))
        style = ttk.Style(self)
        style.configure("Saves.Treeview", background=PANEL, fieldbackground=PANEL, foreground=FG, rowheight=30,
                        borderwidth=0, relief="flat", font=("Segoe UI", 9))
        style.layout("Saves.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])  # no border
        style.configure("Saves.Treeview.Heading", font=("Segoe UI", 8, "bold"), background=PANEL,
                        foreground=ACCENT_HOVER, relief="flat", borderwidth=0, padding=(6, 6))
        style.map("Saves.Treeview.Heading", background=[("active", PANEL)], relief=[("active", "flat")])
        style.map("Saves.Treeview", background=[("selected", UNLIT_HOVER)], foreground=[("selected", FG)])
        tree_box = tk.Frame(self.pages["Saves"], bg=PANEL)
        tree_box.pack(fill="both", expand=True, pady=(12, 0))
        self.saves_tree = ttk.Treeview(tree_box, style="Saves.Treeview", show="headings",
                                       columns=("name", "modified", "size", "folder"))
        self.saves_tree.tag_configure("odd", background="#271b15")  # every other row a shade lighter
        for col, text, width in (("name", "Save", 240), ("modified", "Last saved", 150), ("size", "Size", 70),
                                 ("folder", "Folder", 160)):
            anchor = "e" if col == "size" else "w"
            self.saves_tree.heading(col, text=tr(text, "column").upper(), anchor=anchor)
            self.saves_tree.column(col, width=width, anchor=anchor, stretch=col == "name")
        bar = SlimScrollbar(tree_box, self.saves_tree.yview, PANEL)
        self.saves_tree.configure(yscrollcommand=bar.set)
        self.saves_tree.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        self.saves_tree.bind("<Double-1>", lambda e: self.open_save_folder())

        self._page("Achievements", scroll=False)
        self.achievements_box = tk.Frame(self.pages["Achievements"], bg=PANEL)
        self.achievements_box.pack(fill="both", expand=True)

        # Credits in two columns: each name in copper, what it gave the port, its website.
        box = self._page("Credits", hints=False)
        for i, (title, text, url) in enumerate(CREDITS):
            col, r = (box, box.right)[i % 2], (i // 2) * 3
            tk.Label(col, text=title, font=(HEAD_FONT, 14), fg=ACCENT, bg=PANEL).grid(
                row=r, column=0, columnspan=2, sticky="w", pady=(12 if r else 0, 0))
            wrapping(tk.Label(col, text=tr(text), font=("Segoe UI", 9), fg=FG, bg=PANEL)).grid(
                row=r + 1, column=0, columnspan=2, sticky="ew")
            if url:
                link_button(col, url.split("://", 1)[-1], lambda u=url: webbrowser.open(u)).grid(
                    row=r + 2, column=0, columnspan=2, sticky="w", pady=(4, 0))
        wrapping(tk.Label(box.master, text=tr("Eat Lead: The Return of Matt Hazard is a trademark of its owners. This "
                                              "project is not affiliated with or endorsed by its publisher, its "
                                              "developer or Microsoft."),
                          font=("Segoe UI", 8), fg=DIM, bg=PANEL)).grid(
            row=1, column=0, columnspan=2, sticky="ew", pady=(16, 0))

        # The ground: Save settings and Quit on the left, the status line, then "Close launcher when the game starts"
        # and Defaults on the right.
        foot = self.foot = GroundBar(self, height=62, rows=(31,))
        foot.pack(side="bottom", fill="x")
        on = foot.bg_at(0)
        # Sized to their text, not to a fixed width (the translations are longer).
        save_button = ground_button(foot, tr("Save settings"), self.save, font=("Segoe UI", 10), pady=5)
        foot.add(save_button, gap=4)
        quit_button = ground_button(foot, tr("Quit"), self.quit_launcher, outline=False, font=("Segoe UI", 10),
                                    padx=10, pady=5)
        foot.add(quit_button, gap=14)
        foot.add(tk.Button(foot, text=tr("Defaults"), padx=4, command=self.reset, font=("Segoe UI", 9, "underline"),
                           bd=0, pady=4, fg=ON_GROUND_DIM, bg=on, activebackground=on,
                           activeforeground=ON_GROUND, cursor="hand2"), side="right", gap=14)
        v = self.vars["close_on_play"] = tk.BooleanVar(value=self.s["close_on_play"])
        foot.add(self._slide_switch(foot, v, on), side="right", gap=6)
        foot.add_text(side="right", row=0, text=tr("Close launcher when the game starts"), font=("Segoe UI", 9),
                      fill=ON_GROUND_DIM)
        self.status = tk.StringVar(value=tr("Settings are saved with Save settings, or when you press Play."))
        status_item = foot.add_text(side="left", row=0, text=self.status.get(), font=("Segoe UI", 9),
                                    fill=ON_GROUND_DIM, width=300)
        self.status.trace_add("write", lambda *_: foot.itemconfigure(status_item, text=self.status.get()))

        def fit_status(e):
            # The status line wraps in the room between Quit and "Close launcher...".
            used = save_button.winfo_reqwidth() + 4 + quit_button.winfo_reqwidth() + 14 + foot.row_width("right", 0)
            foot.itemconfigure(status_item, width=max(160, e.width - 2 * foot.PAD - used - 16))
        foot.bind("<Configure>", fit_status, add="+")
        # The AI translation note above the ground, in a translated launcher only.
        if launcher_text.language() != "en":
            line = tk.Frame(self, bg=BG)
            line.pack(side="bottom", fill="x", padx=(40, 36), pady=(0, 4))
            tk.Label(line, text=tr("Translated by AI, not yet checked by native speakers."), font=("Segoe UI", 8),
                     fg=DIM, bg=BG).pack(side="right")
        body.pack(fill="both", expand=True, padx=(40, 36), pady=(8, 8))
        # The status line exists now: check for updates and achievements (they may write to it).
        self.check_updates(manual=False)
        self.check_achievements()
        # Game setup when the launcher opens; the same tab when it's drawn again.
        self.show_tab(self.s.get("tab") if settings and self.s.get("tab") in TABS else "Game setup")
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
        """A flame-orange box under the header for something the player should fix (rebuild, the wrong
        eatlead.exe)."""
        box = tk.Frame(self, bg=WARN)
        box.pack(fill="x", padx=(40, 36), pady=(6, 0))
        tk.Label(box, text=text, font=("Segoe UI", 10, "bold"), fg=ON_ACCENT, bg=WARN, wraplength=700,
                 justify="left").pack(side="left", padx=10, pady=8)
        if button:
            tk.Button(box, text=button, command=cmd, font=("Segoe UI", 10, "bold"), bd=0, padx=10, pady=4,
                      bg=ON_ACCENT, fg=FG, activebackground=BG, activeforeground=ACCENT_HOVER, cursor="hand2"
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
                # The narrow name column: a fixed wrap, right-aligned like the name.
                label = self.override_labels[key] = tk.Label(cell, font=("Segoe UI", 8, "bold"), fg=ACCENT,
                                                             bg=PANEL, wraplength=LABEL_WIDTH, justify="right",
                                                             anchor="e")
            label.configure(text=text)
            label.pack(fill="x", pady=(1, 0))

    def use_launcher_settings(self):
        FORCE_ALL["on"] = True
        self.refresh_overrides()
        self.status.set(tr("At the next Play, all of the launcher's settings go into eatlead.toml, replacing settings "
                           "changed there or in the game's debug menu."))

    # widgets ------------------------------------------------------------
    def _page(self, title, scroll=True, hints=True):
        """A tab's page. With scroll, its settings sit in two columns in a canvas with a scroll bar that shows when
        they don't fit, and the description line at the bottom; without (Saves, Achievements), the page lays out its
        own scrolling list."""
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
        # The description line at the bottom: the setting under the mouse or with the keyboard.
        hint_bar = tk.Frame(page, bg=PANEL, padx=22)
        if hints:
            hint_bar.pack(side="bottom", fill="x", pady=(0, 2))
        tk.Frame(hint_bar, bg=EDGE, height=1).pack(fill="x", pady=(0, 6))
        hint_name = tk.Label(hint_bar, text="", font=("Segoe UI", 8, "bold"), fg=ACCENT, bg=PANEL, anchor="nw")
        hint_name.pack(side="left", anchor="n", padx=(0, 10))
        hint_text = tk.Label(hint_bar, text=tr("Point to a setting to see what it does."), font=("Segoe UI", 9),
                             fg=DIM, bg=PANEL, anchor="nw", justify="left", height=3)
        hint_text.pack(side="left", fill="x", expand=True, anchor="n")
        hint_text.bind("<Configure>", lambda e: hint_text.configure(wraplength=max(200, e.width - 4)))

        def hint(name, text):
            hint_name.configure(text=name.upper())
            hint_text.configure(text=text)
        canvas = tk.Canvas(page, bg=PANEL, highlightthickness=0, bd=0)
        bar = SlimScrollbar(page, canvas.yview, PANEL)
        inner = tk.Frame(canvas, bg=PANEL, padx=22, pady=14)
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
        # Two columns of groups: the page's box is the left one, box.right the right one.
        inner.columnconfigure(0, weight=1, uniform="half")
        inner.columnconfigure(1, weight=1, uniform="half")
        box = make_compact(tk.Frame(inner, bg=PANEL), hint)
        box.grid(row=0, column=0, sticky="new", padx=(0, 14))
        box.right = make_compact(tk.Frame(inner, bg=PANEL), hint)
        box.right.grid(row=0, column=1, sticky="new", padx=(14, 0))
        box.right.right = box.right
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
        """A group's heading, in copper capitals."""
        if not hasattr(box, "setting_cells"):
            box.setting_cells, box.setting_names = {}, {}
        box.setting_names[row] = tr(text)  # the name a row of buttons under it describes itself with
        tk.Label(box, text=tr(text).upper(), font=(HEAD_FONT, 14), fg=ACCENT, bg=PANEL
                 ).grid(row=row, column=0, columnspan=2, sticky="w", pady=(16 if row else 0, 4))

    def show_tab(self, name):
        self.pages[name].tkraise()
        if name == "Saves":
            self.refresh_saves()
        elif name == "Achievements":
            self.refresh_achievements()
        for n, b in self.tab_buttons.items():
            b.set_open(n == name)
        self.s["tab"] = name

    def _link(self, parent, text, cmd):
        return link_button(parent, text, cmd)

    def _button(self, parent, bg, text, cmd):
        """A button in the selectors' style: dark, thin brown border, copper focus outline. Click, or Space/Return
        when it has focus."""
        holder = tk.Frame(parent, bg=EDGE, padx=1, pady=1, highlightthickness=1, highlightbackground=bg,
                          highlightcolor=ACCENT_HOVER, takefocus=1)
        face = tk.Label(holder, text=text, font=("Segoe UI", 9), bg=UNLIT, fg=FG, width=1, pady=2,
                        cursor="hand2")
        face.pack(fill="x")
        face.bind("<Enter>", lambda _: face.config(bg=UNLIT_HOVER))
        face.bind("<Leave>", lambda _: face.config(bg=UNLIT))
        face.bind("<ButtonRelease-1>", lambda _: (cmd(), "break")[1])
        for key in ("<space>", "<Return>"):
            holder.bind(key, lambda _: (cmd(), "break")[1])
        return holder

    def _button_stack(self, box, row, buttons, pady=2):
        """The control column of a row: one button as wide as the column, or two or more side by side sharing it
        equally."""
        stack = tk.Frame(box, bg=PANEL)
        stack.grid(row=row, column=1, sticky="ew", pady=pady)
        for i, (text, cmd) in enumerate(buttons):
            stack.columnconfigure(i, weight=1, uniform="pair")
            self._button(stack, PANEL, text, cmd).grid(row=0, column=i, sticky="ew",
                                                       padx=(0 if i == 0 else 3, 0 if i == len(buttons) - 1 else 3))
        return stack

    def _slide_switch(self, parent, v, bg, invert=False):
        """An on/off slide switch for the BooleanVar v, on background bg. Click it, or Space when it has focus.
        invert: the setting is stored the other way round (hide_achievements under "Achievement pop-ups")."""
        switch = tk.Canvas(parent, width=44, height=22, bg=bg, highlightthickness=1, highlightbackground=bg,
                           highlightcolor=ACCENT_HOVER, cursor="hand2", takefocus=1)

        def draw(*_):
            on_now = bool(v.get()) != invert
            track = ACCENT if on_now else TRACK_OFF
            switch.delete("all")
            switch.create_oval(1, 1, 21, 21, fill=track, outline=track)
            switch.create_oval(23, 1, 43, 21, fill=track, outline=track)
            switch.create_rectangle(11, 1, 33, 21, fill=track, outline=track)
            x = 25 if on_now else 4
            switch.create_oval(x, 4, x + 15, 19, fill=FG, outline="")

        def flip(_=None):
            v.set(not v.get())
            return "break"

        switch.bind("<Button-1>", flip)
        switch.bind("<space>", flip)
        v.trace_add("write", draw)
        draw()
        return switch

    def _buttons(self, parent, bg, labels, current, choose, var, width=1):
        """A horizontal option selector: the current label between a left and a right arrow, a mark per option
        under it with the current one long. current() gives the shown option's index, choose(i) picks one; redrawn
        whenever var changes. The arrows stop at the ends; a click on the label, Space or the wheel steps on, and
        Left/Right step when it has the keyboard. width: the label's width in characters where the selector sits at
        its own size (the settings' grid stretches it across the column)."""
        holder = tk.Frame(parent, bg=EDGE, padx=1, pady=1, highlightthickness=1, highlightbackground=bg,
                          highlightcolor=ACCENT_HOVER, takefocus=1)
        inner = tk.Frame(holder, bg=UNLIT)
        inner.pack(fill="both", expand=True)
        inner.columnconfigure(1, weight=1)
        arrows = []
        for col, points in ((0, (9, 5, 4, 11, 9, 17)), (2, (5, 5, 10, 11, 5, 17))):
            c = tk.Canvas(inner, width=24, height=22, bg=UNLIT, highlightthickness=0, cursor="hand2")
            c.grid(row=0, column=col, rowspan=2, sticky="ns")
            c.points = points
            arrows.append(c)
        chars = max(width, max(len(x) for x in labels)) if width > 1 else 1
        value = tk.Label(inner, font=("Segoe UI", 9, "bold"), fg=FG, bg=UNLIT, width=chars, pady=0, cursor="hand2")
        value.grid(row=0, column=1, sticky="ew", pady=(3, 0))
        n = len(labels)
        marks = tk.Canvas(inner, width=n * 7 + 8, height=5, bg=UNLIT, highlightthickness=0)
        marks.grid(row=1, column=1, pady=(1, 3))
        hovered = [None]

        def draw(*_):
            lit = max(0, min(n - 1, current()))
            value.config(text=labels[lit])
            marks.delete("all")
            x = 0
            for i in range(n):
                w = 10 if i == lit else 4
                marks.create_rectangle(x, 1, x + w, 4, fill=ACCENT if i == lit else EDGE, outline="")
                x += w + 3
            marks.config(width=x - 3)
            for side, c in enumerate(arrows):
                end = lit == 0 if side == 0 else lit == n - 1
                colour = EDGE if end else ACCENT_HOVER if hovered[0] is c else ACCENT
                c.delete("all")
                c.create_line(*c.points, fill=colour, width=2, capstyle="round", joinstyle="round")

        def pick(i, wrap=False):
            i = i % n if wrap else max(0, min(n - 1, i))
            if i != current():
                choose(i)
            holder.focus_set()
            return "break"

        def hover(c, entering):
            hovered[0] = c if entering else None
            draw()

        arrows[0].bind("<Button-1>", lambda _: pick(current() - 1))
        arrows[1].bind("<Button-1>", lambda _: pick(current() + 1))
        for c in arrows:
            c.bind("<Enter>", lambda _, c=c: hover(c, True))
            c.bind("<Leave>", lambda _, c=c: hover(c, False))
        for w in (value, marks, inner):
            w.bind("<Button-1>", lambda _: pick(current() + 1, wrap=True))
        for w in (holder, inner, value, marks, *arrows):
            w.bind("<MouseWheel>", lambda e: pick(current() + (1 if e.delta < 0 else -1)))
            w.bind("<Button-4>", lambda _: pick(current() - 1))
            w.bind("<Button-5>", lambda _: pick(current() + 1))
        holder.bind("<Left>", lambda _: pick(current() - 1))
        holder.bind("<Right>", lambda _: pick(current() + 1))
        holder.bind("<space>", lambda _: pick(current() + 1, wrap=True))
        trace = var.trace_add("write", draw)

        def forget(e):  # a selector that's gone stops following the variable
            if e.widget is holder:
                try:
                    var.trace_remove("write", trace)
                except (tk.TclError, ValueError):
                    pass
        holder.bind("<Destroy>", forget, add="+")
        draw()
        return holder

    def _toggle(self, box, row, key, text, invert=False):
        """An on/off setting: its name, the slide switch beside it. invert: the setting is stored the other way
        round (hide_achievements under "Achievement pop-ups")."""
        v = self.vars[key] = tk.BooleanVar(value=bool(self.s[key]))
        setting_name(box, row, text)
        self.name_cells[key] = box.setting_cells[row]
        self._slide_switch(box, v, PANEL, invert=invert).grid(row=row, column=1, sticky="w", pady=2)

    def _choice(self, box, row, key, text, values, shown=None):
        """A settings row choosing one of a few values with a selector: it shows the short names in CHOICE_LABELS, or
        shown (translated); the variable holds the value itself, so the settings file doesn't change."""
        values = list(values)
        v = self.vars[key] = tk.StringVar(value=self.s[key] if self.s[key] in values else DEFAULTS[key])
        labels = dict(zip(values, shown)) if shown else CHOICE_LABELS.get(key, {})
        label = setting_name(box, row, text)
        self.name_cells[key] = box.setting_cells[row]
        group = self._buttons(box, PANEL, [tr_label(labels.get(x, x)) for x in values],
                              lambda: values.index(v.get()) if v.get() in values else 0,
                              lambda i: v.set(values[i]), v)
        group.grid(row=row, column=1, sticky="ew", pady=2)
        self.combos[key], self.combo_labels[key], self.combo_values[key] = group, label, values

    def _combo(self, box, row, key, text, values):
        """A settings row with a drop-down (lists too long for a selector), styled and sized like the selectors."""
        values = list(values)
        v = self.vars[key] = tk.StringVar(value=self.s[key] if self.s[key] in values else DEFAULTS[key])
        label = setting_name(box, row, text)
        self.name_cells[key] = box.setting_cells[row]
        combo = dropdown(box, PANEL, [tr_label(x) for x in values],
                         lambda: values.index(v.get()) if v.get() in values else 0,
                         lambda i: v.set(values[i]))
        combo.grid(row=row, column=1, sticky="ew", pady=2)
        self.combos[key], self.combo_labels[key], self.combo_values[key] = combo, label, values
        v.trace_add("write", lambda *_: combo.refresh())

    def _slider(self, box, row, key, text, lo, hi, step):
        v = self.vars[key] = tk.IntVar(value=int(self.s[key]))
        setting_name(box, row, text)
        self.name_cells[key] = box.setting_cells[row]
        unit = "%" if "(%" in text else ""
        self._slide_bar(box, v, lo, hi, step, unit).grid(row=row, column=1, sticky="ew", pady=2)

    def _slide_bar(self, parent, v, lo, hi, step, unit=""):
        """A slider: a thin trough, copper up to a round copper knob, the value on the right. Click or drag
        anywhere on it; Left/Right (and the wheel) move one step when it has the keyboard. As wide as its column."""
        holder = tk.Frame(parent, bg=PANEL)
        bar = tk.Canvas(holder, height=22, bg=PANEL, highlightthickness=1, highlightbackground=PANEL,
                        highlightcolor=ACCENT_HOVER, cursor="hand2", takefocus=1, width=120)
        bar.pack(side="left", fill="x", expand=True)
        value = tk.Label(holder, font=("Segoe UI", 9), fg=FG, bg=PANEL, width=5, anchor="e")
        value.pack(side="left", padx=(8, 0))
        pad = 8  # the knob's radius plus a pixel: the knob stays inside at both ends

        def clamp(x):
            x = lo + round((x - lo) / step) * step
            return max(lo, min(hi, x))

        def draw(*_):
            try:
                cur = clamp(int(v.get()))
            except (tk.TclError, ValueError):
                cur = lo
            w = max(bar.winfo_width() - 2, 40)
            x0, x1, y = pad, w - pad, 11
            x = x0 + (x1 - x0) * (cur - lo) / (hi - lo) if hi > lo else x0
            bar.delete("all")
            bar.create_rectangle(x0, y - 2, x1, y + 2, fill=TROUGH, outline="")
            bar.create_rectangle(x0, y - 2, x, y + 2, fill=ACCENT, outline="")
            bar.create_oval(x - 7, y - 7, x + 7, y + 7, fill=ACCENT, outline=KNOB, width=2)
            value.config(text=f"{cur}{unit}")

        def pick(e):
            w = max(bar.winfo_width() - 2, 40)
            frac = (e.x - pad) / max(w - 2 * pad, 1)
            v.set(clamp(lo + frac * (hi - lo)))
            bar.focus_set()
            return "break"

        def nudge(d):
            v.set(clamp(int(v.get()) + d * step))
            return "break"

        bar.bind("<Button-1>", pick)
        bar.bind("<B1-Motion>", pick)
        bar.bind("<Left>", lambda _e: nudge(-1))
        bar.bind("<Right>", lambda _e: nudge(1))
        bar.bind("<MouseWheel>", lambda e: nudge(1 if e.delta > 0 else -1))
        bar.bind("<Button-4>", lambda _e: nudge(1))
        bar.bind("<Button-5>", lambda _e: nudge(-1))
        bar.bind("<Configure>", draw)
        v.trace_add("write", draw)
        draw()
        return holder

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
                    self.status.set(tr("Version {version} is out: \"Download and update\" on the Game setup tab.",
                                       version=found[0].lstrip('vV')))
            elif manual:
                self.status.set(tr("You have the latest version ({version}).", version=VERSION) if found
                                else tr("Couldn't reach GitHub to check for updates."))
        except tk.TclError:
            pass

    def _show_update(self, tag, url, exe_url=None):
        """An update: a small notice in the header above PLAY, which opens the Game setup tab; there, under Check
        for updates, the new version, Download and update and What's new."""
        if self._update_shown:
            return
        self._update_shown = True
        version = tag.lstrip("vV")
        self.head.itemconfigure(self.update_item, text=tr("Update available").upper() + f": {version}")
        row = self.update_row
        for child in row.winfo_children():
            child.destroy()
        tk.Label(row, text=tr("{version} available (you have {current})", version=version, current=VERSION),
                 font=("Segoe UI", 9, "bold"), fg=ACCENT_HOVER, bg=PANEL).pack(anchor="w")
        actions = tk.Frame(row, bg=PANEL)
        actions.pack(anchor="w", pady=(4, 0))
        if exe_url:
            tk.Button(actions, text=tr("Download and update"), font=("Segoe UI", 9, "bold"), bd=0, padx=10, pady=3,
                      bg=ACCENT, fg=ON_ACCENT, activebackground=ACCENT_HOVER, activeforeground=ON_ACCENT,
                      cursor="hand2", command=lambda: self.download_update(version, exe_url)).pack(side="left")
        text_link(actions, tr("What's new"), lambda: webbrowser.open(url)).pack(side="left", padx=(10, 0))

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
            self.saves_tree.insert("", "end", iid=iid, tags=("odd",) if i % 2 else (), values=(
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
            items = load_achievements(self.info, LANGUAGES[game_language()])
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
        bar = SlimScrollbar(outer, canvas.yview, PANEL)
        rows = tk.Frame(canvas, bg=PANEL)
        rows.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        window = canvas.create_window((0, 0), window=rows, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window, width=e.width))
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        self.scrollers["Achievements"] = canvas  # the wheel scrolls it (_wheel)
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
        height = min(730, self.root.winfo_screenheight() - 80)
        self.root.geometry(f"980x{height}")
        self.root.minsize(900, 640)
        self.view = None
        s = load_settings()
        launcher_text.set_language(launcher_text.resolve("same", game_language()))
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
        launcher_text.set_language(launcher_text.resolve("same", game_language()))
        self.show_settings(info, settings=s, saved=saved)

    def show_install(self, first_time=False, iso="", folder=None):
        info = load_install()
        default = Path(info["root"]) if info and info.get("root") else None
        back = None if first_time else (lambda: self.show_settings(load_install()))
        view = InstallView(self.root, on_installed=self.installed, on_back=back, default_dir=default, iso=iso)
        if folder:
            view.dir_var.set(folder)
        if first_time:
            link_button(view, tr("Already installed? Locate eatlead.exe..."), self.locate
                        ).pack(anchor="w", padx=(34, 32), pady=(0, 8))
        self._swap(view)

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
