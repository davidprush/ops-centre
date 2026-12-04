#!/bin/zsh -f
# 0.13.10 fix 2 check: ops-web 0.13.10 (dev venv, review fixture) on a free loopback port, actions off and on (scratch
# make_fleet, files only); geo1310.mjs sweeps the scroll range. Only PIDs started here are stopped. Usage: rungeo1310.zsh <outdir>
W=/Users/Shared/GrokProjects/ops-centre/work/ops-s30h-0.13.10; E=$W/ev; PORT=18695; OUT=${1:a}; [[ -n $1 ]] || OUT=$E/geo; AF=$E/actfleet
mkdir -p $OUT
if /usr/sbin/lsof -nP -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; then print "port $PORT busy"; exit 2; fi
print "port $PORT free (lsof: no listener)" > $OUT/port-check.txt
[[ -d $AF ]] || $W/venv-dev/bin/python -c "from ops_agent.relocfleet import make_fleet; make_fleet('$AF')"
S=$E/states/review
for mode in off on; do
  extra=(); [[ $mode == on ]] && extra=(--actions-fleet $AF)
  $W/venv-dev/bin/ops-web serve --state-dir $S --hostmap $S/hostmap.json --stale-after 1e9 --host 127.0.0.1 --port $PORT $extra >$OUT/serve-$mode.log 2>&1 &
  pid=$!
  for i in {1..50}; do curl -s -o /dev/null http://127.0.0.1:$PORT/healthz && break; sleep 0.2; done
  ( cd $E && node geo1310.mjs http://127.0.0.1:$PORT $OUT actions-$mode ) > $OUT/geo-$mode.log 2>&1
  print "$mode exit $?"
  kill $pid; wait $pid 2>/dev/null
done
cat $OUT/geo-actions-*.txt
