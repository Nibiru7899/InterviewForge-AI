import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { mkdir, writeFile } from 'node:fs/promises';
import { responses } from './redesign-fixtures.mjs';
const require = createRequire(import.meta.url);
const { chromium } = require('C:/Users/SAI KRISHNA/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const stage = process.argv[2] ?? 'final';
const selected = process.argv[3]?.split(',');
const routes = { home: '/', assessments: '/assessments', resume: '/profile/resume', skills: '/profile/skills', projects: '/profile/projects', 'setup-type': '/assessments/new', setup: '/assessments/new', 'setup-review': '/assessments/new', live: '/sessions/session-0', report: '/sessions/session-2/report', practice: '/practice', progress: '/progress', account: '/settings/account', appearance: '/settings/appearance', privacy: '/settings/privacy' };
const out = new URL('../../docs/verification/product-redesign/', import.meta.url);
await mkdir(out, { recursive: true });
const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
const metrics = [], errors = [];
for (const theme of ['light', 'dark']) {
  const context = await browser.newContext();
  await context.addInitScript(theme => {
    localStorage.setItem('interviewforge_token', 'synthetic-preview');
    localStorage.setItem('interviewforge:appearance', theme);
    sessionStorage.setItem('interviewforge:draft:session-0', 'I would introduce a versioned endpoint and keep the existing contract stable. First, inventory consumers and add contract tests for both versions.\n\nThen roll out the new version behind a feature flag, monitor error rates, and publish a deprecation window.');
  }, theme);
  await context.route('**/api/**', async route => {
    const request = route.request(), path = new URL(request.url()).pathname;
    if (request.method() !== 'GET' || !(path in responses)) { errors.push(`${request.method()} ${path}`); await route.abort(); return; }
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(responses[path]) });
  });
  const page = await context.newPage(); page.on('pageerror', error => errors.push(error.message));
  for (const [name, path] of Object.entries(routes)) {
    if (selected && !selected.includes(name)) continue;
    for (const [width, height] of (stage.startsWith("final") ? [[1440,900],[1920,1080],[390,844]] : [[1440,900],[390,844]])) {
      await page.setViewportSize({width,height}); await page.goto(`http://127.0.0.1:5173${path}`); await page.waitForLoadState('networkidle');
      if (name === 'setup' || name === 'setup-review') { await page.getByRole('button', {name:'Choose context',exact:true}).click(); await page.getByRole('radio', {name:/Backend Engineer/}).check(); }
      if (name === 'setup-review') await page.getByRole('button', {name:'Review configuration',exact:true}).click();
      if (name === 'practice' && stage !== 'checkpoint1') {
        await page.screenshot({path:fileURLToPath(new URL(`practice-initial-${theme}-${width}.png`,out))});
        const question = page.getByRole('button', { name: /Your API needs/ }); if (await question.count()) {
          await question.click();await page.locator('.revision-detail').waitFor();
          if(width<=760)await page.waitForFunction(()=>document.activeElement?.className==='revision-detail');
          await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
        }
      }
      await page.screenshot({ path: fileURLToPath(new URL(`${stage}-${name}-${theme}-${width}.png`, out)) });
      metrics.push(await page.evaluate(({name,theme,width,height}) => ({name,theme,width,height,overflow:document.documentElement.scrollWidth > innerWidth,scrollHeight:document.documentElement.scrollHeight,bodyFont:getComputedStyle(document.body).fontSize,visibleRows:[...document.querySelectorAll(".home-session,.history-row")].filter(x=>x.getBoundingClientRect().bottom<=innerHeight).length,headings:[...document.querySelectorAll('main h1,main h2')].map(x=>x.textContent)}), {name,theme,width,height}));
      if(name==='report' && stage==='selected') {
        await page.locator('summary').filter({hasText:'Competency evidence and next practice'}).click();await page.locator('.competency-record').first().click();
        if(width<=760)await page.waitForFunction(()=>document.activeElement?.className==='report-evidence-inspector');
        await page.screenshot({path:fileURLToPath(new URL(`report-selected-${theme}-${width}.png`,out))});
      }
    }
  }
  await context.close();
}
await browser.close();
await writeFile(new URL(`${stage}-metrics.json`, out), JSON.stringify({metrics,errors}, null, 2));
console.log(JSON.stringify({stage,captures:metrics.length,overflow:metrics.filter(x=>x.overflow),errors}));
if(errors.length || metrics.some(x=>x.overflow)) process.exitCode = 1;

