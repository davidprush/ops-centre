# Resume notes, 0.13.6 (Dec 3, 2026)

- Tree s30d-fixes-0.13.6 (branch release-0.13.6 from fbec252, the 0.13.5 head; tag v0.13.6). The generators are in work/ops-s30d-0.13.6:
  - q1.py: the four fixes and their tests.
  - snapdiff.py: snapshot cell diffs.
  - mkblock136.py: the block, made from the shipped 0.13.5 block.
  - mkwrapper136.zsh.
  - mkharness136.py plus sec10.zsh: the harness, made from the 0.13.5 harness.
  - docs136.py.
  - builddist136.zsh: ops-web and ops-tui only.
  - make-release136.zsh, final-suite136.zsh, archive136.zsh, integrity136.zsh.
  - ev/: the visual evidence tools (mkstate136.py, tuishots136.py, svgcheck136.py, cap136.mjs, runweb136.zsh).
  - PROGRESS.md is in the same folder.
- ops-web 0.13.6 and ops-tui 0.1.16 move. Ops Web.app is the 0.13.5 bundle, byte for byte.
- Findings left for a later round are in evidence/visual-0.13.6/REVIEW.md (out of this round's scope).
