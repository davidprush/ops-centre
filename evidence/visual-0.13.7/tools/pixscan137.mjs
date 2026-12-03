// Pixel scan: count pure #ffffff pixels in every evidence PNG (headless shell, file:// data URLs). Usage: node pixscan137.mjs <out.txt> <dir>...
import { chromium } from "playwright";
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
const EXE = "~/Library/Caches/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-mac-arm64/chrome-headless-shell";
const [out, ...dirs] = process.argv.slice(2);
const b = await chromium.launch({ executablePath: EXE });
const p = await b.newPage();
const lines = [];
for (const d of dirs) for (const f of readdirSync(d).filter((x) => x.endsWith(".png")).sort()) {
  const url = "data:image/png;base64," + readFileSync(`${d}/${f}`).toString("base64");
  const r = await p.evaluate(async (u) => {
    const im = new Image(); im.src = u; await im.decode();
    const c = document.createElement("canvas"); c.width = im.width; c.height = im.height;
    const x = c.getContext("2d"); x.drawImage(im, 0, 0);
    const a = x.getImageData(0, 0, c.width, c.height).data; let w = 0;
    for (let i = 0; i < a.length; i += 4) if (a[i] === 255 && a[i + 1] === 255 && a[i + 2] === 255) w++;
    return { w, h: im.height, wd: im.width };
  }, url);
  lines.push(`${f.padEnd(62)} ${String(r.wd).padStart(5)}x${String(r.h).padEnd(5)} white-px=${r.w}`);
}
await b.close();
writeFileSync(out, lines.join("\n") + "\n");
console.log(lines.length, "pngs scanned;", lines.filter((l) => !l.endsWith("white-px=0")).length, "with #ffffff pixels");
