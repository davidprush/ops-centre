# David test checklist, Ops Centre 0.14.3 (item 17: independence)

On each of AirHub, AlphaPro, AirClient after the PASS line:

1. Open Ops.app. The page is live; the look is the same as 0.14.2 (HUDdy default; View > Theme > Slate still works and is kept).
2. AlphaPro / AirClient: this Mac's own card has bars and "Healthy" (or its real state); the other cards say not polled yet.
3. Pull the Thunderbolt cable or turn AirHub off: AlphaPro and AirClient stay live, no banner.
4. `launchctl bootout gui/$(id -u)/net.secondbrain.ops-collector`: within about 3 minutes the banner "Collector stale ...
   collector has not updated its cache" shows (no AirHub or mirror wording). Bring it back with
   `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/net.secondbrain.ops-collector.plist`; the banner goes.
5. AirHub: the other Macs' cards still update; a Mac that is off shows its own badge (Unreachable, Name unresolved,
   Timeout) and AirHub's own card and the page stay live.
