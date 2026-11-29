"""Register original keyframes and bake motion-compensated dense PNG/WebP atlases."""

import argparse
import json
from pathlib import Path
from statistics import median
import subprocess
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from process_lively_art import split_bounds
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from lulu_pet.animation import head_landmark


def normalize(path, count, reference, max_lift=None, anchor="feet"):
    if anchor not in {"feet", "pants"}:
        raise ValueError("Unknown registration anchor")
    source = Image.open(path).convert("RGBA")
    component_masks = None
    if anchor == "pants":
        import cv2
        binary = (np.asarray(source.getchannel("A")) >= 96).astype("uint8")
        total, labels, stats, _ = cv2.connectedComponentsWithStats(binary, 8)
        ids = sorted(range(1, total), key=lambda index: stats[index, 4], reverse=True)[:count]
        if len(ids) != count or min(stats[index, 4] for index in ids) < max(stats[index, 4] for index in ids) * 0.25:
            raise ValueError("Expected separate full-body dance components")
        ids.sort(key=lambda index: stats[index, 0])
        boxes = [(int(stats[index, 0]), int(stats[index, 1]),
                  int(stats[index, 0] + stats[index, 2]), int(stats[index, 1] + stats[index, 3])) for index in ids]
        component_masks = [Image.fromarray(((labels == index) * 255).astype("uint8")) for index in ids]
    else:
        boxes = split_bounds(source, count)
    ref_box = reference.getchannel("A").point(lambda a: 255 if a >= 96 else 0).getbbox()
    scale = min((ref_box[3]-ref_box[1])/(boxes[0][3]-boxes[0][1]),
                170/max(b[2]-b[0] for b in boxes))
    baseline = median((boxes[0][3], boxes[-1][3]))
    frames = []
    for pose_index, box in enumerate(boxes):
        crop = source.crop(box)
        alpha = crop.getchannel("A")
        keep = alpha.point(lambda a: 255 if a >= 96 else 0)
        if component_masks is not None:
            keep = component_masks[pose_index].crop(box)
        else:
            ImageDraw.floodfill(keep, (crop.width//2,crop.height//2), 128)
            keep = keep.point(lambda a: 255 if a == 128 else 0).filter(ImageFilter.MaxFilter(3))
        crop.putalpha(ImageChops.multiply(alpha, keep))
        foot = crop.getchannel("A").crop((0,max(0,crop.height-12),crop.width,crop.height))
        mass = np.asarray(foot).sum(axis=0)
        center = float(np.dot(np.arange(len(mass)),mass)/max(1,mass.sum()))
        if anchor == "pants":
            pixels = np.asarray(crop).astype(float)
            r, g, b, a = (pixels[:, :, channel] for channel in range(4))
            canvas_y = ref_box[3] + (box[1] - baseline + np.arange(crop.height)) * scale
            garment = ((r - g > 65) & (g < 165) & (b < 100) & (a >= 96)
                       & (canvas_y[:, None] >= 140) & (canvas_y[:, None] <= 175))
            weights = garment.sum(axis=0)
            if weights.sum() >= 10:
                center = float(np.dot(np.arange(len(weights)), weights) / weights.sum())
        image = crop.resize((round(crop.width*scale),round(crop.height*scale)),Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA",reference.size)
        y=ref_box[3]+(box[1]-baseline)*scale
        if max_lift is not None:
            clearance=(baseline-box[3])*scale
            y+=max(0,clearance-max_lift)
        canvas.alpha_composite(image,(round(96-center*scale),round(y)))
        # Transparent colorkey presentation must never retain colored matte speckles.
        canvas.putalpha(canvas.getchannel("A").point(lambda a:255 if a >= 112 else 0))
        frames.append(canvas)
    return frames, {"boxes":boxes,"scale":scale,"source_baseline":baseline,"anchor":anchor}


def remove_blue_spill(frame):
    rgba = np.array(frame)
    r, g, b, alpha = (rgba[:, :, i].astype(np.float32) for i in range(4))
    y, x = np.indices(alpha.shape)
    eyes = (x >= 60) & (x <= 132) & (y >= 35) & (y <= 95)
    spill = (alpha > 0) & ~eyes & (b > g * 1.2) & (b > r * 0.8)
    rgba[:, :, 2] = np.where(spill, np.minimum(b, g * 0.3), b).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def bake_rife(keys,count,tool,model,work,align=False,despill=False):
    if all(image.tobytes()==keys[0].tobytes() for image in keys):
        return [keys[0].copy() for _ in range(count)]
    inputs,outputs=work/"in",work/"out"
    inputs.mkdir(parents=True)
    outputs.mkdir()
    shifts=[(0,0)]*len(keys)
    if align:
        anchors=[head_landmark(key) for key in keys]
        cx,cy=anchors[0][:2]
        shifts=[(cx-p[0],cy-p[1]) for p in anchors]
    for index,key in enumerate(keys):
        padding=64 if align else 0
        canvas=Image.new("RGB",(key.width+padding*2,key.height+padding*2),(0,0,255))
        dx,dy=shifts[index]
        canvas.paste(key,(padding+round(dx),padding+round(dy)),key)
        canvas.save(inputs/f"{index:08d}.png")
    command=[str(tool),"-i",str(inputs),"-o",str(outputs),"-n",str(count),"-m",str(model),"-j","1:2:2"]
    result=subprocess.run(command,capture_output=True,timeout=180,
                          creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    (work/"engine.log").write_bytes(result.stdout+result.stderr)
    if result.returncode:raise RuntimeError(f"RIFE failed ({result.returncode}); inspect {work/'engine.log'}")
    files=sorted(outputs.glob("*.png"))
    if len(files)!=count:raise ValueError(f"Expected {count} interpolated frames, found {len(files)}")
    frames=[]
    for index,path in enumerate(files):
        rgb=np.asarray(Image.open(path).convert("RGB")).astype(np.float32)/255
        alpha=1-np.clip(rgb[:,:,2]-np.maximum(rgb[:,:,0],rgb[:,:,1]),0,1)
        color=rgb.copy()
        color[:,:,2]-=1-alpha
        color=np.divide(color,alpha[:,:,None],out=np.zeros_like(color),where=alpha[:,:,None]>0.01)
        rgba=np.dstack((np.clip(color,0,1),np.where(alpha>=0.5,1,0)))
        frame=Image.fromarray(np.clip(rgba*255,0,255).astype(np.uint8),"RGBA")
        if align:
            progress=index*(len(keys)-1)/(count-1)
            part=min(len(keys)-2,int(progress))
            t=progress-part
            dx=shifts[part][0]*(1-t)+shifts[part+1][0]*t
            dy=shifts[part][1]*(1-t)+shifts[part+1][1]*t
            frame=frame.convert("RGBa").transform(keys[0].size,Image.Transform.AFFINE,
                   (1,0,64+dx,0,1,64+dy),Image.Resampling.BICUBIC).convert("RGBA")
            frame.putalpha(frame.getchannel("A").point(lambda a:255 if a>=112 else 0))
        if despill:
            frame = remove_blue_spill(frame)
        frames.append(frame)
    frames[0],frames[-1]=keys[0].copy(),keys[-1].copy()
    return frames


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--run",type=Path,required=True)
    parser.add_argument("--assets",type=Path,required=True)
    parser.add_argument("--rife",type=Path,required=True)
    parser.add_argument("--model",type=Path,required=True)
    parser.add_argument("--work",type=Path,required=True)
    parser.add_argument("--only",nargs="+")
    args=parser.parse_args()
    if args.work.exists():raise FileExistsError("Use a fresh interpolation work directory")
    output=args.assets/"clips"
    output.mkdir(exist_ok=True)
    qa=args.run/"art-qa"
    qa.mkdir(exist_ok=True)
    reference=Image.open(args.assets/"idle/frame_001.png").convert("RGBA")
    families={}
    report={"sources":{},"clips":{},"errors":[]}
    for name,count,file in (("pet",8,"pet.png"),("lift",4,"lift-v3.png"),("fetch",8,"fetch.png")):
        families[name],report["sources"][name]=normalize(args.run/"sources"/file,count,reference,10 if name=="lift" else None)
    # Loop boundaries reuse a family's exact neutral to avoid identity pops.
    families["pet"][0]=reference.copy()
    families["pet"][-1]=reference.copy()
    families["lift"][0]=reference.copy()
    families["fetch"][0]=reference.copy()
    families["fetch"][-1]=reference.copy()
    specs={
        "pet-enter":("pet",[0,1,2,3],18),"pet-loop":("pet",[3,4,3],24),
        "pet-exit":("pet",[3,4,5,6,0],24),
        "lift-enter":("lift",[0,1,2],12),"lift-loop":("lift",[2,2],24),
        "land":("lift",[2,3,0],18),
        "pickup":("fetch",[0,1,2,3,4],24),"carry":("fetch",[4,5,4],24),
        "deliver":("fetch",[4,6],18),"fetch-end":("fetch",[6,7],18),
    }
    manifest=(json.loads((output/"manifest.json").read_text(encoding="utf-8")) if args.only
              else {"version":1,"fps":30,"size":[192,208],"columns":8,"clips":{}})
    previews={}
    sheet=Image.new("RGB",(192*8,232*3),"#edf2f4")
    for row,(family,keys) in enumerate(families.items()):
        for col,image in enumerate(keys):sheet.paste(image,(col*192,row*232+24),image)
        ImageDraw.Draw(sheet).text((8,row*232+6),family,fill="#29353b")
    sheet.save(qa/"keyframes.png")
    for name,(family,indices,count) in specs.items():
        if args.only and name not in args.only:
            with Image.open(output/(name+".webp")) as image:
                image=image.convert("RGBA")
                previews[name]=[image.crop((i%8*192,i//8*208,i%8*192+192,i//8*208+208)) for i in range(count)]
            continue
        frames=bake_rife([families[family][i] for i in indices],count,args.rife.resolve(),args.model.resolve(),
                         (args.work/name).resolve(),align=name in {"lift-enter","land"})
        atlas=Image.new("RGBA",(192*8,208*((count+7)//8)))
        errors=[]
        for index,frame in enumerate(frames):
            box=frame.getchannel("A").getbbox()
            if box is None or box[0]<1 or box[1]<1 or box[2]>191 or box[3]>207:errors.append(index)
            atlas.alpha_composite(frame,(index%8*192,index//8*208))
        if errors:report["errors"].append({"clip":name,"bad_frames":errors})
        atlas.save(output/(name+".webp"),lossless=True,method=6)
        manifest["clips"][name]={"file":name+".webp","frames":count}
        report["clips"][name]={"frames":count,"bad_frames":errors}
        previews[name]=frames
    for name,parts in {"petting":["pet-enter","pet-loop","pet-loop","pet-exit"],
                       "lift-land":["lift-enter","lift-loop","lift-loop","land"],
                       "orange-fetch":["pickup","carry","carry","deliver","fetch-end"]}.items():
        frames=[image for part in parts for image in previews[part]]
        rgb=[]
        for index,image in enumerate(frames):
            canvas=Image.new("RGB",(384,240),"white")
            canvas.paste(Image.new("RGB",(192,240),"#151719"),(192,0))
            canvas.paste(image,(0,24),image)
            canvas.paste(image,(192,24),image)
            ImageDraw.Draw(canvas).text((5,5),name,fill="#33444a")
            rgb.append(canvas)
        rgb[0].save(qa/(name+".gif"),save_all=True,append_images=rgb[1:],duration=33,loop=0,optimize=False)
    report["ok"]=not report["errors"]
    (output/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    (qa/"validation.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))
    return 0 if report["ok"] else 1


if __name__=="__main__":raise SystemExit(main())
