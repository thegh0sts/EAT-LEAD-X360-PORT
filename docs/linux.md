# Linux build (experimental)

The Linux version works like the Windows one: the installer reads the player's own disc image (or extracted game
folder) and builds the game on their PC. The difference is where the compiler comes from. On Linux the build runs
inside a container (Podman, or Docker) from a published image: the Bourne Conspiracy port's, the Steam Runtime 3
"sniper" SDK with clang 21. So players install nothing but Podman (SteamOS 3.5+ already has it), every PC builds
with exactly the toolchain the SDK bundle was built with, and the game runs on any distro with glibc 2.31 or newer
and on the Steam Deck. Added in 0.2.0, from the Bourne port's Linux version.

| Piece | Where |
|---|---|
| Build image | the Bourne port's `tools/linux/Dockerfile`, published as `ghcr.io/thegh0sts/tbc-build:sniper-1`; the installer's `LINUX_BUILD_IMAGE` names the tag |
| Linux SDK bundle | `tools/linux/build_sdk_in_container.sh` → `installer/payload-linux/rexglue-sdk-0.10.1-elN-linux-amd64.zip` (the Windows patch set from `tools/build_sdk.bat`, plus Skullburglar's Linux fixes 0012, 0013, 0014, 0022; no FidelityFX) |
| Launcher / installer | `installer/build_installer.sh` → `installer/dist/EatLead-linux-x86_64` |
| Game | built on the player's PC into `~/.local/share/EatLeadPC/project/out/build/linux-amd64-relwithdebinfo/eatlead`; saves in `~/.local/share/eatlead` |

What differs from Windows: no crash minidumps (the game log and install log still go into the crash report). A menu
entry and desktop shortcut (`eat-lead.desktop`) start the launcher; `Play.sh` in the install folder starts the game
directly.

## Building it on GitHub

`.github/workflows/linux.yml` builds it on GitHub's Linux machines: Actions > Linux launcher > Run workflow (the file
is a download on the run's page), or push a version tag (then it's added to that tag's release, made with
`gh release create`; it waits up to 30 minutes for it). It pulls the build image from ghcr.io, and takes the Linux SDK
bundle from this repo's "sdk" release, or builds it (about an hour) and uploads it there, making the "sdk"
pre-release the first time. A new `SDK_BUNDLE` name in `installer/build_installer.bat` (el7 -> el8 ...) makes the
next run build a new one.

## Building it by hand (WSL2 on the Windows PC)

1. **WSL2 and Docker**, once. In PowerShell: `wsl --install -d Ubuntu`, restart, open Ubuntu. Then:
   ```
   sudo apt update && sudo apt install -y docker.io git python3
   sudo usermod -aG docker $USER
   ```
   Close Ubuntu, run `wsl --shutdown` in PowerShell, open Ubuntu again.
2. **The repo**, inside WSL's own disk (much faster than `/mnt/c`):
   `git clone https://github.com/thegh0sts/EAT-LEAD-X360-PORT ~/eatlead`
3. **The SDK bundle** (whenever the SDK or renderer patches change, like `tools\build_native.bat`):
   `~/eatlead/tools/linux/build_sdk.sh`
4. **The launcher**: `~/eatlead/installer/build_installer.sh`
5. **Compile check**: run `~/eatlead/installer/dist/EatLead-linux-x86_64` (WSLg shows its window) and install from
   the disc image (e.g. `/mnt/c/Users/<you>/...iso`). It builds with Docker exactly as a player's PC would. Starting
   the game in WSL may not work (graphics), but a finished build is the check.

## For players

Download `EatLead-linux-x86_64` from the release, make it executable (`chmod +x EatLead-linux-x86_64`, or
Properties, Permissions), run it. It needs Podman (or Docker): `sudo apt install podman`, `sudo dnf install podman`,
`sudo pacman -S podman`; SteamOS 3.5 and newer have it. Bug reports: the launcher's **Save crash report** zips the
game log, the install log (the build's output) and the launcher settings onto the desktop.
