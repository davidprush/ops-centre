# ---- HUDdy Themes 1.2: HUDdy Slate files + bat, delta, eza, lazygit, fzf, Atuin and yazi themes (any Mac; safe to paste again) ----
# Installs theme FILES only. It changes no active theme anywhere: HUDdy stays what you see until you opt in (the last lines
# print how, per app). Needs ~/Downloads/huddy-themes-1.2.zip (or HUDDY_ZIP=/path/to/huddy-themes-1.2.zip).
( set -e -o pipefail
  cd ~
  echo "== HUDdy Themes 1.2 · pre-check (report only)"
  TB=$( { /sbin/ifconfig bridge0 2>/dev/null || true; } | /usr/bin/awk '/status:/ {print $2}')
  if [ "$TB" = "active" ]; then echo "docked: yes (Thunderbolt Bridge up)"; else echo "docked: no (Thunderbolt Bridge ${TB:-absent}; not needed here)"; fi
  OLL=$( /usr/bin/curl -s -m 3 -o /dev/null -w '%{http_code}' http://127.0.0.1:11434/api/version || true )
  if [ "$OLL" = "200" ]; then echo "Ollama: answering (not used by themes)"; else echo "Ollama: not answering here (${OLL:-no reply}; not used by themes)"; fi
  echo "swap: $(/usr/sbin/sysctl -n vm.swapusage)"
  ZIP="${HUDDY_ZIP:-$HOME/Downloads/huddy-themes-1.2.zip}"
  if [ ! -f "$ZIP" ]; then
    echo "STOP: $ZIP not found. Save huddy-themes-1.2.zip in Downloads (or set HUDDY_ZIP=/path/to/it), then paste again. Nothing changed."
    exit 2
  fi
  TMPB="${TMPDIR:-/tmp}"; TMPB="${TMPB%/}"
  WORK=$(/usr/bin/mktemp -d "$TMPB/ops-s24-ops-themes.XXXXXX")
  trap '/bin/rm -rf "$WORK"' EXIT
  echo "working folder: $WORK"
  /usr/bin/ditto -x -k "$ZIP" "$WORK"
  P="$WORK/huddy-themes-1.2"
  [ -f "$P/MANIFEST.sha256" ] || { echo "STOP: $ZIP is not the HUDdy Themes 1.2 zip (no huddy-themes-1.2/MANIFEST.sha256). Nothing changed."; exit 2; }
  ( cd "$P" && /usr/bin/shasum -a 256 -c --quiet MANIFEST.sha256 ) || { echo "STOP: the zip does not match its MANIFEST. Nothing changed."; exit 2; }
  echo "zip: MANIFEST OK ($(/usr/bin/wc -l < "$P/MANIFEST.sha256" | /usr/bin/tr -d ' ') files)"
  N=0; C=0
  put() {  # put <file in pack> <destination>
    if [ -f "$2" ] && /usr/bin/cmp -s "$P/$1" "$2"; then C=$((C+1)); return 0; fi
    /bin/mkdir -p "$(/usr/bin/dirname "$2")"
    if [ -f "$2" ]; then /bin/cp -p "$2" "$2.huddy-backup.$(/bin/date +%Y%m%d-%H%M%S)"; fi
    /usr/bin/install -m 644 "$P/$1" "$2"; N=$((N+1)); echo "installed: $2"
  }
  CFG="${XDG_CONFIG_HOME:-$HOME/.config}"
  KEEP="$CFG/huddy-themes/1.2"
  echo "== Ghostty, bpytop, btop: Slate theme files next to HUDdy"
  put ghostty/HUDdy-Slate "$HOME/.config/ghostty/themes/HUDdy-Slate"
  put bpytop/huddy-slate.theme "$HOME/.config/bpytop/themes/huddy-slate.theme"
  if [ -x /opt/homebrew/bin/btop ] || command -v btop >/dev/null || [ -d "$CFG/btop" ]; then
    put btop/huddy-slate.theme "$CFG/btop/themes/huddy-slate.theme"
  else echo "btop: not installed, skipped"; fi
  echo "== bat (and delta's syntax colours)"
  BATD="$CFG/bat"; if command -v bat >/dev/null; then BATD=$(bat --config-dir); fi
  B0=$N
  put bat/HUDdy.tmTheme "$BATD/themes/HUDdy.tmTheme"
  put bat/HUDdy-Slate.tmTheme "$BATD/themes/HUDdy-Slate.tmTheme"
  if command -v bat >/dev/null; then
    if [ $N -gt $B0 ] || ! bat --list-themes 2>/dev/null | /usr/bin/grep -qx 'HUDdy-Slate'; then bat cache --build >/dev/null; echo "bat: theme cache rebuilt"; fi
    bat --list-themes 2>/dev/null | /usr/bin/grep -Ex 'HUDdy|HUDdy-Slate' | /usr/bin/sed 's/^/bat lists: /'
  else echo "bat: not installed (brew install bat); the themes are ready for it"; fi
  echo "== yazi flavors"
  for f in huddy huddy-slate; do
    for x in flavor.toml tmtheme.xml README.md; do put "yazi/$f.yazi/$x" "$CFG/yazi/flavors/$f.yazi/$x"; done
  done
  echo "== Atuin themes"
  put atuin/huddy.toml "$CFG/atuin/themes/huddy.toml"
  put atuin/huddy-slate.toml "$CFG/atuin/themes/huddy-slate.toml"
  echo "== delta, eza, lazygit, fzf (kept aside; nothing reads them until you opt in)"
  for f in delta/huddy.gitconfig delta/huddy-slate.gitconfig eza/huddy.yml eza/huddy-slate.yml lazygit/huddy.yml lazygit/huddy-slate.yml fzf/huddy.fzfrc fzf/huddy-slate.fzfrc obsidian/HUDdy-Slate/theme.css obsidian/HUDdy-Slate/manifest.json vscode/huddy-slate-theme/package.json vscode/huddy-slate-theme/themes/HUDdy-Slate-color-theme.json; do
    put "$f" "$KEEP/$f"
  done
  echo "== summary: $N installed, $C already current; no active theme was changed"
  echo "To opt in to HUDdy Slate (each line is optional, one app at a time):"
  echo "  Ghostty:  set 'theme = HUDdy-Slate' in ~/.config/ghostty/config (HUDdy stays until you do)"
  echo "  bpytop:   color_theme=\"+huddy-slate\" in ~/.config/bpytop/bpytop.conf   btop: color_theme = \"huddy-slate\""
  echo "  bat:      export BAT_THEME=HUDdy-Slate     delta: [include] path = $KEEP/delta/huddy-slate.gitconfig"
  echo "  eza:      ln -sf $KEEP/eza/huddy-slate.yml $CFG/eza/theme.yml"
  echo "  lazygit:  LG_CONFIG_FILE=\"\$HOME/Library/Application Support/lazygit/config.yml,$KEEP/lazygit/huddy-slate.yml\" lazygit"
  echo "  fzf:      export FZF_DEFAULT_OPTS_FILE=$KEEP/fzf/huddy-slate.fzfrc"
  echo "  Atuin:    [theme] name = \"huddy-slate\" in $CFG/atuin/config.toml"
  echo "  yazi:     [flavor] dark = \"huddy-slate\" in $CFG/yazi/theme.toml"
  echo "Done."
)
