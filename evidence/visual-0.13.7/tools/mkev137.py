"""Make the 0.13.7 evidence tools from the 0.13.6 ones (work/ops-s30d-0.13.6/ev) into work/ops-s30e-0.13.7/ev."""
from pathlib import Path

O = Path("/Users/Shared/GrokProjects/ops-centre/work")
S, D = O / "ops-s30d-0.13.6/ev", O / "ops-s30e-0.13.7/ev"
D.mkdir(exist_ok=True)


def rep(t: str, a: str, b: str) -> str:
    assert t.count(a) == 1, (t.count(a), a[:60])
    return t.replace(a, b)


# ---- states: the 0.13.6 ones plus "review" (David's 0.13.6 findings as fixture data)
m = (S / "mkstate136.py").read_text().replace("s30d-fixes-0.13.6", "s30e-fixes-0.13.7")
m += '''
# 0.13.7 "review": BotMachine refuses the ops-read key, MediaServer (observe-only) is unreachable with an alert from
# two days ago, Dirlume has only its version, AirHub has an alert from yesterday.
import shutil
rv = OUT / "review"
if rv.exists():
    shutil.rmtree(rv)
shutil.copytree(OUT / "full", rv)
iso = lambda s: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - s))
f = json.loads((rv / "fleet.json").read_text())
for h in f["hosts"]:
    if h["id"] == "botmachine":
        h.update(state="key-refused", health_state="key-refused", reason="key refused", sample=None, last_seen=None)
    if h["id"] == "mediaserver":
        h.update(state="unreachable", health_state="unreachable", reason="no route", sample=None, last_seen=iso(2 * 86400))
(rv / "fleet.json").write_text(json.dumps(f))
a = json.loads((rv / "alerts.json").read_text())
a["alerts"] += [
    {"acked": False, "first_seen": iso(2 * 86400 + 600), "host": "mediaserver", "key": "health:mediaserver:unreachable",
     "last_seen": iso(60), "level": "red", "rule": "health-unreachable", "text": "mediaserver unreachable"},
    {"acked": False, "first_seen": iso(86400), "host": "airhub", "key": "health:airhub:app:warn", "last_seen": iso(60),
     "level": "warn", "rule": "app-warn", "text": "airhub sample-notes warn"},
    {"acked": False, "first_seen": iso(1800), "host": "botmachine", "key": "conn:botmachine:key-refused",
     "last_seen": iso(60), "level": "red", "rule": "conn-key-refused",
     "text": "botmachine: ops-read key not installed there (SSHush \\u203a Install on host)"}]
(rv / "alerts.json").write_text(json.dumps(a))
(rv / "tiles.json").write_text(json.dumps({**json.loads((rv / "tiles.json").read_text()), "dirlume": {"version": "2.0.0-a4"}}))
print("review state ok")
'''
(D / "mkstate137.py").write_text(m)

# ---- captures: 1024 / 1280 / 1440 everywhere, every tile, plus mid-word breaks and heading fonts
c = (S / "cap136.mjs").read_text()
c = rep(c, '  const rs = getComputedStyle(document.documentElement); const T = (n) =>', r'''  // 0.13.7: a word split over two lines (BotMachi/ne), and the heading font sets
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
  const rs = getComputedStyle(document.documentElement); const T = (n) =>''')
c = rep(c, "return { tokens, fading,", "return { midword, wordsChecked, heads, tokens, fading,")
c = c.replace("0.13.6 evidence main: node cap136.mjs", "0.13.7 evidence main: node cap137.mjs")
c = rep(c, 'const VPS = stateName === "full" ? [[1440, 900, "desktop"], [1280, 800, "opsapp"], [1024, 768, "narrow"]] : [[1440, 900, "desktop"]];',
        'const VPS = [[1440, 900, "desktop"], [1280, 800, "opsapp"], [1024, 768, "narrow"]];')
c = rep(c, 'const PAGES = stateName === "full" ?', 'const PAGES = (stateName === "full" || stateName === "review") ?')
c = rep(c, 'misaligned=${res.spacing.misaligned.length} errs=${errs.length}`);',
        'misaligned=${res.spacing.misaligned.length} midword=${res.midword.length}/${res.wordsChecked} h2sets=${Object.keys(res.heads).filter((k) => k.startsWith("H2")).length} errs=${errs.length}`);')
# tiles at every width
c = rep(c, '''  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, bypassCSP: true });
  const p = await ctx.newPage();''', '''  for (const [tw, th] of [[1440, 900], [1280, 800], [1024, 768]]) {
  const ctx = await browser.newContext({ viewport: { width: tw, height: th }, deviceScaleFactor: 1, bypassCSP: true });
  const p = await ctx.newPage();''')
c = rep(c, "/^(Backups|Dirlume|Drives|Library)$/", "/^(Backups|Dirlume|Drives|Library|Minecraft|Models|Research|Computer actions|Alerts)$/")
c = rep(c, "tiles/tile-${stateName}-${theme}-${i.t.toLowerCase()}.png", "tiles/tile-${stateName}-${theme}-${tw}-${i.t.toLowerCase().replace(/ /g, '-')}.png")
c = rep(c, "width: Math.min(1440, i.w + 12)", "width: Math.min(tw, i.w + 12)")
c = rep(c, "summary.push(`tiles-${stateName}-${theme} ", "summary.push(`tiles-${stateName}-${theme}-${tw} ")
c = rep(c, "  await ctx.close();\n}\nwriteFileSync", "  await ctx.close();\n  }\n}\nwriteFileSync")
(D / "cap137.mjs").write_text(c)
(D / "pixscan137.mjs").write_text((S / "pixscan136.mjs").read_text().replace("136", "137"))
nm = D / "node_modules"
if not nm.exists():
    nm.symlink_to((S / "node_modules").resolve())
print("ev tools ok")
