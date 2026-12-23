# Space Rangers HD on macOS

Builds and runs the game natively (Metal, no Wine) from the
[Free Pascal port](https://github.com/pakompom/SpaceRangersHD_FPC) of this
decompilation, pinned in the `port/` submodule. Tested on Apple Silicon (macOS 27)
with the GOG version 2.1.2500; Intel Macs should build the same way but are untested.

## Play

1. Download `SpaceRangersHD-macOS-arm64.zip` from the
   [latest release](https://github.com/InfinityScripter/SpaceRangersHD_decomp/releases/latest)
   (Apple Silicon), or build the application. The first build downloads about 360 MB:

   ```sh
   python3 macos/build.py
   ```

   The same release has `SpaceRangersHD-Source.tar.gz` with the matching sources of the
   port and its libraries. The scripts that build the application are in this folder.

2. Get the game files. They are sold with the game and are not part of this repository.

   - Bought on [Steam](https://store.steampowered.com/app/214730/): double-click
     `macos/get-game.command` in a clone of this repository. It downloads the Windows version (2.8 GB) to
     `~/Games/SpaceRangersHD` through Valve's SteamCMD, which asks for your login.
   - Bought on GOG: download the offline Windows installer and unpack it with
     [innoextract](https://constexpr.org/innoextract/):
     `innoextract --exclude-temp -d ~/Games/SpaceRangersHD setup_space_rangers_hd_*.exe`.
   - Installed elsewhere: copy the folder that contains `DATA`, `CFG` and
     `install.txt` to `~/Games/SpaceRangersHD`, or leave it where it is and
     select it on the first launch.

3. Open `Space Rangers HD.app` (a build puts it in the repository root). You can move
   it to Applications. The downloaded application is not notarized by Apple, so macOS
   blocks the first launch: open System Settings → Privacy & Security and click
   **Open Anyway**.

Saves, settings and `rangers-fpc.log` are in
`~/Library/Application Support/SpaceRangersHD/`. To use another game folder, write
its path to `game-folder.txt` there.

## Play in a browser

The port also runs in Chrome. The first build takes about 15 minutes and 1.6 GB for
Emscripten, which stays in `.local/emsdk`. Run `macos/build.py` once before it, because
the browser build uses the same Free Pascal compiler:

```sh
git clone --depth 1 https://github.com/emscripten-core/emsdk.git .local/emsdk
.local/emsdk/emsdk install 7.0.5 && .local/emsdk/emsdk activate 7.0.5
source .local/emsdk/emsdk_env.sh
FPC_BOOTSTRAP="$PWD/$(ls .local/macos/fpc/ppc*64)" python3 port/tools/build.py --target=wasm --release
```

Then start the local server and open <http://127.0.0.1:8788/>:

```sh
python3 port/tools/run.py --target=wasm --release --game-dir="$HOME/Games/SpaceRangersHD"
```

Saves stay in the browser and are separate from the application's saves.

## Build notes

Needs the Xcode command-line tools, Homebrew, CMake, Ninja, pkg-config and
Python 3.12+, and a repository path without spaces. The Free Pascal bootstrap
compiler, SDL2 and the codecs are pinned, checked against SHA-256/512 and kept in
`.local/macos` and `port/.local`. Nothing is installed system-wide, and the
finished application does not depend on Homebrew.

The port's differences from the Windows original are listed in its
[CHANGES.md](https://github.com/pakompom/SpaceRangersHD_FPC/blob/main/CHANGES.md).
To update the port, run `git submodule update --remote port` and build again.
