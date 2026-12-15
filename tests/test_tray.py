import unittest
from queue import SimpleQueue
from unittest.mock import Mock

from keyboardsync.preview import ScreenColorPreview
from keyboardsync.tray import Tray


class TrayTests(unittest.TestCase):
    def setUp(self):
        self.tray = Tray.__new__(Tray)
        self.tray.root = Mock()
        self.tray.worker = Mock()
        self.tray.worker.is_alive.return_value = True
        self.tray.quit_app = Mock()
        self.tray.instance = Mock()
        self.tray.instance.requested.return_value = False
        self.tray.commands = SimpleQueue()

    def test_hide_restore_and_quit(self):
        tray = self.tray
        tray.hide()
        tray.root.withdraw.assert_called_once()
        tray.quit_app.assert_not_called()
        tray.commands.put("show")
        tray.poll()
        tray.root.deiconify.assert_called_once()
        tray.commands.put("quit")
        tray.poll()
        tray.quit_app.assert_called_once()
        tray.root.after.assert_called_once()

    def test_relaunch_restores_window(self):
        self.tray.instance.requested.return_value = True
        self.tray.poll()
        self.tray.root.deiconify.assert_called_once()

    def test_hidden_preview_captures_only_during_sync_without_mask(self):
        app = ScreenColorPreview.__new__(ScreenColorPreview)
        app.root = Mock()
        app.root.winfo_viewable.return_value = False
        app.closed = app.paused = False
        app.frame_period = 1 / 30
        app.capture = Mock()
        app.keyboard_backend = None
        app._update_preview()
        app.capture.grab.assert_not_called()
        app.keyboard_backend = Mock()
        app.analyzer = Mock()
        app.source_size = (64, 36)
        app.frame_count = 0
        app.frame_starts = []
        app.latest_color = None
        app._sync_color = Mock()
        app._update_preview()
        app.capture.grab.assert_called_once()
        self.assertIsNone(app.analyzer.analyze.call_args.args[1])
        app._sync_color.assert_called_once()
