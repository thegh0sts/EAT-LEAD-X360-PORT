#!/bin/sh
# Builds the Linux SDK bundle: the ReXGlue SDK v0.10.1 with Skullburglar's patches (the Windows set from
# tools/build_sdk.bat plus Skullburglar's Linux fixes), ours (tools/sdk-patches) and Skullburglar's native renderer
# with our patches (native-plugin/patches), zipped as the installer packs it. Linux counterpart of
# tools/build_native.bat, run in the build image so the bundle matches what players build with. The Linux workflow
# (.github/workflows/linux.yml) does the same; this is for building it by hand.
#
#   tools/linux/build_sdk.sh [work folder]        (default ~/rexglue-src-eatlead-linux)
#
# Run from the repo in WSL2 (or any Linux) with Docker. The image is the Bourne Conspiracy port's build image
# (installer/eatlead_installer.py LINUX_BUILD_IMAGE); set IMAGE for another. The zip ends up in
# installer/payload-linux/ (installer/build_installer.sh packs it).
set -e
REPO=$(cd "$(dirname "$0")/../.." && pwd)
WORK=${1:-$HOME/rexglue-src-eatlead-linux}
IMAGE=${IMAGE:-ghcr.io/thegh0sts/tbc-build:sniper-1}
mkdir -p "$WORK"
docker run --rm -it --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$REPO:$REPO" -v "$WORK:$WORK" -w "$REPO" "$IMAGE" \
  sh "$REPO/tools/linux/build_sdk_in_container.sh" "$REPO" "$WORK"
