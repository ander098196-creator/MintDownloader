import importlib.util
import tempfile
import unittest
import sys
import types
from pathlib import Path
from types import SimpleNamespace

# The tests exercise non-GUI logic; provide lightweight Tkinter import stubs
# so the suite also runs on headless Python installations without python3-tk.
tk_stub = types.ModuleType("tkinter")
tk_stub.filedialog = types.ModuleType("tkinter.filedialog")
tk_stub.messagebox = types.ModuleType("tkinter.messagebox")
tk_stub.ttk = types.ModuleType("tkinter.ttk")
sys.modules.setdefault("tkinter", tk_stub)

MODULE_PATH = Path(__file__).resolve().parents[1] / "MintDownloader_1_9.py"
SPEC = importlib.util.spec_from_file_location("mintdownloader", MODULE_PATH)
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class Value:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class Widget:
    def __init__(self):
        self.values = {}

    def configure(self, **kwargs):
        self.values.update(kwargs)


class MintDownloaderLogicTests(unittest.TestCase):
    def bare_app(self):
        app = module.MintDownloader.__new__(module.MintDownloader)
        app.quality = Value("480p")
        app.compatibility = Value("Adaptativo")
        return app

    def test_url_validation_accepts_http_and_https(self):
        app = self.bare_app()
        self.assertTrue(app._valid_url("https://youtube.com/watch?v=abc"))
        self.assertTrue(app._valid_url("http://example.org/video"))
        self.assertFalse(app._valid_url("ftp://example.org/video"))
        self.assertFalse(app._valid_url("https:///missing-host"))
        self.assertFalse(app._valid_url("not a url"))

    def test_video_format_respects_quality_and_compatibility(self):
        app = self.bare_app()
        self.assertEqual(app._video_format_selector(), "best[height<=480]/best")
        app.compatibility.set("Compatibilidad")
        self.assertEqual(
            app._video_format_selector(),
            "best[height<=480][vcodec^=avc1]/best[height<=480]/best",
        )
        app.compatibility.set("Original")
        app.quality.set("Mejor disponible")
        self.assertEqual(app._video_format_selector(), "best/best")

    def test_cancelled_process_is_not_recorded_as_completed(self):
        app = self.bare_app()
        app.process_lock = __import__("threading").Lock()
        app.process = object()
        app.busy = True
        app.cancel_requested = True
        app.download_button = Widget()
        app.cancel_button = Widget()
        app.progress = {"value": 0}
        app.status = Value("")
        app.history_file = Path(tempfile.mkdtemp()) / "history.json"
        app.current_url = "https://example.org/video"
        app.destination = Path(tempfile.gettempdir())
        app._append_log = lambda _message: None

        app._finish(0)

        import json
        saved = json.loads(app.history_file.read_text(encoding="utf-8"))
        self.assertEqual(saved[0]["result"], "Cancelada")
        self.assertEqual(app.status.get(), "Descarga cancelada.")
        self.assertFalse(app.busy)


if __name__ == "__main__":
    unittest.main()
