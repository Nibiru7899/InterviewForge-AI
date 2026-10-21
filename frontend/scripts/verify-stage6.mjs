import { createRequire } from 'node:module';
import { writeFile, mkdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
const require = createRequire(import.meta.url);
const { chromium } = require('C:/Users/SAI KRISHNA/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const pass = process.argv[2] ?? 'review1';
const out = new URL(`../../docs/verification/stage6/browser/${pass}/`, import.meta.url);
await mkdir(out, {recursive:true});
const browser = await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
const page = await browser.newPage();
const base = 'http://127.0.0.1:18081';
const errors = [], checks = [], transcript = [];
page.on('pageerror',e=>errors.push(e.message));
try {
 const login = await page.request.post(base+'/api/auth/login',{data:{email:'stage6-browser@example.com',password:'synthetic-browser-only-password'}});
 assert.equal(login.status(),200);
 const token = (await login.json()).access_token;
 const headers = {Authorization:'Bearer '+token};
 await page.addInitScript(token=>localStorage.setItem('interviewforge_token',token),token);
 const get = async path => {const r=await page.request.get(base+'/api/'+path,{headers});assert.equal(r.status(),200);return r.json();};
 const put = await page.request.put(base+'/api/consent',{headers,data:{hosted_processing:true}});
 assert.equal(put.status(),200);
 let journeys = await get('learning/journeys');
 let jid = journeys[0]?.id;
 await page.setViewportSize({width:1440,height:900});
 await page.goto(base+'/progress');
 await page.getByRole('button',{name:'Open learning plan'}).click();
 const area = page.getByRole('region',{name:'Learning activity'});
 if (!jid) {
  await area.getByRole('button',{name:'Activate this plan'}).click();
  await area.getByRole('heading',{name:'This study week'}).waitFor();
  jid = (await get('learning/journeys'))[0].id;
 }
 if (pass === 'review1') {
  const open = area.getByRole('link',{name:/Open resource/}).first();
  await open.evaluate(el=>el.addEventListener('click',e=>e.preventDefault()));
  await open.click();
  await page.waitForTimeout(300);
  let view = await get('learning/journeys/'+jid);
  assert.equal(view.spent_minutes,0); checks.push('Resource opening records zero study time');
  for(const kind of ['remediation','exercise']) {
   const task = view.tasks.find(t=>t.action.kind===kind);
   const row = area.locator('li.learning-execution-task').filter({has:page.getByRole('heading',{name:task.action.title,exact:true})});
   await row.getByRole('button',{name:kind==='exercise'?'Begin exercise':'Begin study',exact:true}).click();
   await row.getByText('in progress',{exact:true}).waitFor();
   await row.getByRole('button',{name:'Record self-reported completion'}).click();
   await row.getByText('awaiting assessment',{exact:true}).waitFor();
   view = await get('learning/journeys/'+jid);
  }
  checks.push('Study and exercise record self-reported activity without assessment credit');
  await area.getByRole('button',{name:'Reassess',exact:true}).first().click();
  await area.getByRole('link',{name:'Resume assessment'}).click();
  await page.getByText(/Up to 4 questions · 12 active minutes/).waitFor();
  await page.screenshot({path:fileURLToPath(new URL('assessment-ready.png',out))});
  await page.getByRole('button',{name:'Begin interview'}).click();
  const answer = page.getByLabel('Your answer',{exact:true});
  await answer.waitFor();
  for(const theme of ['light','dark']) for(const [width,height] of [[1440,900],[390,844]]) {
   await page.evaluate(theme=>localStorage.setItem('interviewforge:appearance',theme),theme);
   await page.reload(); await answer.waitFor();
   await page.setViewportSize({width,height});
   await page.screenshot({path:fileURLToPath(new URL(`assessment-${theme}-${width}.png`,out))});
  }
  await page.setViewportSize({width:1440,height:900});
  const answers = [
   'I would trace the broadcast axes from the right, compute the expected batch shape and test calibration on a small sensor batch before changing storage.',
   'A slice can share its parent buffer. I would compare a writable copy and check whether normalizing the slice changes the original input.',
   'I would compare out-of-place allocation and independent arrays. The memory limit, ownership and lifetime of shared buffers determine the decision.',
   'I would keep sentinel input snapshots, verify that transformations leave the source unchanged and measure allocations to reveal hidden copies.'
  ];
  for(let i=0;i<4;i++) {
   if(await page.getByRole('link',{name:'Return to your learning journey'}).count()) break;
   await answer.waitFor();
   transcript.push({question:await page.locator('.live-question h3').innerText(),answer:answers[i]});
   await answer.fill(answers[i]);
   await page.getByRole('button',{name:'Submit answer',exact:true}).click();
   await page.waitForFunction(()=>!document.body.textContent.includes('Processing your answer.') && !document.body.textContent.includes('Evaluating and preparing next…'));
   await page.waitForTimeout(400);
  }
  await page.getByRole('link',{name:'Return to your learning journey'}).waitFor();
  await page.screenshot({path:fileURLToPath(new URL('assessment-report-return.png',out))});
  await page.getByRole('link',{name:'Return to your learning journey'}).click();
  checks.push('Actual UI reassessment submits fresh questions through durable fake-provider operations and returns to its journey');
 }
 for(const theme of ['light','dark']) for(const [width,height] of [[1440,900],[1920,1080],[390,844]]) {
  await page.setViewportSize({width,height});
  await page.addInitScript(theme=>localStorage.setItem('interviewforge:appearance',theme),theme);
  for(const route of ['progress','practice']) {
   await page.goto(`${base}/${route}?journey=${jid}`);
   await page.getByRole('button',{name:'Open learning plan'}).click();
   await area.getByRole('heading',{name:'This study week'}).waitFor();
   await page.waitForTimeout(150);
   const overflow=await page.evaluate(()=>({width:innerWidth,total:document.documentElement.scrollWidth}));
   assert.ok(overflow.total<=width,JSON.stringify({theme,route,overflow}));
   await page.screenshot({path:fileURLToPath(new URL(`${route}-${theme}-${width}.png`,out))});
   checks.push(`${route} ${theme} ${width}: current journey loaded, no horizontal overflow`);
  }
 }
 assert.deepEqual(errors,[]);
 const final = await get('learning/journeys/'+jid);
 await writeFile(new URL('results.json',out),JSON.stringify({checks,errors,transcript,final,provenance:'Disposable synthetic persistence; deterministic fake provider, no hosted inference'},null,2));
 console.log(JSON.stringify({passed:checks.length,errors,journey:jid}));
} finally {await browser.close();}
