// Ops Centre 0.14.1 (item 15): pressing and releasing a role chip (the NuzeHub server / ops collector status lines, and every
// other movable role) must not throw. Headless Chromium; fails on any page error or console error, and checks the page is
// left as it was (no ghost left behind, the chip back in place). Also drags a movable role onto another machine.
// Usage: node role-click.mjs <base-url> <chrome-exe> [out.json]. Exit 1 on any failure.
import { chromium } from 'playwright';
import { writeFileSync } from 'node:fs';

const [base, exe, out] = process.argv.slice(2);
const errs = [], fails = [];
let clicked = 0;
const names = [];
const b = await chromium.launch({ executablePath: exe, args: ['--no-sandbox'] });
const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
p.on('pageerror', (e) => errs.push('pageerror ' + e.message));
// a plan the server refuses (HTTP 409 for a move that is not allowed) is an answer, not a script error
p.on('console', (m) => { if (m.type() === 'error' && !m.text().startsWith('Failed to load resource')) errs.push('console ' + m.text()); });
await p.goto(base + '/'); await p.waitForTimeout(500);
const chips = p.locator('.role[data-role]');
const n = await chips.count();
for (let i = 0; i < n; i++) {
  const c = chips.nth(i);
  if (!(await c.isVisible().catch(() => false))) continue;
  const label = (await c.innerText()).trim();
  const bb = await c.boundingBox();
  await p.mouse.move(bb.x + bb.width / 2, bb.y + bb.height / 2); await p.mouse.down(); await p.mouse.up();
  await p.waitForTimeout(120);
  clicked++; names.push(label);
  const left = await p.evaluate(() => document.querySelectorAll('.drag-ghost, .role.ghost, .drop-target').length);
  if (left) fails.push(label + ': ' + left + ' drag leftovers');
  const after = await c.boundingBox();
  if (!after || Math.abs(after.x - bb.x) > 1 || Math.abs(after.y - bb.y) > 1) fails.push(label + ': chip moved');
}
// a real drag onto another machine must run to the end without a page error (it plans the move)
const first = p.locator(".role[data-role][data-movable='true']").first();
const other = p.locator(".card[data-drop='true']").nth(1);
if ((await first.count()) && (await other.count())) {
  const a = await first.boundingBox(), t = await other.boundingBox();
  await p.mouse.move(a.x + a.width / 2, a.y + a.height / 2); await p.mouse.down();
  await p.mouse.move(t.x + t.width / 2, t.y + t.height / 2, { steps: 6 }); await p.mouse.up();
  await p.waitForTimeout(300);
}
await b.close();
for (const want of ['NuzeHub server', 'ops collector']) if (!names.some((x) => x.includes(want))) fails.push('no visible ' + want + ' line was pressed');
for (const e of errs) fails.push(e);
if (out) writeFileSync(out, JSON.stringify({ clicked, errors: errs, failures: fails }, null, 1));
console.log('role-click: ' + clicked + ' chips pressed, ' + errs.length + ' errors, ' + fails.length + ' failures');
for (const f of fails.slice(0, 20)) console.log('FAIL ' + f);
process.exit(fails.length ? 1 : 0);
