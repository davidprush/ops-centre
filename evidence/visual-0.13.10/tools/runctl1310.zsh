#!/bin/zsh -f
# 0.13.10 control: the same captures and the geometry sweep with 0.13.9's ops.css served in place of 0.13.10's (Playwright
# route), actions off and on, so the checks are shown to catch the cards covered at 1440x900 with Computer actions on (the 0.13.9 fault); then the
# real Ops.app windows against the headless captures at 1440x900 (cmp1310.zsh). SKIPGEO=1 re-runs only the captures.
# Only PIDs started here are stopped.
W=/Users/Shared/GrokProjects/ops-centre/work/ops-s30h-0.13.10; E=$W/ev; PORT=18696; OUT=$E/control; AF=$E/actfleet
mkdir -p $OUT
if /usr/sbin/lsof -nP -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; then print "port $PORT busy"; exit 2; fi
print "port $PORT free (lsof: no listener)" > $OUT/port-check.txt
(cd /Users/Shared/GrokProjects/ops-centre/s30h-fixes-0.13.10 && git show v0.13.9:source/packages/ops-web/src/ops_web/static/ops.css) > $OUT/ops-0.13.9.css
S=$E/states/review
for mode in off on; do
  extra=(); [[ $mode == on ]] && extra=(--actions-fleet $AF)
  $W/venv-dev/bin/ops-web serve --state-dir $S --hostmap $S/hostmap.json --stale-after 1e9 --host 127.0.0.1 --port $PORT $extra >$OUT/serve-$mode.log 2>&1 &
  pid=$!
  for i in {1..50}; do curl -s -o /dev/null http://127.0.0.1:$PORT/healthz && break; sleep 0.2; done
  ( cd $E && CSS_OVERRIDE=$OUT/ops-0.13.9.css node cap1310.mjs http://127.0.0.1:$PORT $OUT css139-actions-$mode ) > $OUT/cap-$mode.log 2>&1
  print "control cap $mode exit $?"
  [[ -n ${SKIPGEO:-} ]] || ( cd $E && CSS_OVERRIDE=$OUT/ops-0.13.9.css node geo1310.mjs http://127.0.0.1:$PORT $OUT/geo css139-actions-$mode ) > $OUT/geo-$mode.log 2>&1
  print "control geo $mode exit $?"
  kill $pid; wait $pid 2>/dev/null
done
