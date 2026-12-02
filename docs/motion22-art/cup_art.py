from build_art import *
sys.path.insert(0,str(Q.parents[1]/'src'))
from lulu_pet.animation import warp_head
def main():
    poses=bake.exposures(Q/'cup-raw.mp4')
    held=poses[42]
    def arc(t):return np.sin(t*np.pi)**2
    for k in ('rest-cup-enter','story-cup-steady','rest-cup-hold','drink-thanks','drink-sip','rest-cup-close'):
        seq=[];count=spec['clips'][k]['frames']
        for i in range(count):
            t=i/(count-1)
            if k=='rest-cup-enter':
                im=bake.exposure_at(poses,42*t)
                if i<4:im=bake.neutral_join(hd,im,i/4)
            elif k=='rest-cup-close':
                idx=np.interp(t,[0,.18,.52,1],[42,95,102,120])
                if t<.18:im=bake.neutral_join(held,poses[95],t/.18)
                else:im=bake.exposure_at(poses,float(idx))
                if i>=count-4:im=bake.neutral_join(hd,im,(count-1-i)/4)
            elif k=='drink-sip':
                im=bake.exposure_at(poses,42+54*t)
                if t>.88:im=bake.neutral_join(im,held,(t-.88)/.12)
            elif k=='story-cup-steady':
                # A supported wobble, strongest in the cup and both forepaws.
                arr=np.array(held.convert('RGBa'));y,x=np.indices(arr.shape[:2],dtype=np.float32)
                w=np.exp(-((x-192)/80)**4-((y-268)/47)**4)
                angle=.20*np.sin(3*np.pi*t)*arc(t)
                px=x+angle*w*(y-268);py=y-angle*w*(x-192)
                im=Image.frombytes('RGBa',held.size,cv2.remap(arr,px.astype('float32'),py.astype('float32'),cv2.INTER_CUBIC).tobytes()).convert('RGBA')
            elif k=='drink-thanks':
                im=warp_head(held,(96,75,100,90),(96,75+3.4*arc(t),100,90),floor=105)
            else:
                im=held.copy(); leaf=poses[round(42+8*arc(t))].crop((0,0,384,84));im.paste(leaf,(0,0))
            if k in ('rest-cup-hold','drink-thanks','story-cup-steady','drink-sip') and i in (0,count-1):im=held
            seq.append(im)
        save(k,seq,True)
if __name__=='__main__':main()
