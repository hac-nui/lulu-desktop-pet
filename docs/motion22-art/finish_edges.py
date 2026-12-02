from build_art import *

def edge(im):
    p=np.array(im);a=p[:,:,3];rgb=p[:,:,:3].astype(float)
    # Slate studio shadow sometimes keys as foreground between the two shoes.
    yy,xx=np.indices(a.shape)
    spill=(yy>330)&(rgb[:,:,2]>rgb[:,:,0]+5)&(rgb[:,:,2]>=rgb[:,:,1]);p[spill]=0
    solid=(a>=220).astype('uint8');core=cv2.erode(solid,np.ones((5,5),np.uint8))
    _,labels=cv2.distanceTransformWithLabels(1-core,cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
    inside=rgb[core.astype(bool)][labels-1]
    change=np.maximum((rgb[:,:,2]-inside[:,:,2]-6)/28,(rgb.mean(2)-inside.mean(2)-10)/36)
    w=(np.clip(change,0,1)*(1-core)*(a>0))[:,:,None]
    p[:,:,:3]=np.clip(rgb*(1-w)+inside*w,0,255).astype('uint8')
    return Image.fromarray(p)
def main():
    for k in ('feed-open','feed-eat','feed-close','rest-cup-enter','rest-cup-hold','rest-cup-close','story-cup-steady','drink-thanks','drink-sip'):
        item=spec['clips'][k];frames=[]
        with ZipFile(C/item['detail_pages']) as z:
            for i in range(item['frames']):
                im=Image.open(BytesIO(z.read(f'{i}.webp'))).convert('RGBA')
                neutral_cell=(k in ('rest-cup-enter','feed-open') and i==0 or k in ('rest-cup-close','feed-close') and i==item['frames']-1)
                frames.append(hd if neutral_cell else bake.trim_display_flecks(edge(im)))
        save(k,frames,True)
if __name__=='__main__':main()
