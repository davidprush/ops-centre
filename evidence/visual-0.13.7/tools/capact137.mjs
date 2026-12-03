// 0.13.7: Computer actions with a scratch actions fleet (fake-* hosts): dry-run tags, no stray dots, one Preview plan at a
// time (select a machine, pick each action). HUDdy and Slate at 1024 / 1280 / 1440. Usage: node capact137.mjs <base> <out>
import { chromium } from "playwright";
import { mkdirSync, writeFileSync } from "node:fs";
const EXE = "~/Library/Caches/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-mac-arm64/chrome-headless-shell";
const [base, out] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const b = await chromium.launch({ executablePath: EXE, args: ["--no-sandbox", "--force-device-scale-factor=1"] });
const lines = [];
for (const [theme, q] of [["huddy", ""], ["slate", "?theme=slate"]]) for (const [w, h] of [[1024, 768], [1280, 800], [1440, 900]]) {
  const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
  const p = await ctx.newPage(); const errs = [];
  p.on("pageerror", (e) => errs.push(String(e).slice(0, 120)));
  await p.goto(base + "/" + q, { waitUntil: "load" }); await p.waitForTimeout(900);
  const aside = p.locator("aside.actions");
  await aside.scrollIntoViewIfNeeded();
  await aside.screenshot({ path: `${out}/actions-${theme}-${w}-rest.png` });
  const rest = await p.evaluate(() => { const a = document.querySelector("aside.actions"); return { dry: a.querySelectorAll(".dry").length, ico: a.querySelectorAll(".ico").length, dots: (a.innerText.match(/[\u2022]/g) || []).length, names: [...a.querySelectorAll(".mname")].map((e) => e.textContent.trim()).slice(0, 4), title: (a.querySelector(".mname") || {}).title || "" }; });
  await p.locator("aside.actions .mrow").first().click(); await p.waitForTimeout(500);
  const per = [];
  const n = await p.locator("aside.actions button.act.tool").count();
  for (let i = 0; i < n; i++) {
    const btn = p.locator("aside.actions button.act.tool").nth(i);
    if (await btn.isDisabled()) { per.push("disabled"); continue; }
    await btn.click(); await p.waitForTimeout(400);
    const v = await p.evaluate(() => { const a = document.querySelector("aside.actions"); const vis = (e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.display !== "none" && cs.visibility !== "hidden"; }; return { preview: [...a.querySelectorAll("button")].filter((x) => /Preview plan/.test(x.textContent) && vis(x)).length, forms: [...a.querySelectorAll(".fields")].filter(vis).length, note: (a.querySelector(".fnote") && vis(a.querySelector(".fnote"))) ? 1 : 0 }; });
    per.push(`${i + 1}:preview=${v.preview},forms=${v.forms},note=${v.note}`);
    await aside.screenshot({ path: `${out}/actions-${theme}-${w}-action${i + 1}.png` });
  }
  lines.push(`actions-${theme}-${w} dry=${rest.dry} ico=${rest.ico} dots=${rest.dots} title="${rest.title}" names=${rest.names.join(",")} ${per.join(" ")} errs=${errs.length}`);
  await ctx.close();
}
await b.close();
writeFileSync(`${out}/actions-checks.txt`, lines.join("\n") + "\n"); console.log(lines.join("\n"));
