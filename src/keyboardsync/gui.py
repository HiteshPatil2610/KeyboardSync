"""A compact color picker for the Legion C195 keyboard."""

from __future__ import annotations

from datetime import datetime, timezone
import tkinter as tk
from tkinter import colorchooser, messagebox
from tkinter import font as tkfont

from keyboardsync.backend import LegionC195ProfileBackend
from keyboardsync.models import RGB, ZoneFrame


PROFILE_ID = 5
ZONE_COUNT = 24
BG = "#0D1422"
CARD = "#151F30"
CARD_HOVER = "#1B2940"
TEXT = "#EEF3FB"
MUTED = "#95A4BA"
ACCENT = "#5B9BFF"
SUCCESS = "#61D6A0"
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


class KeyboardColorPicker:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("KeyboardSync · Color Picker")
        self.root.geometry("470x620")
        self.root.resizable(False, False)
        self.root.configure(bg=BG)

        self.font_body = tkfont.Font(root=root, family="Segoe UI", size=10)
        self.font_brand = tkfont.Font(
            root=root, family="Segoe UI", size=9, weight="bold"
        )
        self.font_title = tkfont.Font(
            root=root, family="Segoe UI", size=22, weight="bold"
        )
        self.font_small_bold = tkfont.Font(
            root=root, family="Segoe UI", size=9, weight="bold"
        )
        self.font_swatch = tkfont.Font(root=root, family="Segoe UI", size=9)
        self.font_hex = tkfont.Font(
            root=root, family="Consolas", size=15, weight="bold"
        )
        self.font_button = tkfont.Font(
            root=root, family="Segoe UI", size=11, weight="bold"
        )

        self.selected_color = PRESETS[0][1]
        self.status = tk.StringVar(value="Ready to apply")
        self.palette_items: list[tuple[tk.Canvas, str]] = []

        content = tk.Frame(root, bg=BG)
        content.pack(fill="both", expand=True, padx=24, pady=22)

        tk.Label(
            content,
            text="KEYBOARDSYNC  /  LEGION C195",
            bg=BG,
            fg=ACCENT,
            font=self.font_brand,
        ).pack(anchor="w")
        tk.Label(
            content,
            text="Keyboard color",
            bg=BG,
            fg=TEXT,
            font=self.font_title,
        ).pack(anchor="w", pady=(5, 0))
        tk.Label(
            content,
            text="Choose a color to apply across all 24 zones.",
            bg=BG,
            fg=MUTED,
            font=self.font_body,
        ).pack(anchor="w", pady=(3, 15))

        profile_badge = tk.Label(
            content,
            text="SAVED PROFILE  05",
            bg="#1B2B44",
            fg="#BBD7FF",
            font=self.font_small_bold,
            padx=10,
            pady=6,
        )
        profile_badge.pack(anchor="w", pady=(0, 20))

        section_heading = tk.Frame(content, bg=BG)
        section_heading.pack(fill="x", pady=(0, 9))
        tk.Label(
            section_heading,
            text="PRESET COLORS",
            bg=BG,
            fg=TEXT,
            font=self.font_small_bold,
        ).pack(side="left")
        tk.Label(
            section_heading,
            text="Click a swatch",
            bg=BG,
            fg=MUTED,
            font=self.font_swatch,
        ).pack(side="right")

        palette = tk.Frame(content, bg=BG)
        palette.pack(fill="x")
        for index, (name, color) in enumerate(PRESETS):
            swatch = tk.Canvas(
                palette,
                width=94,
                height=72,
                bg=BG,
                highlightthickness=0,
                cursor="hand2",
            )
            swatch.grid(row=index // 4, column=index % 4, padx=4, pady=4)
            swatch.create_rectangle(
                2,
                2,
                92,
                70,
                fill=CARD,
                outline=ACCENT if color == self.selected_color else CARD,
                width=2 if color == self.selected_color else 1,
                tags=("tile-border",),
            )
            swatch.create_oval(
                37,
                10,
                57,
                30,
                fill=color,
                outline="#FFFFFF" if name == "White" else color,
                width=1,
            )
            swatch.create_text(
                47,
                50,
                text=name,
                fill=TEXT,
                font=self.font_swatch,
            )
            swatch.bind(
                "<Button-1>",
                lambda _event, chosen=color: self.select_color(chosen),
            )
            self.palette_items.append((swatch, color))

        custom_button = tk.Button(
            content,
            text="＋   Choose a custom color",
            command=self.choose_custom_color,
            bg=CARD,
            fg=TEXT,
            activebackground=CARD_HOVER,
            activeforeground=TEXT,
            font=self.font_body,
            relief="flat",
            bd=0,
            padx=12,
            pady=10,
            cursor="hand2",
        )
        custom_button.pack(fill="x", pady=(10, 18))

        selected_card = tk.Frame(
            content,
            bg=CARD,
            padx=14,
            pady=13,
            highlightthickness=1,
            highlightbackground="#26354A",
        )
        selected_card.pack(fill="x")
        self.preview = tk.Canvas(
            selected_card,
            width=48,
            height=48,
            bg=CARD,
            highlightthickness=0,
        )
        self.preview.pack(side="left", padx=(0, 12))
        self.preview.create_oval(
            3,
            3,
            45,
            45,
            fill=self.selected_color,
            outline="#FFFFFF" if self.selected_color == "#FFFFFF" else self.selected_color,
            width=1,
            tags=("preview-swatch",),
        )
        preview_text = tk.Frame(selected_card, bg=CARD)
        preview_text.pack(side="left", fill="y")
        tk.Label(
            preview_text,
            text="SELECTED COLOR",
            bg=CARD,
            fg=MUTED,
            font=self.font_small_bold,
        ).pack(anchor="w")
        self.color_label = tk.Label(
            preview_text,
            text=self.selected_color,
            bg=CARD,
            fg=TEXT,
            font=self.font_hex,
        )
        self.color_label.pack(anchor="w", pady=(4, 0))

        tk.Label(
            content,
            text="Applying updates saved profile 5 and stays saved.",
            bg=BG,
            fg=MUTED,
            font=self.font_swatch,
        ).pack(anchor="w", pady=(13, 6))

        self.apply_button = tk.Button(
            content,
            text="Apply to keyboard",
            command=self.apply_color,
            bg=ACCENT,
            fg="#08111F",
            activebackground="#82B3FF",
            activeforeground="#08111F",
            font=self.font_button,
            relief="flat",
            bd=0,
            padx=12,
            pady=12,
            cursor="hand2",
        )
        self.apply_button.pack(fill="x")

        self.status_label = tk.Label(
            content,
            textvariable=self.status,
            bg=BG,
            fg=MUTED,
            font=self.font_swatch,
        )
        self.status_label.pack(anchor="w", pady=(10, 0))

    def select_color(self, color: str) -> None:
        self.selected_color = color.upper()
        self.preview.itemconfigure("preview-swatch", fill=self.selected_color)
        self.preview.itemconfigure(
            "preview-swatch",
            outline="#FFFFFF" if self.selected_color == "#FFFFFF" else self.selected_color,
        )
        self.color_label.configure(text=self.selected_color)
        for canvas, preset_color in self.palette_items:
            selected = preset_color == self.selected_color
            canvas.itemconfigure(
                "tile-border",
                outline=ACCENT if selected else CARD,
                width=2 if selected else 1,
            )
        self.status.set("Ready to apply")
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
        self.apply_button.configure(state="disabled", text="Applying…")
        self.status.set("Sending color to profile 5…")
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
            self.status_label.configure(fg="#FF7B86")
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
