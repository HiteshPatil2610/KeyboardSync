# User requirements and decisions

## Confirmed device and environment

- Windows.
- Lenovo Legion Pro 5 16AFR10.
- 24-zone RGB keyboard, enumerated as `VID_048D&PID_C195`.
- The full machine type/SKU beginning with `83F2` was not provided. It is not needed for the current screen-only preview.

## Color behavior requested

The original desired lighting effect was to sample the bottom 10–15% of the screen, split it into 24 equal-width cells from left to right, and map the picked colors to 24 keyboard zones. The user then chose a simpler first stage: analyze the complete screen and pick one representative dominant color using a weighted hue histogram or another lightweight approach. White must be a valid selected color.

The current first-stage requirements are:

- Analyze the complete selected screen, not only the bottom band.
- Show the picked color in a small, always-on-top preview so the user can compare it with the screen.
- Read the screen at a 30 frames/sec target and show the actual rate.
- Keep this stage entirely screen-only. The user explicitly asked to test the color selection before connecting it to the keyboard.

After the user validates the selected colors, they may ask to connect this analyzer to the keyboard. That is a later phase and should preserve the original 24-cell bottom-band idea unless the user changes it.

## Product and implementation preferences

- Keep the app lightweight and simple, with fast startup and low processing overhead.
- Use a small, understandable interface rather than a large control panel.
- Keep analysis, preview UI, and keyboard output separated so a screen-preview bug cannot send HID reports.
- Treat flickering from the earlier dynamic keyboard experiment as an unresolved problem. The user observed it; the root cause is not established.
