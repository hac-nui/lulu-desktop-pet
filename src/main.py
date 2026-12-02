from __future__ import annotations

import argparse
import json
from pathlib import Path
import platform
import sys

from lulu_pet.pet_window import run_app
from lulu_pet.version import VERSION


def resource_root() -> Path:
    return Path(sys._MEIPASS) if getattr(sys,"frozen",False) else Path(__file__).resolve().parents[1]


def diagnostics(path: Path) -> None:
    import PIL
    import pymunk
    import tkinter
    path.parent.mkdir(parents=True,exist_ok=True)
    modules={"Pillow":PIL.__file__,"pymunk":pymunk.__file__,"tkinter":tkinter.__file__}
    if sys.platform == "darwin":
        import AppKit
        import Quartz

        modules.update(AppKit=AppKit.__file__, Quartz=Quartz.__file__)
    else:
        import pystray

        modules["pystray"] = pystray.__file__
    from lulu_pet.clip_library import ClipLibrary
    library=ClipLibrary(resource_root()/"assets/lulu/clips")
    decoded=[name for name in library.specs if library.frame(name,0.1) is not None]
    probe=pymunk.Space()
    body=pymunk.Body(1,pymunk.moment_for_circle(1,0,10))
    probe.add(body,pymunk.Circle(body,10))
    probe.step(1/120)
    data={"version":VERSION,"frozen":bool(getattr(sys,"frozen",False)),"python":sys.version,
          "architecture":platform.machine(), "resource_root":str(resource_root()),"assets_present":(resource_root()/"assets/lulu/clips/manifest.json").is_file(),
          "module_paths":modules,"sys_path":sys.path,"executable":sys.executable,
          "physics_ready":True,"clips_decoded":decoded}
    if hasattr(sys,"dllhandle"):
        import ctypes
        buffer=ctypes.create_unicode_buffer(32768)
        dll=ctypes.windll.kernel32.GetModuleFileNameW
        dll.argtypes=[ctypes.c_void_p,ctypes.c_wchar_p,ctypes.c_uint]
        if dll(ctypes.c_void_p(sys.dllhandle),buffer,len(buffer)):
            data["python_dll"]=buffer.value
    path.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run 水豚噜噜 desktop pet.")
    parser.add_argument("--smoke-ms", type=int, help="Close automatically after this many milliseconds.")
    parser.add_argument("--diagnostics",type=Path,help="Write local runtime-path diagnostics.")
    parser.add_argument("--version",action="version",version=VERSION)
    parser.add_argument("--try-fetch", action="store_true", help="Start a free orange throw when the preview opens.")
    parser.add_argument("--try-cup-story", action="store_true", help="Try the cup story and its speech bubble in a temporary session.")
    parser.add_argument("--qa-window",action="store_true",help="Decorated, nonpersistent native-input test host; requires --smoke-ms.")
    parser.add_argument("--qa-work-mode",action="store_true",help="Enable work mode only in the nonpersistent QA host.")
    parser.add_argument("--qa-visual-story",action="store_true",help="Record the nonpersistent work-mode visual fixture.")
    args = parser.parse_args()
    if args.qa_visual_story and not (args.qa_window and args.qa_work_mode and args.diagnostics and (args.smoke_ms or 0)>=20000):
        parser.error("--qa-visual-story requires the diagnostic work-mode QA window and at least 20 seconds")
    if args.qa_window and args.smoke_ms is None:parser.error("--qa-window requires --smoke-ms")
    if args.try_cup_story and (args.smoke_ms is None or args.try_fetch):
        parser.error("--try-cup-story requires --smoke-ms and its own session")
    if args.qa_work_mode and not args.qa_window:parser.error("--qa-work-mode requires --qa-window")

    if args.diagnostics:
        diagnostics(args.diagnostics)
    asset_root = resource_root() / "assets" / "lulu"
    return run_app(asset_root=asset_root,smoke_ms=args.smoke_ms,diagnostic_path=args.diagnostics,
                   qa_window=args.qa_window,qa_work_mode=args.qa_work_mode,start_fetch=args.try_fetch,
                   start_cup=args.try_cup_story, visual_story=args.qa_visual_story)


if __name__ == "__main__":
    raise SystemExit(main())
