set -e -o pipefail
stop() { print -r -- "STOP: $*"; exit 1; }
print -r -- "step: ops-collector launcher fix (run ops-collector through Ops Web.app's ops-web-launch), $(TZ=America/New_York /bin/date '+%Y-%m-%d %H:%M ET')"
SW=$(/usr/sbin/sysctl -n vm.swapusage 2>/dev/null || print -r -- unknown)
print -r -- "swap (information only, never a stop): $SW"
H=${OPS_HOME:-$HOME}
LC=${OPS_LAUNCHCTL:-/bin/launchctl}
SKIP=${OPS_SKIP_LIVE_POLL:-0}
LABEL=net.secondbrain.ops-collector
BID=net.secondbrain.ops-web-helper
PLIST="$H/Library/LaunchAgents/$LABEL.plist"
APP="$H/Applications/Ops Web.app"
LAUNCHER="$APP/Contents/MacOS/ops-web-launch"
BKROOT="$H/.local/share/ops-centre/backups"
LATEST="$BKROOT/collector-launcher-latest.txt"

print -r -- "step: check the LaunchAgent plist"
[[ -f "$PLIST" ]] || stop "$PLIST is missing. Nothing changed."
/usr/bin/plutil -lint "$PLIST" >/dev/null 2>&1 || stop "$PLIST does not pass plutil -lint. Nothing changed."
print -r -- "plist OK: $PLIST"

print -r -- "step: check Ops Web.app and its launcher"
[[ -d "$APP" ]] || stop "$APP is missing. Nothing changed."
[[ -f "$LAUNCHER" ]] || stop "$LAUNCHER is missing. Nothing changed."
[[ -x "$LAUNCHER" ]] || stop "$LAUNCHER is not executable. Nothing changed."
/usr/bin/codesign --verify --strict "$APP" >/dev/null 2>&1 || stop "$APP does not pass codesign --verify --strict. Nothing changed."
GOTBID=$(/usr/bin/plutil -extract CFBundleIdentifier raw -o - "$APP/Contents/Info.plist" 2>/dev/null || print -r -- unknown)
[[ "$GOTBID" == "$BID" ]] || stop "$APP has CFBundleIdentifier '$GOTBID', expected '$BID'. Nothing changed."
print -r -- "launcher OK: $LAUNCHER (signed, $BID)"

print -r -- "step: back up the current plist"
TS=$(TZ=America/New_York /bin/date '+%Y%m%d-%H%M%S')
BK="$BKROOT/collector-launcher-$TS"
N=1
while [[ -e "$BK" ]]; do BK="$BKROOT/collector-launcher-$TS-$N"; N=$((N + 1)); done
/bin/mkdir -p "$BK" || stop "could not create $BK. Nothing changed."
/bin/cp -p "$PLIST" "$BK/$LABEL.plist" || stop "could not back up $PLIST. Nothing changed."
/usr/bin/cmp -s "$PLIST" "$BK/$LABEL.plist" || stop "the backup of $PLIST does not match the original. Nothing changed."
ORIG_SHA=$(/usr/bin/shasum -a 256 "$PLIST" | /usr/bin/awk '{print $1}')
ORIG0=$(/usr/bin/plutil -extract ProgramArguments.0 raw -o - "$PLIST" 2>/dev/null || print -r -- unknown)
if [[ "$ORIG0" == "$LAUNCHER" && -s "$LATEST" ]]; then
  print -r -- "plist already runs through ops-web-launch; keeping the earlier rollback pointer"
else
  print -r -- "$BK/$LABEL.plist" > "$LATEST.tmp.$$"
  /bin/mv -f "$LATEST.tmp.$$" "$LATEST" || stop "could not record the backup path in $LATEST. Plist unchanged."
fi
print -r -- "backup saved: $BK/$LABEL.plist"

print -r -- "step: update the plist (ProgramArguments[0] = ops-web-launch, AssociatedBundleIdentifiers)"
if /usr/bin/python3 - "$PLIST" "$LAUNCHER" "$BID" <<'PY'
import os, plistlib, sys, tempfile

path, launcher, bid = sys.argv[1], sys.argv[2], sys.argv[3]

def stop(msg):
    sys.stdout.write("STOP: " + msg + "\n")
    sys.exit(1)

with open(path, "rb") as f:
    raw = f.read()
fmt = plistlib.FMT_BINARY if raw.startswith(b"bplist00") else plistlib.FMT_XML
try:
    d = plistlib.loads(raw)
except Exception as e:
    stop("could not parse %s (%s). Plist unchanged." % (path, e))
if not isinstance(d, dict):
    stop("the plist root is not a dictionary. Plist unchanged.")
args = d.get("ProgramArguments")
if not isinstance(args, list) or not args or not all(isinstance(a, str) for a in args):
    stop("ProgramArguments is missing or not a list of strings. Plist unchanged.")

def show(label, dd):
    print(label + " ProgramArguments:")
    for i, a in enumerate(dd.get("ProgramArguments", [])):
        print("  %d => %s" % (i, a))
    if "AssociatedBundleIdentifiers" in dd:
        v = dd["AssociatedBundleIdentifiers"]
        print(label + " AssociatedBundleIdentifiers: " + ", ".join(v) if isinstance(v, list) else label + " AssociatedBundleIdentifiers: " + str(v))
    else:
        print(label + " AssociatedBundleIdentifiers: (not set)")

before = plistlib.loads(raw)
show("before:", before)

if args[0] == launcher:
    print("ProgramArguments[0] is already ops-web-launch; not prepending again")
else:
    d["ProgramArguments"] = [launcher] + list(args)
d["AssociatedBundleIdentifiers"] = [bid]

want_args = list(args) if args[0] == launcher else [launcher] + list(args)
if not (d["ProgramArguments"] == want_args):
    stop("internal check: ProgramArguments not as expected. Plist unchanged.")
for k, v in before.items():
    if k in ("ProgramArguments", "AssociatedBundleIdentifiers"):
        continue
    if k not in d or not (d[k] == v):
        stop("internal check: key %s would change. Plist unchanged." % k)
for k in d:
    if k not in before and not (k == "AssociatedBundleIdentifiers"):
        stop("internal check: unexpected new key %s. Plist unchanged." % k)

fd, tmp = tempfile.mkstemp(prefix=".ops-collector-launcher.", suffix=".plist", dir=os.path.dirname(path))
try:
    with os.fdopen(fd, "wb") as f:
        plistlib.dump(d, f, fmt=fmt, sort_keys=False)
    st = os.stat(path)
    os.chmod(tmp, st.st_mode & 0o7777)
    import subprocess
    r = subprocess.run(["/usr/bin/plutil", "-lint", tmp], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if not (r.returncode == 0):
        stop("the updated plist does not pass plutil -lint. Plist unchanged.")
    with open(tmp, "rb") as f:
        chk = plistlib.load(f)
    if not (chk == d):
        stop("the updated plist did not round-trip. Plist unchanged.")
    os.replace(tmp, path)
except BaseException:
    if os.path.exists(tmp):
        os.unlink(tmp)
    raise

with open(path, "rb") as f:
    after = plistlib.load(f)
show("after:", after)
PY
then :; else
  print -r -- "restoring the original plist from the backup after the failed update"
  /bin/cp -p "$BK/$LABEL.plist" "$PLIST.restore.$$" && /bin/mv -f "$PLIST.restore.$$" "$PLIST"
  stop "updating the plist failed. Original plist restored from $BK/$LABEL.plist; LaunchAgent not reloaded."
fi
/usr/bin/plutil -lint "$PLIST" >/dev/null 2>&1 || { /bin/cp -p "$BK/$LABEL.plist" "$PLIST"; stop "the updated plist fails plutil -lint. Original restored; LaunchAgent not reloaded."; }

print -r -- "step: reload the LaunchAgent"
UIDN=$(/usr/bin/id -u)
"$LC" bootout "gui/$UIDN/$LABEL" 2>/dev/null || true
/bin/sleep 1
if "$LC" bootstrap "gui/$UIDN" "$PLIST"; then :; else
  print -r -- "bootstrap failed; restoring the original plist from $BK/$LABEL.plist and reloading it"
  /bin/cp -p "$BK/$LABEL.plist" "$PLIST.restore.$$" && /bin/mv -f "$PLIST.restore.$$" "$PLIST"
  "$LC" bootout "gui/$UIDN/$LABEL" 2>/dev/null || true
  "$LC" bootstrap "gui/$UIDN" "$PLIST" 2>/dev/null || true
  stop "launchctl bootstrap of the updated plist failed. Original plist restored."
fi
"$LC" kickstart -k "gui/$UIDN/$LABEL" || print -r -- "note: launchctl kickstart returned non-zero (RunAtLoad may still start it)"
print -r -- "LaunchAgent reloaded"

if [[ "$SKIP" == 0 ]]; then
  print -r -- "step: wait 6 seconds for the first poll, then show status"
  /bin/sleep 6
  print -r -- "== running ops-collector / ops-web-launch processes =="
  /bin/ps -axo pid,ppid,etime,command | /usr/bin/python3 -c 'import os, sys
for i, line in enumerate(sys.stdin):
    names = [os.path.basename(t) for t in line.split()[3:]]
    if i == 0 or "ops-collector" in names or "ops-web-launch" in names:
        sys.stdout.write(line)'
  print -r -- "== fleet.json =="
  /usr/bin/python3 - "$H/Library/Application Support/ops-centre/fleet.json" <<'PY'
import json, sys
try:
    d = json.load(open(sys.argv[1]))
except Exception as e:
    print("  could not read fleet.json (%s)" % e)
    sys.exit(0)
print("updated_at=%s collector=%s this_mac=%s" % (d.get("updated_at"), d.get("collector"), d.get("this_mac")))
for h in d.get("hosts", []):
    print("  %-12s state=%-18s ep=%-12s fail=%s reason=%r" % (h.get("id"), h.get("state"), str(h.get("endpoint")), h.get("failures"), h.get("reason")))
PY
fi
print -r -- "apply-ops-collector-launcher: DONE"
UNDO=$(/usr/bin/head -n 1 "$LATEST" 2>/dev/null || print -r -- "$BK/$LABEL.plist")
print -r -- "to undo: run rollback-ops-collector-launcher.zsh (restores $UNDO)"
