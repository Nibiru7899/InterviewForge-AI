// Browser-only synthetic data. Never connects to the normal candidate API.
import { createRequire } from 'node:module';
import { writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { responses } from './redesign-fixtures.mjs';
const require = createRequire(import.meta.url);
const { chromium } = require('C:/Users/SAI KRISHNA/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const browser = await chromium.launch({ executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true });
const results=[], errors=[];
const routes=['/','/assessments','/profile/resume','/profile/skills','/profile/projects','/assessments/new','/sessions/session-0','/sessions/session-2/report','/practice','/progress','/settings/privacy','/settings/appearance'];
const out=new URL('../../docs/verification/product-redesign/',import.meta.url);
for (const kind of ['responsive','text-200','long','empty']) {
 const context=await browser.newContext();
 await context.addInitScript(()=>{localStorage.setItem('interviewforge_token','synthetic-preview');localStorage.setItem('interviewforge:appearance','dark');});
 await context.route('**/api/**',async route=>{
  const path=new URL(route.request().url()).pathname;
  if(route.request().method()!=='GET'||!(path in responses)){errors.push(path);return route.abort();}
  let value=structuredClone(responses[path]);
  if(kind==='empty'&&['/api/resumes','/api/sessions','/api/progress','/api/revision/questions'].includes(path))value=[];
  if(kind==='long') {
   if(path==='/api/auth/me')value.email='verylongunbreakableaddress'.repeat(8)+'@example.com';
   if(path==='/api/sessions')value=value.map(s=>({...s,display_title:'APIArchitectureWithoutBreaks'.repeat(12)}));
   if(path.endsWith('/live'))value.turn.question=('Explain this migration with its limitations and an unusually long identifier '+ 'UnbreakableIdentifier'.repeat(20)+'. ').repeat(3);
   if(path==='/api/resumes')value[0].original_filename='VeryLongResumeFilename'.repeat(15)+'.pdf';
  }
  await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(value)});
 });
 const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));
 for(const width of (kind==='responsive'?[320,768,1024,1280]:[390,1440]))for(const path of routes){
  if(kind==='empty'&&path.startsWith('/sessions'))continue;
  await page.setViewportSize({width,height:900});await page.goto('http://127.0.0.1:5173'+path);await page.waitForLoadState('networkidle');
  if(kind==='text-200')await page.addStyleTag({content:'html { font-size: 200% !important; }'});
  const result=await page.evaluate(({kind,width,path})=>({kind,width,path,overflow:document.documentElement.scrollWidth>innerWidth,offenders:[...document.querySelectorAll('main *,header *, .workspace-toolbar *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1&&getComputedStyle(e).position!=='absolute').slice(0,8).map(e=>e.className||e.tagName)}),{kind,width,path});
  results.push(result);
  if(result.overflow)await page.screenshot({path:fileURLToPath(new URL(`stress-${kind}-${width}-${path.replaceAll('/','_')||'home'}.png`,out)),fullPage:true});
 }
 await context.close();
}
// Keyboard and system appearance behavior in a real browser.
const context=await browser.newContext({viewport:{width:390,height:844},colorScheme:'dark',reducedMotion:'reduce'});
await context.addInitScript(()=>localStorage.setItem('interviewforge_token','synthetic-preview'));
await context.route('**/api/**',route=>route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(responses[new URL(route.request().url()).pathname])}));
const page=await context.newPage();await page.goto('http://127.0.0.1:5173/');await page.waitForLoadState('networkidle');
const checks={systemDark:await page.evaluate(()=>document.documentElement.dataset.theme==='dark')};
await page.getByRole('button',{name:'Menu',exact:true}).click();await page.keyboard.press('Escape');checks.escapeClosesMenu=await page.getByRole('dialog').count()===0;checks.menuFocusReturned=await page.getByRole('button',{name:'Menu',exact:true}).evaluate(e=>e===document.activeElement);
await page.emulateMedia({colorScheme:'light'});await page.waitForFunction(()=>document.documentElement.dataset.theme==='light');checks.systemChangesApplied=true;
await page.setViewportSize({width:1440,height:900});await page.keyboard.press('Control+k');checks.commandOpened=await page.getByRole('dialog').count()>0;await page.keyboard.press('Escape');
await browser.close();
await writeFile(new URL('layout-checks.json',out),JSON.stringify({results,checks,errors},null,2));
console.log(JSON.stringify({cases:results.length,overflow:results.filter(x=>x.overflow),checks,errors}));
if(errors.length||results.some(x=>x.overflow)||Object.values(checks).some(x=>!x))process.exitCode=1;
