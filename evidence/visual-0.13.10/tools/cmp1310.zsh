#!/bin/zsh -f
# 0.13.10: the real Ops.app windows (app1310) against the headless captures of the same page at 1440x900 (web1310).
W=/Users/Shared/GrokProjects/ops-centre/work/ops-s30h-0.13.10; E=$W/ev; A=$E/app1310; H=$E/web1310/shots
( cd $E && node cmpapp1310.mjs $A/compare-headless.txt $A/opsapp-online-huddy.png $H/web-actions-off-huddy-1440x900.png $A/opsapp-online-slate.png $H/web-actions-off-slate-1440x900.png $A/opsapp-actions-huddy.png $H/web-actions-on-huddy-1440x900.png $A/opsapp-actions-slate.png $H/web-actions-on-slate-1440x900.png ) > $A/compare.log 2>&1
print "compare exit $?"; cat $A/compare-headless.txt
# and the 0.13.10 Ops.app windows against the 0.13.9 release's Ops.app windows (work/ops-s30g-0.13.9/ev/app139): 1440x900 unchanged
A8=/Users/Shared/GrokProjects/ops-centre/work/ops-s30g-0.13.9/ev/app139
( cd $E && node cmpapp1310.mjs $A/compare-0.13.9-app.txt $A/opsapp-online-huddy.png $A8/opsapp-online-huddy.png $A/opsapp-online-slate.png $A8/opsapp-online-slate.png $A/opsapp-actions-huddy.png $A8/opsapp-actions-huddy.png $A/opsapp-actions-slate.png $A8/opsapp-actions-slate.png ) >> $A/compare.log 2>&1
print "compare-0.13.9 exit $?"; cat $A/compare-0.13.9-app.txt
