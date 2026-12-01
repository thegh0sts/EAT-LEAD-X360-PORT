// eatlead - B on the main menu closes the game.
//
// On the console, B does nothing on the main menu (New / Options / Select Map / Credits): there's no "back" from it.
// On PC that leaves no way out but the window's close button, so B there quits.
//
// How the main menu is told apart (from --menu_trace runs, 2026-11-19; menu_trace.cpp):
// - Menu screens open and close through the "UI Show Dialog" / "UI Hide Dialog" script actions
//   (sub_82259630 / sub_82259258, hooked in menu_trace.cpp, which call OnShow / OnHide here).
// - The main menu's Show action is the object at 0xF3AC0958, and the loading screen's is 0xF5D8B13C: the same
//   addresses in every run, at the first start and when quitting back from a level (the game allocates them in the
//   same order each time). Between the main menu's Show and the next loading screen we're in the front end.
//   Those are English's: each language loads text files of other sizes, so the objects move (1 Dec, --menu_trace in
//   all five: the same sequence of actions, other addresses). kLanguages lists each language's pair; the first main
//   menu Show seen picks the language, and only its pair counts from then on.
// - In the front end, B in a submenu (Options, Continue's screen) closes it: a Hide runs in the same frame. On the
//   main menu itself B closes nothing. So: B pressed in the front end, and no Show or Hide within 150 ms -> quit.
// If the addresses ever differ (another build of the game), the front end is never recognised and B does what it
// always did: nothing is lost. --menu_b_quit=false turns it off.
//
// The hint: while the main menu is the screen on top (front end, and every screen opened since it has closed again,
// for 0.4 s so it doesn't flash during transitions), --menu_hint picks the image from --menu_hint_images: the game's
// language's pair (b_quit / b_quit_ps for English, b_quit_fr / b_quit_ps_fr ...: Xbox B, then the PlayStation circle
// with PlayStation prompts), and the native renderer draws it ("B Quit", "B Quitter" ..., our own art, made by
// tools/make_hints.py) in the bottom-right corner (native-plugin patch 0013, --menu_hint_pos in 1080p pixels). The
// images are all 200 px wide with the content on the right, so the hint ends at the same place in every language.

#include "generated/default/eatlead_pch.h"

#include <chrono>
#include <cstdint>
#include <mutex>
#include <string>

#include <rex/cvar.h>
#include <rex/logging.h>
#include <rex/runtime.h>
#include <rex/ui/window.h>
#include <rex/ui/windowed_app_context.h>

REXCVAR_DEFINE_BOOL(menu_b_quit, true, "UI", "B on the main menu closes the game");
// Read by the native renderer each frame (native-plugin/patches/0013-menu-hint.patch); set here, not by hand.
REXCVAR_DEFINE_INT32(menu_hint, 0, "UI", "Menu hint the renderer draws: 0 none, N the Nth of menu_hint_images; set by the game");
REXCVAR_DEFINE_STRING(menu_hint_images,
                      "b_quit,b_quit_ps,b_quit_fr,b_quit_ps_fr,b_quit_de,b_quit_ps_de,b_quit_it,b_quit_ps_it,b_quit_es,"
                      "b_quit_ps_es",
                      "UI", "The menu hints' images, hints/<name>.png, comma-separated: each language's Xbox and PS pair");
// 1624: the 200 px images end at 1824, where the first 122 px "B Quit" (at 1702) did.
REXCVAR_DEFINE_STRING(menu_hint_pos, "1624,982", "UI", "Where the menu hint goes: x,y in 1080p pixels of the picture");

namespace eatlead::pad_prompts {
bool PlayStation();  // pad_prompts.cpp
}  // namespace eatlead::pad_prompts

namespace {

struct MenuActions {
  const char* language;
  uint32_t main_menu_show;
  uint32_t loading_screen_show;
};
constexpr MenuActions kLanguages[] = {
    {"English", 0xF3AC0958, 0xF5D8B13C}, {"French", 0xF3AC0CE8, 0xF5D8B2FC}, {"German", 0xF3AC0908, 0xF5D8B1CC},
    {"Italian", 0xF3AC0B48, 0xF5D8B36C}, {"Spanish", 0xF3AC0D08, 0xF5D8B1FC},
};
constexpr auto kWait = std::chrono::milliseconds(150);

using Clock = std::chrono::steady_clock;

struct State {
  std::mutex mutex;
  bool front_end = false;  // the main menu has shown since the last loading screen
  bool submenu = false;    // a screen opened on top of it and hasn't closed yet
  Clock::time_point changed;
  bool pending = false;    // B pressed there; quit unless a screen opens or closes first
  Clock::time_point pressed;
  bool quitting = false;
  const MenuActions* language = nullptr;  // set at the first main menu Show
};

State& S() {
  static State s;
  return s;
}

void RequestQuit() {
  REXLOG_INFO("menu_b_quit: B on the main menu, closing the game");
  auto* runtime = rex::Runtime::instance();
  if (!runtime) return;
  auto* window = runtime->display_window();
  auto* app = runtime->app_context();
  if (window && app) app->CallInUIThread([window] { window->RequestClose(); });
}

}  // namespace

namespace eatlead::menu_quit {

void OnShow(uint32_t action) {
  State& s = S();
  std::lock_guard<std::mutex> lock(s.mutex);
  s.pending = false;
  s.changed = Clock::now();
  if (!s.language) {
    for (const auto& l : kLanguages) {
      if (action == l.main_menu_show) {
        s.language = &l;
        REXLOG_INFO("menu_b_quit: main menu actions for {}", l.language);
      }
    }
  }
  if (s.language && action == s.language->main_menu_show) {
    if (!s.front_end) REXLOG_INFO("menu_b_quit: main menu");
    s.front_end = true;
    s.submenu = false;
  } else if (s.language && action == s.language->loading_screen_show) {
    s.front_end = false;
  } else if (s.front_end) {
    s.submenu = true;
  }
}

void OnHide(uint32_t) {
  State& s = S();
  std::lock_guard<std::mutex> lock(s.mutex);
  s.pending = false;
  s.changed = Clock::now();
  s.submenu = false;
}

// Each poll of the controller: `pressed` are the buttons newly down since the last poll.
void OnPad(uint16_t pressed) {
  if (!REXCVAR_GET(menu_b_quit)) {
    if (REXCVAR_GET(menu_hint) != 0) REXCVAR_SET(menu_hint, 0);
    return;
  }
  State& s = S();
  bool quit = false;
  {
    std::lock_guard<std::mutex> lock(s.mutex);
    const auto now = Clock::now();
    const bool on_top = s.front_end && !s.submenu && !s.quitting && now - s.changed >= std::chrono::milliseconds(400);
    // The language's pair in menu_hint_images (kLanguages' order): 1 + 2 * language, + 1 for the PlayStation one.
    const int32_t pair = s.language ? int32_t(s.language - kLanguages) : 0;
    const int32_t hint = !on_top ? 0 : 1 + 2 * pair + (eatlead::pad_prompts::PlayStation() ? 1 : 0);
    if (REXCVAR_GET(menu_hint) != hint) REXCVAR_SET(menu_hint, hint);
    if (s.pending && now - s.pressed >= kWait && !s.quitting) {
      s.pending = false;
      s.quitting = quit = true;
    }
    if ((pressed & 0x2000) && s.front_end && !s.quitting) {  // B
      s.pending = true;
      s.pressed = now;
    }
  }
  if (quit) RequestQuit();
}

}  // namespace eatlead::menu_quit
