// Audio options: speaker setup, dialogue boost, mute in the background (audio_options.cpp).
#pragma once

namespace eatlead::audio {
void Setup();                     // OnPreSetup: before the runtime opens the sound device
void FocusChanged(bool focused);  // OnWindowFocusChanged
}  // namespace eatlead::audio
