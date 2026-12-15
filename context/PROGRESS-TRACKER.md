# Progress tracker

Last updated: 2026-12-15

## Current phase

Keep adaptive full-screen sync separate from the Zone Picker's full-output strip mapping.

## Completed

- Reduced the Zone Picker band to 5% of detected picture height. Full-screen and letterboxed band tests passed.

- Added adjustable strip grouping and a persistent-on-screen zone 1 isolation test. The physical top/bottom spread of the first lamp still needs a visual check.

- Zone Picker detects paired bars and averages each strip vertically before the color vote. The supplied video screenshot tested as 16:9 on a 16:10 display. All 41 tests passed. A hidden live capture with simulated keyboard output processed 43 frames in 1.5 seconds.

- Added Zone Picker screen sync. All 35 tests passed. Real bottom-edge capture with simulated keyboard output processed 43 frames in 1.5 seconds. Verify physical strip alignment visually.

- Added tray support for both live tools with reopen-on-relaunch and a shared keyboard ownership guard. All 30 tests passed. Windows tray checks used real Tk and pystray with simulated lighting output.

- Added seven one-click presets and Freeze to the zone picker. All 26 automated tests passed. All seven buttons were exercised with simulated HID. Sustained animated output on hardware still needs visual verification.

- Added the standalone zone picker. All 22 tests passed. On the C195, zones 1–8 reported red, 9–16 green and 17–24 blue at 180 ms and again 1.5 seconds later. Release restored red across all zones with profile 5 and brightness 9 unchanged.

- Corrected brightness to stay at 10% for 85–100% darkness and 100% for 0–10% darkness, with a linear transition. All 19 tests passed. Simulated preview output rose from #1A1A1A to #FFFFFF as darkness fell from 85% to 10%.

- Added a full-screen dominant hue preview with white detection and a neutral average fallback.
- Added a live frame counter and an overlay mask so the preview does not sample its own swatch.
- Added a Windows GDI sampler that scales the full 2560×1600 monitor directly to 64×36.
- Changed the preview default to 30 fps, allowed `--fps` values from 1 through 30, and scheduled each frame based on remaining frame time.
- Added a process-scoped 1 ms Windows timer-resolution request while the preview runs, matched with a release on exit.
- Added a rolling measured-fps display.
- Added an explicit Start/Stop control that sends one filtered color to all 24 zones via LampArray after the C195 control handoff.
- Added a check of all 24 zone colors after the first update and about once per second while running. A mismatch or failed report releases control.
- The UI distinguishes the most recent color sent from the most recent color reported by the keyboard.
- Shortened the on-screen HID startup error and increased the preview window height so controls remain visible when the lighting interface is missing.
- Updated the README for the 30 fps preview.
- Added this handoff folder and root `CLAUDE.md`.

## Verification in this iteration

- `py_compile` succeeded for `preview.py`, `preview_capture.py`, and `hue_analysis.py`.
- `python -m keyboardsync.preview --help` reports the 1–30 fps range.
- Profiling showed 96×54 capture averaged 28.13 ms combined with analysis; a 64×36 sample averages 23.41 ms (capture 22.74 ms, analysis 0.67 ms), with a 30.80 ms p95 for capture. A 48×27 sample was slightly faster but has lower spatial detail.
- Before timer tuning, the live overlay varied from 21.9 to 29.6 fps. With the 64×36 sample and a process-scoped 1 ms timer-resolution request, the visible overlay displayed 29.8/30 fps on the 2560×1600 monitor.
- Reproduced the failure with both the old direct backend and a bare LampArray update. All 24 zones continued reporting red. Using the Lenovo 24-zone ownership switch allowed green and blue in the same session.
- A `#158EDD` test image passed through the updated preview Start/Stop callbacks and all 24 real zones reported the exact color. After Stop all returned to red. Profile 5 and brightness 9 were unchanged.
- A separate real-screen test using simulated keyboard output measured 29.4 fps. All 16 automated tests passed, including ignored updates, a mismatched zone, failed startup and release.

## Current state

The user confirmed full-screen brightness sync works. The manual editor uses temporary lighting and was released after testing. No saved profile was written.

## Next steps

1. Compare the overlay swatch, latest sent color, last 24-zone check and visible lighting on a changing screen.
2. If the preview stops, record the exact error. Check for competing lighting software before changing the protocol.
3. Check physical alignment using colored blocks at the bottom of the screen.
