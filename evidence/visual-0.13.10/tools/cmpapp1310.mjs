// 0.13.10: the real Ops.app window (WKWebView, 1440x900) against the headless capture of the same page at 1440x900:
// mean absolute difference per channel over the whole window and over its bottom 120 px (where the Computer actions
// bar must sit whole). Usage: node cmpapp1310.mjs <out.txt> <app.png> <headless.png> [...pairs]
import { chromium } from "playwright";
import { readFileSync, writeFileSync } from "node:fs";
const EXE = process.env.HOME + "/Library/Caches/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-mac-arm64/chrome-headless-shell";
const [outf, ...files] = process.argv.slice(2);
const b = await chromium.launch({ executablePath: EXE, args: ["--no-sandbox"] });
const p = await b.newPage(); const lines = [];
for (let i = 0; i < files.length; i += 2) {
  const a = readFileSync(files[i]).toString("base64"), c = readFileSync(files[i + 1]).toString("base64");
  const r = await p.evaluate(async ([a, c]) => {
    const load = async (s) => createImageBitmap(await (await fetch("data:image/png;base64," + s)).blob());
    const A = await load(a), C = await load(c); const w = Math.min(A.width, C.width), h = Math.min(A.height, C.height);
    const px = (bm) => { const cv = new OffscreenCanvas(w, h); const x = cv.getContext("2d"); x.drawImage(bm, 0, 0); return x.getImageData(0, 0, w, h).data; };
    const da = px(A), dc = px(C);
    const md = (y0) => { let s = 0, n = 0; for (let y = y0; y < h; y++) for (let x = 0; x < w; x++) { const k = (y * w + x) * 4; s += Math.abs(da[k] - dc[k]) + Math.abs(da[k + 1] - dc[k + 1]) + Math.abs(da[k + 2] - dc[k + 2]); n += 3; } return Math.round((s / n) * 100) / 100; };
    return { size: `${A.width}x${A.height} vs ${C.width}x${C.height}`, all: md(0), bottom120: md(h - 120) };
  }, [a, c]);
  lines.push(`${files[i].split("/").pop()} vs ${files[i + 1].split("/").pop()}: ${r.size} meanDiff all=${r.all} bottom120=${r.bottom120}`);
}
await b.close(); writeFileSync(outf, lines.join("\n") + "\n"); console.log(lines.join("\n"));
