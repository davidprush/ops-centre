# Ops Centre 0.14.0 checklist (David)

Paste the wrapper on AirHub first, then AlphaPro, then AirClient. Quit Ops.app before pasting. Type `APPROVE OPS 0.14.0 <sha8>`
when it asks. Swap is reported only.

1. AirHub's output has `step: BotMachine host key for the collector (AirHub)` (pinned, or already pinned) and
   `collector check: BotMachine: ok via ...` near the end. A WARN there means the collector could not read BotMachine yet;
   send me that output.
2. Ops.app at 1440x900 (screenshot each), top to bottom:
   - Header: "N of 5 online" equals Oversight's "Online now"; the Grok Bot window button sits left of the HUDdy | Slate switch.
   - BotMachine card: Healthy, CPU / RAM / Swap filled in, no "Key not installed"; no "ops-read key not accepted" alert.
   - AirClient: its card badge and the Live system status row say the same thing; the chip, TB row and link strip agree;
     no "Thunderbolt OK" alert.
   - AlphaPro: swap shows `1.08 GB`-style units and the bar is about a quarter wide at 1 GB.
   - MediaServer: no lone ETH dash. Other Macs' cards: no greyed launcher buttons.
   - Dirlume: Work SSD "mounted · N GB free" (or "not mounted") and an Index age.
   - Library: one fact per row (Primary, Last change, Notes, Checksum).
3. Models: no BotMachine column (a note names it); "Use on AirHub" (never "Use on this Mac"); the default route is a
   model that is installed (or says why none can be routed now); swap note says amber 1 GB, red 4 GB, model load guard 300 MB.
4. SSHush Keys: a BotMachine entry in ops-read (login ok), "not BotMachine (read-only host)" for ops-act and ops-models;
   "checked Dec 5, h:mm AM ET". Deploy: "checked" with the date, and Themes current names the apps that are behind.
5. View > Theme in Ops.app lists HUDdy (default) and Slate (opt-in) only.

Undo (any Mac): `export OPS_UNDO=1`, paste the wrapper again, type `APPROVE OPS 0.14.0 UNDO`. Back to 0.13.11 exactly.
