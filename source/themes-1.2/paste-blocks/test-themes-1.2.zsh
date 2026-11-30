#!/bin/zsh
# Tests the HUDdy Themes 1.2 paste block with scratch HOMEs under ${TMPDIR:-/tmp} (never the real ~): fresh, upgrade from
# Themes 1.1 (its Ghostty and bpytop/btop blocks pasted first), rerun (idempotent), missing zip, and a zip that fails
# its MANIFEST. Interactive zsh (-i) reads the block from stdin, as a paste would.
# Usage: test-themes-1.2.zsh <huddy-themes-1.2.zip>
setopt pipefail
B=${0:A:h}; ZIP=${1:?usage: test-themes-1.2.zsh <huddy-themes-1.2.zip>}; ZIP=${ZIP:A}
T=${TMPDIR:-/tmp}; T=${T%/}/ops-s24-ops-blocktest; rm -rf $T; mkdir -p $T
P=$T/pack; mkdir -p $P; ditto -x -k $ZIP $P; P=$P/huddy-themes-1.2
pass=0; fail=0
ok() { if eval "$2"; then echo "PASS $1"; pass=$((pass+1)); else echo "FAIL $1  [$2]"; fail=$((fail+1)); fi }
paste() { local h=$1 blk=$2; env -i HOME=$h TMPDIR=$h/tmp/ PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin USER=$USER LOGNAME=$USER /bin/zsh -f -i -o interactivecomments < $blk 2>&1; }
newhome() { mkdir -p $T/$1/tmp $T/$1/Downloads; [[ ${2:-zip} == zip ]] && cp $ZIP $T/$1/Downloads/huddy-themes-1.2.zip; echo $T/$1; }
BLK=$B/huddy-themes-1.2.zsh
slate_files() {  # every file the block installs, as <pack path>|<home path>
  local h=$1 c=$1/.config k=$1/.config/huddy-themes/1.2 bd=$1/.config/bat
  command -v bat >/dev/null && bd=$(env -i HOME=$h PATH=/opt/homebrew/bin:/usr/bin:/bin bat --config-dir)
  print -l "ghostty/HUDdy-Slate|$c/ghostty/themes/HUDdy-Slate" "bpytop/huddy-slate.theme|$c/bpytop/themes/huddy-slate.theme" \
    "bat/HUDdy.tmTheme|$bd/themes/HUDdy.tmTheme" "bat/HUDdy-Slate.tmTheme|$bd/themes/HUDdy-Slate.tmTheme" \
    "atuin/huddy.toml|$c/atuin/themes/huddy.toml" "atuin/huddy-slate.toml|$c/atuin/themes/huddy-slate.toml"
  if command -v btop >/dev/null || [ -d $c/btop ]; then print -r -- "btop/huddy-slate.theme|$c/btop/themes/huddy-slate.theme"; fi
  for f in huddy huddy-slate; do for x in flavor.toml tmtheme.xml README.md; do print -r -- "yazi/$f.yazi/$x|$c/yazi/flavors/$f.yazi/$x"; done; done
  for f in delta/huddy.gitconfig delta/huddy-slate.gitconfig eza/huddy.yml eza/huddy-slate.yml lazygit/huddy.yml lazygit/huddy-slate.yml fzf/huddy.fzfrc fzf/huddy-slate.fzfrc obsidian/HUDdy-Slate/theme.css obsidian/HUDdy-Slate/manifest.json vscode/huddy-slate-theme/package.json vscode/huddy-slate-theme/themes/HUDdy-Slate-color-theme.json; do print -r -- "$f|$k/$f"; done
}
all_match() { local l; for l in $(slate_files $1); do cmp -s $P/${l%%|*} ${l#*|} || { echo "  differs: ${l#*|}"; return 1; }; done; }
no_active() {  # no file that makes a theme active was written
  local c=$1/.config
  [[ ! -e $c/ghostty/config && ! -e $c/bpytop/bpytop.conf && ! -e $c/btop/btop.conf && ! -e $c/eza/theme.yml \
     && ! -e $c/atuin/config.toml && ! -e $c/yazi/theme.toml && ! -e $c/bat/config && ! -e $1/.gitconfig ]]
}

echo "### fresh home: paste twice"
H=$(newhome f1); paste $H $BLK > $T/f1-run1.log; paste $H $BLK > $T/f1-run2.log
NF=$(slate_files $H | wc -l | tr -d ' ')
ok "f1 MANIFEST checked" "grep -q 'zip: MANIFEST OK' $T/f1-run1.log"
ok "f1 all $NF files installed, identical to the pack" "all_match $H && grep -q \"summary: $NF installed, 0 already current\" $T/f1-run1.log"
ok "f1 rerun changes nothing" "grep -q \"summary: 0 installed, $NF already current\" $T/f1-run2.log"
ok "f1 no active theme set" "no_active $H"
ok "f1 no backups" "[ \$(find $H -name '*.huddy-backup.*' | wc -l) = 0 ]"
ok "f1 staging removed" "[ \$(ls $H/tmp | grep -c ops-s24-ops-themes) = 0 ]"
ok "f1 staged under ops-s24-ops-*" "grep -q 'working folder: $H/tmp/ops-s24-ops-themes.' $T/f1-run1.log"
if command -v bat >/dev/null; then ok "f1 bat lists HUDdy-Slate" "grep -q 'bat lists: HUDdy-Slate' $T/f1-run1.log && grep -q 'bat lists: HUDdy\$' $T/f1-run1.log"; fi
ok "f1 says nothing active changed" "grep -q 'no active theme was changed' $T/f1-run2.log"

echo "### upgrade from Themes 1.1 (Ghostty + bpytop/btop 1.1 blocks first), then 1.2 twice"
H=$(newhome u1)
paste $H $P/paste-blocks/huddy-ghostty.zsh > $T/u1-11-ghostty.log; paste $H $P/paste-blocks/huddy-bpytop-btop.zsh > $T/u1-11-bpytop.log
before=$(cd $H && find .config -type f | sort | xargs shasum -a 256)
paste $H $BLK > $T/u1-run1.log; paste $H $BLK > $T/u1-run2.log
after=$(cd $H && for l in $(echo $before | awk '{print $2}'); do shasum -a 256 $l; done)
ok "u1 1.1 install happened" "grep -q '^theme = HUDdy' $H/.config/ghostty/config && grep -qx 'color_theme=\"+huddy\"' $H/.config/bpytop/bpytop.conf"
ok "u1 every 1.1 file byte-identical after 1.2" "[ \"\$before\" = \"\$after\" ]"
ok "u1 still HUDdy (theme lines unchanged)" "[ \$(grep -c '^theme = HUDdy\$' $H/.config/ghostty/config) = 1 ] && ! grep -q 'Slate' $H/.config/ghostty/config $H/.config/bpytop/bpytop.conf"
ok "u1 Slate files installed" "all_match $H"
ok "u1 rerun changes nothing" "grep -q 'summary: 0 installed' $T/u1-run2.log"
ok "u1 no new backups" "[ \$(find $H/.config -name '*.huddy-backup.*' | wc -l) = 0 ]"
G=/Applications/Ghostty.app/Contents/MacOS/ghostty
if [ -x $G ]; then
  ok "u1 Ghostty still resolves HUDdy" "env -i HOME=$H $G +show-config 2>/dev/null | grep -q '^background = #080e19'"
  themes=$(env -i HOME=$H $G +list-themes --plain 2>/dev/null)
  ok "u1 Ghostty lists HUDdy-Slate (user theme)" "[[ \$themes == *HUDdy-Slate* ]]"
fi

echo "### missing zip"
H=$(newhome m1 nozip); paste $H $BLK > $T/m1-run1.log
ok "m1 STOP message" "grep -q 'STOP: $H/Downloads/huddy-themes-1.2.zip not found' $T/m1-run1.log && grep -q 'Nothing changed' $T/m1-run1.log"
ok "m1 nothing written" "[ ! -e $H/.config ] && [ \$(ls $H/tmp | wc -l) = 0 ]"

echo "### zip that fails its MANIFEST"
H=$(newhome x1 nozip); X=$T/x1-pack; mkdir -p $X; cp -R $P $X/; print -r -- 'tampered' >> $X/huddy-themes-1.2/ghostty/HUDdy-Slate
(cd $X && ditto -c -k --keepParent huddy-themes-1.2 $H/Downloads/huddy-themes-1.2.zip)
paste $H $BLK > $T/x1-run1.log
ok "x1 STOP on MANIFEST mismatch" "grep -q 'STOP: the zip does not match its MANIFEST' $T/x1-run1.log"
ok "x1 nothing installed, staging removed" "[ ! -e $H/.config ] && [ \$(ls $H/tmp | wc -l) = 0 ]"

echo "### block text rules"
# the banned patterns are assembled from parts so this harness itself carries none of them literally
BAN='Desk''top|/Vol''umes/Wo''rk|[.]loc''al"'
ok "no desktop folder, Work-drive path or quoted .local name" "! grep -nE '$BAN' $BLK"
ok "zsh -n" "zsh -n $BLK"
echo "RESULT: $pass passed, $fail failed"
[ $fail = 0 ]
