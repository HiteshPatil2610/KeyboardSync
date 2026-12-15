# Progress tracker

Last updated: 2026-12-15

## Current phase

Diagnose why the preview detects colors and HIDAPI accepts writes but the C195 LEDs do not visibly change. Keep output off on launch and use the Start/Stop control for user-directed checks.

## Completed

- Added a full-screen dominant hue preview with white detection and a neutral average fallback.
- Added a live frame counter and an overlay mask so the preview does not sample its own swatch.
- Added a Windows GDI sampler that scales the full 2560×1600 monitor directly to 64×36.
- Changed the preview default to 30 fps, allowed `--fps` values from 1 through 30, and scheduled each frame based on remaining frame time.
- Added a process-scoped 1 ms Windows timer-resolution request while the preview runs, matched with a release on exit.
- Added a rolling measured-fps display.
- Added an explicit Start/Stop preview control that applies the filtered selected color to all 24 zones through temporary `D0/A1` direct mode. The `0xCB` saved-profile path is not used.
- Changed the preview to reassert `D0` before each changed `A1` color update, following OpenRGB guidance for a related Gen10 controller. This remains unverified on the C195.
- Changed the UI status from “Synced” to “Sent” because HIDAPI returning without an error does not confirm visible LED output.
- Shortened the on-screen HID startup error and increased the preview window height so controls remain visible when the lighting interface is missing.
- Updated the README for the 30 fps preview.
- Added this handoff folder and root `CLAUDE.md`.

## Verification in this iteration

- `py_compile` succeeded for `preview.py`, `preview_capture.py`, and `hue_analysis.py`.
- `python -m keyboardsync.preview --help` reports the 1–30 fps range.
- Profiling showed 96×54 capture averaged 28.13 ms combined with analysis; a 64×36 sample averages 23.41 ms (capture 22.74 ms, analysis 0.67 ms), with a 30.80 ms p95 for capture. A 48×27 sample was slightly faster but has lower spatial detail.
- Before timer tuning, the live overlay varied from 21.9 to 29.6 fps. With the 64×36 sample and a process-scoped 1 ms timer-resolution request, the visible overlay displayed 29.8/30 fps on the 2560×1600 monitor.
- The user now reports `--list-hid` shows the correct C195 lighting interface (`usage_page=0xFF89`, `usage=0x07`) and the preview displays `Synced #... to all 24 zones`, but the LEDs do not visibly change. This confirms the selected color path and a successful HIDAPI call, not that the controller applied the report.
- Earlier in this development session `--list-hid` returned an empty list; the user's current listing supersedes that result. No successful visible sync has yet been confirmed. The user reports manual static color writes work and earlier dynamic runs flickered.
- OpenRGB's C197 Gen10 report says `D0` may need reassertion before `A1` streaming updates. The preview now performs this before each changed color; the user still needs to visually check the updated behavior.

## Current state

The preview and refreshed handoff notes are in the local branch. Keep output off until the user presses Start sync; avoid interpreting HIDAPI's return value as proof of visible keyboard output.

## Next steps

1. Ask the user to stop the old preview process, launch the updated one, press Start sync, and report whether the keyboard changes.
2. If it still does not change or begins flickering, compare USB reports against a known working Legion Space static-color transaction before changing the protocol again.
3. Keep the experimental stream and exact 24-zone mapping limitations in `docs/DEVICE-PROTOCOL.md` visible.
