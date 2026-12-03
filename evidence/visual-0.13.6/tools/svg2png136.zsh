#!/bin/zsh -f
# svg2png136.zsh <tui dir>: re-render every svg/*.svg to png/*.png on a dark page (#0b0f14), so the browser's default white page
# around Rich's rounded window frame no longer shows up as #ffffff pixels. Headless shell from the Playwright cache; BotMachine only.
A=$1; CH=${PW_HEADLESS_SHELL:?set PW_HEADLESS_SHELL to the Playwright chrome-headless-shell binary}
PROF=$A/../.chrome-profile-136; H=$A/html; rm -rf $A/png $H; mkdir -p $A/png $H
for f in $A/svg/*.svg(N); do
  b=${f:t:r}
  vb=($(grep -o 'viewBox="0 0 [0-9.]* [0-9.]*"' $f | head -1 | sed 's/viewBox="0 0 //; s/"//'))
  w=${vb[1]:r}; h=${vb[2]:r}; (( w += 1 )); (( h += 1 ))
  print -r -- "<html><body style=\"margin:0;background:#0b0f14\"><img src=\"file://$f\" style=\"display:block\"></body></html>" > $H/$b.html
  "$CH" --no-sandbox --disable-gpu --hide-scrollbars --allow-file-access-from-files --force-device-scale-factor=1 --window-size=$w,$h --user-data-dir=$PROF --screenshot=$A/png/$b.png file://$H/$b.html >/dev/null 2>&1
done
rm -rf $H $PROF
print -r -- "png: $(ls $A/png | wc -l | tr -d ' ')"
