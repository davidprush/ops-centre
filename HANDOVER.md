# Ops Centre 0.14.1 handover (O1.1)

Release: `releases/ops-centre-s32-0.14.1.zip` (+ `.sha256`), tag `v0.14.1`, branch `release-0.14.1` (from v0.14.0; not
pushed). Brief: `work/ops-0.14.1-brief/BRIEF.md` plus David's items 12-14, item 15 (the null.from JS error) and the HARD RULE (Dec 6-7). MIT, David P. Rush.

## Versions

ops-web 0.14.1, ops-agent 0.11.4, Ops.app 0.12.2. Unchanged: ops-core 0.11.2, ops-collector 0.13.8, huddy-theme 0.2.1,
ops-tui 0.1.16 (paused), Ops Web.app.

## What changed (detail: CHANGES.md, ALLOWLIST-0.14.1.md)

1-11: actions panel clear of the link strip; every installed model listed (0.14.0 rows kept); Deploy names add up;
words for lone dashes; Grok Bot window button always shown; display names; aligned CPU/RAM/Swap rows; launcher wrap;
"· this Mac"; disabled Keys buttons say why; "4 of 5 trusted".
12: one theme source (boot.js `opsTheme`; `?theme=` saved then stripped; Ops.app saves its choice and pushes it to
the page, the page tells Ops.app). Root cause: three stores (URL, localStorage, Ops.app's URL) and links copying
`?theme=` back to the server.
13: ops-agent `auto` link = live evidence (an active bridge0 member port, and a bridge neighbour answering when one is
known); no TB address unless up; the view drops a peer whose segment is down. Root cause: "a bridge* interface
exists" read as up; bridge0 and its self-assigned address outlive the cable.
14: Slate = the 0.13.11 GitHub Dark token block byte for byte (only the selector and label renamed); HUDdy unchanged.
15: role-chip press threw null.from (dropCard read the cleared drag); fixed in ops.js, no visual change; test_item15_s32.

## Accepted behaviour kept (HARD RULE)

The `docked` / `undocked` overrides still force the link; the host-map TB address still shows unless a live sample says
down; the 0.14.0 Models rows stay in their order. Changes to accepted behaviour are only the ones in
ALLOWLIST-0.14.1.md (each mapped to its item).

## Verification

evidence/VERIFY-0.14.1.md: final suite from wheels, block harness (section 17: 0.14.0 -> 0.14.1 -> undo), Harness
run-all, accepted-baseline gate, scans. evidence/visual-0.14.1: REVIEW.md (findings, difference table), drift JSON,
text diff, theme click-through (0.14.0 reproduces the flip; 0.14.1 has none), real Ops.app theme runs.

## Install

PASTE-BLOCKS-0.14.1.md / CHECKLIST-0.14.1.md: one universal wrapper, sha-pinned. Undo back to 0.14.0.

## Rules kept

bm-gate for builds and tests; MediaServer untouched; no `sshush mesh authkeys install --to botmachine`; BotMachine's
authorized_keys untouched; the accepted-baseline folder only read; no push; released trees and zips untouched (`cp -n`).

## Caveat (item 15)

A real drop of a role chip onto another machine now reaches planMove (before it threw first). The server may answer 409 for a refused plan. A press with no move says "Drag cancelled" in the drag status line instead of staying on "drag in progress". No visual change to the page chrome. For Brainstorm to judge against accepted behaviour.
