# Ops Centre 0.13.11 checklist (David)

Paste the wrapper on AirHub first, then AlphaPro, then AirClient. Quit Ops.app before pasting. Type `APPROVE OPS 0.13.11 <sha8>`
when it asks.

1. The PASS line ends with the next step. Swap is reported only.
2. Ops.app at 1440x900, top to bottom:
   - Drive chips say **mounted** (with GB free), **read-only**, **not mounted** or **check failed**, never "absent" or "unknown". Hover a chip to see where
     its state came from. If AirHub Work / Models still say not mounted while they are mounted, tell me the names under
     /Volumes (the sampler was restarted by the block).
   - AirClient: the TB row shows its bridge address (or "link up"), and the chip says **Via TB** while the strip says TB
     AlphaPro — AirClient up.
   - The link strip's two labels sit side by side without overlapping. The "AirHub — AirClient via AlphaPro" line and the Temp
     line are under the strip.
   - No Temp row on any card.
   - AirHub and AirClient cards: the Open btop / Open ops buttons are greyed out with "opens on this Mac only · use that
     Mac's own Ops" under them.
   - With Computer actions on, no 23 px sliver of the panel at the bottom of the window; scroll to it.
3. Models: "Active route per app" lists **Any app** with a route; the note says **swap guard 300 MB**.
4. Computer actions: no fake-* rows.
5. Backups: the Check row and a one-line reason (not mounted / check failed / no access); Last snapshot shows an age or "not
   readable".
6. SSHush Keys: every column fits inside the card (no sideways scroll); hover a fingerprint for the full value.
7. A BotMachine key warning says what to do in SSHush.

Undo (any Mac): `export OPS_UNDO=1`, paste the wrapper again, type `APPROVE OPS 0.13.11 UNDO`. Back to 0.13.10 exactly.
