# UI context

## Design intent

Keep the utilities small, quick to open, and easy to understand. They use standard Tkinter widgets and Segoe UI, need no extra UI framework, and should stay light on memory and processing. Preserve the distinction between previewing colors and writing colors to a device.

## Screen color preview

- Window title: `KeyboardSync - Screen Color Preview`.
- Compact dark, always-on-top overlay, marked **SCREEN ONLY** until sync starts.
- Shows selected monitor and resolution, with the overlay excluded from the sample.
- Displays the current color swatch, a plain-language color name, hex value, hue weight and color/white coverage.
- Shows the rolling measured rate versus the target rate and an advancing frame counter.
- Defaults to monitor 1 and 30 frames/sec; Pause/Resume, Start/Stop sync, and Close controls are available, and Escape closes the app.
- HID opens only after **Start sync**. The active state displays **SYNC ACTIVE**, sends one smoothed shared color to all 24 zones, and uses temporary direct mode. Stop/Close attempt to return control to firmware lighting.
- The preview reasserts `D0` before each changed `A1` color report. This protocol behavior is based on a related Gen10 device and is still unverified on this C195 keyboard.
- The sync status shows the last color HIDAPI accepted and displays errors if connection, writes, or cleanup fail. It does not claim that the keyboard acknowledged or visibly applied a color.

The sampled color is deliberately unsmoothed in this diagnostic view so the user can compare what the analyzer selected with what is on screen. Apply smoothing only to keyboard output so the displayed analysis color remains clear.

## Color picker

- Separate light-background Tkinter window with eight preset colors, custom color selection, a swatch, hex value, and an explicit **Apply to keyboard** button.
- Its Apply button writes a shared color to saved profile 5 and reports success/failure.
- It is a manual device tool, not the current ambient preview. Do not change its behavior while working on the screen-only analyzer unless requested.

## Keep the interaction simple

Prefer short status text that fits the window, clear current-state feedback, and native controls. Avoid animation, heavy image previews, extra dependencies, and controls that confuse target capture rate with measured rate.
