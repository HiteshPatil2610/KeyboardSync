"""A lightweight Tkinter color picker for the Legion C195 keyboard."""

from __future__ import annotations

from datetime import datetime, timezone
import tkinter as tk
from tkinter import colorchooser, messagebox
from tkinter import font as tkfont

from keyboardsync.backend import LegionC195ProfileBackend
from keyboardsync.models import RGB, ZoneFrame


PROFILE_ID = 5
ZONE_COUNT = 24
BACKGROUND = "#F3F5F7"
SURFACE = "#FFFFFF"
TEXT = "#1D2733"
MUTED = "#536171"
ACCENT = "#1769AA"
SUCCESS = "#18794E"
ERROR = "#B42318"
PRESETS = (
    ("Red", "#FF0000"),
    ("Orange", "#FF8A3D"),
    ("Yellow", "#FFD84D"),
    ("Green", "#35D07F"),
    ("Cyan", "#33D6E8"),
    ("Blue", "#4F8CFF"),
    ("Purple", "#A77BFF"),
    ("White", "#F4F7FF"),
)


def _label_color(hex_color: str) -> str:
    """Choose readable dark or light text for a colored preset button."""
    channels = [int(hex_color[index : index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [
        value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        for value in channels
    ]
    luminance = 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    return TEXT if luminance > 0.18 else "#FFFFFF"


class KeyboardColorPicker:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("KeyboardSync - Color Picker")
        self.root.geometry("390x490")
        self.root.minsize(360, 450)
        self.root.configure(bg=BACKGROUND)

        self.font_body = tkfont.Font(root=root, family="Segoe UI", size=10)
        self.font_title = tkfont.Font(
            root=root, family="Segoe UI", size=18, weight="bold"
        )
        self.font_note = tkfont.Font(root=root, family="Segoe UI", size=9)
        self.font_color = tkfont.Font(
            root=root, family="Consolas", size=13, weight="bold"
        )
        self.font_action = tkfont.Font(
            root=root, family="Segoe UI", size=10, weight="bold"
        )

        self.selected_color = PRESETS[0][1]
        self.status = tk.StringVar(value="Ready")
        self.palette_items: list[tuple[tk.Button, str]] = []

        content = tk.Frame(root, bg=BACKGROUND)
        content.pack(fill="both", expand=True, padx=20, pady=18)

        tk.Label(
            content,
            text="Legion keyboard",
            bg=BACKGROUND,
            fg=TEXT,
            font=self.font_title,
        ).pack(anchor="w")
        tk.Label(
            content,
            text="C195  ·  24 zones  ·  Saved profile 5",
            bg=BACKGROUND,
            fg=MUTED,
            font=self.font_note,
        ).pack(anchor="w", pady=(2, 17))

        tk.Label(
            content,
            text="Quick colors",
            bg=BACKGROUND,
            fg=TEXT,
            font=self.font_action,
        ).pack(anchor="w", pady=(0, 5))

        palette = tk.Frame(content, bg=BACKGROUND)
        palette.pack(fill="x")
        for index, (name, color) in enumerate(PRESETS):
            button = tk.Button(
                palette,
                text=name,
                command=lambda chosen=color: self.select_color(chosen),
                bg=color,
                fg=_label_color(color),
                activebackground=color,
                activeforeground=_label_color(color),
                font=self.font_body,
                width=8,
                height=2,
                relief=tk.SUNKEN if color == self.selected_color else tk.RAISED,
                bd=2 if color == self.selected_color else 1,
                cursor="hand2",
            )
            button.grid(
                row=index // 4,
                column=index % 4,
                sticky="nsew",
                padx=4,
                pady=4,
            )
            self.palette_items.append((button, color))
        for column in range(4):
            palette.columnconfigure(column, weight=1)

        tk.Button(
            content,
            text="Choose custom color...",
            command=self.choose_custom_color,
            bg=SURFACE,
            fg=TEXT,
            activebackground="#E8EDF2",
            activeforeground=TEXT,
            font=self.font_body,
            relief=tk.RAISED,
            padx=10,
            pady=6,
            cursor="hand2",
        ).pack(fill="x", pady=(9, 14))

        selected = tk.Frame(content, bg=SURFACE, padx=12, pady=10)
        selected.pack(fill="x")
        self.preview = tk.Label(
            selected,
            bg=self.selected_color,
            relief=tk.SOLID,
            bd=1,
            width=5,
            height=2,
        )
        self.preview.pack(side="left", padx=(0, 11))

        details = tk.Frame(selected, bg=SURFACE)
        details.pack(side="left", fill="y")
        tk.Label(
            details,
            text="Selected color",
            bg=SURFACE,
            fg=MUTED,
            font=self.font_note,
        ).pack(anchor="w")
        self.color_label = tk.Label(
            details,
            text=self.selected_color,
            bg=SURFACE,
            fg=TEXT,
            font=self.font_color,
        )
        self.color_label.pack(anchor="w", pady=(2, 0))

        tk.Label(
            content,
            text="Apply writes this color to all 24 zones in profile 5.",
            bg=BACKGROUND,
            fg=MUTED,
            font=self.font_note,
        ).pack(anchor="w", pady=(14, 7))

        self.apply_button = tk.Button(
            content,
            text="Apply to keyboard",
            command=self.apply_color,
            bg=ACCENT,
            fg="#FFFFFF",
            activebackground="#0F5D9A",
            activeforeground="#FFFFFF",
            font=self.font_action,
            relief=tk.RAISED,
            padx=10,
            pady=9,
            cursor="hand2",
        )
        self.apply_button.pack(fill="x")

        self.status_label = tk.Label(
            content,
            textvariable=self.status,
            bg=BACKGROUND,
            fg=MUTED,
            font=self.font_note,
        )
        self.status_label.pack(anchor="w", pady=(9, 0))

    def select_color(self, color: str) -> None:
        self.selected_color = color.upper()
        self.preview.configure(bg=self.selected_color)
        self.color_label.configure(text=self.selected_color)
        for button, preset_color in self.palette_items:
            selected = preset_color == self.selected_color
            button.configure(
                relief=tk.SUNKEN if selected else tk.RAISED,
                bd=2 if selected else 1,
            )
        self.status.set("Ready")
        self.status_label.configure(fg=MUTED)

    def choose_custom_color(self) -> None:
        _, color = colorchooser.askcolor(
            color=self.selected_color,
            parent=self.root,
            title="Choose keyboard color",
        )
        if color:
            self.select_color(color)

    def apply_color(self) -> None:
        self.apply_button.configure(state="disabled", text="Applying...")
        self.status.set("Sending color to profile 5...")
        self.status_label.configure(fg=ACCENT)
        self.root.update_idletasks()

        color = RGB(
            int(self.selected_color[1:3], 16),
            int(self.selected_color[3:5], 16),
            int(self.selected_color[5:7], 16),
        )
        frame = ZoneFrame(
            colors=(color,) * ZONE_COUNT,
            captured_at=datetime.now(timezone.utc),
        )

        try:
            with LegionC195ProfileBackend(profile_id=PROFILE_ID) as backend:
                backend.send(frame)
        except (OSError, RuntimeError, ValueError) as error:
            self.status.set("Could not send the color")
            self.status_label.configure(fg=ERROR)
            messagebox.showerror("KeyboardSync", str(error), parent=self.root)
        else:
            self.status.set(f"Sent {self.selected_color} to profile 5")
            self.status_label.configure(fg=SUCCESS)
        finally:
            self.apply_button.configure(state="normal", text="Apply to keyboard")


def main() -> int:
    root = tk.Tk()
    KeyboardColorPicker(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
