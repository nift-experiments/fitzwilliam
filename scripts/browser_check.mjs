#!/usr/bin/env node
import { chromium } from 'playwright';
import fs from 'node:fs';
const base = process.argv[2] || 'http://127.0.0.1:8080';
const out = process.argv[3] || 'investigation/browser-check.json';
const shotDir = process.argv[4] || 'investigation/screenshots';
fs.mkdirSync(shotDir, { recursive: true });
const routes = ['/', '/search', '/api', '/id/object/10', '/id/agent/agent-178634', '/id/exhibition/', '/id/publication/', '/id/terminology/', '/id/departments', '/id/places/', '/id/periods/'];
const browser = await chromium.launch({ headless: true, args: ['--no-sandbox'] });
const report = { base, checked: [], errors: [], console_errors: [], page_errors: [], request_failures: [], remote_requests: [], screenshots: [], search: {}, listing: {} };
async function checkPage(page, route, label, viewport) {
  const resp = await page.goto(base + route, { waitUntil: 'networkidle' });
  const info = await page.evaluate(() => ({
    title: document.title, h1: document.querySelector('h1')?.textContent?.trim() || '',
    lang: document.documentElement.lang, canonical: document.querySelector('link[rel=canonical]')?.getAttribute('href') || '',
    viewport: !!document.querySelector('meta[name=viewport]'), width: document.documentElement.scrollWidth,
    overflow: document.documentElement.scrollWidth > window.innerWidth + 2,
  }));
  const rec = { route, label, viewport, status: resp?.status(), ...info };
  report.checked.push(rec);
  if (!resp || resp.status() !== 200) report.errors.push({ route, label, error: 'HTTP ' + resp?.status() });
  if (!info.h1) report.errors.push({ route, label, error: 'missing h1' });
  if (!info.title) report.errors.push({ route, label, error: 'missing title' });
  if (info.lang !== 'en') report.errors.push({ route, label, error: 'bad lang' });
  if (!info.viewport) report.errors.push({ route, label, error: 'missing viewport' });
  if (info.overflow) report.errors.push({ route, label, error: 'horizontal overflow', width: info.width });
  return rec;
}
for (const [label, viewport] of [['desktop', { width: 1280, height: 900 }], ['mobile', { width: 390, height: 844 }]]) {
  const context = await browser.newContext({ viewport });
  const page = await context.newPage();
  page.on('console', m => { if (m.type() === 'error') report.console_errors.push({ label, text: m.text() }); });
  page.on('pageerror', e => report.page_errors.push({ label, text: String(e) }));
  page.on('requestfailed', r => report.request_failures.push({ label, url: r.url(), error: r.failure()?.errorText }));
  page.on('request', r => { const u = new URL(r.url()); if (u.origin !== new URL(base).origin) report.remote_requests.push({ label, url: r.url() }); });
  for (const route of routes) {
    try { await checkPage(page, route, label, viewport); } catch (e) { report.errors.push({ route, label, error: String(e) }); }
  }
  // search
  try {
    await page.goto(base + '/search?q=portrait', { waitUntil: 'networkidle' });
    await page.waitForFunction(() => { const s = document.getElementById('search-status'); return s && /result/.test(s.textContent); }, null, { timeout: 30000 });
    const status = await page.locator('#search-status').textContent();
    const count = await page.locator('#results li').count();
    const first = await page.locator('#results li a').first().textContent().catch(() => '');
    report.search[label] = { status, count, first };
    if (!count) report.errors.push({ route: '/search?q=portrait', label, error: 'search returned no results' });
    if (!/Page 1 of/.test(await page.locator('#pagination').textContent())) report.errors.push({ route: '/search?q=portrait', label, error: 'pagination not rendered' });
    await page.screenshot({ path: `${shotDir}/search-${label}.png`, fullPage: true });
    report.screenshots.push(`search-${label}.png`);
  } catch (e) { report.errors.push({ route: '/search', label, error: 'search: ' + String(e) }); }
  // listing pagination
  try {
    await page.goto(base + '/id/agent/', { waitUntil: 'networkidle' });
    await page.waitForFunction(() => { const s = document.getElementById('listing-status'); return s && /showing/.test(s.textContent); }, null, { timeout: 30000 });
    const status = await page.locator('#listing-status').textContent();
    const count = await page.locator('#listing-items li').count();
    const next = page.locator('#listing-pagination button', { hasText: 'Next' });
    const hasNext = await next.isEnabled().catch(() => false);
    if (hasNext) { await next.click(); await page.waitForTimeout(250); }
    const status2 = await page.locator('#listing-status').textContent();
    report.listing[label] = { status, count, hasNext, afterNext: status2 };
    if (!count) report.errors.push({ route: '/id/agent/', label, error: 'listing empty' });
  } catch (e) { report.errors.push({ route: '/id/agent/', label, error: 'listing: ' + String(e) }); }
  await page.goto(base + '/id/object/10', { waitUntil: 'networkidle' }).catch(() => {});
  await page.screenshot({ path: `${shotDir}/object-${label}.png`, fullPage: true });
  report.screenshots.push(`object-${label}.png`);
  await context.close();
}
await browser.close();
report.ok = report.errors.length === 0 && report.console_errors.length === 0 && report.page_errors.length === 0 && report.request_failures.length === 0 && report.remote_requests.length === 0;
fs.writeFileSync(out, JSON.stringify(report, null, 2) + '\n');
console.log(JSON.stringify({ ok: report.ok, pages: report.checked.length, errors: report.errors.slice(0, 5), console_errors: report.console_errors.slice(0, 3), remote_requests: report.remote_requests.slice(0, 3), search: report.search, listing: report.listing }, null, 2));
process.exit(report.ok ? 0 : 1);
