# Device and reverse-engineering notes

## User-reported target

- Lenovo Legion Pro 5 16AFR10 running Windows.
- Keyboard: 24-zone RGB.
- HID ID: `VID_048D&PID_C195` (decimal `1165:49557`).
- The lighting interface observed in HID enumeration is usage page `0xFF89`, usage `0x07`.

## What the evidence says

- User-provided USBPcap captures show Legion Space sending a C195 `SET_REPORT` with command `0xCB` to set a shared static color in profile `0x05`; one captured packet contained red (`FF 00 00`) and another contained blue (`15 8E DD`). This is evidence of the Legion Space packet shape, not proof that it is a safe or responsive ambient-lighting stream.
- The project has an experimental `D0/A1` direct-stream backend based on public OpenRGB references. C195 direct mode is not established by the cited hardware validation, which is for related PID `0xC197`.
- The saved-profile `0xCB` path is separate and can alter the chosen saved profile. It is capped at 2 FPS and requires explicit confirmation flags and a profile ID.
- The user's prior dynamic run showed flickering and then held the existing lighting rather than visibly tracking color. The exact cause remains unknown; a competing lighting service, device mode, or undocumented protocol behavior may be involved.
- The current screen-only analyzer does not interact with any of these HID interfaces.

## Safe assumptions for handoff

- Do not treat a device enumeration match as proof a write is safe or works.
- Do not use profile 5 for exploratory repeated writes: it is saved user state.
- Keep experimental hardware paths opt-in and separate from the screen preview.
- Read [`../docs/DEVICE-PROTOCOL.md`](../docs/DEVICE-PROTOCOL.md) and [`../docs/REVERSE-ENGINEERING.md`](../docs/REVERSE-ENGINEERING.md) for packet fields, citations, and detailed evidence boundaries.
