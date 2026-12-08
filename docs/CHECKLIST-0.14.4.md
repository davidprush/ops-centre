# David test checklist, Ops Centre 0.14.4 (peer reading)

After the PASS line on each Mac, and once more on AirHub after all three have run it:

1. Open Ops.app on AlphaPro and AirClient: the AirHub, AlphaPro and AirClient cards carry live data; BotMachine and
   MediaServer say not polled yet; the look is as in 0.14.3 (HUDdy default, Slate opt-in).
2. Turn one Mac off: its card on the others shows its own badge (Unreachable, Timeout); this Mac's own card and the page
   stay live, no banner.
3. `ssh-keygen -lf ~/.ssh/authorized_keys` lists, between the two marker lines, the other Macs' ops-read keys and nothing
   else of ours.
4. Rollback test (optional): the rollback wrapper removes those lines and nothing else.
