# UI context

## Design intent

Keep the utilities small, quick to open, and easy to understand. They use standard Tkinter widgets and Segoe UI, need no extra UI framework, and should stay light on memory and processing. Preserve the distinction between previewing colors and writing colors to a device.

## Screen color preview

- Window title: `KeyboardSync - Screen Color Preview`.
- Compact dark, always-on-top overlay, marked **SCREEN ONLY** until sync starts.
- Shows selected monitor and resolution, with the overlay excluded from the sample.
- Displays the current color swatch, a plain-language color name, hex value, hue weight and color/white coverage.
- Shows the rolling measured rate versus the target rate and an advancing frame counter.
- Dark area shows weighted coverage and Brightness shows the target RGB multiplier. The swatch stays unscaled. Dimming starts above 10% darkness and reaches minimum brightness at 85% darkness.
- Defaults to monitor 1 and 30 frames/sec. On Windows X and Escape hide the preview to the tray. Use Quit to exit.
- **Start sync** opens both C195 lighting interfaces and displays **SYNC ACTIVE**. Stop, Quit and sync errors release control. Pause holds the last output and suspends monitoring.
- **Sent** is the latest filtered output. **24/24 reported** is the most recent matching controller check. They can differ briefly on a moving screen because the check runs about once a second.
- If a readback disagrees with recent output, the preview returns to **SCREEN ONLY** and shows the error. Only the user can confirm how the LEDs look.

The sampled color is deliberately unsmoothed in this diagnostic view so the user can compare what the analyzer selected with what is on screen. Apply smoothing only to keyboard output so the displayed analysis color remains clear.

## Color picker

- Separate light-background Tkinter window with eight preset colors, custom color selection, a swatch, hex value, and an explicit **Apply to keyboard** button.
- Its Apply button writes a shared color to saved profile 5 and reports success/failure.
- It is a manual device tool, not the current ambient preview. Do not change its behavior while working on the screen-only analyzer unless requested.

## Zone picker

**Start screen sync** maps the bottom 12.5% of the detected picture on monitor 1 to 24 distinct zones at maximum RGB output. The framing label shows Auto, Full screen or an estimated picture ratio. **Stop screen sync** releases the keyboard. Freeze keeps the frame for editing. Starting a preset ends screen capture.

`Open-KeyboardSync-Zone-Picker.bat` opens a separate manual editor. Numbered strips toggle selection and group buttons replace it. Color choices paint the selection locally and clear it. Stop screen sync before Apply. X or Escape hides the window to the Windows tray. Release and Quit return firmware control without changing a profile.

The preset row applies a whole-keyboard layout immediately. Wave, Random, Comet, Ocean and Pulse animate. Rainbow and Shuffle are static. Freeze or select a zone to edit a snapshot. Release cancels the timer and returns keyboard control.

## Keep the interaction simple

Prefer short status text that fits the window, clear current-state feedback, and native controls. Avoid animation, heavy image previews, extra dependencies, and controls that confuse target capture rate with measured rate.
