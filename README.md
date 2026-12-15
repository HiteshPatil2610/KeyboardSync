# KeyboardSync

KeyboardSync is a modular screen-to-keyboard color prototype for Windows. It is being developed for a Lenovo Legion Pro 5 16AFR10 with a 24-zone RGB keyboard (`VID_048D&PID_C195`).

For live full-screen sync, double-click **Open-KeyboardSync-Screen-Preview.bat** after setup and press **Start sync**. The preview targets 30 fps and applies one smoothed color to all 24 zones. It includes white. **Stop sync** releases control to the keyboard. Starting the preview alone leaves the keyboard untouched.

## Windows system tray

Close **Screen Preview** or **Zone Picker** with **X** or **Esc** to hide it while active lighting continues. The screen icon is blue and the zone icon has four colored bars. Check the **^** overflow menu beside the clock if the icon is hidden. Click the icon or run the same launcher again to reopen the window. Right-click the icon and choose **Quit** for that app to stop its lighting and release control.

Only one of these apps can control the keyboard at a time. Stop sync or release the keyboard before switching. Hidden Screen Preview stops capturing when sync is off. The separate saved-profile Color Picker still exits normally.

When updating an older installation, run `.venv\Scripts\python.exe -m pip install -e ".[hid]"` once for tray support. The launchers use windowed Python. If the tray cannot start, the app shows a warning and closing it quits.

## What it does today

- Captures one selected monitor.
- Takes the bottom 12.5% of the screen by default and averages the whole band into one shared color for all 24 keyboard zones.
- Keeps an optional mode that analyzes 24 equal-width vertical strips independently and maps them from left to right across keyboard zones.
- Uses the sampled area's average color by default; you can switch to its most frequent quantized color.
- Smooths color changes to reduce flicker.
- Prints the colors as a dry-run by default.
- Uses the C195 control interface and the standard HID LampArray interface together for temporary preview sync.
- Includes a full-screen dominant-hue preview that can stay screen-only or sync one shared color to all 24 zones on demand.

The default `bottom-uniform` policy samples the bottom 10% to 15% of the screen, analyzes that entire band as one region, and repeats the resulting color for all 24 zones. This gives the whole keyboard one shared color that follows the screen's lower edge. The default `average` picker averages the sampled pixels; use `--picker dominant` to select the most frequent 4-bit RGB color bin instead. `bottom-band` remains available for independent colors per zone, and `uniform` samples the full screen as one shared color.

In `bottom-band` mode, the bottom band is divided into 24 vertical strips and mapped left to right. A user with a related C195 model reports the physical lighting as 24 thin vertical strips, but the ID order has not been confirmed on your laptop; add `--reverse-zones` if it appears mirrored. `bottom-uniform` sends one color to every zone, so orientation does not matter.

## Setup

Install Python 3.11 or newer, then from this folder run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
```

For the optional HID backend, install its extra:

```powershell
python -m pip install -e ".[hid]"
```

## Usage

List monitors:

```powershell
keyboardsync --list-monitors
```

Capture one frame and preview the same bottom-band color for all 24 zones:

```powershell
keyboardsync --mode bottom-uniform --band-height 0.125 --picker average --monitor 1 --frames 1
```

The output should show the same RGB value repeated 24 times. Omit `--mode` to use this mode by default.

To preview different colors from each of the 24 screen cells instead:

```powershell
keyboardsync --mode bottom-band --band-height 0.125 --picker average --monitor 1 --frames 1
```

Inspect the matching keyboard HID interfaces without writing to them:

```powershell
keyboardsync --list-hid
```

Run the dry-run continuously at 20 frames per second, using one shared bottom-band color:

```powershell
keyboardsync --mode bottom-uniform --monitor 1 --fps 20 --frames 0
```

The following CLI command is a legacy direct-mode experiment. The tested C195 ignored this type of color update. Use the screen preview above for live sync.

```powershell
keyboardsync --backend legion-c195 --confirm-device --mode bottom-uniform --band-height 0.125 --picker average --monitor 1 --fps 20 --smoothing 0.2 --color-deadband 3 --c195-direct-refresh once --frames 0
```

The CLI `legion-c195` backend reads the active profile, enables direct mode once, and sends zone colors only when the filtered output changes. `--c195-direct-refresh each-frame` reasserts direct mode before each update. This still left all zones red on the tested C195.

The captures also show Legion Space updating a static lighting profile with report `0xCB`. The optional `legion-c195-profile` backend uses that captured report format to write one shared color to the 24 zones of a selected profile. This changes the saved profile; it is not a confirmed low-latency streaming API. It is restricted to uniform color modes, requires both confirmation flags and an explicit profile ID, and repeated updates are capped at 2 frames per second. The captures used profile ID `5`; using that ID can replace its saved static-color settings. Start with a one-frame dry-run unless you have decided to overwrite a profile.

If you choose to update a saved profile, the hardware command is:

```powershell
keyboardsync --backend legion-c195-profile --confirm-device --confirm-profile-write --profile-id 5 --mode bottom-uniform --band-height 0.125 --picker average --monitor 1 --fps 2 --frames 0
```

To send one fixed red color instead of sampling the screen, use `--solid-color FF0000` and one frame:

```powershell
keyboardsync --backend legion-c195-profile --confirm-device --confirm-profile-write --profile-id 5 --solid-color FF0000 --frames 1
```

`--frames 1` sends one sampled color update and exits. `--frames 0` keeps sampling and may repeatedly change the selected saved profile; stop it with Ctrl+C. The profile-update path has only been matched to your Legion Space capture, not validated as continuous ambient lighting on the laptop.

## Color picker window

Double-click `Open-KeyboardSync-Color-Picker.bat` to open the lightweight Tkinter color picker. It uses standard Tkinter controls, offers eight named presets and a custom color picker, and shows a preview before applying. Press **Apply to keyboard** to write the color to saved profile 5. It adds no GUI packages and uses the same captured C195 profile report as the command-line backend.

The project environment and HID extra must already be installed. The Apply button updates saved profile 5, so its color is persistent. The app opens the keyboard HID interface only after you press Apply.

## Zone picker

Double-click **Open-KeyboardSync-Zone-Picker.bat**. This separate window controls the 24 zones manually.

1. Select individual numbered strips or use Left, Center, Right or All.
2. Choose a preset, Custom or Off. The selection clears so you can paint another group. Undo reverses the last edit.
3. Stop any running screen sync, then press **Apply to keyboard**. Untouched zones keep the colors read when control started. The picker checks each zone against the requested layout.
4. Use **Release keyboard** or **Quit Zone Picker** to return control to firmware. You can then start screen sync again.

The layout is temporary. Reset layout clears the editor. Apply again to show the original colors. No saved keyboard profile is edited.

### Screen sync by zone

**Screen strips** defaults to 12. Each pair of adjacent lamps shares a single color, including during fades. Choose 24 for individual lamps, 8 for groups of three, or 6 for groups of four. This affects screen sync only. Wider strips can reduce visible spill between adjacent lights at the cost of horizontal detail. **Test zone 1** holds only the first lamp red until you resume sync, apply another layout or release the keyboard.

Stop sync in the separate Screen Preview first. In Zone Picker choose **Start screen sync**. The picker looks for matching dark bars above and below the picture or on both sides of monitor 1. It divides the bottom 5% of the visible picture into the selected number of strips, leaving a small gap above a detected bottom bar for playback controls. Each strip combines vertical samples and sends one color to its entire keyboard zone.

The label shows **Full screen**, **16:9**, or an estimated aspect ratio. Detection uses visible borders. Very dark scenes, subtitles, overlays or uneven margins can affect the estimate. For best results, hide the player controls. The picker continues in the tray. **Freeze** stops capture and holds the colors for editing. **Stop screen sync** releases the keyboard.

Each strip uses the dominant hue and white detection from the full-screen app. This mode always scales the strongest RGB channel to 255, including during transitions. Black strips keep their previous color and start white. The keyboard's saved brightness setting stays unchanged. Adaptive dimming remains exclusive to Screen Preview.

### One-click lighting presets

Stop screen sync first. Click a preset in the zone picker to immediately replace all 24 colors. Wave moves a rainbow across the keyboard, Random fades each zone through changing colors, Comet sweeps a bright tail across the keys, Ocean blends blue and turquoise, and Pulse gently brightens and dims a violet gradient. Rainbow and Shuffle stay still. Each click on Shuffle creates a new layout.

**Freeze** holds the current frame for editing. Selecting a zone also freezes motion. **Undo** restores the previous layout in the editor, then **Apply to keyboard** sends it. **Release keyboard** stops the effect and returns control to firmware.

## Screen color preview

Double-click `Open-KeyboardSync-Screen-Preview.bat` to open a small always-on-top preview. It samples the complete selected monitor and ranks 10-degree hue bins by saturation-squared times brightness. The Windows capture path scales the monitor into a 64×36 analysis image; other capture paths analyze at up to 96×54. The winning hue and its neighboring bins are averaged into a representative screen color. Bright near-white pixels vote in a separate white bin, so white can be selected when it dominates the screen; mid-gray and very dark pixels do not vote. If neither a clear hue nor white dominates, the preview falls back to the sampled average. The preview shows each frame's measurement directly for easy comparison.

The overlay window is masked out of its own sample so the displayed swatch cannot feed back into the detected color. It shows the selected hex color, histogram weight, color and white coverage, measured rate, and frame counter. On Windows it uses GDI to sample at 64×36, requests 1 ms timer resolution while open, and targets 30 fps. The timer request is released when the preview quits. Press **Pause** to hold screen analysis.

**Start sync** opens the C195 control and LampArray interfaces, requests temporary control once and sends the filtered color when it changes. **Sent** shows that output. **24/24 reported** shows the last matching controller readback. It updates about once per second, so its color can trail the latest frame. If the zones disagree or stop following recent updates, sync stops with an error. **Stop sync** and **Quit** return control to firmware. The preview never saves a profile.

**Dark area** counts black and charcoal pixels, gradually reducing their contribution for lighter grays. **Brightness** shows the target RGB multiplier. It stays at 100% for 0–10% darkness, decreases linearly to 10% at 85% darkness and stays at 10% through full black. The swatch shows the original selection. A black frame keeps the previous hue at minimum output, defaulting to dim white on startup. Smoothing and the RGB deadband can cause small differences from the target. The saved brightness setting stays unchanged.

You can also start it from a terminal with `.venv\Scripts\python.exe -m keyboardsync.preview`. Add `--monitor 2` for another monitor or `--fps 5` for a slower update rate.

For a shared full-screen color instead of sampling only the bottom band:

```powershell
keyboardsync --mode uniform --frames 1
```

`--frames 0` runs until Ctrl+C. `--smoothing` is between `0` (hold the prior color) and `1` (no smoothing); the default is `0.2`. `--color-deadband 3` suppresses tiny per-zone changes, and identical output frames are not sent again. Dry-run colors are listed left to right. Add `--reverse-zones` if the keyboard order is mirrored.

## Hardware status and limitations

The preview checks for `048D:C195` interface 0 (`0xFF89:0x07`) and interface 1 (`0x59:0x01`). The tested 16AFR10 reported release 19. The controller reported green and blue across all 24 zones in a brief hardware check. Stop restored the original red. Brightness and profile were unchanged. See [the protocol notes](docs/DEVICE-PROTOCOL.md).

The controller cannot measure what the LEDs look like. Check visible stability on a changing screen and press **Stop sync** if needed. Forced termination may skip cleanup. The manual picker changes a saved profile and should stay separate from live sync.

No SyncRGB or ASUS driver source was copied into this project. The original repository is used as a behavioral reference only.

## Layout

```text
src/keyboardsync/
  backend.py       dry-run and experimental C195 HID outputs
  capture.py       monitor capture
  cli.py           command-line entry point
  gui.py           preset and custom color picker window
  hue_analysis.py  full-screen weighted dominant-hue analyzer
  lamp_array.py    temporary C195 control, range updates and zone readback
  models.py        RGB and zone-frame types
  pipeline.py      policy + smoothing orchestration
  policies.py      shared bottom-band and per-cell color policies
  preview.py       screen preview with optional explicit C195 sync
  zone_picker.py   manual 24-zone color editor
  smoothing.py     per-zone exponential smoothing
docs/
  DEVICE-PROTOCOL.md  clean-room notes and hardware verification status
```
