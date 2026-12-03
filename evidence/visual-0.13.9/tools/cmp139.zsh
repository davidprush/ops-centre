#!/bin/zsh -f
# 0.13.9: the real Ops.app windows (app139) against the headless captures of the same page at 1440x900 (web139).
W=/Users/Shared/GrokProjects/ops-centre/work/ops-s30g-0.13.9; E=$W/ev; A=$E/app139; H=$E/web139/shots
( cd $E && node cmpapp139.mjs $A/compare-headless.txt $A/opsapp-online-huddy.png $H/web-actions-off-huddy-1440x900.png $A/opsapp-online-slate.png $H/web-actions-off-slate-1440x900.png $A/opsapp-actions-huddy.png $H/web-actions-on-huddy-1440x900.png $A/opsapp-actions-slate.png $H/web-actions-on-slate-1440x900.png ) > $A/compare.log 2>&1
print "compare exit $?"; cat $A/compare-headless.txt
# and the 0.13.9 Ops.app windows against the 0.13.8 release's Ops.app windows (work/ops-s30f-0.13.8/ev/app138): 1440x900 unchanged
A8=/Users/Shared/GrokProjects/ops-centre/work/ops-s30f-0.13.8/ev/app138
( cd $E && node cmpapp139.mjs $A/compare-0.13.8-app.txt $A/opsapp-online-huddy.png $A8/opsapp-online-huddy.png $A/opsapp-online-slate.png $A8/opsapp-online-slate.png $A/opsapp-actions-huddy.png $A8/opsapp-actions-huddy.png $A/opsapp-actions-slate.png $A8/opsapp-actions-slate.png ) >> $A/compare.log 2>&1
print "compare-0.13.8 exit $?"; cat $A/compare-0.13.8-app.txt
