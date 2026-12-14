import numpy as np
from PIL import Image, ImageFilter
im = Image.open('assets/logo_up4.png').convert('RGB')
a = np.asarray(im).astype(np.float32)
mx = a.max(2); mn = a.min(2); sat = (mx-mn)/(mx+1e-3); lum = a.mean(2)
alpha = np.clip((sat-0.15)/0.10,0,1)
alpha = np.maximum(alpha, np.clip((115-lum)/30,0,1))
m = Image.fromarray((alpha*255).astype(np.uint8))
m = m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(1.6))
out = im.copy(); out.putalpha(m)
bb = m.point(lambda v: 255 if v>60 else 0).getbbox(); print(bb)
out = out.crop((bb[0]-16,bb[1]-16,bb[2]+16,bb[3]+16))
out.save('assets/sg_logo_hd.png')
bg = Image.new('RGBA', out.size, (11,13,17,255)); bg.alpha_composite(out); bg.convert('RGB').save('check_logo_hd.png')
# comparación a 720 px de ancho (tamaño real en el video), zoom 2x en detalle
old = Image.open('assets/sg_logo.png'); new = out
def at(im,w): 
    r=im.resize((w,int(im.height*w/im.width)),Image.LANCZOS); b=Image.new('RGBA',r.size,(11,13,17,255)); b.alpha_composite(r); return b.convert('RGB')
o=at(old,720); n=at(new,720)
box=(300,0,620,260)
oc=o.crop(box).resize((640,520),Image.NEAREST); nc=n.crop(box).resize((640,520),Image.NEAREST)
cmp=Image.new('RGB',(1300,520),(60,60,60)); cmp.paste(oc,(0,0)); cmp.paste(nc,(660,0)); cmp.save('compare.jpg',quality=90)
# --- re-entonar reflejos grises interiores a dorado
a = np.asarray(out).astype(np.float32); rgb=a[...,:3]; al=a[...,3:]/255
mx=rgb.max(2,keepdims=True); mn=rgb.min(2,keepdims=True); sat=(mx-mn)/(mx+1e-3); lum=rgb.mean(2,keepdims=True)/255
stops=np.array([[0.0,90,62,22],[0.45,170,122,48],[0.7,214,170,82],[0.88,241,212,135],[1.0,255,244,205]])
gm=np.stack([np.interp(lum[...,0],stops[:,0],stops[:,c]) for c in (1,2,3)],-1)
w=np.clip((0.30-sat)/0.14,0,1)*np.clip((lum-0.4)/0.15,0,1)*np.clip((al-0.5)/0.3,0,1)*0.9
rgb2=rgb*(1-w)+gm*w
out=Image.fromarray(np.concatenate([np.clip(rgb2,0,255),a[...,3:]],2).astype(np.uint8),'RGBA')
out.save('assets/sg_logo_hd.png')
n=at(out,720); nc=n.crop(box).resize((640,520),Image.NEAREST)
cmp.paste(nc,(660,0)); cmp.save('compare.jpg',quality=90)
bg = Image.new('RGBA', out.size, (11,13,17,255)); bg.alpha_composite(out); bg.convert('RGB').resize((1000,int(out.height*1000/out.width)),Image.LANCZOS).save('check_logo_hd.png')
