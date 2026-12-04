import { chromium } from "playwright";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
const EXE = process.env.HOME + "/Library/Caches/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-mac-arm64/chrome-headless-shell";
const [base, out] = process.argv.slice(2);
async function analyzeInPage(shot) {
  const vw = innerWidth, vh = innerHeight;
  const cv = document.createElement("canvas"); cv.width = cv.height = 1;
  const cx = cv.getContext("2d", { willReadFrequently: true });
  const cache = new Map();
  const rgba = (c) => {
    if (!c) return null;
    if (cache.has(c)) return cache.get(c);
    cx.clearRect(0, 0, 1, 1); cx.fillStyle = "#000"; cx.fillStyle = c; cx.fillRect(0, 0, 1, 1);
    const d = cx.getImageData(0, 0, 1, 1).data;
    // fillRect over transparent: premultiplied; recover straight alpha via a second probe on white-less trick
    const a = d[3] / 255; const r = d[0], g = d[1], b = d[2];
    const v = { r, g, b, a }; cache.set(c, v); return v;
  };
  const lum = ({ r, g, b }) => { const f = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const hex = ({ r, g, b }) => "#" + [r, g, b].map((n) => Math.round(n).toString(16).padStart(2, "0")).join("");
  const desc = (e) => { let s = e.tagName.toLowerCase(); const c = (typeof e.className === "string" ? e.className : "").trim().split(/\s+/).slice(0, 2).join("."); if (c) s += "." + c; const t = (e.getAttribute("aria-label") || ""); if (t) s += `[${t.slice(0, 20)}]`; return s; };
  const visible = (e, r) => { const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== "hidden" && cs.display !== "none" && r.right > 0 && r.bottom > 0 && r.left < vw && r.top < vh; };
  const blend = (fg, bg) => ({ r: fg.r * fg.a + bg.r * (1 - fg.a), g: fg.g * fg.a + bg.g * (1 - fg.a), b: fg.b * fg.a + bg.b * (1 - fg.a), a: 1 });
  const effBg = (el) => {
    const chain = [];
    for (let e = el; e; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.backgroundImage && cs.backgroundImage !== "none") return { complex: true, who: desc(e) };
      if (/^(CANVAS|VIDEO|IMG)$/.test(e.tagName)) return { complex: true, who: desc(e) };
      const c = rgba(cs.backgroundColor);
      if (c && c.a > 0) { chain.push(c); if (c.a >= 0.999) break; }
    }
    let bg = { r: 0, g: 0, b: 0, a: 1 };
    if (!chain.length || chain[chain.length - 1].a < 0.999) bg = rgba(getComputedStyle(document.documentElement).backgroundColor) || bg;
    if (bg.a < 1) bg = { r: 255, g: 255, b: 255, a: 1 };
    for (let i = chain.length - 1; i >= 0; i--) bg = blend(chain[i], bg);
    return { bg };
  };
  const opacityOf = (el) => { let o = 1; for (let e = el; e; e = e.parentElement) o *= Number(getComputedStyle(e).opacity); return o; };

  const pcv = document.createElement("canvas"); pcv.width = vw; pcv.height = vh;
  const pcx = pcv.getContext("2d", { willReadFrequently: true });
  pcx.drawImage(await createImageBitmap(await (await fetch("data:image/png;base64," + shot)).blob()), 0, 0);
  const pixelBg = (r, fgc) => {
    const x = Math.max(0, Math.floor(r.left)), y = Math.max(0, Math.floor(r.top));
    const w = Math.min(vw - x, Math.min(Math.ceil(r.width), 360)), h = Math.min(vh - y, Math.min(Math.ceil(r.height), 40));
    if (w < 2 || h < 2) return null;
    const d = pcx.getImageData(x, y, w, h).data; const m = new Map();
    for (let i = 0; i < d.length; i += 4) {
      if (fgc && Math.abs(d[i] - fgc.r) + Math.abs(d[i + 1] - fgc.g) + Math.abs(d[i + 2] - fgc.b) < 120) continue;
      const k = ((d[i] >> 3) << 10) | ((d[i + 1] >> 3) << 5) | (d[i + 2] >> 3); const o = m.get(k) || { n: 0, r: 0, g: 0, b: 0 }; o.n++; o.r += d[i]; o.g += d[i + 1]; o.b += d[i + 2]; m.set(k, o);
    }
    let best = null; for (const o of m.values()) if (!best || o.n > best.n) best = o;
    if (!best) return null;
    return { r: Math.round(best.r / best.n), g: Math.round(best.g / best.n), b: Math.round(best.b / best.n), a: 1 };
  };
  // ---- contrast over visible, uncovered text nodes
  const bad = [], seen = new Set(); let fading = 0, textNodes = 0, complexSkipped = 0, below3 = 0, below45 = 0, covered = 0;
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = tw.nextNode(); n; n = tw.nextNode()) {
    const txt = n.nodeValue.replace(/\s+/g, " ").trim(); if (!txt) continue;
    const el = n.parentElement; if (!el || /^(SCRIPT|STYLE|NOSCRIPT)$/.test(el.tagName)) continue;
    const range = document.createRange(); range.selectNodeContents(n); const r = range.getBoundingClientRect();
    if (!visible(el, r)) continue;
    if (el.closest("[disabled],[aria-disabled=true],svg")) continue;
    const px = Math.min(Math.max(r.left + r.width / 2, 1), vw - 1), py = Math.min(Math.max(r.top + r.height / 2, 1), vh - 1);
    const top = document.elementFromPoint(px, py);
    if (top && !(el.contains(top) || top.contains(el))) { covered++; continue; }
    if (opacityOf(el) < 0.99) { fading++; continue; }
    textNodes++;
    const cs = getComputedStyle(el);
    let b = effBg(el); if (b.complex) { const pb = pixelBg(r, rgba(cs.color)); if (!pb) { complexSkipped++; continue; } b = { bg: pb, px: true }; }
    let fg = rgba(cs.color); if (!fg) continue;
    fg = { ...fg, a: fg.a * opacityOf(el) };
    const flat = blend(fg, b.bg);
    const cr = ratio(flat, b.bg);
    const size = parseFloat(cs.fontSize), bold = Number(cs.fontWeight) >= 700;
    const need = size >= 24 || (size >= 18.66 && bold) ? 3 : 4.5;
    if (cr < need) {
      if (cr < 3) below3++; below45++;
      const key = desc(el) + hex(flat) + hex(b.bg);
      if (!seen.has(key) && bad.length < 12) { seen.add(key); bad.push({ text: txt.slice(0, 40), ratio: Math.round(cr * 100) / 100, need, fg: hex(flat), bg: hex(b.bg), size, el: desc(el) }); }
    }
  }

  // ---- pure white anywhere on screen (computed colour / background / border / outline / svg paint)
  const whites = {}; const whiteSamples = [];
  const isWhite = (c) => { const v = rgba(c); return v && v.a > 0.5 && v.r === 255 && v.g === 255 && v.b === 255; };
  for (const e of document.querySelectorAll("body *")) {
    const r = e.getBoundingClientRect(); if (!visible(e, r)) continue;
    const cs = getComputedStyle(e);
    const props = [];
    if (isWhite(cs.backgroundColor)) props.push("background");
    const hasText = [...e.childNodes].some((c) => c.nodeType === 3 && c.nodeValue.trim());
    if (hasText && isWhite(cs.color)) props.push("text");
    if (parseFloat(cs.borderTopWidth) > 0 && isWhite(cs.borderTopColor)) props.push("border");
    if (cs.outlineStyle !== "none" && parseFloat(cs.outlineWidth) > 0 && isWhite(cs.outlineColor)) props.push("outline");
    if (e instanceof SVGElement && ((cs.fill !== "none" && isWhite(cs.fill)) || (cs.stroke !== "none" && isWhite(cs.stroke)))) props.push("svg-paint");
    for (const p of props) { whites[p] = (whites[p] || 0) + 1; if (whiteSamples.length < 8) whiteSamples.push(p + " " + desc(e) + " " + (e.textContent || "").trim().slice(0, 24)); }
  }

  // ---- overflow / clipping
  const over = { pageHScroll: document.documentElement.scrollWidth > vw + 1, offscreenRight: [], clippedText: [] };
  for (const e of document.querySelectorAll("body *")) {
    const r = e.getBoundingClientRect(); if (r.width < 4 || r.height < 4) continue;
    const cs = getComputedStyle(e); if (cs.display === "none" || cs.visibility === "hidden") continue;
    if (r.right > vw + 2 && r.left < vw && over.offscreenRight.length < 6 && cs.position !== "fixed" && !e.closest("[class*=overflow],canvas,svg")) over.offscreenRight.push(desc(e) + " right=" + Math.round(r.right));
    if ((cs.overflowX === "hidden" || cs.overflowX === "clip") && e.scrollWidth > e.clientWidth + 2 && cs.textOverflow !== "ellipsis" && (e.textContent || "").trim() && r.width > 30 && over.clippedText.length < 8 && visible(e, r)) over.clippedText.push(desc(e) + " " + e.scrollWidth + ">" + e.clientWidth + " '" + (e.textContent || "").trim().slice(0, 24) + "'");
  }

  // ---- card spacing: sibling cards (border/background + radius) should share gaps
  const isCard = (e) => { const r = e.getBoundingClientRect(); if (r.width < 90 || r.height < 36 || !visible(e, r)) return false; const cs = getComputedStyle(e); const bg = rgba(cs.backgroundColor); const bw = parseFloat(cs.borderTopWidth) > 0 || parseFloat(cs.borderLeftWidth) > 0; return (bw || (bg && bg.a > 0.2)) && (parseFloat(cs.borderTopLeftRadius) > 0 || bw); };
  const groups = new Map();
  for (const e of document.querySelectorAll("body *")) { if (!isCard(e)) continue; const p = e.parentElement; if (!groups.has(p)) groups.set(p, []); groups.get(p).push(e); }
  const spacing = { groups: 0, inconsistent: [], misaligned: [] };
  for (const [p, kids] of groups) {
    if (kids.length < 2) continue;
    spacing.groups++;
    const rects = kids.map((k) => k.getBoundingClientRect()).sort((a, b) => a.top - b.top || a.left - b.left);
    const rows = [];
    for (const r of rects) { const row = rows.find((x) => Math.abs(x[0].top - r.top) <= 3); row ? row.push(r) : rows.push([r]); }
    const gaps = [];
    for (const row of rows) { row.sort((a, b) => a.left - b.left); for (let i = 1; i < row.length; i++) gaps.push(Math.round(row[i].left - row[i - 1].right)); }
    for (let i = 1; i < rows.length; i++) { const a = rows[i - 1][0], b = rows[i][0]; if (b.top >= a.bottom - 1) gaps.push(Math.round(b.top - Math.max(...rows[i - 1].map((x) => x.bottom)))); }
    const g = gaps.filter((x) => x >= 0 && x < 80);
    if (g.length >= 2 && Math.max(...g) - Math.min(...g) > 2 && spacing.inconsistent.length < 6) spacing.inconsistent.push(desc(p) + " gaps=" + g.slice(0, 8).join(","));
    for (const row of rows) { if (row.length < 2) continue; const tops = row.map((x) => Math.round(x.top)); const hs = row.map((x) => Math.round(x.height)); if (Math.max(...tops) - Math.min(...tops) > 0 && Math.max(...tops) - Math.min(...tops) <= 3 && spacing.misaligned.length < 6) spacing.misaligned.push(desc(p) + " tops=" + tops.slice(0, 6).join(",")); }
    const lefts = rects.filter((r) => rows.every((row) => row.length === 1)).map((r) => Math.round(r.left));
    if (lefts.length >= 3) { const spread = Math.max(...lefts) - Math.min(...lefts); if (spread > 0 && spread <= 3 && spacing.misaligned.length < 6) spacing.misaligned.push(desc(p) + " lefts=" + lefts.slice(0, 6).join(",")); }
  }
  // 0.13.7: a word split over two lines (BotMachi/ne), and the heading font sets
  const midword = []; let wordsChecked = 0;
  { const tw2 = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n = tw2.nextNode(); n; n = tw2.nextNode()) {
      const el = n.parentElement; if (!el || /^(SCRIPT|STYLE|NOSCRIPT)$/.test(el.tagName)) continue;
      const r0 = el.getBoundingClientRect(); if (!visible(el, r0) && !(r0.width > 0 && r0.height > 0)) continue;
      const s = n.nodeValue; const re = /[A-Za-z0-9]{4,}/g; let mm;
      while ((mm = re.exec(s))) {
        const rg = document.createRange(); rg.setStart(n, mm.index); rg.setEnd(n, mm.index + mm[0].length);
        const rects = [...rg.getClientRects()].filter((x) => x.width > 0.5); wordsChecked++;
        if (new Set(rects.map((x) => Math.round(x.top))).size > 1 && midword.length < 20) midword.push(mm[0] + " in " + desc(el));
      } } }
  const heads = {};
  for (const h of document.querySelectorAll("h1,h2,h3")) { const r = h.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue; const cs = getComputedStyle(h); const k = h.tagName + " | " + cs.fontFamily.split(",")[0] + " | " + cs.fontSize + " | " + cs.fontWeight + " | " + cs.letterSpacing + " | " + cs.textTransform; (heads[k] = heads[k] || []).push((h.textContent || "").trim().slice(0, 24)); }
  const rs = getComputedStyle(document.documentElement); const T = (n) => rgba(rs.getPropertyValue(n).trim());
  const tokens = {}; { const bgc = T("--color-bg"), sf = T("--surface-solid"), s2 = T("--surface-2-solid"); const pairs = [["fg/bg", T("--color-fg"), bgc], ["fg/surface", T("--color-fg"), sf], ["fg/surface2", T("--color-fg"), s2], ["muted/bg", T("--color-muted"), bgc], ["muted/surface", T("--color-muted"), sf], ["muted/surface2", T("--color-muted"), s2], ["soft/surface", T("--ink-soft"), sf], ["accent/bg", T("--color-accent"), bgc], ["accent/surface", T("--color-accent"), sf], ["accentfg/accent", T("--color-accent-fg"), T("--color-accent")], ["up/surface", T("--color-up"), sf], ["down/surface", T("--color-down"), sf], ["line/bg", T("--color-line"), bgc]]; for (const [k, a, b] of pairs) if (a && b) tokens[k] = Math.round(ratio(a, b) * 100) / 100; tokens._bg = bgc ? hex(bgc) : null; tokens._surface = sf ? hex(sf) : null; tokens._fg = T("--color-fg") ? hex(T("--color-fg")) : null; }
  const root = document.documentElement;
  return { midword, wordsChecked, heads, tokens, fading, theme: root.dataset.theme, scheme: root.dataset.scheme, textNodes, covered, complexSkipped, below45, below3, bad, whites, whiteSamples, over, spacing };
}


// ---- 0.13.11 evidence main (0.13.10 checks kept, 0.13.11 facts added): node cap1311.mjs <base> <out> <label> ----
// The fleet page (review fixture: David's state) in HUDdy and Slate at 1024x768, 1280x800, 1440x900, 1680x1050 and
// 1920x1080. For each: the window as it opens, the whole page with the 0.13.7/0.13.9 checks (contrast, #ffffff,
// clipping, mid-word breaks, the key alert, role names, Computer actions buttons against the bottom edge), and the 0.13.10
// facts: (1) card content under the Computer actions panel at rest (rect overlap and elementFromPoint hit-test on every
// visible card leaf), (2) the host and path labels (.ip-val, .peers): full text, cut (scrollWidth or ellipsis), lines,
// line breaks between two letters or digits (mid-word), inside their card. A label is cut when its text is wider than its box by
// any amount (Range width against the box, sub-pixel included) or scrollWidth exceeds clientWidth.
const label = process.argv[4] || "review";
const THEMES = [["huddy", ""], ["github-dark", "?theme=github-dark"]];
const VPS = [[1024, 768], [1280, 800], [1440, 900], [1680, 1050], [1920, 1080]];
mkdirSync(out + "/shots", { recursive: true }); mkdirSync(out + "/clips", { recursive: true });
const browser = await chromium.launch({ executablePath: EXE, args: ["--no-sandbox", "--use-gl=swiftshader", "--force-device-scale-factor=1"] });
const summary = [], all = [];
const facts = () => {
  const H = innerHeight, W = innerWidth;
  const row = [...document.querySelectorAll(".alert")].find((e) => /ops-read key not installed/.test(e.textContent));
  const key = row ? { cls: row.className, tag: (row.querySelector(".tag") || {}).textContent || "" } : null;
  const roles = [...document.querySelectorAll(".role .rname, .role .rn")].map((e) => {
    const cs = getComputedStyle(e); const r = e.getBoundingClientRect(); const lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.3;
    return { t: e.textContent.trim(), cut: e.scrollWidth > e.clientWidth + 1, lines: Math.max(1, Math.round(r.height / lh)) };
  });
  const btns = [...document.querySelectorAll("aside.actions .menu > *, aside.actions .menu button")].map((e) => e.getBoundingClientRect()).filter((q) => q.height > 0);
  const crossing = btns.filter((q) => q.top < H - 0.5 && q.bottom > H + 0.5).length;
  const below = btns.filter((q) => q.top >= H - 0.5).length;
  const a = document.querySelector("aside.actions"); const ar = a ? a.getBoundingClientRect() : null;
  const cards = document.querySelector(".cards"); const cols = cards ? getComputedStyle(cards).gridTemplateColumns.split(" ").length : 0;
  // (1) card content under the panel
  let checked = 0, overlap = 0, hits = 0, cardsOver = 0; const hitEx = [];
  if (a) {
    for (const art of document.querySelectorAll(".cards article")) { const r = art.getBoundingClientRect(); if (r.bottom > 0 && r.top < H && r.left < ar.right && r.right > ar.left && Math.max(r.top, 0) < Math.min(ar.bottom, H) && Math.min(r.bottom, H) > Math.max(ar.top, 0)) cardsOver++; }
    for (const e of document.querySelectorAll(".cards article *")) {
      if (e.children.length && !e.matches(".ip-val, .iv, .peers")) continue;
      const r = e.getBoundingClientRect(); if (r.width < 1 || r.height < 1 || r.bottom <= 0 || r.top >= H) continue;
      checked++;
      if (r.left < ar.right && r.right > ar.left && r.top < ar.bottom && r.bottom > ar.top) overlap++;
      const x = Math.min(W - 1, Math.max(0, (r.left + r.right) / 2)), y = Math.min(H - 1, Math.max(0, (Math.max(r.top, 0) + Math.min(r.bottom, H)) / 2));
      const hit = document.elementFromPoint(x, y); if (hit && a.contains(hit)) { hits++; if (hitEx.length < 3) hitEx.push(String(e.textContent || e.getAttribute("class") || e.tagName).trim().slice(0, 24)); }
    }
  }
  // (2) host and path labels
  const labels = [...document.querySelectorAll(".cards .ip-val, .cards .iv, .cards .peers")].map((e) => {
    const cs = getComputedStyle(e); const r = e.getBoundingClientRect(); const card = e.closest("article").getBoundingClientRect();
    const tn = []; const tw = document.createTreeWalker(e, NodeFilter.SHOW_TEXT); let n; while ((n = tw.nextNode())) tn.push(n);
    let prev = null, prevTop = null, mid = 0, lines = 1; const midEx = [];
    for (const t of tn) for (let i = 0; i < t.length; i++) {
      const ch = t.data[i]; if (ch === " ") { prev = ch; continue; }
      const rg = document.createRange(); rg.setStart(t, i); rg.setEnd(t, i + 1); const rs = rg.getClientRects(); if (!rs.length) continue;
      const top = Math.round(rs[0].top);
      if (prevTop !== null && top > prevTop + 2) { lines++; if (/[A-Za-z0-9]/.test(prev) && /[A-Za-z0-9]/.test(ch)) { mid++; midEx.push(prev + "|" + ch); } }
      prevTop = top; prev = ch;
    }
    const whole = document.createRange(); whole.selectNodeContents(e); const textW = whole.getBoundingClientRect().width;
    // cut: the text is wider than its box by any amount (a sub-pixel overflow is enough for an ellipsis to show)
    return { t: e.textContent, cut: e.scrollWidth > e.clientWidth + 1 || textW > r.width + 0.25, textW: Math.round(textW * 100) / 100, boxW: Math.round(r.width * 100) / 100, ell: cs.textOverflow === "ellipsis", dots: e.textContent.includes("\u2026"),
      lines, mid, midEx, inside: r.left >= card.left - 0.5 && r.right <= card.right + 0.5, wbr: e.querySelectorAll("wbr").length };
  });
  const arts = [...document.querySelectorAll(".cards article")].map((e) => e.getBoundingClientRect());
  const rows = []; for (const r of arts) { const row = rows.find((x) => Math.abs(x.top - r.top) < 1.5); if (row) row.items.push(r); else rows.push({ top: r.top, items: [r] }); }
  const hg = []; for (const row of rows) { row.items.sort((p, q) => p.left - q.left); for (let i = 1; i < row.items.length; i++) hg.push(Math.round((row.items[i].left - row.items[i - 1].right) * 10) / 10); }
  const vg = []; for (let i = 1; i < rows.length; i++) vg.push(Math.round((rows[i].top - Math.max(...rows[i - 1].items.map((x) => x.bottom))) * 10) / 10);
  const align = { rows: rows.length, topsEqual: rows.every((row) => row.items.every((x) => Math.abs(x.top - row.top) < 1)), hgap: [...new Set(hg)], vgap: [...new Set(vg)],
    widthsEqual: new Set(arts.map((r) => Math.round(r.width))).size <= 1 };
  const cardcut = [...document.querySelectorAll(".cards article *")].filter((e) => { const cs = getComputedStyle(e); return cs.textOverflow === "ellipsis" && e.scrollWidth > e.clientWidth + 1; }).map((e) => String(e.getAttribute("class")) + ":" + e.textContent.trim().slice(0, 30));
  // 0.13.11 facts: link labels and notes never overlap, the keys table fits its card, no 23 px panel peek at the top
  // of the page, no Temp row, no fake-* rows, no bare "absent" drive chip
  const ix = (p, q) => p.left < q.right - 0.5 && p.right > q.left + 0.5 && p.top < q.bottom - 0.5 && p.bottom > q.top + 0.5;
  const sl = [...document.querySelectorAll(".seg-label, .sgl")].map((e) => e.getBoundingClientRect()).filter((r) => r.width > 0);
  const ln = [...document.querySelectorAll(".link-note, .lkn")].map((e) => e.getBoundingClientRect()).filter((r) => r.width > 0);
  let segOv = 0; for (let i = 0; i < sl.length; i++) for (let j = i + 1; j < sl.length; j++) if (ix(sl[i], sl[j])) segOv++;
  let noteOv = 0; for (const n of ln) for (const s of sl) if (ix(n, s)) noteOv++;
  const kc = document.querySelector("section.keys"); let keysOver = null;
  if (kc) { const kr = kc.getBoundingClientRect(); keysOver = Math.max(0, ...[...kc.querySelectorAll(".kx th, .kx td")].map((c) => Math.round(c.getBoundingClientRect().right - kr.right))); }
  const pinned = a ? a.classList.contains("pin") : false;
  const peek = a && !pinned ? Math.round(H - (ar.top + scrollY)) : null;
  const temp = [...document.querySelectorAll(".mlab, .ml")].filter((e) => e.textContent.trim() === "Temp").length;
  const fakes = [...document.querySelectorAll("aside.actions .mrow")].filter((e) => /fake-/.test(e.textContent)).length;
  const absent = [...document.querySelectorAll(".drive-pill em, .dpl em")].filter((e) => e.textContent.trim() === "absent").length;
  const x1311 = { segOv, noteOv, keysOver, peek, peekBad: peek !== null && peek > 0 && peek < 120, temp, fakes, absent,
    tbRow: [...document.querySelectorAll("#m-airclient .ip-row")].map((e) => e.textContent.trim()).join(" / "),
    chip: (document.querySelector("#m-airclient .linkchip, #m-airclient .lc") || {}).textContent || "" };
  return { x1311, key, roles, btns: btns.length, crossing, below, aside: ar ? [Math.round(ar.top), Math.round(ar.bottom)] : null, pos: a ? getComputedStyle(a).position : "", cols,
    obs: { checked, overlap, hits, cardsOver, hitEx }, labels, cardcut, align, pin: a ? a.classList.contains("pin") : false };
};
for (const [theme, q] of THEMES) for (const [w, h] of VPS) {
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, bypassCSP: true });
  const page = await ctx.newPage(); const errs = [];
  if (process.env.CSS_OVERRIDE) { const css = readFileSync(process.env.CSS_OVERRIDE, "utf8"); await page.route("**/static/ops.css", (r) => r.fulfill({ status: 200, contentType: "text/css", body: css })); }
  page.on("pageerror", (e) => errs.push("pageerror " + String(e).slice(0, 160)));
  page.on("console", (m) => { if (m.type() === "error") errs.push("console " + m.text().slice(0, 160)); });
  const resp = await page.goto(base + "/" + q, { waitUntil: "load" }); await page.waitForTimeout(1200);
  const tag = `web-${label}-${theme}-${w}x${h}`;
  await page.screenshot({ path: `${out}/shots/${tag}.png` });
  const f = await page.evaluate(facts);
  for (const [name, sel] of [["cards", ".cards"], ["actions", "aside.actions"], ["alerts", ".monitor"]]) {
    const box = await page.evaluate((s) => { const e = document.querySelector(s); if (!e) return null; const r0 = e.getBoundingClientRect(); const y0 = r0.top + scrollY; scrollTo(0, Math.max(0, y0 - 40)); const r = e.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height }; }, sel);
    if (box && box.w > 4 && box.h > 4) { await page.waitForTimeout(250); const y = Math.max(0, box.y - 6); await page.screenshot({ path: `${out}/clips/${name}-${label}-${theme}-${w}x${h}.png`, clip: { x: Math.max(0, box.x - 6), y, width: Math.min(w, box.w + 12), height: Math.min(h - y, box.h + 12) } }); }
  }
  await page.evaluate(() => scrollTo(0, 0)); await page.waitForTimeout(200);
  const dims = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight, cw: innerWidth, th: document.documentElement.dataset.theme }));
  const shot = await page.screenshot();
  const resWin = await page.evaluate(analyzeInPage, shot.toString("base64"));
  await page.setViewportSize({ width: w, height: Math.min(Math.max(dims.sh, h), 4000) }); await page.waitForTimeout(400);
  const buf = await page.screenshot({ path: `${out}/shots/${tag}-full.png` });
  const res = await page.evaluate(analyzeInPage, buf.toString("base64"));
  all.push({ tag, status: resp.status(), dims, errs, facts: f, res, resWin });
  const L = f.labels;
  summary.push(`${tag} status=${resp.status()} theme=${dims.th} cols=${f.cols} actions=${f.pos}@${f.aside} buttons=${f.btns} crossing=${f.crossing} below=${f.below} ` +
    `pin=${f.pin} aligned=${f.align.topsEqual && f.align.widthsEqual && f.align.hgap.length <= 1 ? "yes" : "NO"} hgap=${f.align.hgap.join("/")} vgap=${f.align.vgap.join("/") || "-"} obscured(checked/overlap/hits/cards)=${f.obs.checked}/${f.obs.overlap}/${f.obs.hits}/${f.obs.cardsOver} ` +
    `labels=${L.length} labelcut=${L.filter((x) => x.cut || x.dots).length} labelell=${L.filter((x) => x.ell).length} labelmid=${L.reduce((s, x) => s + x.mid, 0)} outside=${L.filter((x) => !x.inside).length} wrapped=${L.filter((x) => x.lines > 1).length} cardcut=${f.cardcut.length} ` +
    `segOverlap=${f.x1311.segOv} noteOverlap=${f.x1311.noteOv} keysOver=${f.x1311.keysOver} peek=${f.x1311.peek} peekBad=${f.x1311.peekBad} temp=${f.x1311.temp} fakes=${f.x1311.fakes} absent=${f.x1311.absent} airclient=[${f.x1311.tbRow} | ${f.x1311.chip}] ` +
    `key=${f.key ? f.key.cls + "/" + f.key.tag : "none"} rolecut=${f.roles.filter((r) => r.cut).length} ` +
    `midword=${res.midword.length + resWin.midword.length} whites=${JSON.stringify(res.whites)}/${JSON.stringify(resWin.whites)} below4.5=${res.below45}/${resWin.below45} hscroll=${res.over.pageHScroll} clipped=${res.over.clippedText.length}/${resWin.over.clippedText.length} errs=${errs.length}` +
    (f.obs.hitEx.length ? ` hitEx=${f.obs.hitEx.join("|")}` : "") + (f.cardcut.length ? ` cardcutEx=${f.cardcut.slice(0, 3).join("|")}` : ""));
  await ctx.close();
}
// every other page (the models plan, the Grok Bot window) in both themes at 1440x900 and 1280x800: the same checks
const pages = [];
for (const [theme, q] of THEMES) for (const [path, pname] of [["/models/plan", "models-plan"], ["/grokbot", "grokbot"]]) for (const [w, h] of [[1440, 900], [1280, 800]]) {
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, bypassCSP: true });
  const page = await ctx.newPage(); const errs = [];
  if (process.env.CSS_OVERRIDE) { const css = readFileSync(process.env.CSS_OVERRIDE, "utf8"); await page.route("**/static/ops.css", (r) => r.fulfill({ status: 200, contentType: "text/css", body: css })); }
  page.on("pageerror", (e) => errs.push("pageerror " + String(e).slice(0, 160)));
  const resp = await page.goto(base + path + q, { waitUntil: "load" }); await page.waitForTimeout(1000);
  const tag = `page-${pname}-${label}-${theme}-${w}x${h}`;
  const shot = await page.screenshot({ path: `${out}/shots/${tag}.png` });
  const resWin = await page.evaluate(analyzeInPage, shot.toString("base64"));
  const sh = await page.evaluate(() => document.documentElement.scrollHeight);
  await page.setViewportSize({ width: w, height: Math.min(Math.max(sh, h), 4000) }); await page.waitForTimeout(300);
  const buf = await page.screenshot({ path: `${out}/shots/${tag}-full.png` });
  const res = await page.evaluate(analyzeInPage, buf.toString("base64"));
  all.push({ tag, status: resp.status(), errs, res, resWin });
  pages.push(`${tag} status=${resp.status()} midword=${res.midword.length + resWin.midword.length} whites=${JSON.stringify(res.whites)}/${JSON.stringify(resWin.whites)} below4.5=${res.below45}/${resWin.below45} hscroll=${res.over.pageHScroll} clipped=${res.over.clippedText.length}/${resWin.over.clippedText.length} errs=${errs.length}`);
  await ctx.close();
}
summary.push(...pages);
writeFileSync(`${out}/analysis-${label}.json`, JSON.stringify(all, null, 1));
writeFileSync(`${out}/summary-${label}.txt`, summary.join("\n") + "\n");
await browser.close();
console.log(summary.join("\n"));
