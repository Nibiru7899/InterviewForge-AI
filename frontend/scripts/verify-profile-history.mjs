import { createRequire } from 'node:module';
import { writeFile } from 'node:fs/promises';
import assert from 'node:assert/strict';
import { responses } from './redesign-fixtures.mjs';
const require=createRequire(import.meta.url);
const {chromium}=require('C:/Users/SAI KRISHNA/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
try {
 const page=await browser.newPage();await page.addInitScript(()=>localStorage.setItem('interviewforge_token','synthetic-preview'));
 await page.route('**/api/**',route=>{assert.equal(route.request().method(),'GET');return route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(responses[new URL(route.request().url()).pathname])});});
 await page.goto('http://127.0.0.1:5173/profile/resume');await page.getByRole('button',{name:'Skills',exact:true}).click();await page.getByLabel('Edit Python',{exact:true}).fill('Python correction');
 await page.goBack();await page.getByRole('article',{name:'Redacted resume document'}).waitFor();
 await page.goForward();await page.getByLabel('Edit Python correction',{exact:true}).waitFor();await page.getByRole('button',{name:'Source',exact:true}).first().click();
 await page.reload();await page.getByRole('heading',{name:'Python correction · source'}).waitFor();assert.equal(await page.getByLabel('Edit Python correction',{exact:true}).inputValue(),'Python correction');
 const result={passed:['Browser Back restores Resume tab','Forward restores Skills and unsaved correction','Refresh restores source selection and corrected draft'],apiMutations:0};
 await writeFile(new URL('../../docs/verification/product-redesign/profile-history-results.json',import.meta.url),JSON.stringify(result,null,2));console.log(JSON.stringify(result));
} finally {await browser.close();}
