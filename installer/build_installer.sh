#!/bin/sh
# Linux counterpart of build_installer.bat: builds dist/EatLead-linux-x86_64 (launcher + installer, one file) from
# eatlead_launcher.py and the project files, in the build image (the Bourne Conspiracy port's, see
# eatlead_installer.py LINUX_BUILD_IMAGE), so it runs on glibc 2.31 and newer (the Steam Deck included).
#
#   installer/build_installer.sh
#
# Run from the repo in WSL2 (or any Linux) with Docker, after ../tools/linux/build_sdk.sh has put the Linux SDK
# bundle in payload-linux/ (without one, the installer would download the stock SDK, which has no native renderer).
# The Linux workflow (.github/workflows/linux.yml) runs it with --in-container, already inside the image.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(dirname "$HERE")
IMAGE=${IMAGE:-ghcr.io/thegh0sts/tbc-build:sniper-1}
if [ "$1" != "--in-container" ]; then
  exec docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$REPO:$REPO" -w "$HERE" "$IMAGE" \
    sh "$HERE/build_installer.sh" --in-container
fi

cd "$HERE"
echo "Collecting project files into payload/project ..."
rm -rf payload build dist
mkdir -p payload/project/src payload/project/generated payload/project/assets/hints payload/project/assets/prompts \
  payload/licenses payload/sdk
for f in eatlead_manifest.toml default_functions.toml default_functions_scan.toml CMakeLists.txt CMakePresets.json; do
  cp "../$f" payload/project/
done
cp ../src/* payload/project/src/
cp ../generated/rexglue.cmake payload/project/generated/
# The native renderer's images (the game's build copies them beside eatlead).
cp ../assets/hints/* payload/project/assets/hints/
cp ../assets/prompts/* payload/project/assets/prompts/
cp ../licenses/*.txt payload/licenses/
# The Linux SDK bundle (../tools/linux/build_sdk.sh, or the workflow); the newest if there are several.
BUNDLE=$(ls -t payload-linux/rexglue-sdk-*-linux-amd64.zip 2>/dev/null | head -n 1)
if [ -n "$BUNDLE" ]; then
  echo "Using the SDK bundle $BUNDLE"
  cp "$BUNDLE" payload/sdk/
else
  echo "No Linux SDK bundle in payload-linux/: the installer would download the stock ReXGlue SDK, which has no" >&2
  echo "native renderer. Build it with ../tools/linux/build_sdk.sh first." >&2
  exit 1
fi

echo "Building the launcher ..."
pyinstaller --noconfirm --onefile --windowed --name EatLead-linux-x86_64 \
  --add-data "payload:payload" --add-data "icon.ico:." --add-data "icon.png:." --add-data "art:art" eatlead_launcher.py
echo
echo "Done: $HERE/dist/EatLead-linux-x86_64"
