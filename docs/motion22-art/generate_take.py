from pathlib import Path
import sys,json
import cv2,numpy as np
from PIL import Image
Q=Path(__file__).resolve().parent
A=Q.parents[1]/"assets/lulu"
R=Path(sys.argv[1]).resolve() if __name__=="__main__" else Path.cwd()/"runs"
def neutral(size):
    data=np.array(Image.open(Q/'canonical-base.png').convert('RGB')).astype(float)
    r,g,b=data.transpose(2,0,1)
    alpha=np.clip(1-(b-np.maximum(r,g))/245,0,1)
    alpha[alpha<.12]=0
    fg=np.clip((data-(1-alpha[:,:,None])*[1,4,247])/np.maximum(.001,alpha[:,:,None]),0,255)
    im=Image.fromarray(np.uint8(np.dstack((fg,alpha*255)))).convert('RGBA')
    orig=Image.open(A/'idle/frame_001.png').convert('RGBA')
    bbox=orig.getchannel('A').point(lambda a:255 if a>=96 else 0).getbbox()
    x,y,u,v=[round(k*size[0]/192) for k in bbox]
    im=im.crop(im.getchannel('A').point(lambda a:255 if a>=96 else 0).getbbox()).resize((u-x,v-y),Image.Resampling.LANCZOS)
    out=Image.new('RGBA',size);out.paste(im,(x,y));return out
