import { createRequire } from 'node:module';
import { writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { responses } from './redesign-fixtures.mjs';
const require=createRequire(import.meta.url);
const {chromium}=require('C:/Users/SAI KRISHNA/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
const out=new URL('../../docs/verification/product-redesign/',import.meta.url),results=[],errors=[];
for(const theme of ['light','dark'])for(const [state,path] of [['auth','/'],['empty-home','/'],['intake','/profile/resume'],['resume-error','/profile/resume'],['empty-practice','/practice'],['empty-progress','/progress'],['fallback-live','/sessions/session-0']]){
 const context=await browser.newContext();await context.addInitScript(({state,theme})=>{localStorage.setItem('interviewforge:appearance',theme);if(state!=='auth')localStorage.setItem('interviewforge_token','synthetic-preview');},{state,theme});
 await context.route('**/api/**',async route=>{const key=new URL(route.request().url()).pathname;
  if(!(key in responses)||route.request().method()!=='GET'){errors.push(key);return route.abort();}
  if(state==='resume-error'&&key.endsWith('/structure'))return route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Extraction temporarily unavailable. Retry this view.'})});
  let data=structuredClone(responses[key]);
  if(['empty-home','intake'].includes(state)&&['/api/resumes','/api/sessions','/api/progress'].includes(key))data=[];
  if(state==='empty-practice'&&key==='/api/revision/questions')data=[];
  if(state==='empty-progress'&&key==='/api/progress')data=[];
  if(state==='fallback-live'&&key.endsWith('/live'))data={...data,generation_state:'standard_fallback',generation_message:'Fresh question generation is unavailable. A standard question is shown.'};
  await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(data)});
 });
 const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));
 for(const width of [1440,390]){await page.setViewportSize({width,height:width===390?844:900});await page.goto('http://127.0.0.1:5173'+path);await page.waitForLoadState('networkidle');await page.screenshot({path:fileURLToPath(new URL(`state-${state}-${theme}-${width}.png`,out))});results.push({state,theme,width,overflow:await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth)});}
 await context.close();
}
await browser.close();await writeFile(new URL('states-results.json',out),JSON.stringify({results,errors},null,2));console.log(JSON.stringify({captures:results.length,overflow:results.filter(x=>x.overflow),errors}));if(errors.length||results.some(x=>x.overflow))process.exitCode=1;
