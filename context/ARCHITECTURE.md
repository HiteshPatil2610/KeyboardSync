# Architecture

## Main screen-preview path

```text
Windows GDI capture (scaled to 64×36)
        ↓
DominantHueAnalyzer
        ├──→ Tkinter always-on-top preview (screen-only on launch)
        └──→ optional smoothing/deadband → 24-color ZoneFrame → C195 D0/A1 backend
```

The screen preview stays screen-only on launch. It imports no HID backend until the user presses **Start sync**. While sync is active, each selected color is filtered with `ExponentialSmoother(alpha=0.2, deadband=3)`, repeated across all 24 zones, and passed to the direct C195 backend only when the filtered color changes. The preview reasserts `D0` before each changed `A1` report; this follows related Gen10 controller guidance and remains unverified for this exact C195 keyboard. It does not use the profile-writing backend, and the UI reports a successful HIDAPI send rather than claiming the device acknowledged a visible change.

### Capture

- [`src/keyboardsync/preview_capture.py`](../src/keyboardsync/preview_capture.py) uses Windows GDI `StretchBlt` with `COLORONCOLOR` to sample the selected monitor directly into a 64×36 DIB. It returns a small Pillow RGB image, avoiding full-resolution pixel conversion each frame.
- [`src/keyboardsync/capture.py`](../src/keyboardsync/capture.py) provides MSS full-monitor capture and monitor enumeration. It is the non-Windows preview fallback and the capture source for the CLI pipeline.

### Analysis

- [`src/keyboardsync/hue_analysis.py`](../src/keyboardsync/hue_analysis.py) downsamples to at most 96×54, masks the preview window, and converts samples to HSV. The Windows preview supplies the already-scaled 64×36 image.
- It scores 36 hue bins (10 degrees each) with weight `saturation² × value`, then combines the winning bin with its neighbors to reduce hue-boundary instability.
- Bright, nearly unsaturated pixels are candidates for a separate white bin. If neither white nor a chromatic hue has a positive score, the analyzer returns the mean sampled RGB value.
- The returned `HueAnalysis` includes a representative RGB color, dominant hue (when any), histogram share, chromatic coverage, white coverage, and a result kind.

### Preview UI and timing

- [`src/keyboardsync/preview.py`](../src/keyboardsync/preview.py) owns the always-on-top overlay, excludes its own window from sampling, exposes Pause, Start/Stop sync, and Close controls, and shows the color and rolling measured capture rate.
- On Windows it targets 30 frames/sec by default. The scheduler subtracts the work time from each frame period and requests 1 ms timer resolution while the preview is open, releasing the request on exit. The GDI capture makes the target feasible on the user's 2560×1600 display.
- This uses Microsoft's `timeBeginPeriod` / `timeEndPeriod` pair. Windows 10 version 2004 and later scopes the resolution request to the calling process; Windows documentation notes potential power/scheduling cost and that Windows 11 may not guarantee the higher resolution while the window is hidden or minimized. See [Microsoft's `timeBeginPeriod` reference](https://learn.microsoft.com/en-us/windows/win32/api/timeapi/nf-timeapi-timebeginperiod).
- The overlay labels itself **SCREEN ONLY** until sync starts. The swatch reflects each analyzed frame directly; smoothing applies only to keyboard output.

## Separate screen-to-zone pipeline

```text
MonitorCapture → ColorPipeline → ColorPolicy → EMA smoothing/deadband → OutputBackend
```

- `models.py` defines immutable RGB values and zone frames.
- `policies.py` contains full-screen, bottom-band, bottom-uniform, and solid-color policies.
- `pipeline.py` coordinates capture-derived policy results, smoothing, and output.
- `smoothing.py` implements per-zone exponential smoothing.
- `backend.py` defines the output boundary and contains the console dry run plus the two experimental C195 writers. The preview uses only the `D0/A1` direct-stream writer after explicit user action; the `0xCB` profile writer remains separate.
- `cli.py` makes dry run the default and requires explicit flags for device output.
- `gui.py` is the separate color-picker app; its Apply action writes one shared color to saved profile 5. It is not part of the screen preview.

See [`../docs/DEVICE-PROTOCOL.md`](../docs/DEVICE-PROTOCOL.md) before editing the experimental HID paths.
