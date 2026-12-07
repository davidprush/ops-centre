# Ops Centre 0.14.1 checklist (David)

Paste the wrapper on AirHub first, then AlphaPro, then AirClient. Quit Ops.app before pasting. Type `APPROVE OPS 0.14.1 <sha8>`
when it asks. Swap is reported only.

1. Theme (item 12): in Ops.app pick View > Theme > Slate, then click the page switch to HUDdy. Click cards, links, rows and
   the switch itself: the theme stays. Reload (Cmd-R) and quit / reopen Ops.app: still the same; the menu tick and the page
   switch agree. Repeat starting from Slate.
2. Slate (item 14): the colours are the old GitHub Dark ones (dark grey, blue accents, no glass), never pure white.
3. Thunderbolt (item 13), AirClient cable out: within a minute AirClient's card says VIA Wi-Fi with no TB address,
   AlphaPro says "TB to AirHub" only, the link strip shows AlphaPro to AirClient down, the footnote makes no bridge claim and
   the "Thunderbolt Bridge links are up" alert is gone. Plug it back in: Thunderbolt again within a minute.
4. At 1440x900, 1280x800 and 1024x768:
   - the Computer actions panel never covers the link strip (1); the Grok Bot window button is beside the theme switch (5);
   - CPU / RAM / Swap rows line up across the cards (7); wrapped Open ops buttons line up under the first button (8);
   - "· this Mac" has its space (9); the header says "4 of 5 trusted" while MediaServer's key is not pinned, and its Live row
     says "reachable, key not pinned" (11).
5. Models lists every installed model, qwen2.5-coder:1.5b included (2). Deploy's count matches the names listed (3).
6. No lone dashes: MediaServer Live row, Dirlume pending plan / plan hash / undo journals, Research Role, gh-main Installed
   on, the Pull cell (4).
7. Keys: Installed on and "Selected:" use AirClient / AlphaPro / AirHub / BotMachine / MediaServer (6); greyed buttons have a
   line saying why (10).

Undo (any Mac): `export OPS_UNDO=1`, paste the wrapper again, type `APPROVE OPS 0.14.1 UNDO`. Back to 0.14.0 exactly.
