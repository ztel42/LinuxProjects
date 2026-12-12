#!/usr/bin/env bash
# UNTESTED: syntax-checked only; never run end to end. Review before use.
# Build SDL3, SDL3_ttf and FreeRDP 3.31.1 (SDL3 client, AAD + PC/SC) into /usr/local.
# Mirrors the commands that produced a working EITaaS VDI client on Pop!_OS 24.04 (Ubuntu noble).
# Run as your normal user; it calls sudo only for apt and the final "cmake --install" steps.
set -euo pipefail

FREERDP_TAG=3.31.1        # the version this guide was verified with
SDL_TAG=release-3.4.18    # verified; any recent release-3.* should do
TTF_TAG=release-3.2.2     # verified
SRC=${BUILD_DIR:-$HOME/src/eitaas-vdi-build}

sudo apt update
sudo apt install -y build-essential git cmake ninja-build pkg-config \
  libssl-dev libcjson-dev libpcsclite-dev libpulse-dev libasound2-dev zlib1g-dev \
  uuid-dev libicu-dev libx11-dev libxkbfile-dev libxkbcommon-dev libwayland-dev \
  libpipewire-0.3-dev libxext-dev libxrandr-dev libxcursor-dev libxfixes-dev \
  libxi-dev libxss-dev libxtst-dev libdecor-0-dev libegl1-mesa-dev libgl1-mesa-dev \
  libgles2-mesa-dev libdrm-dev libgbm-dev libdbus-1-dev libudev-dev libibus-1.0-dev \
  libfreetype-dev libharfbuzz-dev

mkdir -p "$SRC"; cd "$SRC"

# 1. SDL3
[ -d SDL ] || git clone https://github.com/libsdl-org/SDL.git
git -C SDL fetch --tags && git -C SDL checkout "$SDL_TAG"
cmake -S SDL -B SDL/build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr/local
cmake --build SDL/build
sudo cmake --install SDL/build

# 2. SDL3_ttf (FreeRDP's SDL client needs it)
[ -d SDL_ttf ] || git clone https://github.com/libsdl-org/SDL_ttf.git
git -C SDL_ttf fetch --tags && git -C SDL_ttf checkout "$TTF_TAG"
cmake -S SDL_ttf -B SDL_ttf/build -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX=/usr/local -DSDLTTF_VENDORED=OFF -DSDLTTF_PLUTOSVG=OFF
cmake --build SDL_ttf/build
sudo cmake --install SDL_ttf/build

# 3. FreeRDP
[ -d FreeRDP ] || git clone --depth 1 --branch "$FREERDP_TAG" https://github.com/FreeRDP/FreeRDP.git
cmake -S FreeRDP -B FreeRDP/build -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr/local \
  -DWITH_BINARY_VERSIONING=ON \
  -DWITH_AAD=ON -DWITH_PCSC=ON \
  -DWITH_CLIENT_SDL=ON -DWITH_CLIENT_SDL2=OFF -DWITH_CLIENT_SDL3=ON \
  -DWITH_SDL_IMAGE_DIALOGS=OFF -DWITH_VERBOSE_WINPR_ASSERT=OFF \
  -DWITH_WEBVIEW=OFF -DWITH_SERVER=OFF -DWITH_SAMPLE=OFF \
  -DWITH_FFMPEG=OFF -DWITH_SWSCALE=OFF -DWITH_DSP_FFMPEG=OFF \
  -DWITH_FUSE=OFF -DWITH_CUPS=OFF -DWITH_MANPAGES=OFF \
  -DCHANNEL_URBDRC=OFF -DWITH_KRB5=OFF
cmake --build FreeRDP/build
sudo cmake --install FreeRDP/build
sudo ldconfig

echo
echo "Installed:"; command -v sdl-freerdp3
sdl-freerdp3 --version | head -1
echo "AAD / PC-SC support compiled in?"
sdl-freerdp3 /buildconfig 2>&1 | grep -oE 'WITH_(AAD|PCSC)=[A-Z]+' | sort -u
