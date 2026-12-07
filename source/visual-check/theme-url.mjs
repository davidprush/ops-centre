// Ops Centre 0.14.1 (item 12, the exact report): open with ?theme=slate, switch to HUDdy, then interact. The address must
// stop carrying the theme (boot.js saves the explicit choice and replaceState()s it away; the switch never writes it back),
// so the saved HUDdy is never overridden by a stale ?theme=slate. Checks theme, saved choice and address after every step.
// Usage: node theme-url.mjs <base-url> <chrome-exe> [out.json]. Exit 1 on any failure.
import { chromium } from 'playwright';
import { writeFileSync } from 'node:fs';

const [base, exe, out] = process.argv.slice(2);
const fails = [];
let checks = 0;
const b = await chromium.launch({ executablePath: exe, args: ['--no-sandbox'] });
const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
const p = await ctx.newPage();
async function expect(want, where) {
  checks++;
  const s = await p.evaluate(() => ({ t: document.documentElement.getAttribute('data-theme'), saved: localStorage.getItem('ops-web-theme'), url: location.href }));
  const bad = [];
  if (s.t !== want) bad.push('theme ' + s.t);
  if (s.saved !== want) bad.push('saved ' + s.saved);
  if (/[?&]theme=/.test(s.url)) bad.push('theme in the address');
  if (bad.length) fails.push(where + ': want ' + want + ', ' + bad.join(', '));
}
const settle = async () => { try { await p.waitForLoadState('load', { timeout: 5000 }); } catch (e) { /* no navigation */ } await p.waitForTimeout(250); };
await p.goto(base + '/?theme=slate'); await settle();
await expect('slate', 'opened with ?theme=slate');
await p.locator('[data-theme-set="huddy"]').first().click(); await settle();
await expect('huddy', 'switched to HUDdy');
for (const sel of ['.card[data-host]', 'a.filter', '.mrow[data-select]', 'tr[data-krow]', 'a[href^="?"]:not([data-theme-set])']) {
  const n = Math.min(3, await p.locator(sel).count());
  for (let i = 0; i < n; i++) {
    const el = p.locator(sel).nth(i);
    if (!(await el.isVisible().catch(() => false))) continue;
    try { await el.click({ timeout: 2000 }); } catch (e) { continue; }
    await settle();
    if (!p.url().startsWith(base)) { await p.goto(base + '/'); await settle(); }
    await expect('huddy', 'after clicking ' + sel + ' #' + i);
  }
}
await p.reload(); await settle();
await expect('huddy', 'reload');
const p2 = await ctx.newPage(); await p2.goto(base + '/'); await p2.waitForTimeout(300);
const t2 = await p2.evaluate(() => document.documentElement.getAttribute('data-theme'));
checks++; if (t2 !== 'huddy') fails.push('relaunch (new page, same profile): theme ' + t2);
await b.close();
if (out) writeFileSync(out, JSON.stringify({ checks, failures: fails }, null, 1));
console.log('theme-url: ' + checks + ' checks, ' + fails.length + ' failures');
for (const f of fails.slice(0, 20)) console.log('FAIL ' + f);
process.exit(fails.length ? 1 : 0);
