#!/bin/zsh -f
# 0.13.7 evidence: the real Ops.app 0.12.0 (work/appbuild, not installed) launched on BotMachine's own console session,
# online (ops-web 0.13.7 dev on a free loopback port, "review" fixture) and offline (a closed port -> ops-agent 0.11.2's
# local view). --snapshot-out writes the window's web view as PNG. Only PIDs started here are stopped.
W=/Users/Shared/GrokProjects/ops-centre/work/ops-s30e-0.13.7; E=$W/ev; OUT=$E/app; APP=$W/appbuild/Ops.app/Contents/MacOS/Ops
PORT=18598; DEAD=18599; mkdir -p $OUT
for p in $PORT $DEAD; do if /usr/sbin/lsof -nP -iTCP:$p -sTCP:LISTEN >/dev/null 2>&1; then print "port $p busy"; exit 2; fi; done
print "ports $PORT and $DEAD free (lsof: no listener)" > $OUT/port-check.txt
S=$E/states/review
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
shot opsapp-offline "http://127.0.0.1:$DEAD/"
kill $web; wait $web 2>/dev/null
# the offline local view as Ops.app renders it (ops-agent local-view --html), both themes, for the browser captures
$W/venv-dev/bin/ops-agent local-view --html --last-seen 2026-12-03T17:42:00Z > $OUT/localview-huddy.html 2>$OUT/localview.err
$W/venv-dev/bin/ops-agent local-view --html --theme slate --last-seen 2026-12-03T17:42:00Z > $OUT/localview-slate.html 2>>$OUT/localview.err
ls -la $OUT | tail -n +2 | awk '{print $5, $9}'
