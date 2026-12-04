#!/bin/zsh -f
# 0.13.11 evidence: the real Ops.app 0.12.0 (work/appbuild, not installed) launched on BotMachine's own console session,
# online against ops-web 0.13.11 dev on a free loopback port ("review" fixture), actions off and on (scratch make_fleet).
# The window's web view is 1440x900; --snapshot-out writes it as PNG at rest. Only PIDs started here are stopped.
W=/Users/Shared/GrokProjects/ops-centre/work/ops-s30i-0.13.11; E=$W/ev; OUT=$E/app1311; APP=$W/appbuild/Ops.app/Contents/MacOS/Ops
PORT=18798; DEAD=18799; mkdir -p $OUT
for p in $PORT $DEAD; do if /usr/sbin/lsof -nP -iTCP:$p -sTCP:LISTEN >/dev/null 2>&1; then print "port $p busy"; exit 2; fi; done
print "ports $PORT and $DEAD free (lsof: no listener)" > $OUT/port-check.txt
S=$E/states/review1311
$W/venv-dev/bin/ops-web serve --state-dir $S --hostmap $S/hostmap.json --stale-after 1e9 --host 127.0.0.1 --port $PORT >$OUT/serve.log 2>&1 &
web=$!
for i in {1..50}; do curl -s -o /dev/null http://127.0.0.1:$PORT/healthz && break; sleep 0.2; done
shot() {  # shot <name> <url> [extra args]
  local name=$1 url=$2; shift 2; rm -f $OUT/$name.png $OUT/$name-measure.json
  $APP --url "$url" --agent $W/venv-dev/bin/ops-agent --snapshot-out $OUT/$name.png --measure-out $OUT/$name-measure.json "$@" >$OUT/$name.log 2>&1 &
  local pid=$! n=0
  while (( n < 40 )); do [[ -s $OUT/$name.png ]] && break; sleep 0.5; n=$((n+1)); done
  sleep 1; kill $pid 2>/dev/null; wait $pid 2>/dev/null
  if [[ -s $OUT/$name.png ]]; then print "$name: captured $(/usr/bin/sips -g pixelWidth -g pixelHeight $OUT/$name.png | awk '/pixel/{printf "%s ", $2}')"; else print "$name: NO capture"; fi
}
shot opsapp-online-huddy "http://127.0.0.1:$PORT/"
shot opsapp-online-slate "http://127.0.0.1:$PORT/?theme=slate"
kill $web; wait $web 2>/dev/null
AF=$E/actfleet; [[ -d $AF ]] || $W/venv-dev/bin/python -c "from ops_agent.relocfleet import make_fleet; make_fleet('$AF')"
$W/venv-dev/bin/ops-web serve --state-dir $S --hostmap $S/hostmap.json --stale-after 1e9 --host 127.0.0.1 --port $PORT --actions-fleet $AF >$OUT/serve-actions.log 2>&1 &
web=$!
for i in {1..50}; do curl -s -o /dev/null http://127.0.0.1:$PORT/healthz && break; sleep 0.2; done
shot opsapp-actions-huddy "http://127.0.0.1:$PORT/"
shot opsapp-actions-slate "http://127.0.0.1:$PORT/?theme=slate"
kill $web; wait $web 2>/dev/null
ls -la $OUT | tail -n +2 | awk '{print $5, $9}'
