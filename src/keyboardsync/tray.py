"""Windows tray lifecycle shared by the two live lighting windows."""

from queue import SimpleQueue
import sys
from threading import Event, Thread
from tkinter import messagebox

from PIL import Image, ImageDraw

from keyboardsync.windows_event import Instance


def artwork(name):
    image = Image.new("RGBA", (64, 64))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((1, 1, 62, 62), 13, "#101820")
    if name == "Screen Preview":
        draw.rounded_rectangle((8, 11, 55, 44), 5, "#76DFFF")
        draw.rectangle((27, 45, 36, 49), "#76DFFF")
        draw.rectangle((18, 50, 45, 53), "#76DFFF")
    else:
        for i, color in enumerate(("#FF6991", "#FFCA68", "#51E0B2", "#829DFF")):
            draw.rounded_rectangle((8 + i*13, 13, 17 + i*13, 50), 4, color)
    return image


class Tray:
    def __init__(self, root, name, quit_app, instance):
        import pystray

        self.root = root
        self.quit_app = quit_app
        self.instance = instance
        self.commands = SimpleQueue()
        self.ready = Event()
        self.stopping = Event()
        self.icon = pystray.Icon(
            "KeyboardSync." + name, artwork(name), "KeyboardSync · " + name,
            menu=pystray.Menu(
                pystray.MenuItem("Open " + name, lambda: self.commands.put("show"), default=True),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Quit " + name, lambda: self.commands.put("quit")),
            ),
        )
        self.worker = Thread(target=self.icon.run, args=(self.setup,), daemon=True)

    def setup(self, icon):
        try:
            icon.visible = True
        finally:
            self.ready.set()
            if self.stopping.is_set():
                icon.stop()

    def start(self):
        self.worker.start()
        if not self.ready.wait(3) or not self.icon.visible or not self.worker.is_alive():
            raise RuntimeError("Windows could not create the tray icon.")
        self.root.protocol("WM_DELETE_WINDOW", self.hide)
        self.root.bind("<Escape>", self.hide)
        self.root.after(150, self.poll)

    def hide(self, event=None):
        self.root.withdraw()

    def show(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def poll(self):
        # Tk and all keyboard cleanup stay on the main thread.
        if not self.worker.is_alive():
            self.show()
            self.root.protocol("WM_DELETE_WINDOW", self.quit_app)
            self.root.bind("<Escape>", lambda _: self.quit_app())
            messagebox.showwarning("KeyboardSync", "Tray unavailable. Closing now quits the app.",
                                   parent=self.root)
            return
        if self.instance.requested():
            self.show()
        while not self.commands.empty():
            if self.commands.get() == "quit":
                self.quit_app()
                return
            self.show()
        self.root.after(150, self.poll)

    def stop(self):
        self.stopping.set()
        if self.ready.is_set():
            self.icon.stop()
        if self.worker.is_alive():
            self.worker.join(timeout=2)


def run_window(root, name, quit_app):
    if sys.platform != "win32":
        root.mainloop()
        return
    instance = tray = None
    try:
        try:
            instance = Instance(name)
            if instance.exists:
                instance.request_show()
                root.destroy()
                return
            tray = Tray(root, name, quit_app, instance)
            tray.start()
        except Exception as error:
            if tray:
                tray.stop()
                tray = None
            messagebox.showwarning(
                "KeyboardSync", f"Tray unavailable. Closing the window will quit the app.\n{error}",
                parent=root,
            )
        root.mainloop()
    finally:
        if tray:
            tray.stop()
        if instance:
            instance.close()
