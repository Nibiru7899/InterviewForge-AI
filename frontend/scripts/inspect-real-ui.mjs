import { createRequire } from 'node:module';
import { createServer } from 'node:http';
import { mkdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
const require = createRequire(import.meta.url);
const { chromium } = require('C:/Users/SAI KRISHNA/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const out = fileURLToPath(new URL('../../.impeccable/review/correction/', import.meta.url));
await mkdir(out, { recursive: true });
const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: false });
const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
const page = await context.newPage();
await page.goto('http://127.0.0.1:5173/');
await page.screenshot({ path: `${out}/before-auth-desktop.png`, fullPage: true });
await page.setViewportSize({ width: 390, height: 844 });
await page.screenshot({ path: `${out}/before-auth-mobile.png`, fullPage: true });
await page.setViewportSize({ width: 1440, height: 1000 });
let capturing = false;
createServer(async (req, res) => {
  const url = new URL(req.url, 'http://127.0.0.1:18088');
  if (url.pathname === '/status') {
    res.end(JSON.stringify({ signedIn: await page.getByRole('navigation', { name: 'Main navigation' }).count() > 0 })); return;
  }
  if (url.pathname !== '/capture' || capturing) { res.writeHead(409); res.end('Unavailable'); return; }
  const stage = url.searchParams.get('stage');
  if (!['before', 'iteration', 'after'].includes(stage)) { res.writeHead(400); res.end(); return; }
  capturing = true;
  try {
    const signedIn = await page.getByRole('navigation', { name: 'Main navigation' }).count() > 0;
    const routes = signedIn ? { overview: '/', resume: '/resume', setup: '/assessments/new', progress: '/progress', revision: '/revision', privacy: '/settings/privacy' } : { auth: '/' };
    const results = [];
    for (const [name, route] of Object.entries(routes)) {
      await page.goto(`http://127.0.0.1:5173${route}`);
      await page.waitForLoadState('networkidle');
      await page.evaluate(() => document.fonts.ready);
      for (const [width, height, size] of [[1440, 1000, 'desktop'], [390, 844, 'mobile']]) {
        await page.setViewportSize({ width, height });
        await page.screenshot({ path: `${out}/${stage}-${name}-${size}.png`, fullPage: true });
        results.push({ name, size, overflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth) });
      }
    }
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto('http://127.0.0.1:5173/');
    res.end(JSON.stringify({ signedIn, results }));
  } catch (error) { res.writeHead(500); res.end(error.message); }
  finally { capturing = false; }
}).listen(18088, '127.0.0.1', () => console.log('Inspection browser ready; sign in directly. Read-only capture control: 127.0.0.1:18088'));
