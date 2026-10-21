// Real API journeys only on the disposable fake-agent host (18074/18075).
import { createRequire } from 'node:module';
import { writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
const require = createRequire(import.meta.url);
const { chromium } = require('C:/Users/SAI KRISHNA/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const browser = await chromium.launch({ executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true });
const context = await browser.newContext({viewport:{width:1440,height:900}});
const page = await context.newPage(), passed=[], errors=[];
page.on('pageerror', e=>errors.push(e.message));
const password='synthetic-product-only-password';
const out=new URL('../../docs/verification/product-redesign/',import.meta.url);
const nav = name => page.getByRole('navigation',{name:'Main navigation',exact:true}).getByRole('link',{name,exact:true}).click();
const response = path => page.evaluate(async path=> {const result=await fetch('/api'+path,{headers:{Authorization:'Bearer '+localStorage.getItem('interviewforge_token')}});return {status:result.status,data:await result.json()};},path);
try {
 await page.goto('http://127.0.0.1:18075/');
 await page.getByLabel('Email',{exact:true}).fill(`product-${Date.now()}@example.com`);
 await page.getByLabel('Password',{exact:true}).fill(password);
 await page.getByRole('button',{name:'Create account',exact:true}).click();
 await page.getByRole('heading',{name:'Make your next answer count.'}).waitFor();passed.push('register and authenticated Home');
 await page.getByRole('link',{name:'Privacy',exact:true}).click();
 await page.getByRole('checkbox',{name:/Use hosted free models/}).check();
 await page.getByRole('checkbox',{name:/Remember validated progress/}).check();
 await page.getByRole('button',{name:'Save preferences',exact:true}).click();await page.getByText('Preferences saved.',{exact:true}).waitFor();passed.push('explicit consent save with fake provider host');
 await nav('Profile');await page.getByLabel('Upload resume',{exact:true}).setInputFiles(fileURLToPath(new URL('synthetic-resume.docx',out)));
 await page.getByRole('button',{name:'Confirm this version',exact:true}).click();await page.getByRole('button',{name:'Save review',exact:true}).waitFor();passed.push('DOCX upload and immutable redacted-text confirmation');
 await page.getByRole('button',{name:'Skills',exact:true}).click();await page.getByRole('button',{name:'Source',exact:true}).first().click();await page.getByRole('button',{name:'Close source',exact:true}).click();
 await page.getByRole('button',{name:'Confirm',exact:true}).first().click();await page.getByRole('button',{name:'Save review',exact:true}).click();await page.getByText(/Review saved/).waitFor();passed.push('claim source inspection, confirmation and persisted review');
 await page.getByRole('button',{name:'Projects',exact:true}).click();await page.getByRole('button',{name:'Confirm project',exact:true}).click();await page.getByText('CONFIRMED',{exact:true}).waitFor();passed.push('project source and confirmation');
 await page.getByRole('button',{name:/Continue to interview setup/}).click();await page.getByRole('button',{name:'Choose context',exact:true}).click();await page.getByRole('radio',{name:/Backend Engineer/}).check();await page.getByRole('button',{name:'Review configuration',exact:true}).click();await page.getByRole('button',{name:'Create session',exact:true}).click();
 await page.getByRole('button',{name:'Begin interview',exact:true}).click();await page.getByLabel('Your answer',{exact:true}).waitFor({timeout:30000});passed.push('guided role configuration and durable start operation');
 const id=new URL(page.url()).pathname.split('/')[2];
 const draft='I would add a versioned endpoint, retain the old contract and write consumer contract tests. I would monitor errors and latency, roll back incompatible changes, and communicate a deprecation window.';
 await page.getByLabel('Your answer',{exact:true}).fill(draft);await page.reload();await page.getByLabel('Your answer',{exact:true}).waitFor();assert.equal(await page.getByLabel('Your answer',{exact:true}).inputValue(),draft);passed.push('answer draft recovery after refresh');
 await page.screenshot({path:fileURLToPath(new URL('real-api-live.png',out))});
 let submissions=0;page.on('request',request=>{if(request.method()==='POST'&&request.url().endsWith(`/api/sessions/${id}/operations`))submissions++;});
 await page.getByLabel('Your answer',{exact:true}).press('Control+Enter');await page.getByText(/Question 2 of/).waitFor({timeout:30000});assert.equal(submissions,1);passed.push('Ctrl Enter submits once and receives the next question');
 await page.getByRole('button',{name:'Pause',exact:true}).click();await page.getByRole('button',{name:'Resume',exact:true}).click();await page.getByLabel('Your answer',{exact:true}).waitFor({timeout:30000});passed.push('pause and resume preserve the session');
 await page.getByRole('button',{name:'Finish',exact:true}).click();await page.getByRole('button',{name:'Finish interview',exact:true}).click();await page.getByRole('heading',{name:'Your evidence, at a glance'}).waitFor({timeout:30000});
 const originalReport=await response(`/sessions/${id}/report`);assert.equal(originalReport.status,200);await page.screenshot({path:fileURLToPath(new URL('real-api-report.png',out))});passed.push('finish operation and real saved report');
 await page.getByRole('link',{name:'Review your answers',exact:true}).click();await page.locator('.session-row').first().click();await page.getByRole('button',{name:'Bookmark question',exact:true}).click();await page.getByRole('button',{name:'Remove bookmark',exact:true}).waitFor();
 await page.getByLabel('Try your answer again',{exact:true}).fill('A separate unscored practice answer explaining the compatibility test and rollback strategy.');await page.getByRole('button',{name:'Save practice answer',exact:true}).click();await page.getByText(/Practice answer saved/).waitFor();
 const preserved=await response(`/sessions/${id}/report`);assert.deepEqual(preserved.data,originalReport.data);passed.push('bookmark and unscored practice preserve the original report');
 for(const mode of ['Project deep dive','Combined adaptive interview']) {
  await nav('Home');await page.getByRole('button',{name:'New assessment',exact:true}).click();await page.getByRole('button',{name:new RegExp('^'+mode)}).click();await page.getByRole('button',{name:'Choose context',exact:true}).click();
  if(mode.startsWith('Combined'))await page.getByRole('radio',{name:/Backend Engineer/}).check();
  await page.locator('.project-select').first().click();await page.getByRole('button',{name:'Review configuration',exact:true}).click();await page.getByRole('button',{name:'Create session',exact:true}).click();await page.getByRole('button',{name:'Begin interview',exact:true}).click();await page.getByLabel('Your answer',{exact:true}).waitFor({timeout:30000});
  await page.getByLabel('Your answer',{exact:true}).fill(draft);await page.getByRole('button',{name:'Submit answer',exact:true}).click();await page.getByText(/Question 2 of/).waitFor({timeout:30000});
  await page.getByRole('button',{name:'Finish',exact:true}).click();await page.getByRole('button',{name:'Finish interview',exact:true}).click();await page.getByRole('heading',{name:'Your evidence, at a glance'}).waitFor({timeout:30000});passed.push(mode+' create, answer and report with existing backend');
 }
 await page.setViewportSize({width:390,height:844});for(const name of ['Profile','Assessments','Practice','Progress','Settings and privacy']){await page.getByRole('button',{name:'Menu',exact:true}).click();await page.getByRole('navigation',{name:'Mobile navigation',exact:true}).getByRole('link',{name,exact:true}).click();await page.waitForLoadState('networkidle');assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);}passed.push('mobile menu reaches all core areas without overflow');
 await page.setViewportSize({width:1440,height:900});await page.getByRole('link',{name:'Appearance',exact:true}).click();await page.getByRole('radio',{name:/Dark Charcoal/}).check();await page.reload();assert.equal(await page.evaluate(()=>document.documentElement.dataset.theme),'dark');passed.push('appearance persists through reload');
 await page.getByRole('link',{name:'Privacy and data',exact:true}).click();const downloadPromise=page.waitForEvent('download');await page.getByRole('button',{name:'Export my data',exact:true}).click();const download=await downloadPromise;assert.match(download.suggestedFilename(),/\.json$/);passed.push('privacy export downloads real synthetic account records');
 await page.getByLabel('Confirm account password',{exact:true}).fill(password);await page.getByRole('button',{name:'Delete permanently',exact:true}).click();await page.getByRole('button',{name:'Cancel',exact:true}).click();assert.equal((await response('/auth/me')).status,200);passed.push('cancelled deletion leaves account intact');
 await page.getByRole('button',{name:'Delete permanently',exact:true}).click();await page.getByRole('button',{name:'Delete account and data',exact:true}).click();await page.getByRole('button',{name:'Create account',exact:true}).waitFor();passed.push('confirmed deletion removes only the disposable test account');
 assert.deepEqual(errors,[]);
 await writeFile(new URL('real-api-results.json',out),JSON.stringify({passed,errors,provider:'test OperationalAgents only',database:'disposable synthetic SQLite only',voice:'Physical microphone and real ASR not executed'},null,2));
 console.log(JSON.stringify({passed,errors}));
} catch(error){await page.screenshot({path:fileURLToPath(new URL('real-api-failure.png',out)),fullPage:true});await writeFile(new URL('real-api-results.json',out),JSON.stringify({passed,errors,error:error.message},null,2));console.error(error);process.exitCode=1;}finally{await browser.close();}

