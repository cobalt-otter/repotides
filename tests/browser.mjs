// npm ci --ignore-scripts && npx playwright install chromium
import { chromium } from 'playwright';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync, writeFileSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';

const dir = mkdtempSync(join(tmpdir(), 'repotides-ui-'));
const errors = [],
  requests = [];
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 1400, height: 1040 }, offline: true });
  page.setDefaultTimeout(4000);
  page.on('pageerror', (error) => errors.push(error));
  page.on('console', (msg) => {
    if (msg.type() === 'error') errors.push(msg.text());
  });
  page.on('request', (req) => {
    if (!req.url().startsWith('file:')) requests.push(req.url());
  });
  const run = (...args) =>
    execFileSync(process.env.PYTHON || 'python3', ['-m', 'repotides', ...args]);
  const cleanEnv = Object.fromEntries(
    Object.entries(process.env).filter(([k]) => !k.startsWith('GIT_')),
  );
  const git = (...args) =>
    execFileSync(
      'git',
      ['-C', dir, '-c', 'user.name=Test', '-c', 'user.email=t@example.invalid', ...args],
      { env: { ...cleanEnv, GIT_CONFIG_GLOBAL: '/dev/null', GIT_CONFIG_NOSYSTEM: '1' } },
    );
  const open = (name) => page.goto(pathToFileURL(join(dir, name)).href);
  const click = (name) => page.getByRole('button', { name, exact: true }).first().click();
  const closes = () => page.keyboard.press('Escape');
  const text = (selector) => page.locator(selector).first().innerText();
  const noOverflow = async () =>
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
      true,
    );
  run('demo', '-o', join(dir, 'demo.html'));
  await open('demo.html');
  const embedded = JSON.parse(await page.locator('#history').textContent());
  assert.match(await text('h1'), /Repository pulse/);
  const sourceLink = page.getByRole('link', { name: /GitHub/ });
  assert.equal(await sourceLink.count(), 1, 'The sample should link to setup instructions');
  assert.equal(await sourceLink.getAttribute('href'), 'https://github.com/cobalt-otter/repotides');
  assert.ok((await page.locator('#plot path').count()) >= 5);
  await noOverflow();
  const alignedTicks = () =>
    page
      .locator('#axis span')
      .evaluateAll((nodes) => nodes.every((node) => node.offsetHeight <= 18));
  assert.ok(await alignedTicks(), 'Timeline labels must fit on a single line');
  await page.locator('#plot').focus();
  await page.keyboard.press('ArrowRight');
  assert.equal(await page.locator('#plot').getAttribute('aria-valuenow'), '2');
  await page.keyboard.press('Enter');
  assert.ok(Number(await text('#count')) < 100);
  await click('All');
  await click('Next page');
  assert.match(await text('#results'), /^9/);
  await click('Previous page');
  const file = await page.locator('#detail').getAttribute('data-path');
  assert.ok(file);
  const link = page.locator('#related button').first();
  const pair = await link.getAttribute('data-pair');
  await link.click();
  const evidence = embedded.commits.filter(
    (c) =>
      c.changes.length <= embedded.bulkLimit &&
      [file, pair].every((p) => c.changes.some((x) => x.path === p)),
  );
  assert.ok(evidence.length >= 2);
  assert.match(await text('dialog[open]'), new RegExp(evidence[0].id.slice(0, 8)));
  await page.locator('dialog[open] details').first().locator('summary').click();
  await page.locator('dialog[open] .evidence code').first().waitFor();
  assert.match(await text('dialog[open]'), new RegExp(evidence[0].id));
  await closes();
  await click('Churn');
  await page.locator('#sort').selectOption('churn');
  const cells = await page.locator('.row .churn').allTextContents();
  const parsed = cells.map((s) => Number(s.replaceAll(',', '')));
  assert.deepEqual(
    parsed,
    [...parsed].sort((a, b) => b - a),
  );
  const before = Number((await text('#count')).replaceAll(',', ''));
  await click('30d');
  assert.ok(Number((await text('#count')).replaceAll(',', '')) < before);
  await click('All');
  await click('Folders');
  await page.locator('#rows button').first().click();
  assert.match(await text('#scope'), /\//);
  await click('All paths');
  await click('People');
  await page.locator('#rows button').first().click();
  await page.locator('dialog[open]').waitFor();
  await closes();
  await click('Files');
  await page.getByRole('searchbox').fill('no such path');
  assert.match(await text('#rows'), /No matches/);
  await page.getByRole('searchbox').fill('router.ts');
  assert.match(await text('#rows'), /router\.ts/);
  await page.locator('#rows button').first().click();
  assert.match(await text('#detail'), /router\.ts/);
  await click('How it works');
  assert.match(await text('dialog[open]'), /Jaccard/);
  await closes();
  const download = page.waitForEvent('download');
  await click('Export JSON');
  const data = JSON.parse(readFileSync(await (await download).path()));
  assert.equal(data.head, embedded.head);
  await page.setViewportSize({ width: 370, height: 810 });
  await noOverflow();
  assert.ok(await alignedTicks());
  await click('Custom dates');
  await page.locator('#from').fill('2026-03-10');
  await page.locator('#to').fill('2026-03-20');
  await click('Apply dates');
  assert.ok(Number(await text('#count')) < before);
  await noOverflow();

  git('init', '-q', '-b', 'main');
  run('report', dir, '-o', join(dir, 'empty.html'));
  await open('empty.html');
  assert.match(await text('main'), /No commits/);
  assert.equal(await page.locator('a[href^="https:"]').count(), 0, 'Private reports stay local');
  const odd = '<img onerror=alert(1)>\n\t&' + 'q'.repeat(165);
  writeFileSync(join(dir, odd), 'content');
  git('add', '--', odd);
  git('commit', '-qm', '</script><img src="https://example.invalid" onerror="window.pwned=1">');
  run('report', dir, '-o', join(dir, 'hostile.html'));
  await open('hostile.html');
  await noOverflow();
  assert.ok((await text('#detail')).includes('<img'));
  await click('View commits');
  assert.ok((await text('dialog[open]')).includes('</script>'));
  assert.equal(await page.locator('img').count(), 0);
  await noOverflow();
  await closes();
  await page.setViewportSize({ width: 1360, height: 950 });
  for (let i = 0; i < 9; i++) {
    const paths = ['strong'];
    if (i < 3) paths.push('source');
    if ([0, 1, 3, 4].includes(i)) paths.push('weak');
    if (i < 2) paths.push('odd\nline', 'odd\\nline', 'Ｚ', '🦊');
    for (const path of paths) writeFileSync(join(dir, path), String(i));
    git('add', '--', ...paths);
    git('commit', '-qm', 'Shared change ' + i);
  }
  run('report', dir, '-o', join(dir, 'ties.html'));
  await open('ties.html');
  await page.getByRole('searchbox').fill('source');
  await page.locator('#rows button').first().click();
  await page.locator('#related .link').click();
  const labels = await page.locator('#related .pair strong').allTextContents();
  assert.ok(labels.includes('odd\\nline') && labels.includes('odd\\\\nline'));
  assert.ok(labels.indexOf('Ｚ') < labels.indexOf('🦊'));
  assert.ok(labels.indexOf('strong') < labels.indexOf('weak'));
  for (let i = 0; i < 16; i++) {
    const names = i < 2 ? ['ratio-sample', 'companion'] : ['ratio-sample'];
    for (const name of names) writeFileSync(join(dir, name), String(i));
    git('add', '--', ...names);
    git('commit', '-qm', 'Ratio ' + i);
  }
  run('report', dir, '-o', join(dir, 'ratio.html'));
  await open('ratio.html');
  await page.getByRole('searchbox').fill('ratio-sample');
  await page.locator('#rows button').first().click();
  await page.locator('#related button').first().click();
  assert.match(await text('dialog[open]'), /13%.*Pair score 0\.063/);
  assert.deepEqual(requests, []);
  assert.deepEqual(errors, []);
  console.log(
    'PASS · offline demo, evidence, filters, navigation, export, mobile, empty and hostile histories',
  );
} finally {
  await browser.close();
  rmSync(dir, { recursive: true, force: true });
}
