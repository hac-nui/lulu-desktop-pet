"""Launch an extracted release with no Python environment and inspect its actual runtime."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from zipfile import ZipFile


def verify(archive: Path,output: Path):
    extraction=output.parent/(output.stem+"-files")
    if extraction.exists():raise FileExistsError("Use a fresh verification directory")
    extraction.mkdir(parents=True)
    with ZipFile(archive) as zipped:
        for name in zipped.namelist():
            target=(extraction/name).resolve()
            if not target.is_relative_to(extraction.resolve()):raise ValueError("Unsafe archive path")
            if any(part.lower() in {".venv",".git","runs"} for part in Path(name).parts):
                raise ValueError("Development files leaked into archive")
            if Path(name).name.lower() in {"settings.json",".env"}:raise ValueError("Private file in archive")
        zipped.extractall(extraction)
    bundle=(extraction/"Lulu").resolve()
    manifest=json.loads((bundle/"_internal/assets/lulu/clips/manifest.json").read_text(encoding="utf-8"))
    expected_clips=set(manifest["clips"])
    expected_version=json.loads((bundle/"version.json").read_text(encoding="utf-8"))["Lulu"]
    environment={key:value for key,value in os.environ.items() if key.upper() in {
        "SYSTEMROOT","WINDIR","TEMP","TMP","LOCALAPPDATA","APPDATA","USERPROFILE",
        "COMSPEC","PROCESSOR_ARCHITECTURE","NUMBER_OF_PROCESSORS"}}
    environment["PATH"]=str(Path(os.environ["SYSTEMROOT"])/"System32")
    diagnostic=output.parent/(output.stem+"-runtime.json")
    result=subprocess.run([str(bundle/"Lulu.exe"),"--smoke-ms","1500","--diagnostics",str(diagnostic.resolve())],
                          cwd=output.parent.resolve(),env=environment,capture_output=True,timeout=40)
    data=json.loads(diagnostic.read_text(encoding="utf-8")) if diagnostic.exists() else {}
    paths=list(data.get("module_paths",{}).values())+data.get("sys_path",[])
    imports_contained=bool(paths) and all(Path(p).resolve().is_relative_to(bundle) for p in paths)
    dll_contained=bool(data.get("python_dll")) and Path(data["python_dll"]).resolve().is_relative_to(bundle)
    ui=data.get("ui",{})
    tcl_contained=all(bool(ui.get(key)) and Path(ui[key]).resolve().is_relative_to(bundle)
                      for key in ("tcl_library","tk_library"))
    report={"archive_sha256":hashlib.sha256(archive.read_bytes()).hexdigest(),
            "exit_code":result.returncode,"version":data.get("version"),"frozen":data.get("frozen"),
            "python_path_removed":True,"imports_contained":imports_contained,"python_dll_contained":dll_contained,
            "assets_present":data.get("assets_present"),"ui":data.get("ui"),
            "physics_ready":data.get("physics_ready"),"clips_decoded":data.get("clips_decoded"),
            "tcl_tk_contained":tcl_contained,
            "stderr":result.stderr.decode("utf-8",errors="replace"),
            "verification_boundary":"Isolated environment on this host, not a clean separate Windows machine",
            "bundle":str(bundle)}
    decoded=data.get("clips_decoded",[])
    report["exact_clip_set"]=(bool(expected_clips) and set(decoded)==expected_clips and len(decoded)==len(expected_clips))
    report["expected_version"]=expected_version
    report["ok"]=(result.returncode==0 and data.get("frozen") and imports_contained and dll_contained
                  and data.get("assets_present") and data.get("ui",{}).get("ready")
                  and data.get("ui",{}).get("tray_visible") and data.get("ui",{}).get("dense_clips")==len(expected_clips)
                  and data.get("version")==expected_version and report["exact_clip_set"]
                  and data.get("physics_ready") and tcl_contained)
    output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--archive",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    result=verify(args.archive.resolve(),args.output.resolve())
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result["ok"] else 1)
