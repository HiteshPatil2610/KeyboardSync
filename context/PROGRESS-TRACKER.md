# Progress tracker

Last updated: 2026-12-14

## Current phase

Build and verify the screen-color selection system before connecting it to the keyboard. The latest user request sets a 30 screen reads/sec target. The overlay remains screen-only.

## Completed

- Added a full-screen dominant hue preview with white detection and a neutral average fallback.
- Added a live frame counter and an overlay mask so the preview does not sample its own swatch.
- Added a Windows GDI sampler that scales the full 2560×1600 monitor directly to 64×36.
- Changed the preview default to 30 fps, allowed `--fps` values from 1 through 30, and scheduled each frame based on remaining frame time.
- Added a process-scoped 1 ms Windows timer-resolution request while the preview runs, matched with a release on exit.
- Added a rolling measured-fps display.
- Updated the README for the 30 fps preview.
- Added this handoff folder and root `CLAUDE.md`.

## Verification in this iteration

- `py_compile` succeeded for `preview.py`, `preview_capture.py`, and `hue_analysis.py`.
- `python -m keyboardsync.preview --help` reports the 1–30 fps range.
- Profiling showed 96×54 capture averaged 28.13 ms combined with analysis; a 64×36 sample averages 23.41 ms (capture 22.74 ms, analysis 0.67 ms), with a 30.80 ms p95 for capture. A 48×27 sample was slightly faster but has lower spatial detail.
- Before timer tuning, the live overlay varied from 21.9 to 29.6 fps. With the 64×36 sample and a process-scoped 1 ms timer-resolution request, the visible overlay displayed 29.8/30 fps on the 2560×1600 monitor.
- No keyboard backend was opened and no HID report was sent during this preview work.

## Current working tree

This 30 fps change and the context handoff files are not yet committed. Check `git status` before further edits. The updated live preview process is open from verification; check the window list before launching another copy.

## Next steps

1. Let the user view the live overlay and confirm its color choices update at the intended pace on their normal screen content.
2. If the user reports visible misclassification or missed updates, tune the sampling/analysis path while preserving screen-only behavior; ask what screen content demonstrates the issue if needed.
3. Only integrate keyboard output after the user asks to move to that phase. Keep the mapping and streaming limitations in `docs/DEVICE-PROTOCOL.md` visible.
