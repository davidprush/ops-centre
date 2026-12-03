// 0.13.8 fix 2: geometry sweep. For each theme and viewport, scroll from 0 to the bottom in 10 px steps and count
// Computer actions buttons (.actions .menu > * and every button in aside.actions .menu) whose box crosses the
// viewport's bottom edge (top < innerHeight < bottom). Usage: node geo138.mjs <base> <out> <label>
import { chromium } from "playwright";
import { mkdirSync, writeFileSync } from "node:fs";
const EXE = process.env.HOME + "/Library/Caches/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-mac-arm64/chrome-headless-shell";
const [base, out, label] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const b = await chromium.launch({ executablePath: EXE, args: ["--no-sandbox", "--force-device-scale-factor=1"] });
const lines = []; let total = 0;
for (const [theme, q] of [["huddy", ""], ["slate", "?theme=slate"]]) for (const [w, h] of [[1024, 768], [1280, 800], [1440, 900]]) {
  const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
  const p = await ctx.newPage();
  await p.goto(base + "/" + q, { waitUntil: "load" }); await p.waitForTimeout(800);
  const r = await p.evaluate(async () => {
    const sel = () => [...document.querySelectorAll("aside.actions .menu > *, aside.actions .menu button")];
    const H = window.innerHeight; const max = document.documentElement.scrollHeight - H;
    const bad = []; let steps = 0; let menuTop0 = null; let asideTop0 = null;
    for (let y = 0; y <= max + 10; y += 10) {
      window.scrollTo(0, Math.min(y, max)); await new Promise((res) => requestAnimationFrame(() => requestAnimationFrame(res)));
      steps++;
      if (y === 0) { const m = document.querySelector("aside.actions .menu"); const a = document.querySelector("aside.actions"); menuTop0 = m ? Math.round(m.getBoundingClientRect().top) : null; asideTop0 = a ? Math.round(a.getBoundingClientRect().top) : null; }
      for (const e of sel()) { const q = e.getBoundingClientRect(); if (q.height > 0 && q.top < H - 0.5 && q.bottom > H + 0.5) bad.push(`${Math.min(y, max)}:${(e.textContent || "").trim().slice(0, 18)}`); }
    }
    window.scrollTo(0, 0);
    return { H, max, steps, n: sel().length, bad: bad.length, ex: bad.slice(0, 4), menuTop0, asideTop0 };
  });
  total += r.bad;
  await p.screenshot({ path: `${out}/geo-${label}-${theme}-${w}x${h}-top.png` });
  lines.push(`${label} ${theme} ${w}x${h} vh=${r.H} maxscroll=${r.max} steps=${r.steps} buttons=${r.n} asideTop=${r.asideTop0} menuTop=${r.menuTop0} crossing=${r.bad} ${r.ex.join(" ")}`);
  await ctx.close();
}
await b.close();
lines.push(`${label} total crossing=${total}`);
writeFileSync(`${out}/geo-${label}.txt`, lines.join("\n") + "\n"); console.log(lines.join("\n"));
