const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');const assert=require('node:assert/strict');const fs=require('node:fs/promises');const path=require('node:path');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_EXECUTABLE||undefined});const page=await browser.newPage({viewport:{width:1440,height:1200},acceptDownloads:false});const errors=[];page.on('pageerror',e=>errors.push(e.message));
 const shots=path.resolve(__dirname,'../docs/screenshots');await fs.mkdir(shots,{recursive:true});
 async function command(text){await page.getByRole('textbox',{name:'Command to review',exact:true}).fill(text);await page.getByRole('button',{name:'Process reviewed command',exact:true}).click();}
 try{
  await page.goto('http://127.0.0.1:8505');await page.getByRole('heading',{name:/Speak with intent/}).waitFor();
  await command('what is machine learning');await page.getByText(/Machine learning fits patterns from data/).waitFor();await page.getByText(/Latest response · Typed input/).waitFor();await page.screenshot({path:path.join(shots,'assistant-desktop.png')});
  await command('open calculator');await page.getByRole('button',{name:'Confirm prepared action',exact:true}).waitFor();await page.getByText(/Nothing has executed/).waitFor();await page.screenshot({path:path.join(shots,'confirmation-desktop.png')});
  await command('do not open calculator');await page.getByText(/I do not have a supported offline answer or action/).waitFor();assert.equal(await page.getByRole('button',{name:'Confirm prepared action',exact:true}).count(),0);
  await command('what time is it');await page.getByText(/The local server time is/).waitFor();
  await page.getByRole('tab',{name:'Voice input',exact:true}).click();assert(await page.getByRole('button',{name:'Transcribe offline for review',exact:true}).isDisabled());
  await page.getByRole('tab',{name:'Command history',exact:true}).click();
  for(const [name,needle]of [['Download command history CSV','Typed input'],['Download command history JSON','what time is it']]){
   const pending=page.waitForEvent('download');await page.getByRole('button',{name,exact:true}).click();const dl=await pending;const response=await page.request.get(dl.url());assert(response.ok());assert((await response.text()).includes(needle));
  }
  await page.setViewportSize({width:390,height:844});await page.getByRole('tab',{name:'Assistant desk',exact:true}).click();await page.evaluate(()=>{for(const e of document.querySelectorAll('*'))if(e.scrollTop)e.scrollTop=0;window.scrollTo(0,0)});await page.screenshot({path:path.join(shots,'assistant-mobile.png')});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);
  console.log(JSON.stringify({status:'passed',checks:['typed-faq-and-source-label','separate-unexecuted-action-confirmation','negated-request-clears-action','actual-server-time-answer','microphone-processing-prerequisites','two-history-export-response-contents','mobile-reflow','no-page-errors'],screenshots:3,physical_audio_and_os_launch:'not activated by automated browser tests'}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
