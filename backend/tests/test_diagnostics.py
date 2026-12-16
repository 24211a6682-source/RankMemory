import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import MagicMock

from scripts.check_models import CANDIDATES, ENDPOINTS, listed_models, probe


class CatalogTests(unittest.IsolatedAsyncioTestCase):
    async def test_skipped_credentials_do_not_send(self):
        session = MagicMock()
        with redirect_stdout(io.StringIO()):
            for key in (None, "", "bad\nheader"):
                self.assertFalse(await probe(session, "GROQ", key))
        session.get.assert_not_called()

    async def test_errors_never_print_credentials_or_body(self):
        session = MagicMock()
        response = session.get.return_value.__aenter__.return_value
        response.status = 401
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertFalse(await probe(session, "GROQ", "fake-test-token"))
        self.assertNotIn("fake-test-token", output.getvalue())
        response.read.assert_not_called()
        self.assertEqual(session.get.call_args.args, (ENDPOINTS["GROQ"],))
        self.assertFalse(session.get.call_args.kwargs["allow_redirects"])

    def test_only_exact_model_ids(self):
        self.assertEqual(listed_models({"data": [{"id": CANDIDATES[0]}, {"id": "extra"}]}),
                         [CANDIDATES[0]])
        with self.assertRaises(ValueError):
            listed_models({"data": [{}]})
