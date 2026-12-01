// eatlead - PlayStation button prompts with a PlayStation pad.
//
// The game's prompts cut their buttons out of its own textures (ui_x360buttons: A B X Y, BACK / START, LB RB RT LT;
// ui_buttoncombo_360: stick + button). With a DualShock or DualSense connected, the native renderer paints the
// PlayStation buttons over the Xbox ones as it loads those textures (native-plugin/patches/0014-pad-prompts.patch,
// described by assets/prompts/playstation.txt, our own art in assets/prompts). Which pad is connected comes from the
// SDK (tools/sdk-patches/0010-pad-style.patch); this passes the choice on through --pad_prompts_active, read by the
// renderer each frame (an int, so it can be read while it's written).
//
// --pad_prompts=auto         PlayStation buttons while a PlayStation pad is the one connected (default)
// --pad_prompts=xbox         always the game's own
// --pad_prompts=playstation  always PlayStation's
// With no pad connected (one unplugged before the next is plugged in) the last pad's buttons stay.
//
// Text: the title screen's "Press the START button" is a string in the game's text file (Games/<lang>/
// 0000000100000001.loc, UTF-16 big-endian, length-prefixed), drawn with the game's font. With PlayStation prompts
// it's rewritten in guest memory, where the file is loaded, to "Press OPTIONS to start": the same length, so the
// string table needs no other change; switching back restores it. Found once by scanning guest memory for the
// string on a background thread (retried every few seconds until the text file is loaded), through
// Read/WriteProcessMemory so a page that changes protection fails rather than crashes (Linux: /proc/self/mem, the
// same: a bad address is an error, not a fault; and only the readable regions /proc/self/maps lists are scanned, so
// guest memory never touched isn't faulted in). All five languages on the
// disc (string 38C50007 in each .loc, 1 Dec): a shorter text is padded with spaces on both sides to the original's
// length, so it stays centred.

#include "generated/default/eatlead_pch.h"

#include <chrono>
#include <cstdint>
#include <cstring>
#include <mutex>
#include <thread>
#include <vector>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#else
#include <fcntl.h>
#include <unistd.h>

#include <cstdio>
#endif
#include <algorithm>
#include <string>
#include <string_view>

#include <rex/cvar.h>
#include <rex/input/pad_style.h>
#include <rex/logging.h>

REXCVAR_DEFINE_STRING(pad_prompts, "auto", "Input",
                      "Controller button prompts: auto (PlayStation buttons with a PlayStation pad), xbox, playstation");
REXCVAR_DEFINE_INT32(pad_prompts_active, 0, "Input",
                     "The buttons the prompts show now, 0 Xbox, 1 PlayStation; set by the game for the renderer");

namespace {

std::vector<uint8_t> Utf16Be(std::u16string_view text) {
  std::vector<uint8_t> out;
  for (char16_t c : text) out.insert(out.end(), {uint8_t(c >> 8), uint8_t(c & 0xFF)});
  return out;
}

// The game's text and the PlayStation one, which is at most as long: padded with spaces on both sides to the same
// length (the string table can't grow).
struct TextSwap {
  const char16_t* xbox;
  const char16_t* playstation;
};

constexpr TextSwap kTexts[] = {
    {u"Press the START button", u"Press OPTIONS to start"},  // eng
    {u"Appuyez sur touche START", u"Appuyez sur OPTIONS"},   // fre
    {u"START-Taste dr\u00fccken", u"OPTIONS dr\u00fccken"},    // ger
    {u"Premi Pulsante START", u"Premi tasto OPTIONS"},       // ita
    {u"Pulsar el Bot\u00f3n START", u"Pulsar Bot\u00f3n OPTIONS"},  // spa
};
constexpr size_t kTextCount = sizeof(kTexts) / sizeof(kTexts[0]);

std::vector<uint8_t> XboxText(size_t i) { return Utf16Be(kTexts[i].xbox); }

std::vector<uint8_t> PlayStationText(size_t i) {
  const std::u16string_view xbox = kTexts[i].xbox, play = kTexts[i].playstation;
  const size_t pad = xbox.size() > play.size() ? xbox.size() - play.size() : 0;
  std::u16string text(pad / 2, u' ');
  text += play.substr(0, xbox.size());
  text.append(pad - pad / 2, u' ');
  return Utf16Be(text);
}

// Guest memory is read and written through ReadProcessMemory / WriteProcessMemory, which fail instead of faulting:
// pages can change protection under us (the renderer's write tracking), and the first build, reading directly,
// crashed in the scan (2026-11-19).
#ifndef _WIN32
// Linux: this process's memory as a file. Reads and writes at a bad address fail (EIO / EFAULT) instead of faulting,
// and writes go through page protection as WriteProcessMemory does.
int SelfMem() {
  static const int fd = open("/proc/self/mem", O_RDWR | O_CLOEXEC);
  return fd;
}
#endif

bool ReadGuest(const uint8_t* base, uint64_t a, void* out, size_t size) {
#ifdef _WIN32
  SIZE_T got = 0;
  return ReadProcessMemory(GetCurrentProcess(), base + a, out, size, &got) && got == size;
#else
  const int fd = SelfMem();
  return fd >= 0 && pread(fd, out, size, off_t(reinterpret_cast<uintptr_t>(base + a))) == ssize_t(size);
#endif
}

bool WriteGuest(uint8_t* base, uint64_t a, const void* data, size_t size) {
#ifdef _WIN32
  SIZE_T put = 0;
  return WriteProcessMemory(GetCurrentProcess(), base + a, data, size, &put) && put == size;
#else
  const int fd = SelfMem();
  return fd >= 0 && pwrite(fd, data, size, off_t(reinterpret_cast<uintptr_t>(base + a))) == ssize_t(size);
#endif
}

// Searches buf[0, size) (guest address `at`) for each needle, adding what starts in the first `limit` bytes.
void SearchChunk(const std::vector<uint8_t>& buf, size_t size, size_t limit, uint64_t at,
                 const std::vector<std::vector<uint8_t>>& needles, std::vector<std::vector<uint32_t>>& found) {
  const auto first = buf.begin(), last = buf.begin() + ptrdiff_t(size);
  for (size_t i = 0; i < needles.size(); ++i) {
    const auto& needle = needles[i];
    if (size < needle.size()) continue;
    for (auto p = first; found[i].size() < 8;) {
      p = std::search(p, last, needle.begin(), needle.end());
      if (p == last) break;
      if (size_t(p - first) < limit) found[i].push_back(uint32_t(at + uint64_t(p - first)));
      p += ptrdiff_t(needle.size());
    }
  }
}

bool GuestEquals(const uint8_t* base, uint32_t a, const std::vector<uint8_t>& text) {
  std::vector<uint8_t> now(text.size());
  return ReadGuest(base, a, now.data(), now.size()) && now == text;
}

// Every copy of each needle in committed guest memory from 0x40000000 (at most 8 each), read 1 MB at a time: one
// pass over memory for all the languages.
std::vector<std::vector<uint32_t>> FindInGuest(const uint8_t* base, const std::vector<std::vector<uint8_t>>& needles) {
  std::vector<std::vector<uint32_t>> found(needles.size());
#ifdef _WIN32
  size_t longest = 0;
  for (const auto& n : needles) longest = std::max(longest, n.size());
  constexpr size_t kChunk = 1 << 20;
  std::vector<uint8_t> buf(kChunk + longest);
  uint64_t addr = 0x40000000;
  while (addr < 0xFFFF0000ull) {
    MEMORY_BASIC_INFORMATION info{};
    if (!VirtualQuery(base + addr, &info, sizeof(info))) break;
    const uint64_t region_end = uint64_t(static_cast<const uint8_t*>(info.BaseAddress) - base) + info.RegionSize;
    if (region_end <= addr) break;
    if (info.State == MEM_COMMIT) {
      const uint64_t end = std::min<uint64_t>(region_end, 0xFFFF0000ull);
      for (uint64_t at = addr; at < end; at += kChunk) {
        const size_t size = size_t(std::min<uint64_t>(kChunk + longest - 1, end - at));
        if (!ReadGuest(base, at, buf.data(), size)) continue;
        SearchChunk(buf, size, kChunk, at, needles, found);
      }
    }
    addr = region_end;
  }
#else
  // Linux: the readable mappings inside guest memory [0x40000000, 0xFFFF0000), from /proc/self/maps.
  size_t longest = 0;
  for (const auto& n : needles) longest = std::max(longest, n.size());
  constexpr size_t kChunk = 1 << 20;
  std::vector<uint8_t> buf(kChunk + longest);
  const uint64_t lo = uint64_t(reinterpret_cast<uintptr_t>(base)) + 0x40000000ull;
  const uint64_t hi = uint64_t(reinterpret_cast<uintptr_t>(base)) + 0xFFFF0000ull;
  std::vector<std::pair<uint64_t, uint64_t>> regions;
  if (FILE* maps = std::fopen("/proc/self/maps", "re")) {
    char line[512];
    while (std::fgets(line, sizeof(line), maps)) {
      unsigned long long start = 0, end = 0;
      char perms[8] = {};
      if (std::sscanf(line, "%llx-%llx %7s", &start, &end, perms) != 3 || perms[0] != 'r') continue;
      start = std::max<unsigned long long>(start, lo);
      end = std::min<unsigned long long>(end, hi);
      if (start < end) regions.emplace_back(start, end);
    }
    std::fclose(maps);
  }
  const uint64_t host_base = uint64_t(reinterpret_cast<uintptr_t>(base));
  for (const auto& [start, end] : regions) {
    for (uint64_t at = start - host_base; at < end - host_base; at += kChunk) {
      bool full = true;
      for (const auto& f : found) full = full && f.size() >= 8;
      if (full) break;
      const size_t size = size_t(std::min<uint64_t>(kChunk + longest - 1, end - host_base - at));
      if (!ReadGuest(base, at, buf.data(), size)) continue;
      SearchChunk(buf, size, kChunk, at, needles, found);
    }
  }
#endif
  return found;
}

// The scan runs on its own thread (it reads hundreds of MB), started at most every 3 s and 10 times in all, until the
// text file is loaded.
struct Texts {
  std::mutex mutex;
  std::vector<uint32_t> addresses[kTextCount];
  bool scanning = false;
  int scans = 0;
  std::chrono::steady_clock::time_point next{};
  bool applied = false, last_ps = false;
};

Texts& T() {
  static Texts t;
  return t;
}

void SwapTexts(uint8_t* base, bool ps) {
  Texts& t = T();
  std::lock_guard<std::mutex> lock(t.mutex);
  if (t.scanning) return;
  // Only the game's language is loaded, so one of the texts is found; scan until any is.
  bool missing = true;
  for (size_t i = 0; i < kTextCount; ++i) {
    const auto xbox = XboxText(i), play = PlayStationText(i);
    auto& list = t.addresses[i];
    // Drop copies that are neither text any more (freed or reused).
    std::erase_if(list, [&](uint32_t a) { return !GuestEquals(base, a, xbox) && !GuestEquals(base, a, play); });
    if (list.empty()) continue;
    missing = false;
    if (t.applied && ps == t.last_ps) continue;
    for (uint32_t a : list) WriteGuest(base, a, (ps ? play : xbox).data(), xbox.size());
  }
  t.applied = true;
  t.last_ps = ps;
  const auto now = std::chrono::steady_clock::now();
  if (missing && ps && t.scans < 10 && now >= t.next) {
    t.scanning = true;
    ++t.scans;
    t.next = now + std::chrono::seconds(3);
    std::thread([base] {
      std::vector<std::vector<uint8_t>> needles;
      for (size_t i = 0; i < kTextCount; ++i) needles.push_back(XboxText(i));
      const auto found = FindInGuest(base, needles);
      Texts& t = T();
      std::lock_guard<std::mutex> lock(t.mutex);
      static constexpr const char* kLanguages[kTextCount] = {"eng", "fre", "ger", "ita", "spa"};
      for (size_t i = 0; i < kTextCount; ++i) {
        for (uint32_t a : found[i]) {
          REXLOG_INFO("pad_prompts: title text ({}) at {:08X}", kLanguages[i], a);
          if (std::find(t.addresses[i].begin(), t.addresses[i].end(), a) == t.addresses[i].end())
            t.addresses[i].push_back(a);
        }
      }
      t.applied = false;  // write the new copies on the next poll
      t.scanning = false;
    }).detach();
  }
}

}  // namespace

namespace eatlead::pad_prompts {

// Called on every controller poll (menu_trace.cpp's XInputGetState hook).
void Update(uint8_t* base) {
  static rex::input::PadStyle last_pad = rex::input::PadStyle::kXbox;
  if (const auto style = rex::input::ConnectedPadStyle(); style != rex::input::PadStyle::kNone) last_pad = style;
  const std::string mode = REXCVAR_GET(pad_prompts);
  const bool ps = mode == "playstation" || (mode == "auto" && last_pad == rex::input::PadStyle::kPlayStation);
  const int32_t active = ps ? 1 : 0;
  if (REXCVAR_GET(pad_prompts_active) != active) {
    REXCVAR_SET(pad_prompts_active, active);
    REXLOG_INFO("pad_prompts: {} buttons", ps ? "PlayStation" : "Xbox");
  }
  SwapTexts(base, ps);
}

bool PlayStation() { return REXCVAR_GET(pad_prompts_active) == 1; }

}  // namespace eatlead::pad_prompts
