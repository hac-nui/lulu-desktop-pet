from generate_take import *
from zipfile import ZipFile
from io import BytesIO
sys.path.insert(0,str(R/'lulu-motion20-short-paws/qa'))
import bake_art as bake
C=A/'clips'
bake.BASE=A;bake.CLIPS=C
cv2.setNumThreads(2)
manifest=C/'manifest.json'
spec=json.loads(manifest.read_bytes())
hd=neutral((384,416)); ref=Image.open(A/'idle/frame_001.png').convert('RGBA')
def save(k, frames, both=False):
    item=spec['clips'][k]
    for detail in ([True,False] if both else [True]):
        seq=frames if detail else [im.resize((192,208),Image.Resampling.LANCZOS) for im in frames]
        if not detail and k in ('rest-cup-enter','feed-open'):seq[0]=ref
        if not detail and k in ('rest-cup-close','feed-close'):seq[-1]=ref
        w,h=seq[0].size
        base=k+'-motion22'+('-2x' if detail else '')
        sheet=Image.new('RGBA',(8*w,h*((len(seq)+7)//8)))
        with ZipFile(C/(base+'-pages.zip'),'w') as archive:
            for i,im in enumerate(seq):
                sheet.paste(im,(i%8*w,i//8*h))
                buf=BytesIO();im.save(buf,'WEBP',lossless=True,exact=True,method=1)
                archive.writestr(f'{i}.webp',buf.getvalue())
        sheet.save(C/(base+'.webp'),lossless=True,exact=True,method=1)
        prefix='detail_' if detail else ''
        item[prefix+'file']=base+'.webp';item[prefix+'pages']=base+'-pages.zip'
    current=json.loads(manifest.read_bytes());current['clips'][k]=item
    manifest.write_text(json.dumps(current,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
def idle_detail(pose):
    # Register the canonical portrait into the animation pose. Restore painted
    # changes such as eyelids only where registration cannot explain the change.
    p=np.array(pose.convert('RGBa')); n=np.array(ref.convert('RGBa'))
    gray=lambda im:cv2.cvtColor(im[:,:,:3],cv2.COLOR_RGB2GRAY)
    flow=cv2.calcOpticalFlowFarneback(gray(p),gray(n),None,.5,4,13,4,5,1.2,0)
    y,x=np.indices((208,192),dtype=np.float32)
    registered=cv2.remap(n,x+flow[:,:,0],y+flow[:,:,1],cv2.INTER_LINEAR)
    err=np.max(np.abs(registered.astype(float)-p),axis=2)
    mask=np.uint8(np.clip((err-15)/45,0,1)*255)
    flow=cv2.resize(flow,(384,416))*2;y,x=np.indices((416,384),dtype=np.float32)
    detail=cv2.remap(np.array(hd.convert('RGBa')),x+flow[:,:,0],y+flow[:,:,1],cv2.INTER_CUBIC)
    moved=Image.frombytes('RGBa',hd.size,detail.tobytes()).convert('RGBA')
    return Image.composite(pose.resize(hd.size,Image.Resampling.LANCZOS),moved,Image.fromarray(mask).resize(hd.size,Image.Resampling.BILINEAR))
def idle():
    dest=A/'daily-detail';dest.mkdir(exist_ok=True)
    for group in ('idle','idle_look','idle_doze','waiting','gaze'):
        for f in (A/group).glob('*.png'):
            idle_detail(Image.open(f).convert('RGBA')).save(dest/(group+'-'+f.name))
    for k,it in spec['clips'].items():
        if k not in ('idle-blink','idle-look','scan-blink','notice-waiting','idle-shoulder','idle-cheek') and not k.startswith('expression-'):continue
        sheet=Image.open(C/it['file']).convert('RGBA')
        frames=[idle_detail(sheet.crop((i%8*192,i//8*208,(i%8+1)*192,(i//8+1)*208))) for i in range(it['frames'])]
        save(k,frames)
def movie():
    take=bake.exposures(Q/'meal-raw.mp4')
    for k,(count,keys) in bake.TRACKS['meal'].items():
        steps=np.interp(range(count),*zip(*keys))
        seq=[bake.exposure_at(take,min(len(take)-1,float(t))) for t in steps]
        if k=='feed-open':seq[0]=hd
        if k=='feed-close':seq[-1]=hd
        save(k,[bake.trim_display_flecks(im) for im in seq],True)
if __name__=='__main__':
    for func in sys.argv[1:]:globals()[func]()

