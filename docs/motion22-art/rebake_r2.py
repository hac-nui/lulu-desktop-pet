"""Bake r2 from an unmodified review-ready source extraction, with the workspace as cwd."""
# Import the candidate before any archival bake helpers modify sys.path.
from pathlib import Path
import sys
source = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(source / "src"))
from lulu_pet.animation import warp_head, shift_idle_eyes
assert Path(warp_head.__code__.co_filename).resolve().is_relative_to(source)
from build_art import A, C, Q, R, bake, cv2, hd, np, spec
from finish_edges import edge
from PIL import Image, ImageFilter
from io import BytesIO
from zipfile import ZipFile
import sys, json

cv2.setNumThreads(2)
yy, xx = np.indices((416, 384), dtype=np.float32)

def clean(im):
    # Extend intact inner fur over the pale antialiased rim, preserving alpha.
    p = np.array(edge(im))
    core = cv2.erode(np.uint8(p[:,:,3] >= 246), np.ones((11,11),np.uint8))
    _, lab = cv2.distanceTransformWithLabels(1-core, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    rgb = p[:,:,:3].astype(float)
    inner = rgb[core.astype(bool)][lab-1]
    w = (np.clip((rgb[:,:,2]-inner[:,:,2]-4)/22,0,1)*(1-core)*(p[:,:,3]>0))[:,:,None]
    p[:,:,:3] = np.round(rgb*(1-w)+inner*w)
    # Canonical blue-screen removal also leaves translucent internal highlights.
    # Restrict corrections to the exterior contour, preserving eyes, leaf and pouch.
    alpha=np.uint8(np.asarray(im.getchannel('A'))>=96)
    contours,_=cv2.findContours(alpha,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    solid=np.zeros_like(alpha)
    cv2.drawContours(solid,contours,-1,1,-1)
    interior=cv2.erode(solid,np.ones((13,13),np.uint8)).astype(bool)
    protected=interior | (yy<51) | ((xx<168)&(yy>256)&(yy<330))
    p[protected]=np.asarray(im)[protected]
    return Image.fromarray(p)

def warm(im, strength):
    p=np.array(im)
    r,g,b=p[:,:,:3].astype(float).transpose(2,0,1)
    w=np.clip((r-g-9)/25,0,1)*np.clip((g-b-14)/45,0,1)*strength
    p[:,:,2]=np.clip(b-21*w,0,255)
    p[:,:,0]=np.clip(r+4*w,0,255)
    return Image.fromarray(p)

def frames(k):
    with ZipFile(C/spec['clips'][k]['detail_pages']) as z:
        return [Image.open(BytesIO(z.read(f'{i}.webp'))).convert('RGBA') for i in range(spec['clips'][k]['frames'])]

def save(k, seq, both=True):
    it=spec['clips'][k]
    for detail in ([True,False] if both else [True]):
        prefix='detail_' if detail else ''
        base=it.setdefault(prefix+'file',k+'-r2-2x.webp')
        pages=it.setdefault(prefix+'pages',base[:-5]+'-pages.zip')
        w,h=(384,416) if detail else (192,208)
        atlas=Image.new('RGBA',(8*w,((len(seq)+7)//8)*h))
        with ZipFile(C/pages,'w') as z:
            for i,im in enumerate(seq):
                cell=im if detail else im.resize((w,h),Image.Resampling.LANCZOS)
                if not detail and ((k in ('feed-open','rest-cup-enter','act-full') and i==0) or
                                   (k in ('feed-close','rest-cup-close','act-full') and i==len(seq)-1)):
                    cell=Image.open(A/'idle/frame_001.png').convert('RGBA')
                atlas.paste(cell,((i%8)*w,(i//8)*h))
                buf=BytesIO()
                cell.save(buf,'WEBP',lossless=True,exact=True,method=1)
                z.writestr(f'{i}.webp',buf.getvalue())
        atlas.save(C/base,lossless=True,exact=True,method=1)
    (C/'manifest.json').write_text(json.dumps(spec,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(k,flush=True)

def moved(im,dx,dy):
    return warp_head(im,(96,75,100,90),(96+dx,75+dy,100,90),floor=125)

neutral=clean(Image.open(A/'daily-detail/idle-frame_001.png').convert('RGBA'))
def everyday():
    for p in (A/'daily-detail').glob('*.png'):
        original=Image.open(p).convert('RGBA')
        (neutral if p.name=='idle-frame_001.png' else clean(original)).save(p)
    for k in ('rest-look','idle-shoulder','expression-waiting','idle-blink'):
        old=frames(k)
        seq=[]
        for i,im in enumerate(old):
            t=i/(len(old)-1)
            arc=np.sin(np.pi*t)**2
            if k=='idle-blink':
                # Compress the original opaque pupils against the clean shut-lid pose.
                im=neutral.copy()
                for x in (120,197):
                    box=(x,96,x+63,140)
                    closed=old[-1].crop(box)
                    opened=neutral.crop(box)
                    lid=closed.copy()
                    height=round(44*(1-t))
                    if height:
                        # Compress only the dark iris region; fill the exposed lid from its native closed pose.
                        eye=opened.resize((63,height),Image.Resampling.LANCZOS)
                        mask=np.array(eye.convert('RGB'))
                        skin=np.clip((185-mask[:,:,0].astype(float))/55,0,1)
                        # Keep the white sclera and catchlight inside the iris silhouette.
                        contours,_=cv2.findContours(np.uint8(skin>.18),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
                        matte=np.zeros(skin.shape,np.uint8)
                        cv2.drawContours(matte,contours,-1,255,-1)
                        matte=cv2.dilate(matte,np.ones((3,5),np.uint8))
                        
                        if i==0: lid=opened
                        else: lid.paste(eye,(0,(44-height)//2),Image.fromarray(matte).filter(ImageFilter.GaussianBlur(.6)))
                    im.paste(lid,(x,96))
            elif k=='expression-waiting':
                im=clean(im)
                # The lower strap is attached to the pouch throughout the breath.
                base=Image.open(A/'daily-detail/waiting-frame_001.png').convert('RGBA')
                mask=Image.fromarray(np.uint8(255*np.clip((yy-202)/22,0,1)))
                im=Image.composite(base,im,mask)
            else:
                im=moved(neutral,2.3*arc if k=='rest-look' else 0,-1.8*arc)
                if k=='rest-look': im=shift_idle_eyes(im,1.6*arc,0)
            seq.append(im)
        save(k,seq,False)
    k='act-full'
    seq=frames(k)
    for i in range(len(seq)):
        seq[i]=neutral if i in (0,len(seq)-1) else clean(seq[i])
    save(k,seq)

def registered_join(neutral, posed, t, closing):
    # Eye and muzzle levels track the squat. Both images sample the same
    # intermediate geometry before the texture blend.
    home=np.array([0,40,119,193,253,305,374,415],float)
    other=np.array([0,39,137,202,260,310,374,415] if closing else
                   [0,53,145,219,272,312,374,415],float)
    target=(1-t)*home+t*other
    def align(im,anchors):
        remap=np.interp(yy[:,0],target,anchors).astype(np.float32)
        coords=np.broadcast_to(remap[:,None],yy.shape)
        arr=cv2.remap(np.array(im.convert('RGBa')),xx,coords,cv2.INTER_CUBIC)
        return Image.frombytes('RGBa',im.size,arr.tobytes())
    aa,bb=(np.array(align(im,anchors)) for im,anchors in ((neutral,home),(posed,other)))
    gray=lambda a: cv2.cvtColor(a[:,:,:3],cv2.COLOR_RGB2GRAY)
    estimator=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    ab=estimator.calc(gray(aa),gray(bb),None)
    ba=estimator.calc(gray(bb),gray(aa),None)
    def advect(im,flow,step):
        return cv2.remap(im,xx-step*flow[:,:,0],yy-step*flow[:,:,1],cv2.INTER_CUBIC)
    mixed=cv2.addWeighted(advect(aa,ab,t),1-t,advect(bb,ba,1-t),t,0)
    return Image.frombytes('RGBa',neutral.size,mixed.tobytes()).convert('RGBA')

def movies(keys=None):
    for k in keys or ('feed-open','feed-eat','feed-close','rest-cup-enter','rest-cup-close','rest-cup-hold','drink-sip','drink-thanks','story-cup-steady'):
        seq=frames(k)
        held=seq[0]
        for i,im in enumerate(seq):
            t=i/(len(seq)-1)
            if k=='drink-thanks':
                im=warp_head(held,(96,75,100,90),(96,75+3.4*np.sin(np.pi*t)**2,100,90),floor=105) if 0<i<len(seq)-1 else held
            if k=='story-cup-steady':
                mask=Image.fromarray(np.uint8(255*np.clip((xx-144)/20,0,1)*np.clip((290-yy)/18,0,1)))
                im=Image.composite(im,held,mask)
            seq[i]=warm(im,.78 if k.startswith('feed') else 1.)
        if k in ('rest-cup-enter','rest-cup-close'):
            opening=k.endswith('enter')
            oriented=seq if opening else seq[::-1]
            # Uncover a growing opaque cup at floor height while the arms reach.
            end=7
            pose=oriented[end]
            p=np.array(pose); r,g,b=p[:,:,:3].astype(float).transpose(2,0,1)
            green=(g>r-8)&(g>b+3)&(yy>290)&(xx>142)&(xx<249)&(p[:,:,3]>0)
            contours,_=cv2.findContours(np.uint8(green),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
            cup=np.zeros(green.shape,np.uint8)
            cv2.drawContours(cup,[max(contours,key=cv2.contourArea)],-1,255,-1)
            cup=cv2.dilate(cup,np.ones((3,3),np.uint8))
            layer=pose.copy(); layer.putalpha(Image.fromarray(np.minimum(p[:,:,3],cup)))
            box=layer.getbbox(); tile=layer.crop(box)
            # The neutral feet cover the revealed space behind the cup.
            body=Image.composite(neutral,pose,Image.fromarray(cup).filter(ImageFilter.GaussianBlur(.7)))
            for i in range(end):
                t=i/end
                out=registered_join(neutral,body,t,not opening) if i else neutral.copy()
                if i:
                    w,h=max(1,round(tile.width*t)),max(1,round(tile.height*t))
                    out.alpha_composite(tile.resize((w,h),Image.Resampling.LANCZOS),((box[0]+box[2]-w)//2,box[3]-h))
                oriented[i]=out
            seq=oriented if opening else oriented[::-1]
        elif k=='feed-open': seq[0]=neutral
        elif k=='feed-close': seq[-1]=neutral
        save(k,seq)
def stretch():
    sys.path.insert(0,str(R/'lulu-basket-recover/qa'))
    from media_art import video
    raw,_=video(Q/'stretch-raw.mp4',density=2)
    n=spec['clips']['rest-stretch']['frames']
    seq=[clean(raw[round(i*(len(raw)-1)/(n-1))]) for i in range(n)]
    seq[0]=seq[-1]=neutral
    save('rest-stretch',seq,False)

def face_stats(p):
    rgb=p[:,:,:3].astype(float)
    r,g,b=rgb.transpose(2,0,1)
    mask=(xx>111)&(xx<271)&(yy>98)&(yy<214)&(r>185)&(g>105)&(g-b>45)&(p[:,:,3]>245)
    lab=cv2.cvtColor(np.float32(rgb/255),cv2.COLOR_RGB2LAB)
    return lab,lab[mask].mean(axis=0)

def grade():
    reference=Image.open(A/'daily-detail/idle-frame_001.png').convert('RGBA')
    _,target=face_stats(np.array(reference))
    for k in ('feed-open','feed-eat','feed-close','rest-cup-enter','rest-cup-close','rest-cup-hold','drink-sip','drink-thanks','story-cup-steady'):
        seq=frames(k)
        for i,im in enumerate(seq):
            if (k in ('rest-cup-enter','feed-open') and i==0 or
                k in ('rest-cup-close','feed-close') and i==len(seq)-1):continue
            p=np.array(im)
            lab,center=face_stats(p)
            delta=np.clip(target-center,[-8,-10,-9],[8,10,9])
            if k in ('drink-thanks','rest-cup-hold','story-cup-steady'):
                # Reuse one illuminant for stationary body pixels.
                _,center=face_stats(np.array(seq[0])) if i==0 else (None,first_center)
                first_center=center
                delta=np.clip(target-center,[-8,-10,-9],[8,10,9])
            r,g,b=p[:,:,:3].astype(float).transpose(2,0,1)
            weight=np.clip((r-g+3)/26,0,1)*np.clip((g-b-8)/32,0,1)
            # Mask the low-chroma bag, ceramic and eye whites.
            corrected=cv2.cvtColor((lab+np.float32(weight[:,:,None]*delta)).astype(np.float32),cv2.COLOR_LAB2RGB)
            rgb=np.uint8(np.clip(np.round(corrected*255),0,255))
            p[:,:,:3]=np.where((weight>0)[:,:,None],rgb,p[:,:,:3])
            seq[i]=Image.fromarray(p)
        save(k,seq)

def film_rims():
    for k in ('feed-open','feed-eat','feed-close','rest-cup-enter','rest-cup-close','rest-cup-hold','drink-sip','drink-thanks','story-cup-steady'):
        seq=frames(k)
        for i,im in enumerate(seq):
            if (k in ('feed-open','rest-cup-enter') and i==0 or
                k in ('feed-close','rest-cup-close') and i==len(seq)-1):continue
            finished=clean(im)
            finished.putalpha(im.getchannel('A'))
            seq[i]=finished
        save(k,seq)

def fallback():
    item=spec['clips']['drink-sip']
    with Image.open(C/item['file']) as sheet:
        atlas=Image.new('RGBA',sheet.size)
        for i in range(item['frames']):
            j=min(item['frames']-1,round(round(i*24/30)*30/24))
            x,y=192*(j%8),208*(j//8)
            atlas.paste(sheet.crop((x,y,x+192,y+208)),(192*(i%8),208*(i//8)))
        atlas.save(C/item['fallback_file'],lossless=True,exact=True,method=1)

if __name__=='__main__':
    for part in sys.argv[1:]: globals()[part]()
