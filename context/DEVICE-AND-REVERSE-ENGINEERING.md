# Device and reverse-engineering notes

## User-reported target

- Lenovo Legion Pro 5 16AFR10 running Windows.
- Keyboard: 24-zone RGB.
- HID ID: `VID_048D&PID_C195` (decimal `1165:49557`).
- The preview needs interface 0 (`0xFF89:0x07`) and interface 1 (`0x59:0x01`). Device release 19 was tested.

## What the evidence says

- User-provided USBPcap captures show Legion Space sending a C195 `SET_REPORT` with command `0xCB` to set a shared static color in profile `0x05`; one captured packet contained red (`FF 00 00`) and another contained blue (`15 8E DD`). This is evidence of the Legion Space packet shape, not proof that it is a safe or responsive ambient-lighting stream.
- The `D0/A1` CLI experiment comes from public OpenRGB work on the related C197. On this C195, the controller still reported red on all 24 zones after direct blue, even with a per-frame refresh.
- A standard LampArray green update also left all 24 zones red until the Lenovo `07 AA 01 00 00` handoff was added. With it, green and blue both matched all 24 zone readbacks.
- The saved-profile `0xCB` path is separate and can alter the chosen saved profile. It is capped at 2 FPS and requires explicit confirmation flags and a profile ID.
- The manual picker writes a persistent profile. The user reported it works. The preview now requests temporary control once per session and uses only LampArray range updates for color.
- The updated preview sent `#158EDD` from a test image. All zones reported `#158EDD`. On Stop they returned to `#FF0000` with profile 5 and brightness 9 unchanged. The user still needs to judge long-running visual stability.
- **Start sync** is opt-in. On Stop, Close or a sync failure, send LampArray `06 01` then Lenovo `07 AA 01 00 01`. A forced kill can interrupt cleanup.

## Safe assumptions for handoff

- Do not treat a device enumeration match as proof a write is safe or works.
- Do not use profile 5 for exploratory repeated writes: it is saved user state.
- Keep experimental hardware paths opt-in; never enable them on preview launch.
- Read [`../docs/DEVICE-PROTOCOL.md`](../docs/DEVICE-PROTOCOL.md) and [`../docs/REVERSE-ENGINEERING.md`](../docs/REVERSE-ENGINEERING.md) for packet fields, citations, and detailed evidence boundaries.
