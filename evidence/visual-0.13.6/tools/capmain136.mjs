
// ---- 0.13.6 evidence main: node cap136.mjs <base> <out> <state> ----
const stateName = process.argv[4];
const THEMES = [["huddy", ""], ["slate", "?theme=slate"]];
const VPS = stateName === "full" ? [[1440, 900, "desktop"], [1280, 800, "opsapp"], [1024, 768, "narrow"]] : [[1440, 900, "desktop"]];
const PAGES = stateName === "full" ? [["fleet", "/"], ["grokbot", "/grokbot"], ["models-plan", "/models/plan"]] : [["fleet", "/"]];
mkdirSync(out + "/shots", { recursive: true }); mkdirSync(out + "/tiles", { recursive: true });
const browser = await chromium.launch({ executablePath: EXE, args: ["--no-sandbox", "--use-gl=swiftshader", "--force-device-scale-factor=1"] });
const summary = [], all = [];
for (const [theme, q] of THEMES) {
  for (const [w, h, vn] of VPS) for (const [pn, path] of PAGES) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, bypassCSP: true });
    const page = await ctx.newPage(); const errs = [];
    page.on("pageerror", (e) => errs.push("pageerror " + String(e).slice(0, 160)));
    page.on("console", (m) => { if (m.type() === "error") errs.push("console " + m.text().slice(0, 160)); });
    const resp = await page.goto(base + path + q, { waitUntil: "load" }); await page.waitForTimeout(1200);
    const tag = `web-${stateName}-${theme}-${vn}-${w}x${h}-${pn}`;
    await page.screenshot({ path: `${out}/shots/${tag}.png` });
    const dims = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight, cw: innerWidth, th: document.documentElement.dataset.theme }));
    await page.setViewportSize({ width: w, height: Math.min(Math.max(dims.sh, h), 4000) }); await page.waitForTimeout(400);
    const buf = await page.screenshot({ path: `${out}/shots/${tag}-full.png` });
    const res = await page.evaluate(analyzeInPage, buf.toString("base64"));
    all.push({ tag, status: resp.status(), dims, errs, res });
    summary.push(`${tag} status=${resp.status()} theme=${dims.th} scroll=${dims.sw}x${dims.sh} vs ${dims.cw} text=${res.textNodes} below4.5=${res.below45} below3=${res.below3} whites=${JSON.stringify(res.whites)} hscroll=${res.over.pageHScroll} offR=${res.over.offscreenRight.length} clipped=${res.over.clippedText.length} spacing-inconsistent=${res.spacing.inconsistent.length} misaligned=${res.spacing.misaligned.length} errs=${errs.length}`);
    await ctx.close();
  }
  // the tiles this release touches the data of: Backups, Dirlume, Drives (one clip per tile)
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, bypassCSP: true });
  const p = await ctx.newPage(); await p.goto(base + "/" + q, { waitUntil: "load" }); await p.waitForTimeout(900);
  const info = await p.evaluate(() => {
    const hs = [...document.querySelectorAll("body *")].filter((e) => /^(Backups|Dirlume|Drives|Library)$/.test([...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.nodeValue).join("").trim()));
    return hs.map((e) => { let c = e; for (let i = 0; i < 5 && c.parentElement; i++) { c = c.parentElement; if (/card|tile|panel/.test(String(c.className))) break; } const r = c.getBoundingClientRect(); return { t: e.textContent.trim(), cls: String(c.className).slice(0, 30), x: Math.round(r.x), y: Math.round(r.y + scrollY), w: Math.round(r.width), h: Math.round(r.height) }; });
  });
  const seen = new Set();
  for (const i of info) {
    if (seen.has(i.t) || i.w < 40 || i.h < 20) continue; seen.add(i.t);
    await p.screenshot({ path: `${out}/tiles/tile-${stateName}-${theme}-${i.t.toLowerCase()}.png`, fullPage: true, clip: { x: Math.max(0, i.x - 6), y: Math.max(0, i.y - 6), width: Math.min(1440, i.w + 12), height: Math.min(1200, i.h + 12) } });
  }
  summary.push(`tiles-${stateName}-${theme} ${JSON.stringify(info.map((i) => i.t + "@" + i.x + "," + i.y + " " + i.w + "x" + i.h))}`);
  await ctx.close();
}
writeFileSync(`${out}/analysis-${stateName}.json`, JSON.stringify(all, null, 1));
writeFileSync(`${out}/summary-${stateName}.txt`, summary.join("\n") + "\n");
await browser.close();
console.log(summary.join("\n"));
