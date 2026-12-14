"""A small color picker for sending one color to the Legion C195 keyboard."""

from __future__ import annotations

from datetime import datetime, timezone
import tkinter as tk
from tkinter import colorchooser, messagebox

from keyboardsync.backend import LegionC195ProfileBackend
from keyboardsync.models import RGB, ZoneFrame


PROFILE_ID = 5
ZONE_COUNT = 24
PRESETS = (
    ("Red", "#FF0000"),
    ("Orange", "#FF8000"),
    ("Yellow", "#FFFF00"),
    ("Green", "#00D000"),
    ("Cyan", "#00FFFF"),
    ("Blue", "#0000FF"),
    ("Purple", "#8000FF"),
    ("White", "#FFFFFF"),
)


class KeyboardColorPicker:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("KeyboardSync Color Picker")
        self.root.geometry("420x410")
        self.root.resizable(False, False)

        self.selected_color = "#FF0000"
        self.status = tk.StringVar(value="Choose a color, then press Apply.")

        tk.Label(
            root,
            text="KeyboardSync Color Picker",
            font=("Segoe UI", 16, "bold"),
        ).pack(pady=(18, 4))
        tk.Label(
            root,
            text="Choose a preset or pick any custom color.",
            font=("Segoe UI", 10),
        ).pack(pady=(0, 12))

        presets = tk.Frame(root)
        presets.pack(padx=18)
        for index, (name, color) in enumerate(PRESETS):
            button = tk.Button(
                presets,
                text=name,
                width=11,
                height=2,
                bg=color,
                fg="#111111" if name in ("Yellow", "Cyan", "White") else "white",
                activebackground=color,
                relief="flat",
                command=lambda chosen=color: self.select_color(chosen),
            )
            button.grid(row=index // 4, column=index % 4, padx=4, pady=4)

        tk.Button(
            root,
            text="Choose custom color…",
            command=self.choose_custom_color,
        ).pack(pady=(10, 14))

        preview = tk.Frame(root, bd=1, relief="solid", padx=10, pady=8)
        preview.pack(padx=18, fill="x")
        self.swatch = tk.Label(preview, width=5, height=2, bg=self.selected_color)
        self.swatch.pack(side="left", padx=(0, 10))
        self.color_label = tk.Label(
            preview,
            text=self.selected_color,
            font=("Consolas", 12, "bold"),
        )
        self.color_label.pack(side="left")

        tk.Label(
            root,
            text="Apply writes the selected color to saved keyboard profile 5.",
            wraplength=370,
            font=("Segoe UI", 9),
        ).pack(padx=18, pady=(12, 4))

        self.apply_button = tk.Button(
            root,
            text="Apply to keyboard",
            font=("Segoe UI", 11, "bold"),
            bg="#1769D2",
            fg="white",
            activebackground="#1257B0",
            activeforeground="white",
            relief="flat",
            padx=18,
            pady=8,
            command=self.apply_color,
        )
        self.apply_button.pack(pady=(8, 7))
        tk.Label(root, textvariable=self.status, font=("Segoe UI", 9)).pack()

    def select_color(self, color: str) -> None:
        self.selected_color = color.upper()
        self.swatch.configure(bg=self.selected_color)
        self.color_label.configure(text=self.selected_color)
        self.status.set(f"Selected {self.selected_color}.")

    def choose_custom_color(self) -> None:
        _, color = colorchooser.askcolor(
            color=self.selected_color,
            parent=self.root,
            title="Choose keyboard color",
        )
        if color:
            self.select_color(color)

    def apply_color(self) -> None:
        self.apply_button.configure(state="disabled")
        self.status.set("Sending color to profile 5…")
        self.root.update_idletasks()

        red = int(self.selected_color[1:3], 16)
        green = int(self.selected_color[3:5], 16)
        blue = int(self.selected_color[5:7], 16)
        color = RGB(red, green, blue)
        frame = ZoneFrame(
            colors=(color,) * ZONE_COUNT,
            captured_at=datetime.now(timezone.utc),
        )

        try:
            with LegionC195ProfileBackend(profile_id=PROFILE_ID) as backend:
                backend.send(frame)
        except (OSError, RuntimeError, ValueError) as error:
            self.status.set("Could not send the color.")
            messagebox.showerror("KeyboardSync", str(error), parent=self.root)
        else:
            self.status.set(f"Sent {self.selected_color} to saved profile 5.")
        finally:
            self.apply_button.configure(state="normal")


def main() -> int:
    root = tk.Tk()
    KeyboardColorPicker(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
