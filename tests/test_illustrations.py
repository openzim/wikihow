from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import requests
from PIL import Image

from wikihow2zim.scraper import Global, wikihow2zim


class TestIllustrations(TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.conf = SimpleNamespace(build_dir=Path(tmp.name), icon=None)
        self.scraper = wikihow2zim.__new__(wikihow2zim)
        self.site = {
            "icon": "https://example.org/icon.png",
            "favicon": "https://example.org/favicon.ico",
        }
        stack.enter_context(patch.object(Global, "conf", self.conf))
        stack.enter_context(patch.object(Global, "metadata", self.site))
        stack.enter_context(patch.object(Global, "creator", Mock()))
        stack.enter_context(patch("time.sleep"))

    def test_retry_does_not_duplicate_zim_entries(self):
        attempts = []

        def download(source, dest):
            attempts.append(source)
            if attempts.count(source) == 1:
                raise requests.ConnectionError()
            Image.new("RGB", (128, 128)).save(dest, format="PNG")

        with patch("wikihow2zim.scraper.handle_user_provided_file", download):
            self.scraper.add_illustrations()
        self.assertEqual(attempts, [self.site["icon"]] * 2 + [self.site["favicon"]] * 2)
        self.assertEqual(Global.creator.add_illustration.call_count, 2)
        self.assertEqual(Global.creator.add_item_for.call_count, 2)

    def test_missing_local_icon_is_not_retried(self):
        self.conf.icon = self.conf.build_dir / "missing.png"
        with self.assertRaises(OSError):
            self.scraper.add_illustrations()
        Global.creator.add_illustration.assert_not_called()
