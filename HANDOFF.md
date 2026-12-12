# Eat Lead: The Return of Matt Hazard: handoff

Xbox 360 static recompilation of *Eat Lead: The Return of Matt Hazard* (Vicious Cycle / D3 Publisher,
2009), built with the same ReXGlue SDK build and native renderer as The Bourne Conspiracy port
(`thegh0sts/bourne-conspiracy-x360-recomp`; see its `docs/HANDOFF.md` for the shared routine).
Started 2026-11-19. **This file is how work resumes after a context reset:** update it (here and the project
copy `eat-lead/HANDOFF.md`) whenever something is found, decided or changed, and keep "Resume here" current.

## Resume here (updated 2026-12-12 17:05)

- **Launcher: Game setup tab, options from WWOF (12 Dec 16:44, user; written to the PC, not run or built):**
  1. Tab "Game files" -> **"Game setup"** (TABS, show_tab, update notice/status texts). 2. **Achievement pop-ups**
  moved to Game setup > Game (was Display > Overlays). 3. **Game language removed**: no launcher setting; the game
  follows Windows' display language when the disc has it, else English (`game_language()`, launcher_text
  system_language + GAME_LANGUAGE_CODE), as the 360 followed its dashboard; user_language, the achievements' names
  and the launcher's own language follow it. Saved "language" / "launcher_language" / "fullscreen" are dropped by
  load_settings. A hand edit of user_language in eatlead.toml is still kept (toml sync). 4. **From WWOF:**
  Display: **Display mode** Fullscreen (SDK fullscreen_exclusive) / Borderless (default; what the Fullscreen switch
  was) / Windowed, migrated from "fullscreen"; **Screen** (SDK monitor; shown with 2+ screens); **Upscaling**
  Bilinear / AMD FSR 1 / AMD CAS (SDK present_effect; Windows only; FidelityFX DLL not needed for these, SDK 0018).
  Graphics: **Render threads 4** (native 0103 upload worker, BOTS_GFX_UPLOAD_WORKER; Auto 4 with >= 12 logical
  processors); **Graphics card** (SDK vulkan_device via vulkan_gpus()/gpu_index, saved by name). Audio (Output |
  Mix): **Speaker setup** Auto / Stereo / Headphones, **Dialogue boost**, **Mute in the background** (default on):
  `src/audio_options.cpp/.h` (WWOF's, namespace eatlead::audio; Setup() in EatleadApp::OnPreSetup, FocusChanged in
  OnWindowFocusChanged), in CMakeLists, needs **SDK patch 0023-audio-stereo-output** (WWOF's 0042; only patch touching
  sdl_audio_driver.cpp in either set) -> **OWN_PATCHES own23, SDK bundle el8**. Credits + AMD FidelityFX. Not taken
  (don't apply): V-sync (Eat Lead needs the guest vsync off for its 60 FPS mode), 90/120/uncapped (engine steps a
  fixed time), ultrawide, skip intro, full-res lighting, motion blur (WWOF game hooks). 26 strings with WWOF's
  translations. Checked in the cloud: compile, names, settings migration and cvars for each display mode.
  **Test:** `tools\build_native.bat` (own23: full SDK rebuild), build the game, launcher: each display mode, Screen
  (2 screens), FSR 1 / CAS, Graphics card, Render threads 4, Headphones / Dialogue boost (log "audio: speakers=..."),
  Alt+Tab mutes. A release needs GAME_VERSION bumped (fov, aim_zoom, audio options are game changes).
- **Launcher layout from WWOF + banner/theme from the "EAT LEAD RECOMP" artwork (12 Dec 16:26, user; written to the
  PC, not run: no Tk in the cloud):** the WWOF launcher's layout (itself 007's 0.3.0) ported by hand into
  eatlead_launcher.py / eatlead_installer.py, Eat Lead's settings kept. **Art:** `tools/make_launcher_art.py` (Pillow)
  makes `installer/art/header_L.png` (980x170, launcher), `header_S.png` (980x150, installer) and `ground.png` (980x120)
  from `tools/art/eatlead_recomp.jpg` (the user's PNG saved as JPEG q92, 570 KB: the PNG's 2.9 MB is over the leak
  scan's 1 MB): the logo block (EAT LEAD, subtitle, RECOMP; greys around it darkened, edges faded) on the left, Matt
  from the top of the art in the middle, dark space on the right; ground = generated smoke noise + a few embers on
  GROUND_TOP #3a2216 -> GROUND_BOTTOM #140b07 (the art has no strip without a figure). **Installer module:** new
  colours (UNLIT/UNLIT_HOVER/EDGE = the old FIELD_BG/FIELD_HOVER/BORDER, WARN #ff7a1a flames, TAB_OFF, GROUND_*,
  ON_GROUND(_DIM), GROUND_OFF, KNOB, TROUGH), HEAD_FONT **Impact** (closest to the logo's block letters; WWOF uses
  Bahnschrift), dark_title_bar, art(), ground_colour, PosterHeader, GroundBar, ground_button, SlimScrollbar,
  flat_button (secondary_button removed). InstallView: PosterHeader "S" (launcher-language combobox + slogan at the
  right), the steps on a PANEL card, Back / Open log / INSTALL on the ground (`_go()` keeps INSTALL in capitals and
  re-lays the ground). WWOF's accordion install screen was **not** ported (it's built around WWOF's disc/editions
  code). **Launcher:** header with the launcher-language selector (Game/EN/DE/FR/ES/IT), update notice, PLAY (Impact
  20) and version; RoundedTab row; pages in two columns of groups (compact rows, names right-aligned in capitals,
  copper headings) with the description line at the bottom (notes become hover hints); selectors with arrows instead
  of button groups; slide switches; WWOF slider; Saves as WWOF (striped, copper headings, flat buttons; Folder column
  kept); achievements with SlimScrollbar and the page wheel; Credits in two columns; GroundBar footer (Save settings,
  Quit, status, Close launcher switch, Defaults); orange banner for rebuild / wrong exe. Groups: Game files =
  Install / Help | Game / Updates (update details under Check for updates); Display = Window / Overlays | Picture /
  Frame rate; Graphics = Picture | Performance; Audio = Language | Output; Controls = Input | Controller. Window
  980x730. 13 new strings with WWOF's translations appended to launcher_text.py (CRLF kept). Builds bundle art/
  (build_installer.bat/.sh `--add-data art`, EatLead.spec). Checked in the cloud: compile, undefined/unused names,
  settings -> cvars, a PIL mock-up (outputs: eatlead-launcher-mockup.png). **Test:** `python installer\eatlead_launcher.py`
  (needs installer\art beside it), every tab, hover hints, selectors (click/arrows/wheel), sliders, the install
  screen (Game files > Reinstall...), a non-English launcher (tab widths, translated headings), then build_installer.
  **Launcher language selector removed (user, 12 Dec 16:36):** none in the header or on the install screen; the
  launcher always follows the game's language (Audio > Game language; resolve("same", ...)), the installer Windows'
  language. The saved "launcher_language" setting is now ignored. _launcher_language / _relabel_install removed;
  InstallView no longer takes on_language / language_choice. PLAY sits higher in the header (head_top 40).
- **Aiming zoom (12 Dec, user: "make zoom aim adjustable"; written to the PC, not built):** `--aim_zoom` (default
  1.0, 0-3) in `src/fov.cpp`. The view object's angle is a spring at +3516 (current +0, target +4, speed +8; eased by
  sub_82171B28; target set by sub_82168618(spring, target f1, time r5 in 1/600 s, 0 = at once)). Its target is set
  only by sub_8219C220 (reset to the settings angle) and the visual-script action **"Camera Op"** (gcDoCameraOp, run
  method sub_822527F0, a switch on the op; vtable entry at 0x820118FC), whose set-angle op calls
  **sub_821D7AC8(view, angle f1, time r5)**: hooked. A narrower angle than base (settings +80, else 75) is treated as
  a magnification m = tan(base/2)/tan(angle/2), scaled m' = 1 + (m-1)*aim_zoom, angle' = 2 atan(tan(base/2)/m')
  (75 base, 40 zoom: Off 75, Half 52.6, Original 40, Stronger 32.2). Wider angles pass unchanged. fov_scale still
  applies after it (sub_8210E450). **Unverified:** that aiming actually goes through Camera Op (no other code sets
  the target; the camera profile switch sub_82172B98 turned out to be colour/fog values, not camera); scripted
  cutscene zoom-ins would follow it too. Logs the first 24 calls: "camera op fov: 40.0 over 120 (base 75.0,
  aim_zoom 0.50) -> 52.6". Launcher: Display > "Aiming zoom" Off / Half / Original / Stronger (0 / 0.5 / 1 / 1.5,
  settings "aim_zoom"), translated. **Test:** set Half, aim with a pistol and the sniper rifle; game.log should
  show camera op fov lines at each aim. If nothing is logged when aiming, the zoom is done another way: then look
  for what moves the camera on aim. Line endings: launcher_text.py and CMakeLists.txt are CRLF on the PC (restored
  after the first FOV write had made them LF); eatlead_launcher.py / eatlead_installer.py are LF.
- **Field of view (12 Dec, user: "do we have controllable fov?" no -> add it; written to the PC, not built):**
  `src/fov.cpp`, `--fov_scale` (default 1.0, range 0.5-2.0), in CMakeLists. Found in the decrypted default.xex
  (basic compression, not LZX: 0x420000 data + 0x1E0000 zeros, 0x8000 + 0x8000, 0x78000; retail AES key). The camera
  keeps six frustum planes at +32 (near, far, four sides) and builds its projection from them (sub_820E0640 via
  sub_820EB438). **sub_8210E450(camera, fov f1 degrees, near f2, far f3)** is the cameras' "set perspective":
  sub_820EB1B0 turns fov (across the wider side: horizontal at 16:9) into h/v angles, sub_822622E8(planes, h, v,
  near, far) makes the planes, sub_820EB138 copies them in. Callers: sub_82135F38 (camera set-up: fov from the
  settings object *(0x8244DD9C) +80, near +84, far +88; fallback 75 / 0.05 / 600), sub_821726D0 / sub_821729A8
  (player camera, fov at owner +3516, eased by sub_82171B28: aiming zoom). Hooked: f1 times fov_scale (capped 150),
  so zoom keeps its proportion; sub_8210E4C0 (viewport change) reads angles back from the planes, no double scaling.
  Not scaled: direct callers of sub_822622E8 (shadow / render-to-texture views, 90x90 in sub_8214B530 /
  sub_82154988); whether any cutscene camera goes through sub_8210E450 is unchecked. Logs the first 8 angles ("fov:
  camera 75.0 -> 90.0"). Launcher: Display > "Field of view" Original / +10% .. +40% (settings "fov", cvar
  fov_scale, LAUNCHER_CVARS), translated. **Test:** build, launcher +20%, check the log line, gameplay view wider,
  aiming zoom still zooms, cutscenes, the HUD crosshair still on target, models not switching detail (as 007's pistol
  LOD at wide FOV). A game change: a release needs GAME_VERSION bumped (installs rebuild).
- **Launcher colour theme from the "Eat Lead Recomp" artwork (4 Dec 22:10, written to the PC, not built):** all
  colours now in one block in eatlead_installer.py (the launcher imports them): BG #120a07 (logo outline), PANEL
  #1e1410, FG #f6e6cc (logo cream), DIM #a8988b (smoke), ACCENT #dd8d50 (logo copper) with dark ON_ACCENT #1b0803
  text, ACCENT_HOVER #f6b272, FIELD_BG / FIELD_HOVER / BORDER #2b201b / #382a22 / #5a3e2e, TRACK_OFF, BUTTON_BG /
  BUTTON_ACTIVE, LOG_BG, DISABLED_ON_ACCENT. Previously unstyled buttons (Quit, Defaults, Open log, Back, Browse,
  banner button, Download and update), the install screen's path entry, the saves list's heading / selection and the
  scroll bars now use it too (secondary_button()). Contrast: FG on BG 16:1, DIM on PANEL 6.5:1, text on copper
  7.4:1. **Test:** build_installer, run dist\EatLead.exe: install screen, every launcher tab, Saves selection,
  hover / focus, Installing... (disabled copper button).
- **State:** v0.1.0 (19 Nov) and v0.1.1 (27 Nov) released on GitHub (`EatLead.exe`). Last release commit `405a641`.
  **Pushed 30 Nov 23:10: `598755c` on main** (areas 1-2, Bourne 0.3.8 ports, 0127 cyan fix, 1080p back; diagnostics
  in patches-off). Local main now tracks origin/main. The Bourne 0.3.9 / 007 0.2.6 ports below are committed and
  pushed (user, 1 Dec). Area 2 A/B passed (Render threads 1 vs 3: "no issues so far"). Area 3 tested, committed and pushed (below).
  Area 4 tested ("game works", 19:28) and committed.
  Desktop shortcut fix tested from a rebuilt installer (user, 20:31: "shortcut fixed").
  PlayStation title text checked in another language (user, 20:34). Linux version and "Press OPTIONS to start" in
  all five languages both done (user, 22:13). **Released as v0.2.0** (user's choice, not
  0.1.2): CMakeLists project/EATLEAD_RELEASE, launcher VERSION / GAME_VERSION and README status 0.2.0,
  docs/release-0.2.0.md. Release steps: commit, rebuild the game and installer (launcher shows 0.2.0), tag v0.2.0,
  `gh release create v0.2.0 installer\dist\EatLead.exe --notes-file docs\release-0.2.0.md`.
  **After the release:** decal-on-decal flicker (24-bit depth rounding idea), a full install from a disc image, .wmv
  videos, other fractional scales, play past the first level.
- **Linux version (1 Dec 21:15, written; user 22:13: fixed / done; user's request: "make a linux workflow so we can
  release a linux version"):** ported from the Bourne port's Linux build (Eat Lead's installer is Bourne's). The game builds on the
  player's PC inside Bourne's build image `ghcr.io/thegh0sts/tbc-build:sniper-1` (Podman or Docker; Steam Runtime
  sniper, clang 21: runs on glibc 2.31+ and the Steam Deck). **Files:** `.github/workflows/linux.yml` (tag v* or by
  hand: pulls the image, takes the Linux SDK bundle `rexglue-sdk-0.10.1-elN-linux-amd64.zip` from this repo's "sdk"
  pre-release or builds and uploads it (made the first time), builds `EatLead-linux-x86_64` in the image, adds it to
  the tag's release after waiting for `gh release create`); `tools/linux/build_sdk_in_container.sh` (reads SDK_TAG,
  SKULL_COMMIT, PATCHES from build_sdk.bat and SDK_BUNDLE from build_installer.bat; + Skullburglar's Linux patches
  0012 0013 0014 0022; no Xenos, no FidelityFX) and `build_sdk.sh` (by hand, Docker); `installer/build_installer.sh`;
  `installer/icon.png`; `docs/linux.md`. **Code:** eatlead_installer.py (IS_WINDOWS / IS_LINUX, data_home
  ~/.local/share/EatLeadPC, host_env, open_path, extract_zip keeping exec bits, ensure_container / container_command
  / build_linux / make_launchers_linux (Play.sh, eat-lead.desktop in applications and on the desktop),
  copy_plugins_and_licences, Linux install note, icon.png); eatlead_launcher.py (LAUNCHER_ASSET
  EatLead-linux-x86_64 for the update check, user data $XDG_DATA_HOME/eatlead, open_path, librexgpu-native*.so
  check, locate dialog); launcher_text.py (the 5 container strings, from Bourne's translations); CMakeLists
  (librexgpu-native[rd].so from the SDK's lib/, runtime .so beside the game, FidelityFX DLL steps Windows only);
  src/frame_pacing.cpp (Bourne's: clock_nanosleep), gpu_preload.cpp (dlopen + BOTS_GFX_DEPTH_BIAS_SCALE=4 via
  setenv), version_log.cpp (options from /proc/self/cmdline), pad_prompts.cpp (/proc/self/mem + readable
  /proc/self/maps regions). **Checked in the cloud:** Skullburglar's Linux patches + Eat Lead SDK 0001-0022 apply on
  v0.10.1; the Linux install steps run (bundle unpacks with exec bits, container command, Play.sh, .desktop); the
  changed sources compile for Linux (clang) and their Windows branches against stub headers; the title-text scan finds
  and rewrites text on a write-protected page; workflow YAML parses; the sed name lookups read the real files.
  **Done (user, 22:13).**
- **B quits / "B Quit" hint in every language (1 Dec 20:20, built and tested by the user):** the hint and B-quit only
  worked in English: menu_quit.cpp knew the main menu and loading screen by English's action addresses, and every
  language's text files move the objects. --menu_trace in all five (logs 089-095): the same action sequence, other
  addresses. Main menu / loading screen Show: eng F3AC0958 / F5D8B13C, fre F3AC0CE8 / F5D8B2FC, ger F3AC0908 /
  F5D8B1CC, ita F3AC0B48 / F5D8B36C, spa F3AC0D08 / F5D8B1FC. kLanguages holds the pairs; the first main menu Show
  picks the language (logged "main menu actions for <language>") and only its pair counts after that. User: works
  in every language (20:24). **Translated hint (20:20, tested by the user 20:29: right language in each):** tools/make_hints.py makes b_quit[_ps]_fr / _de /
  _it / _es.png ("Quitter", "Beenden", "Esci", "Salir"; the original discs, label in DejaVu Sans Condensed matched to
  the original "Quit"); all ten images 200x44 with the content on the right (English's pixels unchanged, only
  padded); menu_hint_images lists the five pairs, menu_quit picks 1 + 2 * language (+1 PlayStation); menu_hint_pos
  1624,982 (right edge still 1824). The installer copies assets\hints\*.* already.
  **Menu character model missing in non-English runs (1 Dec 19:35): not reproduced** (later runs in all five languages
  with and without PlayStation prompts showed it; tile log identical French vs English). Likely the first runs after
  clearing the pipeline cache (draws wait for their pipelines). Native **0128-tile-resolve-log** (diagnostic:
  BOTS_GFX_NO_TILES=1, BOTS_GFX_TILE_LOG=1) is in native-plugin/patches; move it to patches-off before committing.
  Note: the menu model is drawn into a 1024x1024 target in two tiles (704 + 320: 1C071000 into 1C05B000), so
  BOTS_GFX_NO_TILES=1 hides its right part in any language.
- **"Press OPTIONS to start" in all five languages (1 Dec 19:40; done, user 22:13):** src/pad_prompts.cpp.
  The title text is string 38C50007 in each Games/<lang>/0000000100000001.loc: eng "Press the START button" (22), fre
  "Appuyez sur touche START" (24), ger "START-Taste drücken" (19), ita "Premi Pulsante START" (20), spa "Pulsar el
  Botón START" (21). PlayStation text: "Press OPTIONS to start", "Appuyez sur OPTIONS", "OPTIONS drücken", "Premi
  tasto OPTIONS", "Pulsar Botón OPTIONS", padded with spaces on both sides to the original's length (the table can't
  grow). Texts are char16_t now (ü / ó); one guest-memory scan looks for all five; scanning stops once any is
  found (only the game's language is loaded). Checked in the cloud: compiles (stub headers), each original matches its
  .loc once, lengths equal.
- **Area 4 (1 Dec 19:25; built and tested by the user 19:28: "game works"; committed and pushed 1 Dec):** 007's native 0115-0117 and 0119-0121 and 007's SDK 0032 as **SDK
  0022-native-device-extensions** (VK_KHR_push_descriptor, extended dynamic state 1/2/3, pipeline libraries enabled
  when offered; comments renumbered, code unchanged). 0115 push descriptors for the pixel shader's textures (on;
  BOTS_GFX_PUSH_DESCRIPTORS=0 off; pipelines rebuilt once at the first start), 0116 hot page draw limit (a hot page
  read by more than BOTS_GFX_HOT_MAX_DRAWS draws a frame, default 16, goes back to protection), 0117 extended dynamic
  state (**off**: in 007 a pistol switched looks between frames; BOTS_GFX_DYNAMIC_STATE=1 to try), 0119 plain upscale
  compares in pixels (MSAA letterbox fix in 007), 0120 decal depth slack (draws on D24FS8 with depth test, no depth
  write, no guest bias get 8 float32 steps; BOTS_GFX_DECAL_DEPTH_SLACK=n, 0 off; may not touch Eat Lead's
  decal-on-decal flicker, whose decals have a guest bias), 0121 SMAA 1x (BOTS_GFX_SMAA=1). Launcher: Anti-aliasing
  Off / SMAA / FXAA (as 007; default still FXAA; always sets BOTS_GFX_SMAA). OWN_PATCHES own22, SDK bundle **el7**.
  Checked in the cloud: native patches apply cleanly after area 3; SDK 0022 after 0001-0021; launcher compiles.
  **Test:** build_native (full SDK rebuild), build, delete `Documents\eatlead\cache\native`, first level at 1x and
  2x, the checkpoint cinematic, SMAA vs FXAA (BOTS_GFX_SMAA=1 with BOTS_GFX_FXAA=0), decals (posters, bullet holes)
  for any change; then optionally BOTS_GFX_DYNAMIC_STATE=1.
- **Area 3 (1 Dec 19:00; built and tested by the user 19:14: the checkpoint cinematic's heat haze shows with no cyan; committed and pushed 1 Dec):** 007's native 0102-0114 (no 0108: dropped in 007) and 007's SDK
  0029-0031 as **SDK 0019-cp-before-guest-write, 0020-packet-profile, 0021-invalidation-pages** (references to the SDK
  numbers in the native patches' comments renumbered to match; code unchanged). 0102 upload hoisting (on;
  BOTS_GFX_HOIST_UPLOADS=0 off), 0103 upload worker (BOTS_GFX_UPLOAD_WORKER=1, needs SDK 0019), 0104 tracker read
  bitmap + memo (BOTS_GFX_TRACKER_MEMO=0 off), 0105 CP packet profile (needs SDK 0020; BOTS_DRAW_PROFILE=1 +
  BOTS_CP_PACKETS=1), 0106 PM4 fast path (on; BOTS_GFX_FAST_PM4=0 off), 0107 hoist diagnostic (BOTS_GFX_HOIST_DIAG=1),
  0109 memory sync profile, 0110 texture index by 64 KB block (on; BOTS_GFX_TEXTURE_INDEX=0 off), 0111 stream
  diagnostic (BOTS_GFX_STREAM_DIAG=1), 0112 hot vertex pages (on; BOTS_GFX_HOT_PAGES=0 off), 0113 draw sub-phase
  profile, 0114 draw trims. SDK 0021: BOTS_GFX_INVALIDATION_PAGES=1..32 (unset = SDK's 64, unchanged). OWN_PATCHES
  own21, SDK bundle **el6**. Checked in the cloud: native 0102-0114 apply cleanly (no fuzz) on Skullburglar 67aacb2 +
  Eat Lead's set (0001-0029, 0090-0100, 0118, 0122, 0127); SDK 0019-0021 apply in order after 0001-0018. **Test:**
  build_native (full SDK rebuild), build, delete `Documents\eatlead\cache\native`, first level at 1x and 2x: same
  picture as before; if anything is off, A/B with BOTS_GFX_HOT_PAGES=0, BOTS_GFX_FAST_PM4=0, BOTS_GFX_HOIST_UPLOADS=0
  one at a time. BOTS_DRAW_PROFILE=1 for the per-frame profile lines in the log.
- **Bourne 0.3.9 / 007 0.2.6 fixes ported (1 Dec 18:45, user: "add the same SDK patches to Eat Lead"; built,
  tested, committed and pushed by the user, 1 Dec):** SDK 0017-config-save-escape (the debug menu's Save to config wrote strings
  unescaped: Windows paths such as log_file made eatlead.toml unparseable, so every setting in it was ignored; values
  from the command line / environment are no longer saved), 0018-fidelityfx-delay-load (rexruntime delay-loads
  amd_fidelityfx_dx12*.dll, only fsr2/fsr3 use it with a fallback to fsr; rexglue_setup_target copies it unless
  REXGLUE_COPY_FIDELITYFX OFF), Skullburglar 0031 ("Too few processor cores" logged once) in PATCHES. OWN_PATCHES
  own18, SDK bundle **el5**. CMakeLists sets REXGLUE_COPY_FIDELITYFX OFF when the SDK has it and removes the
  FidelityFX and Xenos DLLs left beside eatlead.exe. Launcher: repair_toml_line (fixes eatlead.toml lines already
  broken that way before each sync); **Audio tab** (after Graphics) with Game language (moved from Game files; the
  Game subheading there went with it, and its trace_add for _game_language_changed moved from the Display page) and
  Audio buffer Normal / Large / Largest (audio_maxqframes 8 / 16 / 32). Translations from Bourne. Checked in the cloud:
  the SDK patches apply on v0.10.1 + Skullburglar's set (with 0031) + 0001-0016; the launcher compiles and the repair
  round-trips a broken file. Test: build_native (full SDK rebuild), build, dumpbin /dependents rexruntimerd.dll
  (amd_fidelityfx under "delay load"), no FidelityFX DLL beside eatlead.exe, the launcher's Audio tab, a debug-menu
  save that survives a restart.
- **Bringing over 007's renderer work, one area at a time (user, 29 Nov).** Eat Lead's native patches 0001-0015 and
  SDK patches 0001-0013 were byte-for-byte 007's (except 0013's hint size limit), so 007's later patches stack on top
  in 007's order. Areas: (1) 0016-0029 + SDK 0014: correctness and render scale (point lists, shaders copied at load,
  plain upscale, render-scale texture weights, resolve into a taller texture, shadow/depth guest weights) and the
  first draw-CPU round (0028, 0029); 007-only bits (0021/0022 texture replacement lists, 0027 fastfile shader refs)
  ride along inert. (2) 0090-0100 + SDK 0016: draw memo, recording thread, index table, texture reload hash, texture
  worker, trace-now, keyboard prompt lists. (3) 0102-0114 + SDK 0029-0031: upload hoisting / worker, PM4 fast path,
  hot pages, draw trims. (4) 0115-0121 + SDK 0032: push descriptors, extended dynamic state (off), decal depth slack,
  SMAA. Each needs build_native + a check in game (1x and 2x; the 4-target deferred scene in two tiles is what 007
  never had). **Numbering (30 Nov):** native patches keep 007's numbers (0090-0100, 0102-0121, 0122 stats interval), so
  Eat Lead's set is 007's set; SDK patches 0015/0016 are Eat Lead's own numbers for the Bourne ports below, so 007's
  SDK 0029-0032 will get the next free numbers here (0019 on: 0017 / 0018 are the Bourne 0.3.9 fixes).
- **Area 2 written (30 Nov 20:10, not built; on top of area 1 and the Bourne ports):** 007's native 0090-0100
  copied unchanged: 0090 frame capture (BOTS_GFX_CAPTURE; native-plugin/CMakeLists.txt now lists
  src/gfx/frame_capture.cpp), 0091 CP profile, 0092 draw memo (on; BOTS_GFX_DRAW_MEMO=0 off), 0093 recording
  thread (BOTS_GFX_RECORD_THREAD=1), 0094 index table (BOTS_GFX_INDEX_FLAT=0 off), 0095 texture reload hash
  (BOTS_GFX_RELOAD_HASH=0 off), 0096 two-line hints, 0097 trace-now, 0098 keyboard prompt lists (inert without
  prompts/keyboard.txt), 0099 texture worker (BOTS_GFX_WORKER=1), 0100 vertex shaders in traces. Checked: all apply
  in order on Skullburglar 67aacb2 after 0001-0029, then 0122. No SDK patch needed (0098's keyboard detection is game
  code in 007). Launcher Graphics **Render threads** Auto / 1 / 2 / 3 (Auto: 3 with >= 8 logical processors, 2 with
  >= 4), always sets BOTS_GFX_RECORD_THREAD and BOTS_GFX_WORKER; translated. **Test:** build_native + game build,
  delete `Documents\eatlead\cache\native`, play at 2x with render threads 1 then 3 (env vars, or the launcher):
  same picture, no flicker or missing objects; FPS counter Detailed for the difference. Then area 3.
- **Area 1 written (29 Nov 23:00, not built):** native-plugin/patches 0013 (007's: hint up to 256x48) and
  0016-0029 copied from 007; tools/sdk-patches/0014-render-scale-texture-weights; OWN_PATCHES own14. Checked in the
  cloud: all 29 native patches apply on Skullburglar 67aacb2, and Skullburglar's SDK patches + our 14 apply on SDK
  v0.10.1. **Own SDK folder:** `C:\rexglue-src-eatlead` (build_sdk.bat / build_native.bat / build_installer.bat
  defaults, README): the shared `C:\rexglue-src` let Bourne's builds replace Eat Lead's renderer. SDK bundle el3.
  Test: `tools\build_native.bat` (first run clones and builds the SDK into the new folder), reconfigure with
  `-DCMAKE_PREFIX_PATH=C:/rexglue-src-eatlead/rexglue-sdk/out/install/win-amd64`, build, delete
  `Documents\eatlead\cache\native`, play the first level at 1x and 2x; also try 1.5x (BOTS_GFX_RENDER_SCALE=1.5):
  0024's texture weights may or may not fix the green/orange stripes (those came from vPos, SDK 0012).
- **Bourne 0.3.8 launcher/installer/SDK fixes ported (30 Nov, user: "get started with the same optimizations for eat
  lead"; written to the PC, not built or run, uncommitted, on top of area 1):**
  1. **Settings in `eatlead.toml`** (Bourne 8bcfc5b): `game_args` now returns only `--gpu_plugin native`;
     `game_cvars(s, screen)` gives every launcher-owned cvar explicitly (fullscreen, resolution, video_mode_*,
     window_*, vsync false, frame_rate, show_fps(_detail), achievement_popups, brightness, user_language,
     left/right_stick_deadzone_percentage, vibration_strength, vibration, pad_prompts, menu_b_quit);
     `sync_game_toml` writes them into `eatlead.toml` beside eatlead.exe before each Play. Most recent change wins:
     a value edited by hand stays until that setting is changed in the launcher (state in settings.json
     `toml_written`); the status line says "From eatlead.toml: ..." for kept values. Tested in the cloud (write,
     hand edit kept, launcher change wins, other tables untouched). SDK patch **0015-config-before-paths** (Bourne's
     0017: eatlead.toml read before the path settings).
  2. **Install from an extracted game folder** as well as the ISO (Bourne 3ec89d8): FolderSource / game_folder /
     open_source, `source_is_install` (the install's own game folder is never deleted or copied over itself),
     title ID 445007EB checked before copying, **Folder...** button on the install screen. README updated.
  3. **Fresh game.log each start** (previous kept as game.previous.log; the crash report also takes it, install.log
     and eatlead.toml) and native patch **0122-stats-interval** (007's number; first written as 0030) (`BOTS_GFX_STATS_FRAMES`; launcher 3600, 600 with the
     new Game files switch **Detailed logs**, default off).
  4. **SDK without Xenos, RelWithDebInfo only:** SDK patch **0016-xenos-plugin-optional** (Bourne's 0018:
     REXGLUE_BUILD_XENOS, codegen installed from RelWithDebInfo, MAP_IMPORTED_CONFIG fix); build_sdk.bat
     `-DREXGLUE_BUILD_XENOS=OFF` for the native build, install folder wiped first, RelWithDebInfo only; OWN_PATCHES
     **own16**; build_installer.bat leaves `share/vulkan` out, SDK bundle **el4**; CMakeLists
     `rexglue_setup_target(eatlead)` (no `GPU_PLUGINS xenos`); installer `sdk_codegen()` finds rexglue.exe or
     **rexgluerd.exe** and re-unpacks the bundle when the codegen is missing. `--gpu_plugin xenos` no longer exists
     in these builds (it was a blank screen anyway).
  Checked in the cloud: SDK patches 0001-0016 apply on v0.10.1 + Skullburglar's set; native 0001-0029 + 0122 apply on
  Skullburglar 67aacb2; both Python files compile; new strings translated (launcher_text.py, from Bourne's).
  **Test:** `tools\build_native.bat` (own16: full SDK rebuild), reconfigure + build the game; in the dev build the
  codegen is now `bin\rexgluerd.exe`. Then `cd installer`, `build_installer.bat`, run `dist\EatLead.exe`: Play (check
  eatlead.toml appears beside eatlead.exe in the install, game.log starts fresh), edit frame_rate in eatlead.toml by
  hand and Play again (kept, status line says so), change FPS in the launcher (launcher wins); Game files ->
  Reinstall (SDK el4 unpacked, codegen rexgluerd.exe found); a fresh install from **Folder...** with
  `eatlead-game`. Expect the SDK zip around 35 MB (was ~57).
- **Desktop shortcut fix (from 007's 0.2.1):** "Eat Lead: The Return of Matt Hazard.lnk" has a colon, which on NTFS
  made an empty file "Eat Lead" with the shortcut in an alternate data stream (wouldn't open, no icon). Now
  shortcut_name() = "Eat Lead - The Return of Matt Hazard.lnk", on the desktop Windows really uses
  (SHGetFolderPath, desktop_dir(); OneDrive), the old leftover removed, icon falls back to the launcher exe, and the
  log says where it went. The launcher's crash report also uses desktop_dir(). Existing installs: Reinstall.
  **Redone 30 Nov 23:20 (written to the PC, not built or committed):** it had been lost (not on the PC or GitHub);
  ported again from 007's qos_installer.py: eatlead_installer.py desktop_dir() / shortcut_name(), leftover removal,
  icon fallback, log line; the launcher's crash report imports desktop_dir(). Test: build_installer, Reinstall, check
  the desktop for "Eat Lead - The Return of Matt Hazard" (opens, has the icon) and that an old "Eat Lead" file is gone.
- **Cyan cinematic after a checkpoint: FIXED (30 Nov 23:00, native 0127-tile-resolve-fit, user confirmed).**
  An in-engine cinematic after the checkpoint autosave turned cyan at a camera cut and couldn't really be played on
  (repeatable; v0.1.1 too; every renderer switch and the old 0001-0015 renderer the same; Xenia Canary fine).
  **Cause:** the game copies its finished scene to two textures 4 KB apart, 1C05B000 (for the heat haze, ps
  D685E0A94641A068, which samples it with a wobble) and, from the cut on, also 1C05A000. TiledResolveBase (patch
  0012's tile rule: a resolve whose address falls inside an existing texture of the same format and size is a tile of
  it) took the whole-frame copy to 1C05B000 as tile 1 (x 32) of the 1C05A000 texture, so the scene went there and
  1C05B000 kept what was resolved to it earlier in the frame: a 512x512 16_16 shadow map (R16G16, host vkfmt 77). The
  haze read that as colour (red ~0, green/blue ~1) and after the cut its quad covers the screen: cyan. **Fix (0127):**
  TiledResolveBase gets the copied rect's end (guest x1/y1) and only takes a tile when the rect, moved to the tile's
  place, fits in the enclosing texture (Eat Lead's 704 + 576 tiles and 007's 512x2048 shadow atlas still do).
  **Wrong turns, for next time:** the grade lookup 09B4A000 (it held leftover memory but wasn't the cause), resolve
  invalidation (0123-keep-unchanged-resolves, a fluke, removed), the gamma ramp (0124: a plain grey 256-entry table,
  format 8888), render pass merging (0125: no draw samples its own target; ending the pass after each draw changed
  nothing). An earlier probe trace looked normal only because it was taken before the cut. **What found it:** a
  trace-now with BOTS_TRACE_PROBE while cyan (the pixel goes 0C0606 -> 00DDEE at the haze draw), then 0126's host
  image info / BOTS_TRACE_SNAP on that draw (t3 = 512x512 vkfmt 77 instead of 1280x720 RGBA8).
  **Diagnostic patches, moved to native-plugin/patches-off by the user (30 Nov 23:03):** 0123-memexport-log (memexport / mode-skip logs,
  BOTS_TRACE_PS_CONSTS), 0124-gamma-log (gamma state log at changes, BOTS_GFX_NO_GAMMA), 0125-split-passes
  (self-sampling draw log, BOTS_GFX_SPLIT_PASSES), 0126-trace-snap (resolved texture host info in traces,
  BOTS_TRACE_SNAP); move back into patches to use them again. 0127 applies with or without them.
- **1080p render resolution back (30 Nov 23:06):** at BOTS_GFX_RENDER_SCALE=1.5 the main menu and the checkpoint
  cinematic look right with 0127 (user), so the 19 Nov 1.5x "cyan cutscene" was the same tile-resolve bug. Launcher
  render resolution is 720p / 1080p / 1440p / 2160p again (SCALES, default still 2x; saved choices unchanged).
- **Open items:** full install from a disc image untested; decal-on-decal flicker; other fractional scales untested;
  .wmv videos; only the first level played.
- **Release lessons (from Bourne 0.3.8):** bump the SDK bundle name (el4 -> el5 ...) for any SDK or renderer change
  (the installer skips unpacking when `.eatlead-sdk` matches, and the game's rex_app.cpp comes from the SDK);
  bump OWN_PATCHES when a patch's content changes; no parentheses in `rem` lines inside batch `if (...)` blocks;
  test a release by rebuilding the installer and reinstalling (Play runs the install, not the repo build).

## Where things are

| What | Where |
|---|---|
| Project folder | `%USERPROFILE%\source\repos\EAT-LEAD-X360-PORT` |
| Game files (extracted disc) | `EAT-LEAD-X360-PORT\eatlead-game` (5.6 GB): `default.xex`, `Cinematics`, `Configurations`, `Games`, `LoadingScreens`, `Maps`, `Movies` (.wmv), `Regions`, `RenderConfig`, `Sounds`, `nxeart`, `$SystemUpdate` |
| GitHub repository | thegh0sts/EAT-LEAD-X360-PORT |
| SDK | ReXGlue v0.10.1 (`bd833a2`) with Skullburglar's SDK patches (including 0031) and the project's `tools/sdk-patches` (0001-0022, tag own22), built by `tools/build_sdk.bat` / `build_native.bat` into `C:\rexglue-src-eatlead\rexglue-sdk\out\install\win-amd64` (RelWithDebInfo only, no Xenos) |
| Native renderer | Skullburglar at `67aacb28670077e839f84931dee9b162526bbdb2` with the project's `native-plugin/patches` (0001-0029, 0090-0100, 0102-0117, 0118-0121, 0122: 007's set and numbers, from the 007 port after 0015; 0127 tile resolve fit: Eat Lead's own; diagnostics 0123-0126 in patches-off) |
| Runtime settings | `eatlead.toml` beside `eatlead.exe` (the launcher writes it) |
| User data | `Documents\eatlead` (saves, `cache\native` pipeline cache) |

## The game

- `default.xex`: title ID **445007EB**, media ID 4B85F016, version 6, disc 1 of 1.
- Image base `0x82000000`, entry point `0x82269C10`, default stack `0xD0000`.
- Encrypted and compressed (normal retail XEX). Imports only the system libraries (xam, xboxkrnl).
- Original PE name `default.exe`.
- Engine: Vicious Cycle's own Vicious Engine, **not Unreal Engine 3**. Bourne's UE3-specific work
  (Kismet, `Coalesced.ini`, takedowns, menus) doesn't carry over; the SDK, renderer, launcher,
  installer, translations and release routine do.
- Languages on the disc: eng, fre, ger, ita, spa (per-language folders under each asset folder).
- Videos are `.wmv` (Bourne's were Bink); the SDK's video path for them is untested.

## Status (2026-11-19, evening)

**Boots to the main menu and into the first level with the native renderer, full screen.**

- **Code generation:** clean. `default_functions.toml` has 2 hand-checked starts; `default_functions_scan.toml`
  has 85 found by scanning the decrypted code for stretches no function covers (`gapscan.py` + `classify.py`,
  repeated after each code generation until nothing new appears: rows of thunks and virtual-call forwarders
  otherwise only show one per run). The first runs crashed on two of them (0x821A9300, 0x822977A0).
- **Tiled rendering (native renderer patch 0012, `0012-tiled-resolve-offset.patch`).** Eat Lead is a deferred
  renderer: four G-buffer colour targets plus depth at 1280x720 (about 18 MB, more than the 360's 10 MB EDRAM),
  so it draws the scene in **two side-by-side tiles, 704 and 576 wide** (one sample per pixel: not MSAA, so
  nothing to switch off as in Bourne). Each tile is drawn at the top-left of EDRAM and resolved with
  RB_COPY_DEST_BASE pointing inside the full texture (tile 2: +0x16000 = 22 blocks of 32x32 texels = x 704).
  The renderer filed resolve textures by exact address, so tile 2 went to a texture nothing read and only the
  left 704 px showed. Patch 0012 finds the enclosing texture (same format and size) and copies the tile there
  (colour and depth). Draws were already right: the SDK's viewport/scissor helpers apply the window offset.
- **60 FPS works** (`src/fps_unlock.cpp`, `src/frame_pacing.cpp`): `--vsync=false --frame_rate=60`. The 30 FPS
  cap is the presentation interval (two vblanks); with the SDK's guest vsync off the vblank runs at 1 kHz and a
  host limiter in D3D Swap (sub_822765C0, the caller of VdSwap) paces frames (Bourne's frame pacing). The engine
  steps a fixed time per frame, so 60 alone ran at double speed; it has its own unused 60 FPS mode:
  sub_820A19F0 (settings object in r3, field +16 == 1) stores 1/59.94 s (0x82001E58) and 600/60 = 10, else
  1/29.97 s (0x82001E50) and 20, into the frame time global 0x824114A8 (double) and 0x824B4C40 (int). With
  `--frame_rate=60` the 60 values are stored after that function and before every Swap. Only 30 and 60 are
  right; other rates run the game at rate/30 speed. Confirmed in game: normal speed at 60.
- **Higher resolution** works with the native renderer: `BOTS_GFX_RENDER_SCALE=2` (2560x1440) and 3 (3840x2160)
  looked right in the first level (2026-11-19), the two tiles included. The launcher offers 1x to 3x.
- **B quits from the main menu** (`src/menu_quit.cpp`, hooks in `src/menu_trace.cpp`; `--menu_b_quit=false` off).
  Confirmed in game 2026-11-19. Menu screens open/close through the "UI Show Dialog" / "UI Hide Dialog" script
  actions (run method: sub_82259630 / sub_82259258). The main menu's Show action is the object at 0xF3AC0958 and
  the loading screen's at 0xF5D8B13C, the same in every run; between them is the front end, where a B press that
  opens or closes no screen within 150 ms closes the window (B does nothing on the console's main menu).
  `--menu_trace=true` logs the actions, button presses (XInputGetState is sub_82268C50) and sub_82269408's file
  opens (which never ran: regions load another way). Screen names weren't found in the action objects.
  A "B Quit" hint (Xbox or PS art) shows bottom-right on the main menu (native patch 0013).
- **PlayStation prompts** (`src/pad_prompts.cpp`, native patch 0014): `--pad_prompts=auto|playstation|xbox`;
  the button sheets are replaced with PS art and "Press the START button" becomes "Press OPTIONS to start"
  (all five languages since 1 Dec).
- **Lighting above render scale 1** (2026-11-19): bright, hard-edged patches of light on walls at 4K, gone at
  scale 1. The deferred lights find their G-buffer texels from the pixel position (vPos, ps_param_gen), which the
  SDK's translator gave in host pixels: Skullburglar's SDK patch 0003 adds `Features::render_scale` (the native
  renderer sets it) but only its patch 0015, not applied, used it. `tools/sdk-patches/0012-pixel-position-scale`
  maps each host pixel centre back to guest pixels. Confirmed fixed at 4K (2026-11-19).
- **Decal flicker** (2026-11-19): the notice board's posters z-fought with the board (whole triangles flickering).
  The game gives decals a depth bias that, converted to the host's float depth, came out too small:
  `BOTS_GFX_DEPTH_BIAS_SCALE` 4, 8 and 16 all fixed it, 0 made it worse. `src/gpu_preload.cpp` sets 4 before the
  plugin loads unless the environment has a value. Still to check: nothing (decals) showing through what's in front.
  Native patch 0015 also scales the slope part of the bias with the render scale.
  **Known issue, left for later (2026-11-19):** a decal on a decal (bullet holes on the posters) still flickers, at any
  bias scale (4, 8). Likely the depth precision: both get the same bias and rely on landing at the same depth, which
  the Xbox's 24-bit depth rounds to equal and the host's 32-bit float doesn't. Fix idea: round decal draws' depth to
  24 bits in the pixel shader (an SDK translator change, biased draws only).
- **FPS counter**: `--show_fps` (and `--show_fps_detail`, `--brightness`, `--achievement_popups`), drawn by the
  native renderer as in Bourne.
- **Xenos** (`--gpu_plugin xenos`): showed the menu, then a blank screen with audio still playing; no errors in
  the log. Never looked into; since 30 Nov the SDK is built without Xenos (SDK patch 0016), so it's gone. To try it
  again, build the SDK with `-DREXGLUE_BUILD_XENOS=ON` and put `GPU_PLUGINS xenos` back in CMakeLists.txt.
- **Lessons:** stage every file copy to the PC in a new folder (reusing a staging path once left an old file on
  the PC); check the renderer DLL's date next to the exe after an SDK rebuild.
- **Launcher and installer** (`installer/`, 2026-11-19): `EatLead.exe` from the Bourne port's, slimmed to Eat Lead:
  native renderer only, Display (fullscreen, output and render resolution 1x-3x, FXAA, 30/60, FPS counter,
  achievement pop-ups), Graphics (brightness, texture filtering), Controls (button prompts Auto / PlayStation only /
  Xbox only, extra stick dead zone, vibration via `src/vibration.cpp`, B quits), Saves, Achievements, Save settings.
  `build_installer.bat` packs the SDK built by `tools\build_native.bat` (bundle `el4` since 2026-11-30). Version
  0.1.0. Our own icon. First run (2026-11-19): at render scale 1.5 the main menu's model drew in green/orange
  stripes and a cutscene went cyan; at 2x both are right. The launcher offers 1x / 2x / 3x only (default 2x).
  Fractional scales would need vPos in whole guest pixels for those effects (SDK patch 0012 gives fractional ones).
  Decisions for the first release (2026-11-19): native renderer only (`gpu_plugin` stays in the config for
  testing); controller only (keyboard and mouse only if players ask); `src/achievement_list.cpp` (from Bourne)
  writes the achievement list and icons for the launcher's Achievements tab.

## Commands

1. **Code generation on the PC** (x64 Native Tools prompt, in the project folder; `rexglue.exe` with SDKs built
   before own16):
   ```
   C:\rexglue-src-eatlead\rexglue-sdk\out\install\win-amd64\bin\rexgluerd.exe codegen eatlead_manifest.toml
   ```
2. **Build:**
   ```
   tools\build_native.bat
   cmake --preset win-amd64-relwithdebinfo -DCMAKE_PREFIX_PATH=C:/rexglue-src-eatlead/rexglue-sdk/out/install/win-amd64
   cmake --build out\build\win-amd64-relwithdebinfo
   ```
3. **Run** (native renderer):
   ```
   out\build\win-amd64-relwithdebinfo\eatlead.exe --game_data_root eatlead-game
   ```
   Crashes on a missing function show an address: check it with `xexdump.py`/`ppcdis.py` and add it
   to `default_functions.toml`, as for Bourne.
4. **Installer:** `cd installer`, `build_installer.bat` → `installer\dist\EatLead.exe`.
5. **Repository:** the leak-scan hooks keep game files out (`git config core.hooksPath .githooks`).

## Open questions

- Whether the game's `.wmv` videos play under the SDK.
- Does the game use setjmp/longjmp (as 007 does, for Com_Error)? If an error-recovery path crashes, set
  `setjmp_address`/`longjmp_address` in the codegen config (see the 007 handoff).
