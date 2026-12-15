# Architecture

## Main screen-preview path

```text
Windows GDI capture (scaled to 64×36)
        ↓
DominantHueAnalyzer
        ├──→ Tkinter always-on-top preview (screen-only on launch)
        └──→ optional smoothing/deadband → 24-color ZoneFrame → C195 LampArray
```

The preview opens [`lamp_array.py`](../src/keyboardsync/lamp_array.py) only on **Start sync**. It applies `ExponentialSmoother(alpha=0.2, deadband=3)` to the selected color and sends a uniform frame on changes. The backend validates both interfaces and the 24 lamps, requests control once, and uses a single range update per changed frame. It polls all zones even if the color stays constant. ExitStack releases LampArray control before returning the keyboard to firmware mode and closing both handles.

### Capture

- [`src/keyboardsync/preview_capture.py`](../src/keyboardsync/preview_capture.py) uses Windows GDI `StretchBlt` with `COLORONCOLOR` to sample the selected monitor directly into a 64×36 DIB. It returns a small Pillow RGB image, avoiding full-resolution pixel conversion each frame.
- [`src/keyboardsync/capture.py`](../src/keyboardsync/capture.py) provides MSS full-monitor capture and monitor enumeration. It is the non-Windows preview fallback and the capture source for the CLI pipeline.

### Analysis

- [`src/keyboardsync/hue_analysis.py`](../src/keyboardsync/hue_analysis.py) downsamples to at most 96×54, masks the preview window, and converts samples to HSV. The Windows preview supplies the already-scaled 64×36 image.
- It scores 36 hue bins (10 degrees each) with weight `saturation² × value`, then combines the winning bin with its neighbors to reduce hue-boundary instability.
- Bright, nearly unsaturated pixels are candidates for a separate white bin. If neither white nor a chromatic hue has a positive score, the analyzer returns the mean sampled RGB value.
- The returned `HueAnalysis` includes a representative RGB color, dominant hue (when any), histogram share, chromatic coverage, white coverage, and a result kind.
- `HueAnalysis.dark_coverage` counts HSV value ≤40 fully, 40–80 proportionally and ≥80 as zero. `keyboard_color` applies a linear multiplier from 100% at 10% darkness to 10% at 85% darkness, clamped at both ends, with an RGB peak floor of 26. Black frames reuse the previous target hue or dim white. Smoothing follows this step.

### Windows tray lifecycle

Windows launchers use pythonw. `tray.py` runs pystray on a separate thread and dispatches Open and Quit through a queue polled by Tk. X and Escape withdraw the window. While hidden, active capture uses the entire screen without the overlay mask. Idle capture sleeps. Zone effects continue until release or quit. `windows_event.py` provides a named event per tool for relaunch and a shared ownership handle to prevent simultaneous LampArray writers.

### Preview UI and timing

- [`src/keyboardsync/preview.py`](../src/keyboardsync/preview.py) owns the always-on-top overlay, excludes its own window from sampling, exposes Pause, Start/Stop sync, and Quit controls, and shows the color and rolling measured capture rate.
- On Windows it targets 30 frames/sec by default. The scheduler subtracts the work time from each frame period and requests 1 ms timer resolution while the preview is open, releasing the request on exit. The GDI capture makes the target feasible on the user's 2560×1600 display.
- This uses Microsoft's `timeBeginPeriod` / `timeEndPeriod` pair. Windows 10 version 2004 and later scopes the resolution request to the calling process; Windows documentation notes potential power/scheduling cost and that Windows 11 may not guarantee the higher resolution while the window is hidden or minimized. See [Microsoft's `timeBeginPeriod` reference](https://learn.microsoft.com/en-us/windows/win32/api/timeapi/nf-timeapi-timebeginperiod).
- The overlay labels itself **SCREEN ONLY** until sync starts. The swatch reflects each analyzed frame directly; smoothing applies only to keyboard output.

## Zone Picker screen sync

Zone Picker defaults to 12 independent screen strips across 24 lamps. Each strip has a single color history, expanded after smoothing to 1, 2, 3 or 4 identical adjacent outputs. The C195 reports 24 increasing X coordinates and one shared Y coordinate. This does not establish which keys each light illuminates.

`zone_sync.py` captures monitor 1 at 288×180. `framing.py` checks opposite edges for dark bars every sixth frame. After the initial estimate it requires two matching observations to switch. The bottom eighth of the picture is inset by 2% of picture height above detected horizontal bars. Each of 24 strips is averaged vertically before the hue vote, producing one RGB per lamp. RGB normalization around smoothing keeps every peak at 255. Black holds the last output or white at startup. The picker targets 30 Hz, skips identical writes and uses the same readback and release path as the animated presets. Freeze closes capture while holding the last layout.

## Manual zone output

`zone_picker.py` edits a list of 24 optional colors. On Apply, `LegionC195LampArray.apply_zones` fills unassigned entries from the pre-handoff readback, groups adjacent matching colors into inclusive LampArray ranges, commits the last range and verifies each zone. The uniform preview keeps its separate send and monitoring methods.

`patterns.py` generates RGB tuples from elapsed time and a seed. The picker verifies the first frame with `apply_zones`, then schedules changed patterns via Tk every 80 ms plus processing time. `write_zones` skips the manual settling delay. Once per second the picker checks the controller against the last five frames and releases on disagreement. No animation code runs in the screen preview.

## Separate screen-to-zone pipeline

```text
MonitorCapture → ColorPipeline → ColorPolicy → EMA smoothing/deadband → OutputBackend
```

- `models.py` defines immutable RGB values and zone frames.
- `policies.py` contains full-screen, bottom-band, bottom-uniform, and solid-color policies.
- `pipeline.py` coordinates capture-derived policy results, smoothing, and output.
- `smoothing.py` implements per-zone exponential smoothing.
- `backend.py` defines the output boundary, HID enumeration, the console dry run and the legacy `D0/A1` and saved-profile `0xCB` writers. The overlay uses neither writer.
- `cli.py` makes dry run the default and requires explicit flags for device output.
- `gui.py` is the separate color-picker app; its Apply action writes one shared color to saved profile 5. It is not part of the screen preview.

See [`../docs/DEVICE-PROTOCOL.md`](../docs/DEVICE-PROTOCOL.md) before editing the experimental HID paths.
