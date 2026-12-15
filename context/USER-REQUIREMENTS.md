# User requirements and decisions

## Confirmed device and environment

- Windows.
- Lenovo Legion Pro 5 16AFR10.
- 24-zone RGB keyboard, enumerated as `VID_048D&PID_C195`.
- The full machine type/SKU beginning with `83F2` was not provided. It is not needed for the current preview integration.

## Color behavior requested

The original desired lighting effect was to sample the bottom 10–15% of the screen, split it into 24 equal-width cells from left to right, and map the picked colors to 24 keyboard zones. The user then chose a simpler first stage: analyze the complete screen and pick one representative dominant color using a weighted hue histogram or another lightweight approach. White must be a valid selected color.

The current requirements are:

- Analyze the complete selected screen, not only the bottom band.
- Show the picked color in a small, always-on-top preview so the user can compare it with the screen.
- Read the screen at a 30 frames/sec target and show the actual rate.
- Keep the preview screen-only on launch.
- The user has now asked to sync the selected color to the keyboard. Add an explicit Start/Stop control that applies one shared, filtered color to all 24 zones. Do not write to a saved profile from this feature.

The original 24-cell bottom-band idea remains a possible later enhancement unless the user changes the screen-analysis rule.

## Product and implementation preferences

- Keep the app lightweight and simple, with fast startup and low processing overhead.
- Use a small, understandable interface rather than a large control panel.
- Keep analysis, preview UI, and keyboard output separated so a screen-preview bug cannot send HID reports.
- Treat flickering from the earlier dynamic keyboard experiment as an unresolved problem. The user observed it; the root cause is not established.
