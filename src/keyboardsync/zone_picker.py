"""Standalone, temporary 24-zone editor for the Legion C195."""

from __future__ import annotations

from collections import deque
import random
import time
import tkinter as tk
from tkinter import colorchooser, font, messagebox

from keyboardsync.gui import PRESETS, _label_color
from keyboardsync.lamp_array import LegionC195LampArray
from keyboardsync.models import RGB
from keyboardsync.patterns import ANIMATED, STATIC, pattern
from keyboardsync.tray import run_window
from keyboardsync.zone_sync import BAND_FRACTION, STRIP_COUNTS, ZoneSync

BG = "#101820"
PANEL = "#233342"
INK = "#F4F7FA"
MUTED = "#B6C7D5"
ACCENT = "#83DCFF"
COUNT = 24


class ZonePicker:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.device: LegionC195LampArray | None = None
        self.layout: list[RGB | None] = [None] * COUNT
        self.selected: set[int] = set()
        self.history: list[list[RGB | None]] = []
        self.effect = None
        self.screen = None
        self.timer = None
        self.recent = deque(maxlen=5)
        root.title("KeyboardSync · Zone picker")
        root.configure(bg=BG, padx=22, pady=20)
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Escape>", lambda _: self.close())
        root.bind("<Control-z>", lambda _: self.undo())
        self.body = font.Font(root=root, family="Segoe UI", size=10)
        self.bold = font.Font(root=root, family="Segoe UI", size=10, weight="bold")
        self.title = font.Font(root=root, family="Segoe UI", size=17, weight="bold")

        def row(gap=12):
            bar = tk.Frame(root, bg=BG)
            bar.pack(fill="x", pady=(gap, 0))
            return bar

        def button(bar, text, command, bg=PANEL, fg=INK, side="left"):
            widget = tk.Button(
                bar, text=text, command=command, bg=bg, fg=fg, font=self.bold,
                activebackground=ACCENT, activeforeground=BG, relief="flat",
                cursor="hand2", bd=0, padx=10, pady=6,
            )
            widget.pack(side=side, padx=(0, 5))
            return widget

        header = row(0)
        tk.Label(header, text="Zone picker", bg=BG, fg=INK, font=self.title).pack(side="left")
        self.badge = tk.Label(header, text="PREVIEW ONLY", bg=BG, fg=ACCENT, font=self.bold)
        self.badge.pack(side="right")
        tk.Label(root, text="Select zones, then choose a color. Repeat for each group and apply together.",
                 bg=BG, fg=MUTED, font=self.body).pack(anchor="w", pady=(4, 0))

        sync = row(14)
        self.sync_button = button(sync, "Start screen sync", self.toggle_screen, ACCENT, BG)
        self.framing = tk.Label(sync, font=self.body, fg=MUTED, bg=BG)
        self.framing.pack(side="left", padx=6)
        grouping = row(8)
        tk.Label(grouping, text="Screen strips", font=self.bold, fg=INK, bg=BG).pack(side="left", padx=6)
        self.strips = 12
        self.strip_buttons = {
            n: button(grouping, str(n), lambda count=n: self.set_strips(count))
            for n in STRIP_COUNTS
        }
        self.group_label = tk.Label(grouping, font=self.body, fg=MUTED, bg=BG)
        self.group_label.pack(side="left", padx=6)
        button(grouping, "Test zone 1", self.test_first_zone, side="right")
        self.set_strips(self.strips)
        effects = row(12)
        self.presets = {}
        for name in (*ANIMATED, *STATIC):
            self.presets[name] = button(
                effects, name, lambda n=name: self.play(n), "#29465B" if name in ANIMATED else PANEL
            )
        self.freeze_button = button(effects, "Freeze", self.freeze, side="right")
        tk.Label(root, text="Presets replace zone sync immediately. Rainbow and Shuffle are static.",
                 font=self.body, fg=MUTED, bg=BG).pack(anchor="w", pady=(5, 0))
        tools = row(18)
        self.counter = tk.Label(tools, bg=BG, fg=INK, font=self.bold)
        self.counter.pack(side="left")
        button(tools, "Clear selection", lambda: self.select(()), side="right")
        for name, indices in (("All", range(24)), ("Right", range(16, 24)),
                              ("Center", range(8, 16)), ("Left", range(8))):
            button(tools, name, lambda ids=indices: self.select(ids), side="right")

        strip = row()
        self.tiles = []
        for i in range(COUNT):
            tile = tk.Button(
                strip, width=3, height=4, font=self.bold, bd=0, padx=1,
                relief="flat", cursor="hand2", command=lambda n=i: self.toggle(n),
            )
            tile.pack(side="left", padx=1, fill="x", expand=True)
            self.tiles.append(tile)
        tk.Label(root, text="A tick marks selected zones. Unassigned zones keep their original color.",
                 font=self.body, fg=MUTED, bg=BG).pack(anchor="w", pady=(6, 0))
        palette = row(16)
        for name, value in (*PRESETS, ("Off", "#000000")):
            button(palette, name, lambda v=value: self.paint(v), value, _label_color(value))
        button(palette, "Custom…", self.custom)
        self.status = tk.Label(root, bg=BG, fg=MUTED, font=self.body, justify="left",
                               wraplength=690, anchor="w")
        self.status.pack(fill="x", pady=(18, 0))
        actions = row()
        self.undo_button = button(actions, "Undo", self.undo)
        button(actions, "Reset layout", self.reset)
        self.apply_button = button(actions, "Apply to keyboard", self.apply, ACCENT, BG, "right")
        self.release_button = button(actions, "Release keyboard", self.release, side="right")
        self.refresh("Stop sync in Screen Preview before using this picker.")

    def refresh(self, message=None, error=False):
        mode = self.screen.framing if self.screen else "Auto"
        self.framing.configure(
            text=f"{mode}   ·   Bottom {BAND_FRACTION:.0%}   ·   24 zones   ·   Max brightness"
        )
        self.sync_button.configure(text="Stop screen sync" if self.screen else "Start screen sync")
        self.freeze_button.configure(state="normal" if self.effect else "disabled")
        self.counter.configure(text=f"{len(self.selected)} selected")
        for i, tile in enumerate(self.tiles):
            color = self.layout[i]
            if color is None and self.device is not None:
                color = self.device.initial_zones[i]
            bg = color.hex if color else PANEL
            marker = "✓" if i in self.selected else ("·" if self.layout[i] is None else " ")
            fg = _label_color(bg)
            tile.configure(text=f"{i+1:02}\n{marker}", bg=bg, fg=fg,
                           activebackground=bg, activeforeground=fg)
        self.badge.configure(text=self.effect.upper() if self.effect else
                             ("KEYBOARD ACTIVE" if self.device else "PREVIEW ONLY"))
        self.undo_button.configure(state="normal" if self.history else "disabled")
        self.release_button.configure(state="normal" if self.device else "disabled")
        self.apply_button.configure(state="normal" if self.device or any(self.layout) else "disabled")
        if message is not None:
            self.status.configure(text=message, fg="#FF9999" if error else MUTED)

    def freeze(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        if self.screen is not None:
            self.screen.close()
            self.screen = None
        if self.effect:
            self.effect = None
            self.refresh("Pattern frozen. Edit this frame or choose another preset.")

    def test_first_zone(self):
        self.freeze()
        colors = (RGB(255, 0, 0),) + (RGB(0, 0, 0),) * (COUNT - 1)
        try:
            if self.device is None:
                self.device = LegionC195LampArray()
            self.device.apply_zones(colors)
        except Exception as error:
            if self.release():
                self.refresh(f"Zone test failed · {error}", True)
            return
        self.history.append(self.layout.copy())
        self.selected.clear()
        self.layout = list(colors)
        self.refresh("Only zone 1 is red. Start screen sync to resume or Release keyboard to exit.")

    def set_strips(self, count):
        self.strips = count
        if self.screen:
            self.screen.set_strips(count)
        for n, widget in self.strip_buttons.items():
            widget.configure(bg=ACCENT if n == count else PANEL, fg=BG if n == count else INK)
        group = COUNT // count
        self.group_label.configure(text="Independent lights" if group == 1 else
                                   f"One color per {group} neighboring lights")

    def toggle_screen(self):
        if self.screen:
            self.release()
        else:
            self.play("Screen sync")

    def play(self, name):
        self.freeze()
        self.history.append(self.layout.copy())
        self.selected.clear()
        self.seed = random.randrange(2**32)
        try:
            if name == "Screen sync":
                self.screen = ZoneSync(self.strips)
                self.screen.start()
                colors = self.screen.sample(self.root)
            else:
                colors = pattern(name, 0, self.seed)
            if self.device is None:
                self.device = LegionC195LampArray()
            self.device.apply_zones(colors)
            self.layout = list(colors)
        except Exception as error:
            if self.release():
                self.refresh(f"Could not start {name} · {error}", True)
            return
        if name in STATIC:
            self.refresh(f"{name} applied · All 24 zones matched.")
            return
        self.effect = name
        self.started = time.monotonic()
        self.next_check = self.started + 1
        self.recent.clear()
        self.recent.append(colors)
        self.refresh("Live · Monitor 1 · Full RGB output · Freeze to hold the current colors."
                     if self.screen else f"{name} playing · Freeze to hold a frame or edit zones.")
        self.timer = self.root.after(33 if self.screen else 80, self.tick)

    def tick(self):
        self.timer = None
        if not self.effect or self.device is None:
            return
        now = time.monotonic()
        try:
            if now >= self.next_check:
                if self.device.read_zones() not in self.recent:
                    raise RuntimeError("Keyboard no longer matches the pattern")
                self.next_check = now + 1
            colors = (self.screen.sample(self.root) if self.screen else
                      pattern(self.effect, now - self.started, self.seed))
            if not self.screen or colors != self.recent[-1]:
                self.device.write_zones(colors)
                self.layout = list(colors)
            self.recent.append(colors)
            if self.root.winfo_viewable():
                self.refresh()
            delay = 80
            if self.screen:
                delay = max(1, round(1000 * (1 / 30 - (time.monotonic() - now))))
            self.timer = self.root.after(delay, self.tick)
        except Exception as error:
            if self.release():
                self.refresh(f"Lighting stopped · {error}", True)

    def select(self, indices):
        self.freeze()
        self.selected = set(indices)
        self.refresh()

    def toggle(self, index):
        self.freeze()
        self.selected.symmetric_difference_update({index})
        self.refresh()

    def custom(self):
        if not self.selected:
            self.refresh("Select at least one zone first.", True)
            return
        current = self.layout[min(self.selected)]
        _, value = colorchooser.askcolor(parent=self.root, color=current.hex if current else ACCENT)
        if value:
            self.paint(value)

    def paint(self, value):
        if not self.selected:
            self.refresh("Select at least one zone first.", True)
            return
        color = RGB(*bytes.fromhex(value.lstrip("#")))
        self.history.append(self.layout.copy())
        for i in self.selected:
            self.layout[i] = color
        self.selected.clear()
        self.refresh(f"Assigned {color.hex}. Choose another group or apply the layout.")

    def undo(self):
        self.freeze()
        if self.history:
            self.layout = self.history.pop()
            self.selected.clear()
            self.refresh("Last edit undone. Apply to update the keyboard.")

    def reset(self):
        self.freeze()
        if any(self.layout):
            self.history.append(self.layout)
        self.layout = [None] * COUNT
        self.selected.clear()
        self.refresh("Layout cleared. Unassigned zones use their original colors.")

    def apply(self):
        self.freeze()
        if self.device is None and not messagebox.askokcancel(
            "Apply zone colors", "Stop sync in Screen Preview first.\n\n"
            "Apply these colors until you release the keyboard or quit the app?",
            parent=self.root,
        ):
            return
        try:
            if self.device is None:
                self.device = LegionC195LampArray()
            self.device.apply_zones(tuple(self.layout))
        except Exception as error:
            if self.release():
                self.refresh(f"Could not apply layout · {error}", True)
            return
        self.refresh("All 24 zones matched. Release the keyboard or quit to restore firmware control.")

    def release(self):
        self.freeze()
        device, self.device = self.device, None
        if device:
            try:
                device.close()
            except Exception as error:
                self.refresh(f"Could not release keyboard · {error}", True)
                return False
        self.refresh("Keyboard released. Your layout is still available here.")
        return True

    def close(self):
        if not self.release():
            messagebox.showwarning("KeyboardSync", self.status.cget("text"), parent=self.root)
        self.root.destroy()


def main():
    root = tk.Tk()
    picker = ZonePicker(root)
    try:
        run_window(root, "Zone Picker", picker.close)
    finally:
        if picker.screen:
            picker.screen.close()
        if picker.device:
            picker.device.close()


if __name__ == "__main__":
    main()
