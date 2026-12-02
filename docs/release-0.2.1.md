Fourth release (0.2.1) of the Eat Lead: The Return of Matt Hazard PC recompilation: the launcher and `eatlead.toml` now agree, warnings for setups that cause trouble, and faster updates (fixes carried over from the Bourne Conspiracy port).

**Updating from 0.2.0?** Download `EatLead.exe` and run it: it shows that your game was built with 0.2.0; press
**Reinstall now** to rebuild the game. Updates are now much quicker: only what changed is compiled again. Your
settings and saves are kept.

## Fixes

- **A setting changed back to its default in the game's debug menu now stays that way**, instead of the launcher
  putting its own value back at the next Play.
- **Clicking a setting in the launcher makes the game use it again**, even if you click the value it already shows.
  Before, a value saved from the debug menu could keep winning, so the launcher could show one frame rate while the
  game ran another.

## What's new

- **See where `eatlead.toml` overrides the launcher.** A note under the setting shows the value the game will use.
  **Use the launcher's settings** (Game files tab) puts all of the launcher's settings back at the next Play.
- **Warnings for setups that cause trouble:** `eatlead.exe` not being the one this install built (for example,
  copied from an older install), and installing inside another install or build folder, or into a very long path.
- **The game log and the install log name your CPU, its cores and threads, and your RAM**, which helps with bug
  reports.
- **Faster updates:** updating no longer recompiles everything from scratch, and the game code is generated once
  instead of twice.

## Known issues

- A decal on another decal (bullet holes on the posters) can flicker.
- Controller only for now.
- Only the first level has been played through: please report anything further on with the launcher's Save crash
  report (Game files tab).

## Credits

[ReXGlue SDK](https://github.com/rexglue/rexglue-sdk) (built on Xenia's work), [Skullburglar](https://github.com/nlwstein/skullburglar)
by nlwstein (native renderer, BSD 3-Clause), the [Bourne Conspiracy port](https://github.com/thegh0sts/bourne-conspiracy-x360-recomp)'s
launcher and tooling, and the [007: Quantum of Solace port](https://github.com/thegh0sts/007-QOS-X360-PORT)'s renderer work.
