// Real production API/browser regression. No physical microphone or Windows action execution.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'../frontend/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs/promises'),path=require('node:path');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_EXECUTABLE||undefined});
 const page=await browser.newPage({viewport:{width:1440,height:1000},acceptDownloads:false,reducedMotion:'reduce'});
 const errors=[],mutations=[];page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(r.method()!=='GET')mutations.push(new URL(r.url()).pathname)});
 const shots=path.resolve(__dirname,'../docs/screenshots');await fs.mkdir(shots,{recursive:true});
 const state=()=>page.evaluate(async()=>await(await fetch('/api/state')).json());
 async function command(text){const response=page.waitForResponse(r=>r.url().endsWith('/api/message')&&r.request().method()==='POST');await page.getByRole('textbox',{name:'Message JARVIS',exact:true}).fill(text);await page.getByRole('button',{name:'Send command',exact:true}).click();const r=await response;assert(r.ok(),await r.text());return r.json();}
 async function shot(name){await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:path.join(shots,name),fullPage:true});}
 try{
  const initialResponse=page.waitForResponse(r=>r.url().endsWith('/api/state')&&r.request().method()==='GET');await page.goto('http://127.0.0.1:8605');await page.getByRole('heading',{name:/Intelligence/}).waitFor();await page.waitForFunction(()=>!document.querySelector('button[aria-label="Send command"]')?.disabled||document.querySelector('input#command-input'));
  const first=await (await initialResponse).json();assert.equal(first.messages.length,0);assert.equal(first.pending_actions.length,0);assert(first.system.observed_at);assert(first.system.source);assert.equal(await page.locator('audio').count(),0);
  await page.getByRole('button',{name:'Mute voice',exact:true}).click();await shot('premium-idle-desktop.png');
  let answer=await command('What is machine learning?');assert.equal(answer.reply.intent,'offline_faq');assert(answer.reply.text.includes('independent data'));
  answer=await command('calculate (12 + 8) * 3');assert(answer.reply.text.includes('60'));
  answer=await command('How much battery is remaining?');assert.equal(answer.reply.intent,'system');assert(answer.reply.text.includes('Observed'));await shot('premium-conversation-desktop.png');
  answer=await command('restart my laptop');assert.equal(answer.pending_actions.length,1);assert.equal(answer.pending_actions[0].kind,'power');await page.getByRole('button',{name:'Confirm',exact:true}).waitFor();await shot('premium-confirmation-desktop.png');
  const cancel=page.waitForResponse(r=>r.url().endsWith('/api/action/cancel'));await page.getByRole('button',{name:'Cancel',exact:true}).click();assert((await cancel).ok());await page.getByRole('button',{name:'Confirm',exact:true}).waitFor({state:'detached'});
  answer=await command('Do not restart my laptop');assert.equal(answer.pending_actions.length,0);assert.notEqual(answer.reply.intent,'action_prepared');
  await page.getByRole('button',{name:'Voice and privacy settings',exact:true}).click();await page.getByRole('dialog').waitFor();const speed=page.getByRole('slider',{name:/Speaking speed/});assert.equal(await speed.getAttribute('min'),'0.75');assert.equal(await speed.getAttribute('max'),'1.3');await shot('premium-settings-desktop.png');await page.keyboard.press('Escape');await page.getByRole('dialog').waitFor({state:'detached'});assert(await page.getByRole('button',{name:'Voice and privacy settings',exact:true}).evaluate(e=>e===document.activeElement));
  await page.getByRole('button',{name:'Enable microphone',exact:true}).click();await page.getByRole('dialog').waitFor();await page.getByRole('button',{name:'Keep typing',exact:true}).click();assert.equal(await page.getByRole('button',{name:'Disable microphone',exact:true}).count(),0);
  const hist=await page.request.get('http://127.0.0.1:8605/api/history.json');assert(hist.ok());assert((await hist.text()).includes('machine learning'));
  await page.setViewportSize({width:390,height:844});await page.getByRole('textbox',{name:'Message JARVIS',exact:true}).scrollIntoViewIfNeeded();console.log('reflow',await page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,overflow:[...document.querySelectorAll('*')].map(e=>({tag:e.tagName,cls:e.className,left:e.getBoundingClientRect().left,right:e.getBoundingClientRect().right,width:e.getBoundingClientRect().width})).filter(e=>e.right>innerWidth+1&&e.width>0).slice(0,14)})));assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await shot('premium-mobile.png');
  await page.setViewportSize({width:720,height:450});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await page.goto('http://127.0.0.1:8605');await page.keyboard.press('Tab');const skip=page.getByRole('link',{name:'Skip to command input',exact:true});await skip.press('Enter');assert.equal(await page.evaluate(()=>document.activeElement?.id),'command-input');
  assert.deepEqual(errors,[]);assert(!mutations.includes('/api/action/confirm'));assert(!mutations.includes('/api/speech'));assert(!mutations.includes('/api/transcribe'));
  console.log(JSON.stringify({status:'passed',screenshots:5,actual_backend:true,physical_microphone:false,audible_playback:false,windows_actions_executed:false,ollama_answer_tested:false}));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
