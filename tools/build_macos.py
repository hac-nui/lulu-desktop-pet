"""Freeze a native macOS app and verify the signed archive structure."""

from __future__ import annotations

import argparse
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets/lulu"
BUNDLE_ID = "local.lulu.desktoppet"
DEPENDENCIES = (
    "Pillow", "pymunk", "cffi", "pycparser", "pyobjc-core",
    "pyobjc-framework-Cocoa", "pyobjc-framework-Quartz", "PyInstaller",
)
MEDIA_FIELDS = ("file", "fallback_file", "pages", "detail_file", "detail_pages")


def native_architecture() -> str:
    if sys.platform != "darwin":
        raise SystemExit("Run this builder on macOS.")
    arch = platform.machine()
    translated = subprocess.run(
        ["/usr/sbin/sysctl", "-in", "sysctl.proc_translated"],
        capture_output=True, text=True, check=False,
    ).stdout.strip()
    if arch not in {"x86_64", "arm64"} or translated == "1":
        raise SystemExit("Use a native x86_64 or arm64 Python on the corresponding Mac.")
    return arch


def build_environment(work: Path) -> tuple[dict[str, str], str]:
    import _tkinter

    if _tkinter.TCL_VERSION != "8.6" or _tkinter.TK_VERSION != "8.6":
        raise SystemExit("Build Lulu with CPython linked to Tcl/Tk 8.6 (Aqua).")
    env = dict(
        os.environ,
        PYINSTALLER_CONFIG_DIR=str(work / "pyinstaller-cache"),
        PYINSTALLER_STRICT_BUNDLE_CODESIGN_ERROR="1",
    )
    for variable, folder in (("TCL_LIBRARY", "tcl8.6"), ("TK_LIBRARY", "tk8.6")):
        library = Path(sys.base_prefix) / "lib" / folder
        if library.is_dir():
            env.setdefault(variable, str(library))
    patchlevel = subprocess.check_output([
        sys.executable, "-c", 'import tkinter as tk; print(tk.Tcl().call("info", "patchlevel"))',
    ], env=env, text=True).strip()
    if not patchlevel.startswith("8.6."):
        raise SystemExit(f"Expected Tcl 8.6 at runtime. Found {patchlevel}.")
    return env, patchlevel


def runtime_assets() -> tuple[list[Path], set[str]]:
    state_manifest = ASSETS / "asset-manifest.json"
    clip_manifest = ASSETS / "clips/manifest.json"
    states = json.loads(state_manifest.read_text(encoding="utf-8"))
    clips = json.loads(clip_manifest.read_text(encoding="utf-8"))["clips"]
    files = {state_manifest, clip_manifest, ASSETS / "behavior.json"}
    files.update(ASSETS / "nest" / name for name in (
        "cushion.png", "cushion-blue.png", "cushion-pink.png", "blanket.png",
    ))
    for state in states["states"]:
        frames = sorted((ASSETS / state).glob("frame_*.png"))
        expected = states["frameCounts"].get(state)
        if not frames or (expected is not None and len(frames) != expected):
            raise ValueError(f"Frame count mismatch for {state}")
        files.update(frames)
    # Keep every runtime fallback and detail page, excluding superseded atlases.
    for clip in clips.values():
        for field in MEDIA_FIELDS:
            if field in clip:
                name = clip[field]
                if Path(name).name != name:
                    raise ValueError(f"Invalid clip asset name: {name}")
                files.add(clip_manifest.parent / name)
    for path in sorted(files):
        if not path.is_file():
            raise FileNotFoundError(path)
    return sorted(files), set(clips)


def create_icon(work: Path) -> Path:
    from PIL import Image, ImageOps

    icon_set = work / "Lulu.iconset"
    icon_set.mkdir()
    with Image.open(ASSETS / "idle/frame_001.png") as source:
        rgba = source.convert("RGBA")
        art = rgba.crop(rgba.getchannel("A").getbbox())
        for points in (16, 32, 128, 256, 512):
            for density, suffix in ((1, ""), (2, "@2x")):
                pixels = points * density
                ink = ImageOps.contain(art, (pixels * 7 // 8,) * 2, Image.Resampling.LANCZOS)
                canvas = Image.new("RGBA", (pixels, pixels))
                canvas.alpha_composite(ink, ((pixels - ink.width) // 2, (pixels - ink.height) // 2))
                canvas.save(icon_set / f"icon_{points}x{points}{suffix}.png")
    icon = work / "Lulu.icns"
    subprocess.run(["/usr/bin/iconutil", "-c", "icns", "-o", str(icon), str(icon_set)], check=True)
    return icon


def collect_licenses(work: Path) -> tuple[Path, dict[str, str]]:
    directory = work / "LICENSES"
    shutil.copytree(ROOT / "licenses/macos", directory)
    versions = {name: metadata.version(name) for name in DEPENDENCIES}
    for name in DEPENDENCIES:
        distribution = metadata.distribution(name)
        for entry in distribution.files or ():
            if "license" not in entry.name.lower() and "copying" not in entry.name.lower():
                continue
            source = Path(distribution.locate_file(entry))
            if source.is_file():
                destination = directory / name / entry.name
                destination.parent.mkdir(exist_ok=True)
                shutil.copyfile(source, destination)
    candidates = [Path(sysconfig.get_path("stdlib")) / "LICENSE.txt", Path(sys.base_prefix) / "LICENSE.txt"]
    for source in candidates:
        if source.is_file():
            shutil.copyfile(source, directory / "CPython-LICENSE.txt")
            break
    else:
        raise FileNotFoundError("CPython LICENSE.txt was not found in the build interpreter")
    versions["CPython"] = platform.python_version()
    return directory, versions


def freeze(app_parent: Path, work: Path, *, arch: str, identity: str | None,
           version: str, data: list[tuple[str, str]], icon: Path, env: dict[str, str]) -> None:
    spec = work / "Lulu.spec"
    bundle_version = version.split("-", 1)[0]
    if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", bundle_version) is None:
        raise ValueError(f"Invalid bundle version: {bundle_version}")
    info = {"CFBundleVersion": bundle_version, "LSUIElement": True, "LuluVersion": version}
    spec.write_text(f'''from PyInstaller.utils.hooks import collect_dynamic_libs

a = Analysis(
    [{str(ROOT / "src/main.py")!r}],
    pathex=[{str(ROOT / "src")!r}],
    binaries=collect_dynamic_libs('pymunk'),
    datas={data!r},
    hiddenimports=['AppKit', 'Foundation', 'Quartz', 'objc'],
    excludes=['cv2', 'numpy', 'pystray'],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name='Lulu', console=False,
    upx=False, target_arch={arch!r}, codesign_identity={identity!r},
)
app = BUNDLE(
    exe, a.binaries, a.datas, name='Lulu.app', icon={str(icon)!r},
    bundle_identifier={BUNDLE_ID!r}, version={bundle_version!r}, info_plist={info!r},
)
''', encoding="utf-8")
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--distpath", str(app_parent), "--workpath", str(work / "analysis"), str(spec),
    ], cwd=ROOT, env=env, check=True)


def inspect_bundle(app: Path, assets: list[Path], arch: str, version: str) -> None:
    contents = app / "Contents"
    info = plistlib.loads((contents / "Info.plist").read_bytes())
    if info["CFBundleIdentifier"] != BUNDLE_ID or info["LSUIElement"] is not True or info["LuluVersion"] != version:
        raise RuntimeError("Incorrect macOS bundle metadata")
    resources = contents / "Resources"
    for asset in assets:
        if not (resources / asset.relative_to(ROOT)).is_file():
            raise FileNotFoundError(f"Missing bundled asset: {asset.relative_to(ROOT)}")
    executable = contents / "MacOS/Lulu"
    architectures = subprocess.check_output(["/usr/bin/lipo", "-archs", str(executable)], text=True).split()
    if architectures != [arch]:
        raise RuntimeError(f"Expected architecture {arch}; found {architectures}")
    subprocess.run(["/usr/bin/codesign", "--verify", "--strict", "--deep", str(app)], check=True)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build(output: Path, work: Path, *, arch: str, version: str, identity: str | None) -> dict:
    if output.exists():
        raise FileExistsError(output)
    env, tcl_patchlevel = build_environment(work)
    work.mkdir(parents=True)
    assets, clips = runtime_assets()
    licenses, versions = collect_licenses(work)
    versions["Tcl"] = tcl_patchlevel
    versions["Tk ABI"] = "8.6"
    versions["Lulu"] = version
    versions["architecture"] = arch
    versions["built_on_macos"] = platform.mac_ver()[0]
    versions["signing"] = "developer-id" if identity else "ad-hoc"
    version_receipt = work / "version.json"
    version_receipt.write_text(json.dumps(versions, indent=2) + "\n", encoding="utf-8")
    notices = (ROOT / "LICENSE", ROOT / "ARTWORK-RIGHTS.md", ROOT / "THIRD_PARTY_NOTICES.md")
    data = [(str(path), str(path.parent.relative_to(ROOT))) for path in assets]
    data.extend((str(notice), ".") for notice in notices)
    data.extend([(str(licenses), "LICENSES"), (str(version_receipt), ".")])

    app_parent = work / "dist"
    freeze(
        app_parent, work, arch=arch, identity=identity, version=version,
        data=data, icon=create_icon(work), env=env,
    )
    app = app_parent / "Lulu.app"
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".lulu-release-") as temp:
        staged = Path(temp) / "Lulu.zip"
        subprocess.run(["/usr/bin/ditto", "-c", "-k", "--keepParent", str(app), str(staged)], check=True)
        with ZipFile(staged) as archive:
            broken = archive.testzip()
            if broken is not None:
                raise ValueError(f"Invalid ZIP member: {broken}")
        unpacked = work / "extracted"
        subprocess.run(["/usr/bin/ditto", "-x", "-k", str(staged), str(unpacked)], check=True)
        inspect_bundle(unpacked / app.name, assets, arch, version)
        report = {
            "archive": str(output),
            "bytes": staged.stat().st_size,
            "sha256": sha256(staged),
            "source_sha256": {
                path.relative_to(ROOT).as_posix(): sha256(path)
                for path in sorted({
                    *assets, *(ROOT / "src").rglob("*.py"), *(ROOT / "licenses/macos").rglob("*"),
                    ROOT / "requirements-macos.txt", Path(__file__).resolve(), *notices,
                }) if path.is_file()
            },
            "runtime_assets": len(assets),
            "clips": len(clips),
            "bundle": str(app),
            "versions": versions,
        }
        # Publish only after testing, with exclusive creation even if builds race.
        os.link(staged, output)
    (work / "build-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Destination ZIP. Defaults to dist/Lulu-<version>-macOS-<arch>.zip.")
    parser.add_argument("--work", type=Path, help="Fresh build directory. Defaults to <archive-stem>-build beside the ZIP.")
    parser.add_argument("--codesign-identity", help="Developer ID Application identity. Defaults to ad-hoc signing.")
    args = parser.parse_args()
    arch = native_architecture()
    sys.path.insert(0, str(ROOT / "src"))
    from lulu_pet.version import VERSION

    output = (args.output or ROOT / "dist" / f"Lulu-{VERSION}-macOS-{arch}.zip").resolve()
    work = (args.work or output.with_name(f"{output.stem}-build")).resolve()
    report = build(output, work, arch=arch, version=VERSION, identity=args.codesign_identity)
    print(f"{output}\nSHA-256 {report['sha256']}\nBuild receipt {work / 'build-report.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
