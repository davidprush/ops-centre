#!/bin/zsh -f
# 0.13.7 evidence: ops-web 0.13.7 (dev venv) with a scratch actions fleet (ops_agent.relocfleet.make_fleet: files only, no
# service is started by a GET) on a free loopback port. Only PIDs started here are stopped.
W=/Users/Shared/GrokProjects/ops-centre/work/ops-s30e-0.13.7; E=$W/ev; PORT=18595; OUT=$E/web/actions; AF=$E/actfleet
mkdir -p $OUT
if /usr/sbin/lsof -nP -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; then print "port $PORT busy"; exit 2; fi
rm -rf $AF; $W/venv-dev/bin/python -c "from ops_agent.relocfleet import make_fleet; make_fleet('$AF')"
S=$E/states/review
$W/venv-dev/bin/ops-web serve --state-dir $S --hostmap $S/hostmap.json --stale-after 1e9 --host 127.0.0.1 --port $PORT --actions-fleet $AF >$OUT/serve.log 2>&1 &
pid=$!
for i in {1..50}; do curl -s -o /dev/null http://127.0.0.1:$PORT/healthz && break; sleep 0.2; done
( cd $E && node capact137.mjs http://127.0.0.1:$PORT $OUT ) > $OUT/cap.log 2>&1
print "actions exit $?"; curl -s http://127.0.0.1:$PORT/ > $OUT/page-review-actions.html
kill $pid; wait $pid 2>/dev/null
cat $OUT/actions-checks.txt
