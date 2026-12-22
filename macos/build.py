#!/usr/bin/env python3
"""Build a self-contained "Space Rangers HD.app" from the Free Pascal port.

Everything is downloaded and built under .local/macos; nothing is installed
system-wide. Requires the Xcode command-line tools, Homebrew, CMake, Ninja and
pkg-config.
"""

import hashlib
import os
import plistlib
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORT = ROOT / "port"
WORK = ROOT / ".local/macos"
PREFIX = WORK / "prefix"
APP_NAME = "Space Rangers HD.app"

FPC_URL = (
    "https://downloads.sourceforge.net/project/freepascal/"
    "Mac%20OS%20X/3.2.2/fpc-3.2.2.intelarm64-macosx.dmg"
)
FPC_SHA256 = "05d4510c8c887e3c68de20272abf62171aa5b2ef1eba6bce25e4c0bc41ba8b7d"


def bootstrap_compiler(cpu: str) -> Path:
    """Unpack the official FPC 3.2.2 compiler without running its installer."""
    compiler = WORK / "fpc" / ("ppca64" if cpu == "aarch64" else "ppcx64")
    if compiler.is_file():
        return compiler
    image = WORK / "fpc-3.2.2.dmg"
    if not image.is_file():
        print(f"Downloading {FPC_URL}", flush=True)
        partial = image.with_suffix(".partial")
        urllib.request.urlretrieve(FPC_URL, partial)
        partial.replace(image)
    if hashlib.sha256(image.read_bytes()).hexdigest() != FPC_SHA256:
        raise RuntimeError(f"Checksum mismatch: {image}")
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

    directory = WORK / name
    if (directory / "install_manifest.txt").is_file():
        return
    directory.mkdir(exist_ok=True)
    run_step(WORK, f"{name}-configure", [
        "cmake", "-S", source, "-B", directory, "-G", "Ninja",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DBUILD_SHARED_LIBS=ON",
        "-DCMAKE_POLICY_VERSION_MINIMUM=3.5",
        f"-DCMAKE_OSX_DEPLOYMENT_TARGET={deployment_target}",
        f"-DCMAKE_INSTALL_PREFIX={PREFIX}",
        f"-DCMAKE_PREFIX_PATH={PREFIX}",
        "-DCMAKE_INSTALL_NAME_DIR=@executable_path",
        "-DCMAKE_BUILD_WITH_INSTALL_NAME_DIR=ON",
        *options,
    ])  # fmt: skip
    run_step(WORK, name, ["cmake", "--build", directory, "--target", "install"])


def build_libraries(deployment_target: str) -> None:
    from build_support import dependency_archive, dependency_source

    sdl = WORK / "sdl2-source"
    if not sdl.is_dir():
        unpacked = WORK / "sdl2-unpacked"
        shutil.rmtree(unpacked, ignore_errors=True)
        shutil.unpack_archive(dependency_archive("sdl2"), unpacked)
        next(unpacked.iterdir()).rename(sdl)
        unpacked.rmdir()
    build_library("sdl2", sdl, deployment_target, "-DSDL_STATIC=OFF", "-DSDL_TEST=OFF")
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


def package(built: Path) -> Path:
    """Add a launcher that remembers the game folder, then sign the bundle again."""
    app = ROOT / APP_NAME
    shutil.rmtree(app, ignore_errors=True)
    shutil.copytree(built, app, symlinks=True)
    contents = app / "Contents"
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
    if not (PORT / "vendor/fpc/Makefile").is_file():
        subprocess.run(
            ["git", "-C", ROOT, "submodule", "update", "--init", "--recursive", "port"], check=True
        )
    sys.path.insert(0, str(PORT / "tools"))
    from targets import MACOS_MIN_VERSION, BuildConfig, host_cpu

    WORK.mkdir(parents=True, exist_ok=True)
    compiler = bootstrap_compiler(host_cpu())
    build_libraries(MACOS_MIN_VERSION)

    config = BuildConfig("macos", release=True)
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
    print(f"\nReady: {package(config.artifact)}")


if __name__ == "__main__":
    main()
