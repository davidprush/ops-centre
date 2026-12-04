#!/bin/zsh -f
# 0.13.11 evidence: ops-web 0.13.11 (dev venv) on a free loopback port, review fixture, actions off and on (scratch
# make_fleet, files only); cap1311.mjs. Only PIDs started here are stopped. Usage: runcap1311.zsh <outdir> [css-override]
W=/Users/Shared/GrokProjects/ops-centre/work/ops-s30i-0.13.11; E=$W/ev; PORT=18697; OUT=${1:a}; AF=$E/actfleet
mkdir -p $OUT
if /usr/sbin/lsof -nP -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; then print "port $PORT busy"; exit 2; fi
print "port $PORT free (lsof: no listener)" > $OUT/port-check.txt
[[ -d $AF ]] || $W/venv-dev/bin/python -c "from ops_agent.relocfleet import make_fleet; make_fleet('$AF')"
S=$E/states/review1311
T=/Users/Shared/GrokProjects/ops-centre/s30i-fixes-0.13.11
if [[ ! -s $E/sshush-stub.txt ]]; then $W/venv-dev/bin/python -c "import sys; from pathlib import Path; sys.path.insert(0, '$T/source/tools'); import stubsshush; print(*stubsshush.install(Path('$E/sshush')))" > $E/sshush-stub.txt; fi
read KX KS < $E/sshush-stub.txt
for mode in off on; do
  extra=(--keys-sshush $KX --keys-state $KS); [[ $mode == on ]] && extra+=(--actions-fleet $AF)
  $W/venv-dev/bin/ops-web serve --state-dir $S --hostmap $S/hostmap.json --stale-after 1e9 --host 127.0.0.1 --port $PORT $extra >$OUT/serve-$mode.log 2>&1 &
  pid=$!
  for i in {1..50}; do curl -s -o /dev/null http://127.0.0.1:$PORT/healthz && break; sleep 0.2; done
  ( cd $E && node cap1311.mjs http://127.0.0.1:$PORT $OUT actions-$mode ) > $OUT/cap-$mode.log 2>&1
  print "$mode exit $?"
  kill $pid; wait $pid 2>/dev/null
done
