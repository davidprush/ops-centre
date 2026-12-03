// 0.13.7: the offline local view (Ops.app's OFFLINE window) in HUDdy and Slate at 1024 / 1280 / 1440, with the same checks.
import { chromium } from "playwright";
import { readFileSync, writeFileSync } from "node:fs";
const EXE = "~/Library/Caches/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-mac-arm64/chrome-headless-shell";
const out = process.argv[2];
const b = await chromium.launch({ executablePath: EXE, args: ["--no-sandbox", "--force-device-scale-factor=1"] });
const lines = [];
for (const theme of ["huddy", "slate"]) for (const [w, h] of [[1024, 768], [1280, 800], [1440, 900]]) {
  const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
  const p = await ctx.newPage();
  await p.setContent(readFileSync(`${out}/localview-${theme}.html`, "utf8"), { waitUntil: "load" });
  await p.waitForTimeout(300);
  await p.screenshot({ path: `${out}/localview-${theme}-${w}x${h}.png`, fullPage: true });
  const r = await p.evaluate(() => {
    const mid = []; const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n = tw.nextNode(); n; n = tw.nextNode()) { const re = /[A-Za-z0-9]{4,}/g; let m; while ((m = re.exec(n.nodeValue))) { const rg = document.createRange(); rg.setStart(n, m.index); rg.setEnd(n, m.index + m[0].length); if (new Set([...rg.getClientRects()].filter((x) => x.width > 0.5).map((x) => Math.round(x.top))).size > 1) mid.push(m[0]); } }
    let white = 0; for (const e of document.querySelectorAll("*")) { const cs = getComputedStyle(e); for (const v of [cs.color, cs.backgroundColor, cs.borderTopColor]) if (/rgba?\(255, 255, 255(, 1)?\)/.test(v)) white++; }
    const sw = document.documentElement.scrollWidth;
    const h1 = document.querySelector("h1"); const f = h1 ? getComputedStyle(h1).fontFamily.split(",")[0] : "";
    const mem = [...document.querySelectorAll("*")].map((e) => e.textContent).find((t) => /\/ [0-9]+ GB/.test(t || "") && (t || "").length < 40) || "";
    return { mid, white, hscroll: sw > innerWidth + 1, font: f, mem };
  });
  lines.push(`localview-${theme}-${w}x${h} midword=${r.mid.length} ${r.mid.slice(0, 4).join(",")} white=${r.white} hscroll=${r.hscroll} h1font=${r.font} memory="${r.mem.trim()}"`);
  await ctx.close();
}
await b.close();
writeFileSync(`${out}/localview-checks.txt`, lines.join("\n") + "\n"); console.log(lines.join("\n"));
