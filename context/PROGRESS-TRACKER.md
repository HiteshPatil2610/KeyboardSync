# Progress tracker

Last updated: 2026-12-15

## Current phase

Check sustained visible tracking with the new uniform LampArray output on the Legion Pro 5 16AFR10. Keep the preview screen-only on launch.

## Completed

- Added adaptive dimming above 85% darkness with a 10% minimum. All 19 tests passed. A simulated overlay check transitioned from white at 85% darkness to a 40% target at 95%. Physical brightness remains to be judged visually.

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

Sync was left off after testing. No saved profile was written. The checks measured controller state, with sustained live visual behavior still to be assessed.

## Next steps

1. Compare the overlay swatch, latest sent color, last 24-zone check and visible lighting on a changing screen.
2. If the preview stops, record the exact error. Check for competing lighting software before changing the protocol.
3. Keep independent per-zone colors for a later phase. The preview currently sends a single shared color.
