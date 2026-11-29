"""Local deformation of a shoe or the lower paws, in 192 x 208 logical pixels."""
from PIL import Image

def move_patch(image, center, offset, inner, outer):
    ox,oy=offset
    if abs(ox)+abs(oy)<.08:
        return image
    sx,sy=image.width/192,image.height/208
    cx,cy=center[0]+ox,center[1]+oy
    def axis(c,i,o,scale,limit):
        return sorted({0,limit,*[max(0,min(limit,round(v*scale))) for v in (c-o,c-i,c+i,c+o)]})
    xs=axis(cx,inner[0],outer[0],sx,image.width)
    ys=axis(cy,inner[1],outer[1],sy,image.height)
    def source(x,y):
        wx=max(0,min(1,(outer[0]-abs(x/sx-cx))/(outer[0]-inner[0])))
        wy=max(0,min(1,(outer[1]-abs(y/sy-cy))/(outer[1]-inner[1])))
        return x-ox*sx*wx*wy,y-oy*sy*wx*wy
    tiles=[((x,y,r,b),(*source(x,y),*source(x,b),*source(r,b),*source(r,y)))
           for x,r in zip(xs,xs[1:]) for y,b in zip(ys,ys[1:])]
    return image.convert("RGBa").transform(image.size,Image.Transform.MESH,tiles,
                                            Image.Resampling.BICUBIC).convert("RGBA")
