// 0.13.9 geometry sweep. For each theme and viewport, scroll from 0 to the bottom in 10 px steps. At every step count
// (a) Computer actions buttons whose box crosses the window's bottom edge (top < innerHeight < bottom) and (b) visible
// card leaves whose centre hit-tests to the actions panel (card content under the panel). The panel is pinned only at
// widths below 1600 px and heights above 800 px (0.13.8 rule kept); at 800 px or less it flows after the cards, so its
// buttons scroll past the edge like any other content: those viewports report their crossings separately (flow) and the
// at-rest state. CSS_OVERRIDE=<file> serves that stylesheet instead (the 0.13.8 control). Usage: node geo139.mjs <base> <out> <label>
import { chromium } from "playwright";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
const EXE = process.env.HOME + "/Library/Caches/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-mac-arm64/chrome-headless-shell";
const [base, out, label] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const b = await chromium.launch({ executablePath: EXE, args: ["--no-sandbox", "--force-device-scale-factor=1"] });
const lines = []; let pinnedCross = 0, hitsAll = 0;
for (const [theme, q] of [["huddy", ""], ["slate", "?theme=slate"]]) for (const [w, h] of [[1024, 768], [1280, 800], [1440, 900], [1680, 1050], [1920, 1080]]) {
  const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
  const p = await ctx.newPage();
  if (process.env.CSS_OVERRIDE) { const css = readFileSync(process.env.CSS_OVERRIDE, "utf8"); await p.route("**/static/ops.css", (r) => r.fulfill({ status: 200, contentType: "text/css", body: css })); }
  await p.goto(base + "/" + q, { waitUntil: "load" }); await p.waitForTimeout(800);
  const r = await p.evaluate(async () => {
    const sel = () => [...document.querySelectorAll("aside.actions .menu > *, aside.actions .menu button")];
    const a = document.querySelector("aside.actions");
    const H = window.innerHeight, W = window.innerWidth; const max = document.documentElement.scrollHeight - H;
    const bad = []; let steps = 0, hits = 0, rest = null; const hitEx = [];
    for (let y = 0; y <= max + 10; y += 10) {
      window.scrollTo(0, Math.min(y, max)); await new Promise((res) => requestAnimationFrame(() => requestAnimationFrame(res)));
      steps++;
      const bs = sel().map((e) => e.getBoundingClientRect()).filter((q) => q.height > 0);
      const cross = bs.filter((q) => q.top < H - 0.5 && q.bottom > H + 0.5).length;
      if (cross) bad.push(Math.min(y, max));
      if (a) for (const e of document.querySelectorAll(".cards article *")) {
        if (e.children.length && !e.matches(".ip-val, .iv, .peers")) continue;
        const r = e.getBoundingClientRect(); if (r.width < 1 || r.height < 1 || r.bottom <= 0 || r.top >= H) continue;
        const hit = document.elementFromPoint(Math.min(W - 1, Math.max(0, (r.left + r.right) / 2)), Math.min(H - 1, Math.max(0, (Math.max(r.top, 0) + Math.min(r.bottom, H)) / 2)));
        if (hit && a.contains(hit)) { hits++; if (hitEx.length < 3) hitEx.push(`${Math.min(y, max)}:${(e.textContent || "").trim().slice(0, 16)}`); }
      }
      if (y === 0) { const ar = a ? a.getBoundingClientRect() : null; rest = { asideTop: ar ? Math.round(ar.top) : null, pos: a ? getComputedStyle(a).position : "", crossing: cross, below: bs.filter((q) => q.top >= H - 0.5).length, n: bs.length }; }
    }
    window.scrollTo(0, 0);
    return { H, max, steps, bad: bad.length, ex: bad.slice(0, 3), hits, hitEx, rest };
  });
  const pinned = r.rest.pos === "sticky";
  if (pinned) pinnedCross += r.bad; hitsAll += (w === 1024 && h === 768) ? r.hits : 0;
  await p.screenshot({ path: `${out}/geo-${label}-${theme}-${w}x${h}-top.png` });
  lines.push(`${label} ${theme} ${w}x${h} vh=${r.H} maxscroll=${r.max} steps=${r.steps} buttons=${r.rest.n} panel=${r.rest.pos}${pinned ? "(pinned)" : "(flows)"} asideTop@rest=${r.rest.asideTop} ` +
    `rest:crossing=${r.rest.crossing} below=${r.rest.below} sweep:crossing-steps=${r.bad}${pinned ? "" : "(flow: scrolls past like content)"} ${r.ex.join(",")} card-hits-under-panel=${r.hits} ${r.hitEx.join(" ")}`);
  await ctx.close();
}
await b.close();
lines.push(`${label} total: pinned-viewport crossing-steps=${pinnedCross} (must be 0); 1024x768 card-hits-under-panel over the whole sweep=${hitsAll} (must be 0)`);
writeFileSync(`${out}/geo-${label}.txt`, lines.join("\n") + "\n"); console.log(lines.join("\n"));
