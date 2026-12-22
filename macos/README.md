# Space Rangers HD on macOS

Builds and runs the game natively (Metal, no Wine) from the
[Free Pascal port](https://github.com/pakompom/SpaceRangersHD_FPC) of this
decompilation, pinned in the `port/` submodule. Tested on Apple Silicon (macOS 27);
Intel Macs should build the same way but are untested.

## Play

1. Build the application (about five minutes the first time):

   ```sh
   git submodule update --init --recursive port
   python3 macos/build.py
   ```

2. Get the game files. They are sold with the game and are not part of this repository.

   - Bought on [Steam](https://store.steampowered.com/app/214730/): double-click
     `macos/get-game.command`. It downloads the Windows version (2.8 GB) to
     `~/Games/SpaceRangersHD` through Valve's SteamCMD, which asks for your login.
   - Installed elsewhere: copy the folder that contains `DATA`, `CFG` and
     `install.txt` to `~/Games/SpaceRangersHD`, or leave it where it is and
     select it on the first launch.

3. Open `Space Rangers HD.app` in the repository root. You can move it to Applications.

Saves, settings and `rangers-fpc.log` are in
`~/Library/Application Support/SpaceRangersHD/`. Delete `game-folder.txt` there to
choose another game folder.

## Build notes

Needs the Xcode command-line tools, Homebrew, CMake, Ninja, pkg-config and
Python 3.12+. The Free Pascal bootstrap compiler, SDL2 and the codecs are pinned,
checked against SHA-256/512 and kept in `.local/macos`. Nothing is installed
system-wide, and the finished application does not depend on Homebrew.

The port's differences from the Windows original are listed in its
[CHANGES.md](https://github.com/pakompom/SpaceRangersHD_FPC/blob/main/CHANGES.md).
To update the port, run `git submodule update --remote port` followed by the
two commands from step 1.
