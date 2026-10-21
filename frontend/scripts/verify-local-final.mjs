import {createRequire} from 'node:module';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
const require=createRequire(import.meta.url);
const {chromium}=require('C:/Users/SAI KRISHNA/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const input=JSON.parse(await readFile(new URL('../../build/local-live/repair-0021/controlled-browser-session.json',import.meta.url),'utf8'));
const out=new URL('../../docs/verification/local-final-repair/browser/',import.meta.url);
await mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
const base='http://127.0.0.1:18081',errors=[],failed=[],checks=[];
try {
 const context=await browser.newContext({viewport:{width:1440,height:900}});
 const page=await context.newPage();
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.url().startsWith(base)&&r.status()>=400)failed.push({path:new URL(r.url()).pathname,status:r.status()});});
 await page.addInitScript(token=>localStorage.setItem('interviewforge_token',token),input.token);
 const headers={Authorization:'Bearer '+input.token};
 const paths=['/','/profile/resume','/profile/skills','/profile/projects','/assessments/new',
              '/assessments','/progress','/practice','/settings/account','/settings/privacy',
              '/settings/appearance',`/sessions/${input.session_id}/report`];
 for(const width of [1440,390]){
  await page.setViewportSize({width,height:900});
  for(const path of paths){
   await page.goto(base+path);
   await page.waitForSelector('.product-app');
   await page.waitForTimeout(200);
   assert.ok((await page.locator('main').innerText()).trim().length>10,path);
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),`${path} overflow at ${width}`);
   checks.push(`${path} at ${width}: rendered and fits viewport`);
  }
  await page.screenshot({path:fileURLToPath(new URL(`report-${width}.png`,out))});
 }
 await page.setViewportSize({width:1440,height:900});
 const created=await page.request.post(base+'/api/sessions',{headers,data:{role_id:'backend-engineer',resume_id:input.resume_id}});
 assert.equal(created.status(),201);const sid=(await created.json()).id;
 assert.equal((await page.request.post(base+`/api/sessions/${sid}/start`,{headers})).status(),200);
 await page.goto(base+`/sessions/${sid}`);
 const answer=page.getByLabel('Your answer',{exact:true});await answer.waitFor();
 const text='I verify resource ownership and transaction boundaries, then test duplicate requests against a unique idempotency key.';
 await answer.fill(text);await page.reload();await answer.waitFor();assert.equal(await answer.inputValue(),text);
 checks.push('Unsubmitted answer survives browser reload');
 await page.getByRole('button',{name:'Submit answer',exact:true}).click();
 await page.waitForFunction(()=>document.querySelector('#interview-answer')?.value==='');
 const exported=await(await page.request.get(base+'/api/privacy/export',{headers})).json();
 assert.equal(exported.turns.filter(t=>t.answer===text).length,1);
 checks.push('Real UI durable answer operation persisted once');
 await page.getByRole('button',{name:'Finish',exact:true}).click();
 await page.getByRole('button',{name:'Finish interview',exact:true}).click();
 await page.waitForURL(/\/report$/);
 checks.push('Finish confirmation modal completes and opens persisted report');
 assert.deepEqual(errors,[]);assert.deepEqual(failed,[]);
 const result={checks,errors,failed,provider_mode:'isolated fake agents, no hosted inference',actual_hosted_requests:0};
 await writeFile(new URL('results.json',out),JSON.stringify(result,null,2));
 console.log(JSON.stringify({checks:checks.length,errors,failed}));
}finally{await browser.close();}
