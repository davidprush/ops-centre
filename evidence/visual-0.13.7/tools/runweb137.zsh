#!/bin/zsh -f
# 0.13.7 evidence: ops-web 0.13.7 (dev venv) on a free loopback port, one fixture state at a time; headless captures.
# Only PIDs started here are stopped.
W=/Users/Shared/GrokProjects/ops-centre/work/ops-s30e-0.13.7; E=$W/ev; PORT=18597; OUT=$E/web
mkdir -p $OUT
if /usr/sbin/lsof -nP -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; then print "port $PORT busy"; exit 2; fi
print "port $PORT free (lsof: no listener)" > $OUT/port-check.txt
for st in ${@:-review full empty}; do
  S=$E/states/$st
  $W/venv-dev/bin/ops-web serve --state-dir $S --hostmap $S/hostmap.json --stale-after 1e9 --host 127.0.0.1 --port $PORT >$OUT/serve-$st.log 2>&1 &
  pid=$!
  for i in {1..50}; do curl -s -o /dev/null http://127.0.0.1:$PORT/healthz && break; sleep 0.2; done
  ( cd $E && node cap137.mjs http://127.0.0.1:$PORT $OUT $st ) > $OUT/cap-$st.log 2>&1
  print "$st exit $?"
  kill $pid; wait $pid 2>/dev/null
done
