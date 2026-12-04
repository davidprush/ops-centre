#!/bin/zsh -f
# evidence: WKWebView geometry of the real Ops.app 0.12.0 (work/appbuild) at 1440x900, off and on, both themes.
W=/Users/Shared/GrokProjects/ops-centre/work/ops-s30i-0.13.11; E=$W/ev; OUT=$E/appgeo; APP=$W/appbuild/Ops.app/Contents/MacOS/Ops
PORT=18798; PX=18796; mkdir -p $OUT
for p in $PORT $PX; do if /usr/sbin/lsof -nP -iTCP:$p -sTCP:LISTEN >/dev/null 2>&1; then print "port $p busy"; exit 2; fi; done
print "ports $PORT and $PX free (lsof: no listener)" > $OUT/port-check.txt
S=$E/states/review1311; AF=$E/actfleet
for mode in off on; do
  extra=(); [[ $mode == on ]] && extra=(--actions-fleet $AF)
  $W/venv-dev/bin/ops-web serve --state-dir $S --hostmap $S/hostmap.json --stale-after 1e9 --host 127.0.0.1 --port $PORT $extra >$OUT/serve-$mode.log 2>&1 &
  web=$!
  /opt/homebrew/bin/python3.13 $E/appprobe.py $PX $PORT >$OUT/proxy-$mode.log 2>&1 &
  px=$!
  for i in {1..50}; do curl -s -o /dev/null http://127.0.0.1:$PX/healthz && break; sleep 0.2; done
  for th in huddy slate; do
    q=""; [[ $th == slate ]] && q="?theme=slate"
    f=$OUT/app-$mode-$th; rm -f $f.png $f.json
    $APP --url "http://127.0.0.1:$PX/$q" --agent $W/venv-dev/bin/ops-agent --snapshot-out $f.png --measure-out $f.json >$f.log 2>&1 &
    pid=$! n=0
    while (( n < 40 )); do [[ -s $f.png && -s $f.json ]] && break; sleep 0.5; n=$((n+1)); done
    sleep 1; kill $pid 2>/dev/null; wait $pid 2>/dev/null
    print "$mode $th: $(/usr/bin/python3 -c "import json,sys;print(json.loads(json.load(open('$f.json'))['title']))" 2>&1)"
  done
  kill $px $web; wait $px $web 2>/dev/null
done
