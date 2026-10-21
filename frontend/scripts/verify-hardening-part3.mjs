// Synthetic browser fixtures, not model-quality or production certification.
import { createRequire } from 'node:module';
import { mkdir, writeFile } from 'node:fs/promises';
import assert from 'node:assert/strict';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'C:/Users/SAI KRISHNA/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const base = process.env.UI_URL || 'http://127.0.0.1:18073';
const output = '../.impeccable/review';
await mkdir(output, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
const session = { id: 'synthetic-project', mode: 'project_deep_dive', role_id: null, role_name: null, display_title: 'Atlas API Platform', project_name: 'Atlas API Platform', status: 'completed', created_at: '2026-10-14T00:00:00Z' };
const project = { id: 'project', name: 'Atlas API Platform', description: 'A candidate-confirmed API platform for a student library.', contribution: 'Implemented resource ownership and idempotent request handling.', architecture: 'FastAPI with PostgreSQL', technologies: ['FastAPI', 'PostgreSQL'], outcomes: [], metrics: [], uncertainties: [], source_span_ids: [], is_confirmed: true };
const resume = { id: 'resume', original_filename: 'Synthetic_Resume.docx', is_confirmed: true, redacted_text: 'Projects\nAtlas API Platform\nFastAPI with PostgreSQL', confirmed_version_id: 'v1' };
const roles = [{ id: 'backend-engineer', name: 'Backend Engineer', version: 'v2', competencies: [{ id: 'api', name: 'API design' }] }, { id: 'ai-ml-engineer', name: 'AI / ML Engineer', version: 'v2', competencies: [] }, { id: 'devops', name: 'DevOps / Cloud / SRE Engineer', version: 'v2', competencies: [] }];
const dimensions = ['Ownership', 'Architecture', 'Technical depth', 'Decision-making', 'Debugging and failure handling', 'Validation and outcomes'];
const report = { ...session, session_id: session.id, report_version: 'checkpoint6.v1', narrative: 'This synthetic interview collected limited project evidence. Missing evidence does not establish a weakness.', competencies: dimensions.map((name, index) => ({ competency_id: `project.${index}`, name, status: index === 0 ? 'meets_target' : 'not_assessed', evidence_count: index === 0 ? 2 : 0, independent_evidence_count: index === 0 ? 2 : 0, evidence_summary: index === 0 ? ['I implemented ownership checks at the resource boundary.'] : [], misconceptions: [], next_practice: `Practice a different scenario demonstrating ${name.toLowerCase()}.`, mastery: 0.75, confidence: 0.75, assessment_basis: index === 0 ? 'Two independent examples support this result.' : 'This area was not reached.' })), skill_gaps: [], coverage_limitations: [{ competency_id: 'session_scope', name: 'Selective project coverage', reason: 'Seven questions provide selective screening, not exhaustive project coverage.' }], scoring: { overall_score: null, coverage_percent: 17, confidence_percent: 0, assessed_area_count: 1, total_area_count: 6, basis: 'Selective screening; not overall role readiness.', label: 'More evidence needed', is_provisional: true }, job_targeting: {}, resume_claims: [], question_audit: [] };
const live = { ...session, session_id: session.id, status: 'active', question_number: 1, question_budget: 7, elapsed_seconds: 10, time_budget_seconds: 1500, generation_state: 'generated', turn: { id: 'turn-1', category: 'Ownership', question: 'In Atlas, how did your ownership checks protect a resource from access by another user?' } };
const question = { turn_id: 'turn-1', session_id: session.id, display_title: session.display_title, project_id: project.id, topic: 'Ownership', asked_at: session.created_at, question: live.turn.question, answer: 'I checked the resource owner against the authenticated user.', feedback: [], evaluation_status: 'insufficient_evidence', attempts: [], can_practice: true, bookmarked: false };
const results = [];
try {
  for (const width of [1440, 768, 390]) {
    const context = await browser.newContext({ viewport: { width, height: 960 }, reducedMotion: 'reduce' });
    const page = await context.newPage();
    await page.addInitScript(() => localStorage.setItem('interviewforge_token', 'synthetic-browser-token'));
    await page.route('**/api/**', async route => {
      const url = new URL(route.request().url()), path = url.pathname;
      let value = null;
      if (path === '/api/auth/me') value = { email: 'synthetic@example.com' };
      else if (path === '/api/roles') value = roles;
      else if (path === '/api/resumes') value = [resume];
      else if (path.endsWith('/projects')) value = [project];
      else if (path.endsWith('/structure')) value = { source_version: 'v1', revision: 1, items: [], blocks: [], warnings: [] };
      else if (path === '/api/sessions') value = [session];
      else if (path === '/api/consent') value = { hosted_processing: true, long_term_memory: false, revision: 1 };
      else if (path === '/api/progress') value = [];
      else if (path === '/api/revision/questions') value = url.searchParams.has('topic') ? [] : [question];
      else if (path.startsWith('/api/revision/questions/')) value = question;
      else if (path.endsWith('/report')) value = report;
      else if (path.endsWith('/live') || path.endsWith('/resume')) value = live;
      else if (path.endsWith('/pause')) value = { ...live, status: 'paused' };
      else if (path.endsWith('/operations')) value = { id: 'operation', session_id: session.id, kind: 'start', request_key: 'synthetic', status: 'ready' };
      else if (path === `/api/sessions/${session.id}`) value = session;
      await route.fulfill({ json: value });
    });
    const baseline = process.argv.includes('--baseline');
    for (const [name, path, heading] of [['dashboard', '/', 'Your next conversation starts here.'], ['setup', '/assessments/new', 'Choose what you want to practice.'], ['report', `/sessions/${session.id}/report`, session.display_title], ['privacy', '/settings/privacy', 'Privacy settings'], ['resume', '/resume', 'Synthetic_Resume.docx'], ['live', `/sessions/${session.id}`, live.turn.question]]) {
      await page.goto(base + path);
      await page.getByRole('heading', { name: heading, exact: true }).waitFor();
      if (!baseline) {
        assert.equal(await page.getByRole('main').count(), 1);
        const a11y = await page.evaluate(() => {
          const rgb = value => value.match(/[\d.]+/g)?.slice(0, 3).map(Number) ?? [0, 0, 0];
          const luminance = color => rgb(color).map(n => { n /= 255; return n <= .04045 ? n / 12.92 : ((n + .055) / 1.055) ** 2.4; }).reduce((sum, n, i) => sum + n * [.2126, .7152, .0722][i], 0);
          const contrasts = [...document.querySelectorAll('.muted, small, .nav-item, .text-button, .primary')].filter(el => el.checkVisibility() && !el.disabled).map(el => {
            let parent = el, background = 'rgba(0, 0, 0, 0)';
            while (parent && background === 'rgba(0, 0, 0, 0)') { background = getComputedStyle(parent).backgroundColor; parent = parent.parentElement; }
            const a = luminance(getComputedStyle(el).color), b = luminance(background);
            return (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
          });
          const unlabelled = [...document.querySelectorAll('input:not([type="hidden"]),textarea,select')].filter(el => el.checkVisibility() && !el.labels?.length && !el.getAttribute('aria-label') && !el.getAttribute('aria-labelledby')).length;
          return { minimumSampledContrast: Math.min(...contrasts), unlabelled, font: getComputedStyle(document.body).fontSize };
        });
        assert.equal(a11y.unlabelled, 0, `${name}: unlabelled controls`);
        assert.ok(a11y.minimumSampledContrast >= 4.5, `${name}: sampled contrast ${a11y.minimumSampledContrast}`);
        if (name === 'dashboard') {
          await page.keyboard.press('Tab');
          assert.equal(await page.evaluate(() => document.activeElement.textContent), 'Skip to content');
          await page.keyboard.press('Enter');
          assert.equal(await page.evaluate(() => document.activeElement.id), 'workspace');
          await page.locator('main').evaluate(el => el.blur());
        }
        if (name === 'report') {
          await page.getByText(/Competency evidence and next practice/).click();
          await page.locator('.report-card').first().waitFor();
          await page.getByText(/Competency evidence and next practice/).click();
        }
        results.push({ name, width, accessibility: a11y });
      }
      await page.screenshot({ path: `${output}/${baseline ? 'before' : 'after'}-${name}-${width}.png`, fullPage: true });
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
      if (!baseline) {
        assert.equal(overflow, false, `${name} overflows at ${width}`);
        assert.equal(await page.getByRole('button', { name: 'Sign out', exact: true }).isVisible(), true, `Sign out hidden at ${width}`);
        if (name === 'setup') {
          await page.getByRole('button', { name: /Project deep dive/ }).click();
          assert.equal(await page.locator('[aria-pressed="true"]').count() > 0, true);
          assert.equal(await page.getByRole('button', { name: /Backend Engineer/ }).count(), 0);
        }
        if (name === 'live') {
          await page.getByLabel('Your answer', { exact: true }).fill('Synthetic draft survives refresh.');
          await page.reload();
          await page.getByLabel('Your answer', { exact: true }).waitFor();
          assert.equal(await page.getByLabel('Your answer', { exact: true }).inputValue(), 'Synthetic draft survives refresh.');
          await page.getByRole('button', { name: 'Pause', exact: true }).click();
          await page.locator('.paused-card').getByRole('button', { name: 'Resume', exact: true }).waitFor();
          await page.locator('.paused-card').getByRole('button', { name: 'Resume', exact: true }).click();
          await page.getByLabel('Your answer', { exact: true }).waitFor();
        }
      }
      results.push({ name, width, overflow });
    }
    if (!baseline) {
      await page.goto(base + '/revision');
      await page.getByRole('button', { name: /In Atlas/ }).waitFor();
      await page.getByText('Filter questions', { exact: false }).click();
      await page.getByLabel('Topic', { exact: true }).fill('missing');
      await page.getByText('No questions match your filters.', { exact: false }).waitFor();
      await page.getByRole('button', { name: 'Clear filters', exact: true }).click();
      await page.getByRole('button', { name: /In Atlas/ }).waitFor();
      await page.goto(base + `/sessions/${session.id}/report`);
      await page.getByRole('heading', { name: session.display_title, exact: true }).waitFor();
      await page.getByRole('button', { name: 'Overview', exact: true }).click();
      await page.goBack();
      await page.getByRole('heading', { name: session.display_title, exact: true }).waitFor();
      await page.getByRole('button', { name: 'Sign out', exact: true }).click();
      await page.getByRole('heading', { name: 'Create your workspace', exact: true }).waitFor();
      await page.screenshot({ path: `${output}/after-auth-${width}.png`, fullPage: true });
      if (width === 1440) {
        await page.setViewportSize({ width: 720, height: 960 });
        await page.goto(base + '/progress');
        await page.getByRole('heading', { name: 'Progress across sessions', exact: true }).waitFor();
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
        results.push({ name: 'effective-200-percent-reflow', width: 720, overflow: false });
      }
    }
    await context.close();
  }
  await writeFile(`${output}/${process.argv.includes('--baseline') ? 'before' : 'after'}-results.json`, JSON.stringify({ scope: 'Synthetic API fixtures in actual Chromium; not hosted-model evidence', results }, null, 2));
  console.log(JSON.stringify(results));
} finally { await browser.close(); }
