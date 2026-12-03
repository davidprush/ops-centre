#!/bin/zsh -f
# Control run for the checks: the same 0.13.7 page with 0.13.6's ops.css swapped in (Playwright route), review fixture,
# HUDdy and Slate at 1024 / 1280 / 1440. Shows that the mid-word / heading checks do see what David saw in 0.13.6.
W=/Users/Shared/GrokProjects/ops-centre/work/ops-s30e-0.13.7; E=$W/ev; PORT=18596; OUT=$E/control
T=/Users/Shared/GrokProjects/ops-centre/s30e-fixes-0.13.7
mkdir -p $OUT
if /usr/sbin/lsof -nP -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; then print "port $PORT busy"; exit 2; fi
git -C $T show ca30951:source/packages/ops-web/src/ops_web/static/ops.css > $OUT/ops-0.13.6.css
S=$E/states/review
$W/venv-dev/bin/ops-web serve --state-dir $S --hostmap $S/hostmap.json --stale-after 1e9 --host 127.0.0.1 --port $PORT >$OUT/serve.log 2>&1 &
pid=$!
for i in {1..50}; do curl -s -o /dev/null http://127.0.0.1:$PORT/healthz && break; sleep 0.2; done
sed -e 's#^const \[base, out\] = process.argv.slice(2);#const [base, out] = process.argv.slice(2); const CSS136 = (await import("node:fs")).readFileSync(out + "/ops-0.13.6.css", "utf8");#' \
    -e 's#const page = await ctx.newPage(); const errs = \[\];#const page = await ctx.newPage(); const errs = []; await page.route("**/*.css*", (r) => /ops\\.css/.test(r.request().url()) ? r.fulfill({ status: 200, contentType: "text/css", body: CSS136 }) : r.continue());#' \
    -e 's#const PAGES = (stateName === "full" || stateName === "review") ?#const PAGES = false ?#' \
    -e 's#^  for (const \[tw, th\] of \[\[1440, 900\], \[1280, 800\], \[1024, 768\]\]) {#  for (const [tw, th] of []) {#' $E/cap137.mjs > $E/capctl137.mjs
( cd $E && node capctl137.mjs http://127.0.0.1:$PORT $OUT review ) > $OUT/cap.log 2>&1
print "control exit $?"
kill $pid; wait $pid 2>/dev/null
grep -c 'route' $E/capctl137.mjs
