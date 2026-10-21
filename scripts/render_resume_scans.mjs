import {createRequire} from 'node:module';
import {mkdir} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
const require=createRequire(import.meta.url);
const {chromium}=require('C:/Users/SAI KRISHNA/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const out=new URL('../docs/verification/resume-intelligence/challenge/',import.meta.url);await mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
try {const page=await browser.newPage({viewport:{width:612,height:792},deviceScaleFactor:1});for(const [name,skills,project] of [['dev12_image_only','Python, PostgreSQL','Atlas'],['holdout06_image_only','TypeScript, FastAPI','Ledger']]){await page.setContent(`<html><body style="padding:40px;font:16px Arial;background:white;color:black"><h1>Synthetic candidate</h1><h2>Skills</h2><p>${skills}</p><h2>Projects</h2><h3>${project}</h3><p>I implemented request validation and regression tests.</p><h2>Education</h2><p>Computer Science</p></body></html>`);await page.screenshot({type:'jpeg',quality:90,path:fileURLToPath(new URL(name+'.jpg',out))});}}finally{await browser.close();}
