"""Validate dense art and production game callbacks; outputs are renderer replays."""

import argparse
import json
import hashlib
from pathlib import Path
import sys

import numpy as np
import cv2
from PIL import Image,ImageDraw

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from lulu_pet.clip_library import ClipLibrary
from preview_playful import game_replay
from qa_soft_motion import previews,timing


ROOT=Path(__file__).resolve().parents[1]


def landmark_boxes(image):
    rgba=np.asarray(image)
    rgb=rgba[:145,:,:3]
    maximum=rgb.max(axis=2)
    minimum=rgb.min(axis=2)
    strict=np.uint8((maximum<150)&(maximum-minimum<80)&(rgba[:145,:,3]>220))
    _,_,stats,_=cv2.connectedComponentsWithStats(strict,connectivity=8)
    candidates=[row for row in stats[1:] if abs(row[0]+row[2]/2-96)<14 and 4<=row[2]<=20
                and 2<=row[3]<=14 and row[4]>=8 and row[1]>40]
    if not candidates:return []
    def blackness(row):
        x,y,w,h,_=row
        values=maximum[y:y+h,x:x+w]
        return float(values[strict[y:y+h,x:x+w]>0].mean())
    x,y,w,h,_=min(candidates,key=blackness)
    center=x+w/2
    left,right=max(0,int(center-40)),min(192,int(center+40))
    top,bottom=max(0,int(y-45)),min(145,int(y+h+6))
    crop=rgba[top:bottom,left:right]
    maximum=crop[:,:,:3].max(axis=2)
    minimum=crop[:,:,:3].min(axis=2)
    mask=np.uint8((maximum<190)&(maximum-minimum<180)&(crop[:,:,3]>220))
    _,_,features,_=cv2.connectedComponentsWithStats(mask,connectivity=8)
    return [(left+int(row[0]),top+int(row[1]),int(row[2]),int(row[3])) for row in features[1:]
            if row[cv2.CC_STAT_AREA]>=8 and row[cv2.CC_STAT_WIDTH]<28 and row[cv2.CC_STAT_HEIGHT]<23]


def dark_landmarks(image):
    return len(landmark_boxes(image))


def review_approved(reviews,name,index,image):
    digest=hashlib.sha256(image.tobytes()).hexdigest()
    return any(item.get("clip")==name and item.get("frame")==index and item.get("rgba_sha256")==digest
               for item in reviews.get("approvals",[]))


def art(output):
    library=ClipLibrary(ROOT/"assets/lulu/clips")
    try:reviews=json.loads((ROOT/"assets/lulu/continuous-review.json").read_text(encoding="utf-8"))
    except (OSError,ValueError):reviews={}
    names=("pet-enter","pet-loop","pet-exit","lift-enter","land","pickup","carry","deliver")
    sheet=Image.new("RGB",(192*6,240*len(names)),"#edf2f4")
    reports={}
    for row,name in enumerate(names):
        count=library.count(name)
        deltas=[]
        bad=[]
        repeated_features=[]
        unresolved_features=[]
        previous=None
        for index in range(count):
            frame=library.frame(name,index/30)
            alpha=frame.getchannel("A")
            box=alpha.getbbox()
            if not box or box[0]<1 or box[1]<1 or box[2]>191 or box[3]>207:bad.append(index)
            if dark_landmarks(frame)>3:
                repeated_features.append(index)
                if not review_approved(reviews,name,index,frame):unresolved_features.append(index)
            image=np.asarray(frame).astype(np.float32)
            rgb=image[:,:,:3]*(image[:,:,3:4]/255)
            if previous is not None:deltas.append(float(np.abs(rgb-previous).mean()))
            previous=rgb
        for col,fraction in enumerate((0,0.2,0.4,0.6,0.8,1)):
            frame=library.frame(name,round((count-1)*fraction)/30)
            sheet.paste(frame,(col*192,row*240+24),frame)
        ImageDraw.Draw(sheet).text((8,row*240+5),name,fill="#26363b")
        reports[name]={"frames":count,"bad_frames":bad,"max_pixel_delta":max(deltas,default=0),
                       "mean_pixel_delta":sum(deltas)/max(1,len(deltas)),"repeated_features":repeated_features,
                       "unresolved_features":unresolved_features}
    sheet.save(output/"dense-contact.png")
    return {"ok":all(not item["bad_frames"] and not item["unresolved_features"]
                     and item["max_pixel_delta"]<18 for item in reports.values()),"clips":reports}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--previews-only",action="store_true")
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    if args.previews_only:
        report=json.loads((args.output/"validation.json").read_text(encoding="utf-8"))
        report["art"],report["motion"]=art(args.output),previews(args.output)
    else:
        report={"art":art(args.output),"motion":previews(args.output),"timing":timing(),"games":{}}
        for variant in ("plain","inspect","fumble"):
            path=args.output/variant
            path.mkdir(exist_ok=True)
            report["games"][variant]=game_replay(path,variant)
    report["ok"]=(report["art"]["ok"] and report["timing"]["ok"]
                    and all(item["ok"] for item in report["motion"].values())
                    and all(item["ok"] for item in report["games"].values()))
    (args.output/"validation.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))
    return 0 if report["ok"] else 1


if __name__=="__main__":raise SystemExit(main())
