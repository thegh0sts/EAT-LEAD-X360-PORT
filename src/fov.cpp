// eatlead - field of view (--fov_scale, the launcher's Display tab "Field of view").
//
// Found 12 Dec 2026 in the decrypted default.xex (basic compression, retail AES key). The engine's camera keeps
// six frustum planes (+32 in the camera object, 16 bytes each: near, far, then the four sides) and builds its
// projection from them (sub_820E0640, through sub_820EB438). The planes come from angles:
//
//   sub_8210E450(camera r3, fov f1, near f2, far f3)    "set perspective": the one place the game cameras give
//                                                       their field of view, in degrees
//     -> sub_820EB1B0(camera, fov, ..., &h, &v)         fov is the angle across the wider side of the viewport
//                                                       (horizontal at 16:9); the other one from the aspect:
//                                                       v = 2 atan(tan(fov/2) / aspect)  (tan sub_822DF0C0,
//                                                       atan sub_822DE240, pi/360 at 0x82003654)
//     -> sub_822622E8(planes, h, v, near, far)          the six planes
//     -> sub_820EB138(camera, planes)                   copies them in and marks the projection dirty
//
// Callers of sub_8210E450: the camera set-up sub_82135F38 (fov from the camera settings object at
// *(0x8244DD9C) +80, near +84, far +88; 75 degrees, 0.05, 600 when there's none) and the player camera's
// sub_821726D0 / sub_821729A8 (its fov at +3516 in its owner, eased by sub_82171B28: aiming zooms in by changing
// it). sub_8210E4C0 (the viewport changed) reads the angles back from the current planes, so a widened view stays
// widened without being widened twice.
//
// Not through sub_8210E450, so left as they are: the cameras that call sub_822622E8 directly (shadow and other
// render-to-texture views, e.g. 90 x 90 degree faces in sub_8214B530 / sub_82154988; whether any cutscene
// camera takes this way hasn't been checked).
//
// The angle the game asks for is multiplied by fov_scale for the call (so aiming zoom keeps its proportion:
// 75 -> 90 at 1.2, a 40-degree zoom -> 48), capped at 150 degrees. 1.0 leaves the game as it was.
//
// Zoom (--aim_zoom, the launcher's "Aiming zoom"; added 12 Dec). The view object's angle is a spring at +3516
// (current +0, target +4, speed +8 ...; eased by sub_82171B28, target set by sub_82168618(spring, target f1, time
// r5: 0 = at once, else in 1/600 s)). Only two things set its target: sub_8219C220 (reset to the settings angle,
// *(0x8244DD9C) +80) and the visual-script action "Camera Op" (gcDoCameraOp, run method sub_822527F0: a switch on
// the op), whose set-angle op calls sub_821D7AC8(view r3, angle f1, time r5). So a zoom, aiming included, is a
// script asking for a narrower angle; aim_zoom scales how much narrower, as a magnification:
//   m = tan(base/2) / tan(angle/2);  m' = 1 + (m - 1) * aim_zoom;  angle' = 2 atan(tan(base/2) / m')
// with base the settings angle (75 if there's no settings object). 1 = the game's, 0 = no zoom, 1.5 = 50% more.
// Angles at or wider than base (zooming back out) pass unchanged. Not checked in game which scripts use the op:
// scripted zoom-ins in cutscenes would follow the setting too. The first calls are logged ("camera op fov").

#include "generated/default/eatlead_pch.h"

#include <algorithm>
#include <cmath>
#include <cstring>

#include <rex/cvar.h>
#include <rex/logging.h>

REXCVAR_DEFINE_DOUBLE(fov_scale, 1.0, "Game",
                      "Field of view: the game cameras' angle times this (1 = the game's own; 1.2 = 20% wider)")
    .range(0.5, 2.0);

REXCVAR_DEFINE_DOUBLE(aim_zoom, 1.0, "Game",
                      "Zoom strength of the game's scripted zoom-ins, aiming included (1 = the game's, 0 = none)")
    .range(0.0, 3.0);

REX_EXTERN(__imp__sub_8210E450);
REX_EXTERN(__imp__sub_821D7AC8);

namespace {
constexpr double kMaxFov = 150.0;  // degrees, across the wider side
}

// Camera "set perspective" (camera r3, fov f1 in degrees, near f2, far f3).
extern "C" REX_FUNC(sub_8210E450) {
  const double scale = REXCVAR_GET(fov_scale);
  const double fov = ctx.f1.f64;
  if (scale == 1.0 || !(fov > 0.0) || fov >= kMaxFov) {
    __imp__sub_8210E450(ctx, base);
    return;
  }
  const double wide = std::min(fov * scale, kMaxFov);
  // The first few angles only (the set-up value, then a zoom): aiming eases the angle every frame.
  static double last_logged = -1.0;
  static int logged = 0;
  if (logged < 8 && std::fabs(fov - last_logged) > 0.5) {
    last_logged = fov;
    ++logged;
    REXLOG_INFO("fov: camera {:.1f} -> {:.1f} degrees (fov_scale {:.2f})", fov, wide, scale);
  }
  ctx.f1.f64 = wide;
  __imp__sub_8210E450(ctx, base);
}

namespace {
float LoadF32(uint8_t* base, uint32_t addr) {
  const uint32_t bits = REX_LOAD_U32(addr);
  float f;
  std::memcpy(&f, &bits, sizeof(f));
  return f;
}

// The angle the views go back to: the camera settings object's (+80), or the game's fallback.
double BaseFov(uint8_t* base) {
  const uint32_t settings = REX_LOAD_U32(0x8244DD9C);
  if (settings) {
    const double fov = LoadF32(base, settings + 80);
    if (fov > 1.0 && fov < 170.0) return fov;
  }
  return 75.0;
}
}  // namespace

// "Camera Op" set angle (view r3, angle f1 in degrees, time r5).
extern "C" REX_FUNC(sub_821D7AC8) {
  const double zoom = REXCVAR_GET(aim_zoom);
  const double fov = ctx.f1.f64;
  const double base_fov = BaseFov(base);
  double wanted = fov;
  if (zoom != 1.0 && fov > 0.0 && fov < base_fov) {
    constexpr double kHalfRad = 3.14159265358979323846 / 360.0;
    const double t = std::tan(base_fov * kHalfRad);
    const double m = t / std::tan(fov * kHalfRad);
    const double m2 = std::max(1.0, 1.0 + (m - 1.0) * zoom);
    wanted = std::atan(t / m2) / kHalfRad;  // atan gives the half angle in radians; / (pi/360) = degrees
  }
  static int logged = 0;
  if (logged < 24) {
    ++logged;
    REXLOG_INFO("camera op fov: {:.1f} over {} (base {:.1f}, aim_zoom {:.2f}) -> {:.1f}", fov, ctx.r5.s32,
                base_fov, zoom, wanted);
  }
  ctx.f1.f64 = wanted;
  __imp__sub_821D7AC8(ctx, base);
}
