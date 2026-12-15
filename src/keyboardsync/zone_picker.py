"""Standalone, temporary 24-zone editor for the Legion C195."""

from __future__ import annotations

import tkinter as tk
from tkinter import colorchooser, font, messagebox

from keyboardsync.gui import PRESETS, _label_color
from keyboardsync.lamp_array import LegionC195LampArray
from keyboardsync.models import RGB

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
        self.refresh("Stop screen sync before applying. Closing this window restores firmware control.")

    def refresh(self, message=None, error=False):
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
        self.badge.configure(text="KEYBOARD ACTIVE" if self.device else "PREVIEW ONLY")
        self.undo_button.configure(state="normal" if self.history else "disabled")
        self.release_button.configure(state="normal" if self.device else "disabled")
        self.apply_button.configure(state="normal" if self.device or any(self.layout) else "disabled")
        if message is not None:
            self.status.configure(text=message, fg="#FF9999" if error else MUTED)

    def select(self, indices):
        self.selected = set(indices)
        self.refresh()

    def toggle(self, index):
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
        if self.history:
            self.layout = self.history.pop()
            self.selected.clear()
            self.refresh("Last edit undone. Apply to update the keyboard.")

    def reset(self):
        if any(self.layout):
            self.history.append(self.layout)
        self.layout = [None] * COUNT
        self.selected.clear()
        self.refresh("Layout cleared. Unassigned zones use their original colors.")

    def apply(self):
        if self.device is None and not messagebox.askokcancel(
            "Apply zone colors", "Stop screen sync first to avoid competing lighting updates.\n\n"
            "Apply these colors until you release the keyboard or close this window?",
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
        self.refresh("All 24 zones matched. Keep this window open to hold the colors.")

    def release(self):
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
        if self.release():
            self.root.destroy()


def main():
    root = tk.Tk()
    picker = ZonePicker(root)
    try:
        root.mainloop()
    finally:
        if picker.device:
            picker.device.close()


if __name__ == "__main__":
    main()
