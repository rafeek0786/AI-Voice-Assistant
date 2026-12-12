// Browser audio regression using an explicitly supplied, actually generated WAV fixture.
// This checks Web Audio/gesture/animation behavior, not physical speakers or microphones.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'../frontend/node_modules/playwright');
const fs=require('node:fs/promises'),assert=require('node:assert/strict');
(async()=>{
 const payload=await fs.readFile(process.env.VOICE_FIXTURE);
 assert(payload.length>100&&payload.length<10*1024*1024);
 assert.equal(payload.toString('ascii',0,4),'RIFF');
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_EXECUTABLE||undefined});
 try{
  const page=await browser.newPage();
  await page.addInitScript(()=>{
   const Original=window.AudioContext;window.__audio={contexts:[],meters:[],starts:0};
   window.AudioContext=class extends Original{
    constructor(...args){super(...args);window.__audio.contexts.push(this);}
    createAnalyser(){const meter=super.createAnalyser();window.__audio.meters.push(meter);return meter;}
    createBufferSource(){const source=super.createBufferSource(),start=source.start.bind(source);source.start=(...args)=>{window.__audio.starts++;return start(...args)};return source;}
   };
  });
  let speech=0;
  await page.route('**/api/speech',async route=>{
   speech++;await new Promise(resolve=>setTimeout(resolve,1200));
   await route.fulfill({status:200,contentType:'audio/wav',body:payload});
  });
  await page.goto(process.env.BASE_URL||'http://127.0.0.1:8605');
  await page.getByRole('textbox',{name:'Message JARVIS',exact:true}).fill('calculate 2+3');
  await page.getByRole('button',{name:'Send command',exact:true}).click();
  await page.locator('.state-display.thinking').waitFor();
  await page.locator('.state-display.speaking').waitFor();
  await page.waitForFunction(()=>window.__audio.meters.some(m=>{const b=new Uint8Array(m.frequencyBinCount);m.getByteFrequencyData(b);return b.some(v=>v>0)}));
  assert.equal(await page.evaluate(()=>window.__audio.contexts.length),1);
  assert.equal(await page.evaluate(()=>window.__audio.contexts[0].state),'running');
  assert.equal(speech,1);
  await page.getByRole('button',{name:'Stop speaking',exact:true}).click();
  await page.locator('.state-display.speaking').waitFor({state:'detached'});
  console.log(JSON.stringify({status:'passed',real_web_audio:true,delayed_generation_fixture:true,nonzero_audio_analyser:true,one_gesture_context:true,stop_verified:true,actual_speech_endpoint:false,physical_microphone:false,physical_speakers:false}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1});
