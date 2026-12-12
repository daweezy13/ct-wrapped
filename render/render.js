// Usage: node render.js <handle> stills [<review_dir>] | node render.js <handle> full <music.wav> <out.mp4>
const puppeteer=require('puppeteer-core');const {spawn}=require('child_process');const fs=require('fs');const path=require('path');
const ROOT=path.resolve(__dirname,'..');
(async()=>{
 const h=process.argv[2].replace(/^@/,'').toLowerCase(),mode=process.argv[3]||'stills';
 const dd=path.join(ROOT,'data',h);const sc=JSON.parse(fs.readFileSync(path.join(dd,'script.json')));
 const pal=JSON.parse(fs.readFileSync(path.join(dd,'palette.json')));const med=JSON.parse(fs.readFileSync(path.join(dd,'media.json')));
 const data={screens:sc.screens,bpm:sc.bpm,handle:sc.handle,year:sc.screens.find(s=>s.kind==='final').year-1,pal,base:'file://'+dd+'/',pfp:med.pfp||'media/pfp.jpg'};
 const b=await puppeteer.launch({executablePath:process.env.CHROME_PATH||'/usr/bin/google-chrome',headless:true,args:['--allow-file-access-from-files','--no-sandbox','--disable-web-security','--font-render-hinting=none']});
 const p=await b.newPage();await p.setViewport({width:1080,height:1920,deviceScaleFactor:1});
 await p.goto('file://'+path.join(__dirname,'template.html'));await p.evaluate(()=>document.fonts.ready);
 const info=await p.evaluate(d=>init(d),data);const FPB=info.fpb;const TOTAL=Math.round(sc.total_beats*FPB);
 await p.evaluate(async()=>{await document.fonts.load('96px Titan');await document.fonts.load('100px Anton');await document.fonts.load('40px GMono');await document.fonts.load('40px Arch')});
 if(mode==='stills'){const dir=process.argv[4]||path.join(ROOT,'review',h);fs.mkdirSync(dir,{recursive:true});const rep={};
  for(const [i,s] of sc.screens.entries()){
   const off=s.kind==='logo'?100:s.kind==='final'?Math.min(70,s.beats*FPB-5):Math.min(Math.round(s.beats*FPB*0.6),s.beats*FPB-5);
   const f=s.start*FPB+off;await p.evaluate(f=>renderFrame(f),f);const r=await p.evaluate(()=>overflowReport());if(r.length)rep[i]=r;
   const nm=`${String(i+1).padStart(2,'0')}_${s.kind==='logo'?'logo':(s.section.toLowerCase().replace(/\s+/g,'_')+'_'+s.kind)}.jpg`;
   await p.screenshot({path:path.join(dir,nm),type:'jpeg',quality:88});}
  console.log(JSON.stringify(rep));await b.close();return;}
 const wav=process.argv[4],out=process.argv[5];
 const ff=spawn('ffmpeg',['-v','error','-y','-f','image2pipe','-framerate','60','-c:v','mjpeg','-i','-','-i',wav,'-map','0:v','-map','1:a','-vf','scale=in_range=pc:out_range=tv,format=yuv420p','-c:v','libx264','-preset','medium','-crf','17','-pix_fmt','yuv420p','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-r','60','-c:a','aac','-b:a','256k','-ar','48000','-movflags','+faststart','-t',String(TOTAL/60),out],{stdio:['pipe','inherit','inherit']});
 const t0=Date.now();
 for(let f=0;f<TOTAL;f++){await p.evaluate(f=>renderFrame(f),f);const buf=await p.screenshot({type:'jpeg',quality:93});if(!ff.stdin.write(buf))await new Promise(r=>ff.stdin.once('drain',r));if(f%400==0)console.log('frame',f,'/',TOTAL,(Date.now()-t0)/1000);}
 ff.stdin.end();await new Promise(r=>ff.on('close',r));await b.close();console.log('done',(Date.now()-t0)/1000);
})();
