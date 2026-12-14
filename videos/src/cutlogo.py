import numpy as np
from PIL import Image, ImageFilter
im = Image.open('/tmp/claude-0/-home-user-agent-portal/356bb8fa-646c-5331-8e5b-a8fb38fd7856/images/1.jpg').convert('RGB')
a = np.asarray(im).astype(np.float32)
mx = a.max(2); mn = a.min(2)
sat = (mx-mn)/(mx+1e-3)
lum = a.mean(2)
# gold: saturated; dark metal grooves: low luminance
alpha = np.clip((sat-0.15)/0.10,0,1)
alpha = np.maximum(alpha, np.clip((115-lum)/30,0,1))
m = Image.fromarray((alpha*255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
out = im.copy(); out.putalpha(m)
bb = m.point(lambda v: 255 if v>40 else 0).getbbox(); print(bb)
out = out.crop((bb[0]-6,bb[1]-6,bb[2]+6,bb[3]+6))
out.save('assets/sg_logo.png')
bg = Image.new('RGBA', out.size, (11,13,17,255)); bg.alpha_composite(out); bg.convert('RGB').save('check_logo.png')
