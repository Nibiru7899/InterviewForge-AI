// Browser-only synthetic fixtures. No requests reach the candidate database.
import { createRequire } from 'node:module';
import { mkdir, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
const require = createRequire(import.meta.url);
const { chromium } = require('C:/Users/SAI KRISHNA/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const stage = process.argv[2] ?? 'before';
const interactionOnly = process.argv.includes('--interactions-only');
const liveOnly = process.argv.includes('--live-only');
const out = fileURLToPath(new URL('../../docs/verification/interface-density/', import.meta.url));
await mkdir(out, { recursive: true });
const resume = { id: 'resume-demo', original_filename: 'engineering-resume.pdf', is_confirmed: true, redacted_text: 'Software engineer with experience building APIs and machine learning systems.' };
const projects = [{ id: 'atlas', name: 'Atlas API', description: 'Built a FastAPI service for document indexing. Implemented versioned API contracts, PostgreSQL queries and integration tests. Deployed the service with Docker.', technologies: ['Python', 'FastAPI', 'PostgreSQL', 'Docker'], contribution: 'Designed the API and wrote integration tests.', architecture: 'FastAPI service with PostgreSQL persistence.', outcomes: [], metrics: [], uncertainties: [], source_span_ids: ['project-block'], is_confirmed: true }];
const roles = ['Backend Engineer', 'AI / ML Engineer', 'DevOps / Cloud / SRE Engineer'].map((name, i) => ({ id: `role-${i}`, name, version: 'v2.0', competencies: Array.from({ length: 8 }, (_, n) => ({ id: `competency-${n}`, name: `Competency ${n}` })) }));
const sessions = Array.from({ length: 12 }, (_, i) => ({ id: `session-${i}`, display_title: i % 3 === 1 ? 'Atlas API' : roles[i % 3].name, role_id: roles[i % 3].id, role_name: roles[i % 3].name, role_version: 'v2.0', mode: i % 3 === 1 ? 'project_deep_dive' : 'adaptive_role', status: i === 0 ? 'active' : i === 1 ? 'paused' : 'completed', competency_count: 8, created_at: new Date(Date.UTC(2026, 9, 14 - i, 9)).toISOString() }));
const blocks = [
  { id: 'summary', kind: 'SUMMARY', page: 1, text: 'Software engineer\nExperience building reliable APIs and applied machine learning systems.' },
  { id: 'skills-block', kind: 'SKILLS', page: 1, text: 'Skills\nPython, TypeScript, FastAPI, PostgreSQL, Docker, PyTorch, Git and Linux.' },
  { id: 'project-block', kind: 'PROJECTS', page: 1, text: 'Atlas API\nBuilt a FastAPI service for document indexing. Implemented versioned API contracts, PostgreSQL queries and integration tests. Deployed the service with Docker.' },
  { id: 'experience-block', kind: 'EXPERIENCE', page: 1, text: 'Engineering internship\nImplemented API endpoints and regression tests. Reviewed database queries with the engineering team.' },
  { id: 'education-block', kind: 'EDUCATION', page: 1, text: 'Education\nB.Tech in Computer Science, 2023–2027.' },
];
const items = ['Python', 'TypeScript', 'FastAPI', 'PostgreSQL', 'Docker', 'PyTorch', 'Git', 'Linux'].map((name, i) => ({ id: `skill-${i}`, displayed_name: name, normalized_name: name.toLowerCase(), raw_text: name, canonical_id: null, category: 'SKILLS', source_type: 'RESUME_EXTRACTED', source_span_ids: ['skills-block'], explicitly_listed: true, project_derived: false, confidence: 1, confirmed: i < 5 }));
const structure = { resume_id: resume.id, source_version: 'version-demo', revision: 1, items, blocks, warnings: [] };
const live = { session_id: 'session-0', role_name: roles[0].name, status: 'active', question_number: 3, question_budget: 12, elapsed_seconds: 420, time_budget_seconds: 2700, can_resume: false, stopping_reason: null, generation_state: 'fresh', turn: { id: 'turn-demo', sequence: 3, category: 'API design', question: 'Your API needs to support a breaking schema change while existing clients continue to work. How would you design the migration, validate compatibility, and decide when to retire the old version?' } };
const revision = [{ turn_id: 'turn-demo', session_id: 'session-2', display_title: roles[0].name, question: live.turn.question, topic: 'API design', asked_at: sessions[2].created_at, bookmarked: false, can_practice: true, answer: 'Introduce a versioned endpoint and test existing consumers before the migration.', feedback: ['Versioned endpoint and consumer tests were identified.'], attempts: [], evaluation_status: 'evaluated' }];
const progress = items.slice(0, 5).map((item, i) => ({ role_id: 'role-0', competency_id: item.id, competency_name: ['API design', 'Data modeling', 'Testing', 'Reliability', 'Security'][i], status: i < 2 ? 'strong_evidence' : 'insufficient_evidence', evidence_sessions: i < 2 ? 3 : 1 }));
const report = { session_id: 'session-2', display_title: roles[0].name, mode: 'adaptive_role', report_version: 'current', competencies: progress.map((p) => ({ ...p, name: p.competency_name, evidence_count: 2, independent_evidence_count: 1, evidence_summary: ['Identified a versioned endpoint and compatibility tests.'], misconceptions: [], next_practice: 'Explain how to validate the migration.', assessment_basis: 'Based on submitted answer evidence.' })), skill_gaps: [], coverage_limitations: [{ competency_id: 'security', name: 'Security', reason: 'More independent evidence is needed.' }], narrative: 'Your answers described API compatibility and testing. More evidence is needed for remaining areas.', scoring: { overall_score: 65, coverage_percent: 40, confidence_percent: 55, assessed_area_count: 2, total_area_count: 5, label: 'Selective evidence', basis: 'Based only on assessed areas; this is not overall role readiness.', is_provisional: true } };
const responses = { '/api/auth/me': { id: 'demo', email: 'preview@example.com' }, '/api/roles': roles, '/api/resumes': [resume], '/api/sessions': sessions, '/api/consent': { hosted_processing: true, long_term_memory: true, revision: 1 }, '/api/resumes/resume-demo/projects': projects, '/api/resumes/resume-demo/structure': structure, '/api/sessions/session-0/live': live, '/api/sessions/session-0/operations/current': null, '/api/progress': progress, '/api/revision/questions': revision, '/api/revision/questions/turn-demo': revision[0], '/api/sessions/session-2/report': report };
const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
const context = await browser.newContext();
await context.addInitScript(() => { localStorage.setItem('interviewforge_token', 'synthetic-preview'); if (!sessionStorage.getItem('interviewforge:draft:session-0')) sessionStorage.setItem('interviewforge:draft:session-0', 'I would introduce a versioned endpoint and keep the existing contract stable. First, I would inventory consumers and add contract tests for both versions.\n\nThen I would roll out the new version behind a feature flag, monitor error rates, and publish a deprecation window.'); });
const page = await context.newPage();
await page.route('**/api/**', async route => {
  const request = route.request();
  if (request.method() !== 'GET') throw new Error(`Unexpected mutation: ${request.method()} ${request.url()}`);
  const path = new URL(request.url()).pathname;
  if (!(path in responses)) throw new Error(`Missing fixture: ${path}`);
  await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(responses[path]) });
});
const metrics = [];
const routes = { overview: '/', resume: '/resume', live: '/sessions/session-0', setup: '/assessments/new', report: '/sessions/session-2/report', progress: '/progress', revision: '/revision', privacy: '/settings/privacy' };
for (const [name, path] of interactionOnly ? [] : Object.entries(routes)) {
  if (liveOnly && name !== 'live') continue;
  for (const [width, height] of [[1440, 900], [1920, 1080], ...(stage === 'after' ? [[390, 844]] : [])]) {
    await page.setViewportSize({ width, height });
    await page.goto(`http://127.0.0.1:5173${path}`);
    await page.waitForLoadState('networkidle');
    await page.evaluate(() => document.fonts.ready);
    if (name === 'resume') await page.getByRole('button', { name: 'Save review', exact: true }).waitFor();
    if (name === 'live') await page.getByLabel('Your answer', { exact: true }).waitFor();
    if (name === 'revision' && stage === 'after') { await page.getByRole('button', { name: /Your API needs/ }).click(); }
    await page.screenshot({ path: `${out}/${stage}-${name}-${width}x${height}.png` });
    metrics.push(await page.evaluate(({ name, width, height }) => {
      const bottom = el => el.getBoundingClientRect().bottom <= innerHeight && el.getBoundingClientRect().top >= 0;
      const visible = el => el.getBoundingClientRect().height > 0 && bottom(el);
      return { name, width, height, scrollHeight: document.documentElement.scrollHeight, overflow: document.documentElement.scrollWidth > innerWidth, visibleHistoryRows: [...document.querySelectorAll('.history-row')].filter(visible).length, answerVisible: !!document.querySelector('#interview-answer') && bottom(document.querySelector('#interview-answer')), submitVisible: [...document.querySelectorAll('button')].filter(el => el.textContent === 'Submit answer' && visible(el)).length > 0, sidebarWidth: document.querySelector('.sidebar')?.getBoundingClientRect().width, bodyFont: getComputedStyle(document.body).fontSize };
    }, { name, width, height }));
  }
}
if (stage === 'after') {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('http://127.0.0.1:5173/');
  await page.getByLabel('Search interview history').fill('Atlas');
  if (await page.locator('.history-row').count() !== 4) throw new Error('History search failed');
  await page.getByRole('button', { name: /Commands/ }).focus();
  await page.keyboard.press('Control+k');
  await page.keyboard.press('Escape');
  if (!(await page.getByRole('button', { name: /Commands/ }).evaluate(el => el === document.activeElement))) throw new Error('Command focus restoration failed');
  await page.keyboard.press('Control+k');
  await page.getByRole('combobox', { name: 'Find a page' }).fill('Resume');
  await page.keyboard.press('Enter');
  await page.getByRole('button', { name: 'Skills', exact: true }).click();
  await page.getByRole('button', { name: 'Source', exact: true }).first().click();
  await page.getByRole('heading', { name: 'Python · source' }).waitFor();
  await page.getByRole('button', { name: 'Close source' }).click();
  await page.getByRole('button', { name: 'New assessment', exact: true }).click();
  await page.getByRole('button', { name: /Backend Engineer.*competencies/ }).click();
  if (!(await page.getByRole('button', { name: 'Create session' }).isEnabled())) throw new Error('Setup selection failed');
  await page.goto('http://127.0.0.1:5173/sessions/session-0');
  await page.getByLabel('Your answer', { exact: true }).fill('Restored draft check');
  await page.reload();
  if (await page.getByLabel('Your answer', { exact: true }).inputValue() !== 'Restored draft check') throw new Error('Draft recovery failed');
  await page.evaluate(() => document.documentElement.style.fontSize = '200%');
  if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)) throw new Error('Text resizing causes horizontal overflow');
}
if (!interactionOnly && !liveOnly) await writeFile(`${out}/${stage}-metrics.json`, JSON.stringify(metrics, null, 2));
console.log(interactionOnly ? 'History search, command keyboard navigation and focus restoration, source inspector, setup selection, draft recovery and 200% live text resizing passed.' : JSON.stringify(metrics));
await browser.close();

