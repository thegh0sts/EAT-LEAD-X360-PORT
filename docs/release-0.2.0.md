Third release (0.2.0) of the Eat Lead: The Return of Matt Hazard PC recompilation.

**Updating from 0.1.1?** Download `EatLead.exe` and run it: it shows that your game was built with 0.1.1; press
**Reinstall now** to rebuild the game with this version's SDK and renderer. Your settings and saves are kept. The
first start after updating builds the renderer's shaders again, so give it a moment (some objects can be missing
from the main menu until they're ready).

## Fixes

- **In-game cinematic turning cyan** after the first checkpoint (at a camera cut, until the next scene): a copy of
  the finished frame for the heat-haze effect was filed into the wrong texture. Fixed.
- **Desktop shortcut:** it's now "Eat Lead - The Return of Matt Hazard" and opens with its icon (before, the colon in
  the name made an empty "Eat Lead" file that wouldn't open). Reinstalling removes the old one.
- **Settings saved from the debug menu** no longer break `eatlead.toml` (Windows paths were written without escaping,
  so every setting in the file was ignored); the launcher repairs a file already broken that way.
- **B quits from the main menu, with its hint, in every language** (it only worked in English).

## What's new

- **Linux (experimental):** `EatLead-linux-x86_64` installs and builds the game the same way, inside a container
  (Podman or Docker; SteamOS 3.5+ has Podman), and runs on any distro with glibc 2.31 or newer and on the Steam Deck.
  Make it executable (`chmod +x`) and run it. See [docs/linux.md](https://github.com/thegh0sts/EAT-LEAD-X360-PORT/blob/main/docs/linux.md).
- **Faster renderer:** the native renderer's CPU work per draw is much lower (the 007 port's draw memo, recording
  thread, upload hoisting, PM4 fast path, push descriptors and more), most noticeable at 60 FPS in busy scenes.
  Graphics tab: **Render threads** (Auto / 1 / 2 / 3).
- **SMAA** anti-aliasing: Display tab, Anti-aliasing Off / SMAA / FXAA (FXAA is still the default).
- **1080p render resolution** is back (720p / 1080p / 1440p / 2160p).
- **Audio tab:** Game language moved here, and a new **Audio buffer** (Normal / Large / Largest) for crackling sound.
- **PlayStation prompts in every language:** the title screen's "Press the START button" becomes the OPTIONS
  button's text in French, German, Italian and Spanish too, and the main menu's Quit hint is translated.
- **Install from a folder:** besides a disc image, **Folder...** takes a game you've already extracted.
- A fresh `game.log` each start (the previous one is kept as `game.previous.log`), and **Detailed logs** in the Game
  files tab for bug reports.

## Known issues

- A decal on another decal (bullet holes on the posters) can flicker.
- Controller only for now.
- Only the first level has been played through: please report anything further on with the launcher's Save crash
  report (Game files tab).

## Credits

[ReXGlue SDK](https://github.com/rexglue/rexglue-sdk) (built on Xenia's work), [Skullburglar](https://github.com/nlwstein/skullburglar)
by nlwstein (native renderer, BSD 3-Clause), the [Bourne Conspiracy port](https://github.com/thegh0sts/bourne-conspiracy-x360-recomp)'s
launcher and tooling, and the [007: Quantum of Solace port](https://github.com/thegh0sts/007-QOS-X360-PORT)'s renderer work.
