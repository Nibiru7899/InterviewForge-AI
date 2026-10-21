import { createRequire } from 'node:module';
import { writeFile, mkdir } from 'node:fs/promises';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
const require = createRequire(import.meta.url);
const { chromium } = require('C:/Users/SAI KRISHNA/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const out = new URL('../../docs/verification/stage5/browser/', import.meta.url);
await mkdir(out, {recursive:true});
const browser = await chromium.launch({ executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe', headless:true });
const page = await browser.newPage();
const errors = [], checks = [];
page.on('pageerror', error => errors.push(error.message));
const base = 'http://127.0.0.1:18078';
try {
 const login = await page.request.post(base+'/api/auth/login', {data:{email:'stage5-browser@example.com',password:'synthetic-browser-only-password'}});
 assert.equal(login.status(),200);
 const token = (await login.json()).access_token;
 await page.addInitScript(token=>localStorage.setItem('interviewforge_token',token),token);
 for (const theme of ['light','dark']) for (const [width,height] of [[1440,900],[1920,1080],[390,844]]) {
  await page.setViewportSize({width,height});
  await page.addInitScript(theme=>localStorage.setItem('interviewforge:appearance',theme),theme);
  for (const route of ['progress','practice']) {
   await page.goto(`${base}/${route}`);
   const section = page.getByRole('region',{name:'Weekly learning plan'});
   await section.getByRole('button',{name:'Open learning plan'}).click();
   await section.getByText(/24 of 24 topics/).waitFor();
   await section.getByRole('button',{name:'Generate weekly plan'}).click();
   await section.getByText('180 / 180 min planned',{exact:true}).waitFor();
   const overflow = await page.evaluate(()=>({width:innerWidth, total:document.documentElement.scrollWidth, elements:[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,8).map(e=>({tag:e.tagName,cls:e.className,width:e.getBoundingClientRect().width,text:e.textContent.slice(0,70)}))}));
   assert.equal(overflow.total > width, false, JSON.stringify({route,theme,overflow}));
   await page.screenshot({path:fileURLToPath(new URL(`${route}-${theme}-${width}.png`,out)),fullPage:false});
   checks.push(`${route} ${theme} ${width}: real API generation, saved version and no horizontal overflow`);
  }
 }
 const h = {Authorization:'Bearer '+token};
 const history = await (await page.request.get(base+'/api/learning/plans',{headers:h})).json();
 assert.equal(history.length,1); checks.push('twelve identical requests share one immutable plan');
 const bad = await page.request.post(base+'/api/learning/plans',{headers:h,data:{role_id:'ai-ml-engineer',weekly_minutes:5,idempotency_key:'bad-budget'}});
 assert.equal(bad.status(),422);checks.push('invalid weekly budget rejected');
 assert.deepEqual(errors,[]);
 await writeFile(new URL('results.json',out),JSON.stringify({checks,errors,scope:'Disposable synthetic API and actual built UI; no hosted inference'},null,2));
 console.log(JSON.stringify({passed:checks.length,errors}));
} finally { await browser.close(); }
