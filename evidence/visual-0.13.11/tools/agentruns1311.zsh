#!/bin/zsh
# usage: agentruns1311.zsh <label> <normal-runs> <shuffled-seeds...>   full ops-agent suite in the dev venv:
# N runs in the normal order, then one run per seed with every test shuffled (shuffle1311 plugin), then
# test_relocate_act_live.py alone 8 times (shuffled). Summary lines start with RUN.
set -u
W=/Users/Shared/GrokProjects/ops-centre/work/ops-s30i-0.13.11; V=$W/venv-dev
cd /Users/Shared/GrokProjects/ops-centre/s30i-fixes-0.13.11/source
L=$1; N=$2; shift 2
zsh $W/swaplog.zsh step agent-$L
export OPS_SSHUSH_PYTHON=/Users/Shared/GrokProjects/ops-centre/work/ops-s19-grok-bot-window/venv-sshush/bin/python
export PYTHONPATH=$W/tools
run() {  # run <name> <seed|-> <paths...>
  local name=$1 seed=$2; shift 2
  local out
  if [[ $seed == - ]]; then out=$(env -u PYTHONDONTWRITEBYTECODE -u OPS_SHUFFLE_SEED $V/bin/python -m pytest -q -p no:cacheprovider -p shuffle1311 --tb=line "$@" 2>&1)
  else out=$(env -u PYTHONDONTWRITEBYTECODE OPS_SHUFFLE_SEED=$seed $V/bin/python -m pytest -q -p no:cacheprovider -p shuffle1311 --tb=line "$@" 2>&1); fi
  print -r -- "$out" | grep -E '^(FAILED|ERROR|/.*Error)' | head -10
  print -r -- "RUN $name seed=$seed: $(print -r -- "$out" | tail -1)"
}
for i in {1..$N}; do run full-$i - packages/ops-agent/tests; done
for s in "$@"; do run shuffled-$s $s packages/ops-agent/tests; done
for i in {1..8}; do run reloc-$i $((7000 + i)) packages/ops-agent/tests/test_relocate_act_live.py; done
zsh $W/swaplog.zsh check agent-$L
print "agentruns done"
