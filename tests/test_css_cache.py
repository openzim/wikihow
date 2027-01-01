from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import requests

from wikihow2zim.scraper import Global, wikihow2zim


def response(status, body):
    result = requests.Response()
    result.status_code = status
    result._content = body
    return result


class TestCssCache(TestCase):
    url = "https://example.org/main.css"

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.scraper = wikihow2zim.__new__(wikihow2zim)
        self.session = Mock()
        stack.enter_context(patch.object(Global, "session", self.session))
        stack.enter_context(
            patch.object(Global, "conf", SimpleNamespace(build_dir=self.directory))
        )
        stack.enter_context(patch("time.sleep"))

    def test_connection_failure_does_not_leave_an_empty_cache_entry(self):
        self.session.get.side_effect = [
            requests.ConnectionError(),
            response(200, b"body {}"),
        ]
        self.assertEqual(self.scraper.get_from_cache(self.url), b"body {}")
        self.assertEqual(self.scraper.get_from_cache(self.url), b"body {}")
        self.assertEqual(self.session.get.call_count, 2)

    def test_server_error_is_not_cached(self):
        self.session.get.side_effect = [
            response(503, b"unavailable"),
            response(200, b"body {}"),
        ]
        self.assertEqual(self.scraper.get_from_cache(self.url), b"body {}")

    def test_missing_resource_is_not_retried_or_cached(self):
        self.session.get.return_value = response(404, b"missing")
        with self.assertRaises(requests.HTTPError):
            self.scraper.get_from_cache(self.url)
        self.session.get.assert_called_once_with(self.url)
        self.assertEqual(list(self.directory.iterdir()), [])
