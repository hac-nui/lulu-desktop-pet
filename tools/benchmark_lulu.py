"""Compare source revisions in the same mapped Tk event loop and DPI context."""

import argparse
from dataclasses import replace
import json
from pathlib import Path
import statistics
import sys
import time
import tkinter as tk


def memory_mib():
    import ctypes
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_=[("size",wintypes.DWORD),("page_faults",wintypes.DWORD)]+[(name,ctypes.c_size_t) for name in
                   ("peak_working","working","peak_paged","paged","peak_nonpaged","nonpaged","pagefile","peak_pagefile")]
    counters=Counters()
    counters.size=ctypes.sizeof(counters)
    process=ctypes.windll.kernel32.GetCurrentProcess
    process.restype=wintypes.HANDLE
    info=ctypes.windll.psapi.GetProcessMemoryInfo
    info.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
    info.restype=wintypes.BOOL
    if not info(process(),ctypes.byref(counters),counters.size):raise ctypes.WinError()
    return round(counters.working/(1024*1024),2)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--assets",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--dpi-aware",action="store_true")
    parser.add_argument("--touch-x",type=float)
    parser.add_argument("--scenario",choices=("pet", "idle", "sleep", "ground-roll", "ground-pass"),default="pet")
    parser.add_argument("--seconds",type=float,default=5)
    args=parser.parse_args()
    if args.dpi_aware:
        import ctypes
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    sys.path.insert(0,str(args.source.resolve()))
    from lulu_pet.pet_window import PetWindow
    from lulu_pet.companion import Action,begin,sleep
    root=tk.Tk()
    window=PetWindow(root,args.assets.resolve())
    render_scale=getattr(window,"render_scale",1.0)
    stamps=[]
    costs=[]
    errors=[]
    root.report_callback_exception=lambda *items:errors.append(str(items))
    original=window._show_current_frame
    def paint():
        start=time.perf_counter()
        original()
        stamps.append(start)
        costs.append((time.perf_counter()-start)*1000)
    window._show_current_frame=paint
    if args.scenario == "pet":
        window.companion=replace(begin(window.companion,Action.PET,time.monotonic()),touching_head=True,strokes=4)
    elif args.scenario == "sleep":
        window.companion=sleep(window.companion,time.monotonic())
    elif args.scenario.startswith("ground-"):
        window._start_fetch(args.scenario.split("-", 1)[1])
    else:
        window.state=replace(window.state,work_mode=True)
        window.work_var.set(True)
    if args.touch_x is not None:
        window.touch_feel.begin(time.monotonic(),args.touch_x,75)
    cpu=time.process_time()
    start=time.perf_counter()
    phases=[]
    def snapshot(label):
        phases.append({"phase":label,"seconds":time.perf_counter()-start,
                       "cpu_seconds":time.process_time()-cpu,"working_set_mib":memory_mib(),"frames":len(stamps)})
    root.after(3000,lambda:snapshot("cold"))
    root.after(max(1,round(args.seconds*1000)-100),lambda:snapshot("warm"))
    root.after(round(args.seconds*1000),window.close)
    root.mainloop()
    elapsed=time.perf_counter()-start
    intervals=[(b-a)*1000 for a,b in zip(stamps[10:],stamps[11:])]
    report={"fps":1000/statistics.mean(intervals),"p95_ms":sorted(intervals)[int(len(intervals)*0.95)],
            "render_p95_ms":sorted(costs)[int(len(costs)*0.95)],"cpu_one_core_percent":100*(time.process_time()-cpu)/elapsed,
            "working_set_mib":memory_mib(),"errors":errors,"frames":len(stamps)}
    report["render_scale"]=render_scale
    report["dpi_aware"]=args.dpi_aware
    report["scenario"]="held-directional-touch" if args.touch_x is not None else args.scenario
    report["elapsed_seconds"]=elapsed
    report["samples"]=phases
    report["ok"]=not errors and report["fps"]>=22 and report["p95_ms"]<=65
    args.output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))
    return 0 if report["ok"] else 1


if __name__=="__main__":raise SystemExit(main())
