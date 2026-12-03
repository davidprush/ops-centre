#!/bin/zsh -f
# 0.13.8 control: the same captures with 0.13.7's ops.css served in place of 0.13.8's (Playwright route), actions off,
# so the checks are shown to catch the ellipsis and the cut buttons; then the real Ops.app windows against the headless
# captures at 1440x900. Only PIDs started here are stopped.
W=/Users/Shared/GrokProjects/ops-centre/work/ops-s30f-0.13.8; E=$W/ev; PORT=18696; OUT=$E/control
if /usr/sbin/lsof -nP -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; then print "port $PORT busy"; exit 2; fi
print "port $PORT free (lsof: no listener)" > $OUT/port-check.txt
S=$E/states/review
$W/venv-dev/bin/ops-web serve --state-dir $S --hostmap $S/hostmap.json --stale-after 1e9 --host 127.0.0.1 --port $PORT >$OUT/serve.log 2>&1 &
pid=$!
for i in {1..50}; do curl -s -o /dev/null http://127.0.0.1:$PORT/healthz && break; sleep 0.2; done
( cd $E && CSS_OVERRIDE=$OUT/ops-0.13.7.css node cap138.mjs http://127.0.0.1:$PORT $OUT css137 ) > $OUT/cap.log 2>&1
print "control exit $?"
kill $pid; wait $pid 2>/dev/null
A=$E/app138; H=$E/web138/shots
( cd $E && node cmpapp138.mjs $A/compare-headless.txt $A/opsapp-online-huddy.png $H/web-actions-off-huddy-1440x900.png $A/opsapp-online-slate.png $H/web-actions-off-slate-1440x900.png $A/opsapp-actions-huddy.png $H/web-actions-on-huddy-1440x900.png $A/opsapp-actions-slate.png $H/web-actions-on-slate-1440x900.png ) > $A/compare.log 2>&1
print "compare exit $?"
