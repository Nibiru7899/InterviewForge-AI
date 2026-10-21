import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
const require = createRequire(import.meta.url);
const { chromium } = require('C:/Users/SAI KRISHNA/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
const page = await browser.newPage();
for (const [width, height, size] of [[1440, 1000, 'desktop'], [390, 844, 'mobile']]) {
  await page.setViewportSize({ width, height });
  await page.goto('http://127.0.0.1:5173/');
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: fileURLToPath(new URL(`../../.impeccable/review/correction/after-auth-${size}.png`, import.meta.url)), fullPage: true });
  console.log(JSON.stringify({ size, fontLoaded: await page.evaluate(() => document.fonts.check('14px "Schibsted Grotesk"')), overflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth) }));
}
await browser.close();
