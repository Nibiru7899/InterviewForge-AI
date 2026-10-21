import {createRequire} from 'node:module';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
const require=createRequire(import.meta.url);
const {chromium}=require('C:/Users/SAI KRISHNA/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const pass=process.argv[2]??'review1';
const out=new URL(`../../docs/verification/pre-stage8/browser/${pass}/`,import.meta.url);
await mkdir(out,{recursive:true});
const audio=fileURLToPath(new URL('../../docs/verification/stage7/controlled.wav',import.meta.url));
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',`--use-file-for-fake-audio-capture=${audio}`]});
const context=await browser.newContext({permissions:['microphone'],viewport:{width:1440,height:900}});
const page=await context.newPage(); const errors=[];page.on('pageerror',e=>errors.push(e.message));
const base='http://127.0.0.1:18083',checks=[];
try{
 const response=await page.request.post(base+'/api/auth/login',{data:{email:'stage7-browser@example.com',password:'synthetic-browser-only-password'}});
 assert.equal(response.status(),200);const token=(await response.json()).access_token;const headers={Authorization:'Bearer '+token};
 await page.request.put(base+'/api/consent',{headers,data:{hosted_processing:true}});
 const created=await page.request.post(base+'/api/sessions',{headers,data:{role_id:'backend-engineer'}});assert.equal(created.status(),201);
 const sid=(await created.json()).id;
 await page.request.post(base+`/api/sessions/${sid}/start`,{headers});
 await page.addInitScript(token=>localStorage.setItem('interviewforge_token',token),token);
 await page.goto(base+`/sessions/${sid}`);
 const answer=page.getByLabel('Your answer',{exact:true});await answer.waitFor();await answer.fill('Typed context stays.');
 await page.getByText('Voice input',{exact:true}).click();
 const checkbox=page.getByLabel('Allow local microphone transcription');
 if(!await checkbox.isChecked()){await checkbox.click();await page.waitForFunction(()=>document.querySelector(".voice-preference input")?.checked);}
 await page.getByRole('button',{name:'Record answer',exact:true}).waitFor();
 await page.waitForFunction(()=>[...document.querySelectorAll('button')].some(b=>b.textContent==='Record answer'&&!b.disabled));
 await page.getByRole('button',{name:'Record answer',exact:true}).click();
 await page.getByRole('button',{name:'Stop recording',exact:true}).waitFor();
 await page.waitForTimeout(9000);
 let completed;
 await page.route('**/api/sessions/*/transcriptions',async route=>{
   if(route.request().method()!=='POST')return route.continue();
   const response=await route.fetch();completed=await response.json();
   // The backend has published encrypted text; the client has not received it.
   await new Promise(resolve=>setTimeout(resolve,3000));
   await route.fulfill({response}).catch(()=>{});
 });
 await page.getByRole('button',{name:'Stop recording',exact:true}).click();
 await page.waitForFunction(()=>JSON.parse(sessionStorage.getItem(Object.keys(sessionStorage).find(k=>k.startsWith('interviewforge:voice-review:')))||'null')?.requestId);
 const deadline=Date.now()+60000; while(!completed && Date.now()<deadline)await new Promise(resolve=>setTimeout(resolve,100)); assert.ok(completed,"ASR did not complete before deadline");
 const transcript=completed;
 await page.reload();await answer.waitFor();
 await page.getByText('Voice input',{exact:true}).click();
 checks.push('Backend-ready transcript survives refresh before the original POST response is delivered');
 await page.unroute('**/api/sessions/*/transcriptions');
 // The interrupted response wait is deliberately not used for recovery.
 const reviewed=page.getByLabel('Reviewed transcript');await reviewed.waitFor();
 assert.equal(await answer.inputValue(),'Typed context stays.');checks.push('Actual MediaRecorder fixture capture and real faster-whisper produce an unsubmitted review draft');
 await reviewed.fill(transcript.text+' I verify PostgreSQL queries.');
 for(const theme of ['light','dark'])for(const [width,height]of [[1440,900],[1920,1080],[390,844]]){
  await page.setViewportSize({width,height});await page.evaluate(theme=>{document.documentElement.dataset.theme=theme;document.documentElement.style.colorScheme=theme;},theme);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.screenshot({path:fileURLToPath(new URL(`voice-${theme}-${width}.png`,out))});
 }
 const localVoices=await page.evaluate(()=>window.speechSynthesis?.getVoices().filter(v=>v.localService&&v.lang.startsWith('en')).length??0);
 await page.getByRole('button',{name:'Use transcript',exact:true}).click();
 const expected='Typed context stays.\n'+transcript.text+' I verify PostgreSQL queries.';
 await page.waitForFunction(expected=>document.querySelector('#interview-answer')?.value===expected,expected);
 assert.equal(await answer.inputValue(),expected);checks.push('Explicit review/edit/use preserves typed text and corrects a technical term');
 await page.reload();await answer.waitFor();assert.equal(await answer.inputValue(),expected);checks.push('Refresh restores the confirmed answer draft without automatic evaluation');
 await page.getByRole('button',{name:'Submit answer',exact:true}).click();
 await page.waitForTimeout(1200);
 const exported=await(await page.request.get(base+'/api/privacy/export',{headers})).json();
 assert.equal(exported.turns.filter(t=>t.answer===expected).length,1);checks.push('Existing evaluator/answer persistence receives the explicitly submitted text');
 await page.getByRole('button',{name:'Finish',exact:true}).click();
 await page.getByRole('button',{name:'Finish interview',exact:true}).click();
 await page.waitForURL(/\/report$/);checks.push('Normal report completion remains functional');
 assert.deepEqual(errors,[]);
 await writeFile(new URL('results.json',out),JSON.stringify({checks,errors,transcript,localVoices,session_id:sid,
  provenance:'Synthetic WAV routed through Chrome fake microphone and real MediaRecorder; actual local ASR; fake evaluator; no physical microphone or hosted inference'},null,2));
 console.log(JSON.stringify({checks:checks.length,errors,transcript:transcript.text,localVoices}));
}finally{await browser.close();}
