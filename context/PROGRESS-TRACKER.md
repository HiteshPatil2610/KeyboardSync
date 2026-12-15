# Progress tracker

Last updated: 2026-12-15

## Current phase

Connect the dominant-screen-color preview to the C195 keyboard using the existing direct stream. The user has asked to start syncing; keep it off on launch and provide a clear Start/Stop control.

## Completed

- Added a full-screen dominant hue preview with white detection and a neutral average fallback.
- Added a live frame counter and an overlay mask so the preview does not sample its own swatch.
- Added a Windows GDI sampler that scales the full 2560×1600 monitor directly to 64×36.
- Changed the preview default to 30 fps, allowed `--fps` values from 1 through 30, and scheduled each frame based on remaining frame time.
- Added a process-scoped 1 ms Windows timer-resolution request while the preview runs, matched with a release on exit.
- Added a rolling measured-fps display.
- Added an explicit Start/Stop preview control that applies the filtered selected color to all 24 zones through temporary `D0/A1` direct mode. The `0xCB` saved-profile path is not used.
- Shortened the on-screen HID startup error and increased the preview window height so controls remain visible when the lighting interface is missing.
- Updated the README for the 30 fps preview.
- Added this handoff folder and root `CLAUDE.md`.

## Verification in this iteration

- `py_compile` succeeded for `preview.py`, `preview_capture.py`, and `hue_analysis.py`.
- `python -m keyboardsync.preview --help` reports the 1–30 fps range.
- Profiling showed 96×54 capture averaged 28.13 ms combined with analysis; a 64×36 sample averages 23.41 ms (capture 22.74 ms, analysis 0.67 ms), with a 30.80 ms p95 for capture. A 48×27 sample was slightly faster but has lower spatial detail.
- Before timer tuning, the live overlay varied from 21.9 to 29.6 fps. With the 64×36 sample and a process-scoped 1 ms timer-resolution request, the visible overlay displayed 29.8/30 fps on the 2560×1600 monitor.
- The live screen preview was previously observed near 30 fps. No successful sync run has occurred in this iteration; the direct stream still needs the user's visual check once the interface enumerates. The user previously reported manual color writes changed the LED and earlier dynamic runs flickered.
- The latest Start attempt failed during HID enumeration: the app could not find the C195 lighting interface and `hid.enumerate()` returned no matching devices. It failed before opening the interface or sending any reports. The user asked to stop sync; it remains off.

## Current state

The sync UI and refreshed handoff notes are in the local branch. Keep hardware output off until `--list-hid` shows the C195 lighting interface.

## Next steps

1. Once `--list-hid` shows the lighting interface, let the user choose when to press Start sync and observe the keyboard.
2. If tracking flickers or stalls, compare report cadence and competing lighting control before changing the captured protocol.
3. Keep the experimental stream and exact 24-zone mapping limitations in `docs/DEVICE-PROTOCOL.md` visible.
