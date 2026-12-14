import numpy as np, onnxruntime as ort, sys
from PIL import Image
src='/tmp/claude-0/-home-user-agent-portal/356bb8fa-646c-5331-8e5b-a8fb38fd7856/images/1.jpg'
im=Image.open(src).convert('RGB').crop((170,270,850,760))   # zona del logo con margen
x=np.asarray(im).astype(np.float32)/255.
s=ort.InferenceSession('models/RealESRGAN_x4plus.onnx',providers=['CPUExecutionProvider'])
T,P=192,16; h,w,_=x.shape; out=np.zeros((h*4,w*4,3),np.float32)
for y0 in range(0,h,T):
    for x0 in range(0,w,T):
        y1,x1=min(h,y0+T),min(w,x0+T)
        ya,xa,yb,xb=max(0,y0-P),max(0,x0-P),min(h,y1+P),min(w,x1+P)
        tile=x[ya:yb,xa:xb].transpose(2,0,1)[None]
        r=s.run(None,{'input':tile})[0][0].transpose(1,2,0)
        out[y0*4:y1*4,x0*4:x1*4]=r[(y0-ya)*4:(y0-ya)*4+(y1-y0)*4,(x0-xa)*4:(x0-xa)*4+(x1-x0)*4]
    print(y0,flush=True)
Image.fromarray((np.clip(out,0,1)*255).round().astype(np.uint8)).save('assets/logo_up4.png')
