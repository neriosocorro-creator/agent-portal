// Render video.html frame-by-frame to MP4 (1080x1920, 30fps) and mux the voice-over.
// Uso: node render.js <audio.mp3> <salida.mp4>
const {chromium}=require('playwright'); const {spawn,execFileSync}=require('child_process'); const path=require('path'); const os=require('os'); const fs=require('fs');
const [audio,out]=process.argv.slice(2); const FPS=30, W=4;
(async()=>{
  const b=await chromium.launch(); const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'vid-'));
  const page0=await b.newPage({viewport:{width:1080,height:1920}});
  await page0.goto('file://'+path.join(__dirname,'video.html')); const TOTAL=await page0.evaluate(()=>TOTAL); await page0.close();
  const N=Math.round(TOTAL*FPS), per=Math.ceil(N/W);
  await Promise.all([...Array(W).keys()].map(async w=>{
    const p=await b.newPage({viewport:{width:1080,height:1920}}); await p.goto('file://'+path.join(__dirname,'video.html')); await p.waitForTimeout(300);
    const ff=spawn('ffmpeg',['-y','-loglevel','error','-f','image2pipe','-framerate',String(FPS),'-c:v','mjpeg','-i','-','-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p',path.join(tmp,`part${w}.mp4`)]);
    for(let f=w*per; f<Math.min(N,(w+1)*per); f++){ await p.evaluate(t=>render(t),f/FPS); const buf=await p.screenshot({type:'jpeg',quality:95}); if(!ff.stdin.write(buf)) await new Promise(r=>ff.stdin.once('drain',r)); }
    ff.stdin.end(); await new Promise(r=>ff.on('close',r));
  }));
  await b.close();
  fs.writeFileSync(path.join(tmp,'list.txt'),[...Array(W).keys()].map(w=>`file 'part${w}.mp4'`).join('\n'));
  execFileSync('ffmpeg',['-y','-loglevel','error','-f','concat','-safe','0','-i',path.join(tmp,'list.txt'),'-i',audio,'-map','0:v','-map','1:a','-c:v','copy','-af','apad,loudnorm=I=-14:TP=-1.5:LRA=11','-c:a','aac','-b:a','192k','-t',String(TOTAL),'-movflags','+faststart',out]);
  console.log('OK',out,N,'frames');
})();
