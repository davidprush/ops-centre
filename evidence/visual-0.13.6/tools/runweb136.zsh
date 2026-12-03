#!/bin/zsh -f
# 0.13.6 evidence: ops-web 0.13.6 (dev venv) on a free loopback port, one fixture state at a time; headless captures;
# plus the Host allowlist answers (fix 3). Only PIDs started here are stopped.
W=/Users/Shared/GrokProjects/ops-centre/work/ops-s30d-0.13.6; E=$W/ev; PORT=18590; OUT=$E/web
mkdir -p $OUT
if /usr/sbin/lsof -nP -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; then print "port $PORT busy"; exit 2; fi
print "port $PORT free (lsof: no listener)" > $OUT/port-check.txt
for st in full tm-newest tm-notmounted tm-noaccess tm-nodest empty; do
  S=$E/states/$st
  $W/venv-dev/bin/ops-web serve --state-dir $S --hostmap $S/hostmap.json --stale-after 1e9 --host 127.0.0.1 --port $PORT >$OUT/serve-$st.log 2>&1 &
  pid=$!
  for i in {1..50}; do curl -s -o /dev/null http://127.0.0.1:$PORT/healthz && break; sleep 0.2; done
  if [[ $st == full ]]; then
    {
      for h in 127.0.0.1:$PORT localhost:$PORT '[::1]:'$PORT 127.0.0.1 localhost evil.example evil.example:$PORT 0.0.0.0:$PORT localhost:1; do
        print -r -- "Host: $h -> $(curl -s -o /dev/null -w '%{http_code}' -H "Host: $h" http://127.0.0.1:$PORT/)"
      done
      print -r -- "no Host header -> $(printf 'GET / HTTP/1.0\r\n\r\n' | nc 127.0.0.1 $PORT | head -1 | tr -d '\r')"
      print -r -- "body for evil.example: $(curl -s -H 'Host: evil.example' http://127.0.0.1:$PORT/)"
    } > $OUT/host-allowlist.txt
  fi
  ( cd $E && node cap136.mjs http://127.0.0.1:$PORT $OUT $st ) > $OUT/cap-$st.log 2>&1
  print "$st exit $?"
  kill $pid; wait $pid 2>/dev/null
done
