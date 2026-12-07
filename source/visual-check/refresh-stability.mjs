// Ops Centre 0.14.2 (item 16): refresh stability. Opens the page, then reloads it N times and lets the quiet refresh tick
// T times after each load, sampling every painted frame from the first one (a rAF + message-channel hop lands after
// the paint). Per frame: each fleet card's box and body (metric rows with a value, roles, drives, apps, launcher row)
// and the box of every page section. Only frames that differ from the one before are kept.
// Usage: node refresh-stability.mjs <url> <chromium|webkit> <chrome-exe|-> <WxH> <huddy|slate> <reloads> <ticks> <out.json>
import { chromium, webkit } from 'playwright';
import { writeFileSync } from 'node:fs';

const [url, bname, exe, size, theme, reloads, ticks, out] = process.argv.slice(2);
const [W, H] = size.split('x').map(Number);
const INIT = `(() => {
  try { localStorage.setItem('ops-web-theme', ${JSON.stringify(theme)}); } catch (e) {}
  const S = window.__rs = { frames: [], n: 0, cls: 0, shifts: 0, ticks: 0, last: '' };
  try { new PerformanceObserver(l => l.getEntries().forEach(e => { if (!e.hadRecentInput) { S.cls += e.value; S.shifts++; } })).observe({ type: 'layout-shift', buffered: true }); } catch (e) {}
  const R = el => { const r = el.getBoundingClientRect(); return [Math.round(r.x), Math.round(r.y + scrollY), Math.round(r.width), Math.round(r.height)]; };
  function snap() {
    const cards = document.querySelectorAll('.fleet .cards .card');
    if (!cards.length) return;
    S.n++;
    const c = {}, s = {};
    cards.forEach(el => {
      const vals = [...el.querySelectorAll(':scope > .metrics > *, :scope > .mts > *')].filter(m => !/^\\s*\\u2014\\s*$/.test((m.querySelector('.mval, .mv') || {}).textContent || '\\u2014')).length;
      c[el.id] = R(el).concat([vals, el.querySelectorAll(':scope > .roles > *').length, el.querySelectorAll('.drive-pill, .dpl').length,
        el.querySelectorAll('.apps .app').length, el.querySelector('.launch-row') ? 1 : 0]);
    });
    document.querySelectorAll('#ops-root > *, .fleet > *, .fleet .flm > *, .fleet .fleet-main > *').forEach((el, i) => {
      s[(el.id || String(el.className).split(' ')[0] || el.tagName) + '#' + i] = R(el);
    });
    const sig = JSON.stringify([c, s]);
    if (sig === S.last) return;
    S.last = sig;
    S.frames.push({ t: Math.round(performance.now()), k: S.ticks, c: c, s: s });
  }
  const mc = new MessageChannel();
  mc.port1.onmessage = () => { try { snap(); } catch (e) {} };
  function loop() { mc.port2.postMessage(0); requestAnimationFrame(loop); }
  requestAnimationFrame(loop);
  document.addEventListener('DOMContentLoaded', () => {
    const root = document.getElementById('ops-root');
    if (root) new MutationObserver(() => { S.ticks++; }).observe(root, { childList: true });
  });
})();`;
const b = await (bname === 'webkit' ? webkit : chromium).launch(bname === 'webkit' ? {} : { executablePath: exe, args: ['--no-sandbox'] });
const ctx = await b.newContext({ viewport: { width: W, height: H } });
await ctx.addInitScript(INIT);
const p = await ctx.newPage();
const runs = [];
for (let i = 0; i <= Number(reloads); i++) {
  if (i === 0) { await p.goto(url, { waitUntil: 'commit' }); } else { await p.reload({ waitUntil: 'commit' }); }
  await p.waitForFunction(n => window.__rs && window.__rs.ticks >= n, Number(ticks), { timeout: 90000, polling: 100 }).catch(() => {});
  await p.waitForTimeout(150);
  const d = await p.evaluate(() => ({ frames: window.__rs.frames, n: window.__rs.n, cls: window.__rs.cls, shifts: window.__rs.shifts, ticks: window.__rs.ticks }));
  if (i > 0) { runs.push(d); }  // load 0 opens the page; the N reloads are what is measured
}
await b.close();
writeFileSync(out, JSON.stringify({ browser: bname, size, theme, runs }));
