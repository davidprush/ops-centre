// Ops Centre 0.14.1 (item 12): the theme stays where it was put. Headless Chromium, a fresh profile per start theme.
// For each start theme (HUDdy, Slate): open the page the way Ops.app does (an explicit ?theme=), switch away and back
// with the page's own switch, then click every interactive control (cards, roles, machine rows, Keys / Research /
// Deploy rows, filters, buttons, inputs, the theme switch itself, the Grok Bot window link) and check after EVERY
// click that the theme, the saved choice, the switch's current mark and the address all agree with the choice; then a
// reload and a new page (a relaunch of the same profile). Ops.app is simulated: window.webkit.messageHandlers.opsTheme
// records what the page tells the app, and window.opsSetTheme is how the app's View > Theme pushes a choice.
// Usage: node theme-click.mjs <base-url> <chrome-exe> [out.json] [maxPerKind]. Exit 1 on any failure.
import { chromium } from "playwright";
import { writeFileSync } from "node:fs";

const [base, exe, out, maxArg] = process.argv.slice(2);
const MAX = Number(maxArg || 4);
const KINDS = [".card[data-host]", ".role[data-role]", ".mrow[data-select]", "tr[data-krow]", "tr[data-rrow]",
  "tr[data-drow]", "a.filter", "button:not([disabled])", "input", "[data-theme-set][aria-current]", "a.gentry",
  "a[href^='?']:not([data-theme-set])"];
const fails = [];
let checks = 0, clicks = 0;
const other = (t) => (t === "huddy" ? "slate" : "huddy");

async function state(p) {
  return p.evaluate(() => ({
    theme: document.documentElement.getAttribute("data-theme"),
    saved: (() => { try { return localStorage.getItem("ops-web-theme"); } catch (e) { return null; } })(),
    current: (document.querySelector("[data-theme-set][aria-current]") || { getAttribute: () => null }).getAttribute("data-theme-set"),
    url: location.href,
    told: (() => { try { return JSON.parse(sessionStorage.getItem("__told") || "[]"); } catch (e) { return []; } })(),
  }));
}

async function expect(p, want, where, toldToo) {
  checks++;
  const s = await state(p);
  const bad = [];
  if (s.theme !== want) bad.push(`theme ${s.theme}`);
  if (s.saved !== want) bad.push(`saved ${s.saved}`);
  if (s.current !== want) bad.push(`switch ${s.current}`);
  if (/[?&]theme=/.test(s.url)) bad.push("theme in the address");
  if (toldToo && s.told[s.told.length - 1] !== want) bad.push(`Ops.app told ${s.told[s.told.length - 1]}`);
  if (bad.length) fails.push(`${where}: want ${want}, ${bad.join(", ")}`);
}

async function settle(p) {
  try { await p.waitForLoadState("load", { timeout: 5000 }); } catch (e) { /* no navigation */ }
  await p.waitForTimeout(250);
}

async function clickAll(ctx, p, want, label) {
  for (const kind of KINDS) {
    const n = Math.min(MAX, await p.locator(kind).count());
    for (let i = 0; i < n; i++) {
      const el = p.locator(kind).nth(i);
      if (!(await el.isVisible().catch(() => false))) continue;
      const popup = kind === "a.gentry" ? ctx.waitForEvent("page", { timeout: 3000 }).catch(() => null) : null;
      try { await el.click({ timeout: 2000, noWaitAfter: false }); clicks++; } catch (e) { continue; }
      await settle(p);
      if (p.url().startsWith("http") === false || !p.url().startsWith(base)) { await p.goto(base + "/"); await settle(p); }
      await expect(p, want, `${label} after clicking ${kind} #${i}`);
      if (popup) {
        const gp = await popup;
        if (gp) { await settle(gp); await expect(gp, want, `${label} Grok Bot window`); await gp.close(); }
      }
    }
  }
}

const browser = await chromium.launch({ executablePath: exe, args: ["--no-sandbox", "--force-device-scale-factor=1"] });
for (const start of ["huddy", "slate"]) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => {
    window.webkit = { messageHandlers: { opsTheme: { postMessage: (t) => {
      const a = JSON.parse(sessionStorage.getItem("__told") || "[]"); a.push(t); sessionStorage.setItem("__told", JSON.stringify(a));
    } } } };
  });
  const p = await ctx.newPage();
  const label = `start ${start}`;
  await p.goto(`${base}/?theme=${start}`); await settle(p);
  await expect(p, start, `${label}: opened like Ops.app`, true);
  for (const t of [other(start), start]) {  // HUDdy, Slate, HUDdy (or Slate, HUDdy, Slate)
    await p.locator(`[data-theme-set="${t}"]`).first().click(); clicks++; await settle(p);
    await expect(p, start === t ? start : t, `${label}: switch to ${t}`, true);
    await clickAll(ctx, p, t, `${label} -> ${t}`);
  }
  await p.reload(); await settle(p);
  await expect(p, start, `${label}: reload`);
  const p2 = await ctx.newPage(); await p2.goto(base + "/"); await settle(p2);
  await expect(p2, start, `${label}: new page, same profile (relaunch)`);
  await p2.close();
  // Ops.app's View > Theme pushes the other theme into the page; the page must follow and stay there
  const ok = await p.evaluate((t) => (typeof window.opsSetTheme === 'function' ? window.opsSetTheme(t) : 'missing'), other(start)); checks++;
  if (ok !== true) fails.push(`${label}: opsSetTheme refused`);
  await expect(p, other(start), `${label}: Ops.app menu pick`);
  await clickAll(ctx, p, other(start), `${label} after the menu pick`);
  // the Grok Bot window page: the same rules
  await p.goto(base + "/grokbot"); await settle(p);
  await expect(p, other(start), `${label}: Grok Bot window opens in the choice`);
  await p.locator(`[data-theme-set="${start}"]`).first().click(); clicks++; await settle(p);
  await expect(p, start, `${label}: Grok Bot window switch`, true);
  for (const kind of ["tr[data-gb]", "[data-theme-set][aria-current]"]) {
    const n = Math.min(MAX, await p.locator(kind).count());
    for (let i = 0; i < n; i++) {
      try { await p.locator(kind).nth(i).click({ timeout: 2000 }); clicks++; } catch (e) { continue; }
      await settle(p); await expect(p, start, `${label}: Grok Bot window after ${kind} #${i}`);
    }
  }
  await ctx.close();
}
await browser.close();
const res = { checks, clicks, failures: fails };
if (out) writeFileSync(out, JSON.stringify(res, null, 1));
console.log(`theme-click: ${checks} checks, ${clicks} clicks, ${fails.length} failures`);
for (const f of fails.slice(0, 30)) console.log("FAIL " + f);
process.exit(fails.length ? 1 : 0);
