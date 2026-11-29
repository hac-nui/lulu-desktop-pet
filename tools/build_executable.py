"""Freeze a self-contained Windows onedir application and package it without user data."""

import argparse
import hashlib
from importlib import metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED

from PIL import Image

from build_portable import runtime_files


ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from lulu_pet.version import VERSION


def build(output: Path, work: Path) -> dict:
    if output.exists():raise FileExistsError(output)
    if work.exists():raise FileExistsError("Use a fresh build work directory")
    stage=work/"stage/assets/lulu"
    stage.mkdir(parents=True)
    for path in runtime_files(ROOT):
        if path.is_relative_to(ROOT/"assets/lulu"):
            destination=stage/path.relative_to(ROOT/"assets/lulu")
            destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(path,destination)
    icon=work/"Lulu.ico"
    with Image.open(ROOT/"assets/lulu/idle/frame_001.png") as image:
        image.save(icon,format="ICO",sizes=[(32,32),(48,48),(64,64),(128,128),(192,192)])
    command=[sys.executable,"-m","PyInstaller","--noconfirm","--clean","--onedir","--windowed",
             "--name","Lulu","--paths",str(ROOT/"src"),"--add-data",str(stage)+":assets/lulu",
             "--icon",str(icon),"--manifest",str(ROOT/"tools/Lulu.manifest"),
             "--version-file",str(ROOT/"tools/Lulu-version.txt"),
             "--hidden-import","pystray._win32","--collect-binaries","pymunk",
             "--exclude-module","cv2","--exclude-module","numpy",
             "--distpath",str(work/"dist"),"--workpath",str(work/"analysis"),"--specpath",str(work/"spec"),
             str(ROOT/"src/main.py")]
    subprocess.run(command,cwd=ROOT,check=True)
    bundle=work/"dist/Lulu"
    shutil.copy2(ROOT/"docs/portable-guide.zh-CN.txt",bundle/"使用说明.txt")
    shutil.copy2(ROOT/"tools/Show-LuluTask.ps1",bundle/"Show-LuluTask.ps1")
    shutil.copy2(ROOT/"THIRD_PARTY_NOTICES.md",bundle/"THIRD_PARTY_NOTICES.md")
    for notice in ("LICENSE", "ARTWORK-RIGHTS.md"):
        shutil.copy2(ROOT/notice, bundle/notice)
    licenses=bundle/"LICENSES"
    licenses.mkdir()
    for name in ("Pillow","pymunk","cffi","pystray","six"):
        dist=metadata.distribution(name)
        destination=licenses/name
        destination.mkdir()
        for file in dist.files or []:
            if "license" in str(file).lower() or "copying" in str(file).lower():
                source=Path(dist.locate_file(file))
                if source.is_file():
                    shutil.copy2(source,destination/source.name)
    python_license=Path(sys.base_prefix)/"LICENSE.txt"
    if python_license.is_file():shutil.copy2(python_license,licenses/"Python-LICENSE.txt")
    for library in ("tcl8.6","tk8.6"):
        notice=Path(sys.base_prefix)/"tcl"/library/"license.terms"
        if notice.is_file():shutil.copy2(notice,licenses/(library+"-license.terms"))
    versions={name:metadata.version(name) for name in ("Pillow","pymunk","pystray","PyInstaller")}
    versions["Lulu"]=VERSION
    (bundle/"version.json").write_text(json.dumps(versions,indent=2)+"\n",encoding="utf-8")
    output.parent.mkdir(parents=True,exist_ok=True)
    files=sorted(p for p in bundle.rglob("*") if p.is_file())
    with ZipFile(output,"x",compression=ZIP_DEFLATED) as archive:
        for path in files:archive.write(path,Path("Lulu")/path.relative_to(bundle))
    with ZipFile(output) as archive:
        if archive.testzip() is not None:raise ValueError("Frozen archive integrity failure")
    source_hashes={str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest()
                   for path in sorted((ROOT/"src").rglob("*.py"))}
    report={"archive":str(output.resolve()),"files":len(files),"bytes":output.stat().st_size,
            "source_sha256":source_hashes,
            "sha256":hashlib.sha256(output.read_bytes()).hexdigest(),"bundle":str(bundle.resolve()),"versions":versions}
    (work/"build-report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--work",type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(build(args.output.resolve(),args.work.resolve()),indent=2))
