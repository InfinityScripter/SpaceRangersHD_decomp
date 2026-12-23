#!/usr/bin/env python3
"""Build a self-contained "Space Rangers HD.app" from the Free Pascal port.

Everything is downloaded and built under .local/macos; nothing is installed
system-wide. Requires the Xcode command-line tools, Homebrew, CMake, Ninja and
pkg-config.
"""

import json
import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORT = ROOT / "port"
WORK = ROOT / ".local/macos"
LIBRARIES = WORK / "libraries"
PREFIX = LIBRARIES / "prefix"
APP_NAME = "Space Rangers HD.app"

FPC_BOOTSTRAP = (
    "https://downloads.sourceforge.net/project/freepascal/"
    "Mac%20OS%20X/3.2.2/fpc-3.2.2.intelarm64-macosx.dmg",
    "05d4510c8c887e3c68de20272abf62171aa5b2ef1eba6bce25e4c0bc41ba8b7d",
)


def bootstrap_compiler(cpu: str) -> Path:
    """Unpack the official FPC 3.2.2 compiler without running its installer."""
    compiler = WORK / "fpc" / ("ppca64" if cpu == "aarch64" else "ppcx64")
    if compiler.is_file():
        return compiler
    from build_support import DEPENDENCY_SOURCES, dependency_archive

    DEPENDENCY_SOURCES["fpc"] = FPC_BOOTSTRAP
    image = dependency_archive("fpc")
    mount, unpacked = WORK / "fpc-image", WORK / "fpc-unpacked"
    subprocess.run(
        ["hdiutil", "attach", "-quiet", "-nobrowse", "-readonly", "-mountpoint", mount, image],
        check=True,
    )
    try:
        shutil.rmtree(unpacked, ignore_errors=True)
        package = next(mount.glob("*.mpkg/Contents/Packages/*.pkg"))
        subprocess.run(["pkgutil", "--expand-full", package, unpacked], check=True)
    finally:
        subprocess.run(["hdiutil", "detach", "-quiet", mount], check=True)
    compiler.parent.mkdir(exist_ok=True)
    shutil.copy2(unpacked / "Payload/usr/local/lib/fpc/3.2.2" / compiler.name, compiler)
    shutil.rmtree(unpacked)
    image.unlink()
    return compiler


def build_library(name: str, source: Path, deployment_target: str, *options: str) -> None:
    """Build one pinned library as a dylib that the executable finds beside itself."""
    from build_support import run_step

    directory = LIBRARIES / name
    run_step(LIBRARIES, f"{name}-configure", [
        "cmake", "-S", source, "-B", directory, "-G", "Ninja",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DBUILD_SHARED_LIBS=ON",
        "-DCMAKE_POLICY_VERSION_MINIMUM=3.5",
        f"-DCMAKE_OSX_DEPLOYMENT_TARGET={deployment_target}",
        f"-DCMAKE_INSTALL_PREFIX={PREFIX}",
        f"-DCMAKE_PREFIX_PATH={PREFIX}",
        f"-DCMAKE_C_FLAGS=-ffile-prefix-map={ROOT}=.",
        "-DCMAKE_INSTALL_NAME_DIR=@executable_path",
        "-DCMAKE_BUILD_WITH_INSTALL_NAME_DIR=ON",
        *options,
    ])  # fmt: skip
    run_step(LIBRARIES, name, ["cmake", "--build", directory, "--target", "install"])


def build_libraries(deployment_target: str, game_build: Path) -> None:
    from build_support import DEPENDENCY_SOURCES, dependency_archive, dependency_source

    names = ("sdl2", "jpeg", "png", "ogg", "vorbis")
    pins = json.dumps([deployment_target, str(ROOT), *(DEPENDENCY_SOURCES[name] for name in names)])
    stamp = LIBRARIES / "pins.json"
    if stamp.is_file() and stamp.read_text() == pins:
        return
    # The game's CMake cache remembers these libraries, so rebuild it as well.
    for outdated in (LIBRARIES, game_build):
        shutil.rmtree(outdated, ignore_errors=True)
    shutil.unpack_archive(dependency_archive("sdl2"), LIBRARIES / "sdl2-source")
    build_library(
        "sdl2",
        next((LIBRARIES / "sdl2-source").iterdir()),
        deployment_target,
        "-DSDL_STATIC=OFF",
        "-DSDL_TEST=OFF",
    )
    build_library(
        "jpeg",
        dependency_source("jpeg"),
        deployment_target,
        "-DENABLE_STATIC=OFF",
        "-DWITH_TURBOJPEG=OFF",
        "-DWITH_TOOLS=OFF",
    )
    build_library(
        "png",
        dependency_source("png"),
        deployment_target,
        "-DPNG_STATIC=OFF",
        "-DPNG_FRAMEWORK=OFF",
        "-DPNG_TESTS=OFF",
        "-DPNG_TOOLS=OFF",
    )
    build_library("ogg", dependency_source("ogg"), deployment_target)
    build_library("vorbis", dependency_source("vorbis"), deployment_target)
    stamp.write_text(pins)


def copy_licenses(config, directory: Path) -> None:
    from build_support import dependency_source, package_licenses

    sdl = next((LIBRARIES / "sdl2-source").iterdir())
    licenses = package_licenses(config) | {
        "LICENSE.txt": PORT / "LICENSE",
        "NOTICE.md": PORT / "NOTICE.md",
        "pasjpeg.txt": PORT / "vendor/fpc/packages/pasjpeg/readme.txt",
        "SDL2.txt": sdl / "LICENSE.txt",
        "jpeg.txt": dependency_source("jpeg") / "LICENSE.md",
        "jpeg-IJG.txt": dependency_source("jpeg") / "README.ijg",
        "png.txt": dependency_source("png") / "LICENSE",
        "ogg.txt": dependency_source("ogg") / "COPYING",
        "vorbis.txt": dependency_source("vorbis") / "COPYING",
    }
    directory.mkdir()
    for name, source in licenses.items():
        shutil.copyfile(source, directory / name)


def package(config) -> Path:
    """Add a launcher that remembers the game folder, then sign the bundle again."""
    app = ROOT / APP_NAME
    shutil.rmtree(app, ignore_errors=True)
    shutil.copytree(config.artifact, app, symlinks=True)
    contents = app / "Contents"
    copy_licenses(config, contents / "Resources/licenses")
    shutil.rmtree(contents / "MacOS/Rangers.dSYM", ignore_errors=True)
    shutil.copy2(ROOT / "macos/launcher.sh", contents / "MacOS/launcher")
    info_file = contents / "Info.plist"
    info = plistlib.loads(info_file.read_bytes())
    info["CFBundleExecutable"] = "launcher"
    info["LSApplicationCategoryType"] = "public.app-category.role-playing-games"
    # Without this macOS treats a script launcher as an Intel program.
    info["LSRequiresNativeExecution"] = True
    info_file.write_bytes(plistlib.dumps(info))
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", app], check=True)
    return app


def main() -> None:
    if " " in str(ROOT):
        sys.exit(f"Free Pascal cannot be built in a path with spaces. Move the repository: {ROOT}")
    update = ["submodule", "update", "--init", "--recursive", "--depth", "1"]
    if not (PORT / "tools/build.py").is_file():
        subprocess.run(["git", "-C", ROOT, *update, "port"], check=True)
    # Follow the port's own pins, also after it was updated.
    subprocess.run(["git", "-C", PORT, *update], check=True)
    sys.path.insert(0, str(PORT / "tools"))
    from targets import MACOS_MIN_VERSION, BuildConfig, host_cpu

    WORK.mkdir(parents=True, exist_ok=True)
    compiler = bootstrap_compiler(host_cpu())
    config = BuildConfig("macos", release=True)
    build_libraries(MACOS_MIN_VERSION, config.work)
    config.create_directories()
    # The port searches the bundle before Homebrew, so linking against these
    # copies also makes the application independent of Homebrew.
    for library in (PREFIX / "lib").glob("*.dylib"):
        copy = config.binary_directory / library.name
        copy.unlink(missing_ok=True)
        shutil.copy2(library, copy, follow_symlinks=False)
    environment = os.environ | {
        "FPC_BOOTSTRAP": str(compiler),
        "PKG_CONFIG_PATH": str(PREFIX / "lib/pkgconfig"),
        "CMAKE_PREFIX_PATH": str(PREFIX),
        "CMAKE_TOOLCHAIN_FILE": str(ROOT / "macos/toolchain.cmake"),
    }
    subprocess.run(
        [sys.executable, PORT / "tools/build.py", "--release"], env=environment, check=True
    )
    print(f"\nReady: {package(config)}")


if __name__ == "__main__":
    main()
