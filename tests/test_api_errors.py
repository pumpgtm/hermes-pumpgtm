import importlib.util
import io
import json
import os
import unittest
import urllib.error
from unittest import mock

_spec = importlib.util.spec_from_file_location(
    "pumpgtm_api", os.path.join(os.path.dirname(__file__), "..", "api.py"))
api = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(api)


def _http_error(code, body):
    raw = body if isinstance(body, bytes) else body.encode()
    return urllib.error.HTTPError("https://x", code, "err", {}, io.BytesIO(raw))


def _call(code, body):
    with mock.patch.object(api, "_api_key", return_value="k"), \
         mock.patch.object(api.urllib.request, "urlopen", side_effect=_http_error(code, body)):
        with raises(api.PumpGTMError) as ctx:
            api.request("GET", "/x")
    return ctx.exception


class raises:
    def __init__(self, exc):
        self.exc = exc

    def __enter__(self):
        return self

    def __exit__(self, et, ev, tb):
        if et is None:
            raise AssertionError("expected %s" % self.exc.__name__)
        if issubclass(et, self.exc):
            self.exception = ev
            return True
        return False


class ApiErrorTests(unittest.TestCase):
    def test_long_json_body_extracts_message(self):
        msg = "m" * 700
        exc = _call(422, json.dumps({"message": msg, "pad": "p" * 600}))
        self.assertEqual(exc.status, 422)
        self.assertEqual(exc.message, msg[:500])

    def test_message_after_byte_500(self):
        exc = _call(400, json.dumps({"details": "d" * 800, "message": "real problem"}))
        self.assertEqual(exc.message, "real problem")

    def test_non_object_json_keeps_status(self):
        for body in ('["bad"]', "null"):
            exc = _call(502, body)
            self.assertEqual(exc.status, 502)
            self.assertEqual(exc.message, body)

    def test_long_plain_text_truncated(self):
        exc = _call(500, "x" * 900)
        self.assertEqual(exc.status, 500)
        self.assertEqual(exc.message, "x" * 500)


if __name__ == "__main__":
    unittest.main()
