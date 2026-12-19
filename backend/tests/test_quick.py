import base64
import io
import json
import sys
import unittest
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from analyzer.quick import evaluate, fix_pack
from api import app
from state.auth import authenticated_user


class QuickTests(unittest.IsolatedAsyncioTestCase):
    def test_existing_description_uses_complete_sentence(self):
        sentence = 'This public page contains a detailed description of its activities and services.'
        raw = f'<html><head><meta name="description" content="{sentence} {sentence} {sentence}"></head><body><h1>Page</h1></body></html>'
        report = evaluate(raw, True, False)
        result = fix_pack(raw, report, True, False)
        self.assertGreater(result['after']['score'], result['before']['score'])
        self.assertIn('sentence boundary', result['changes'][0])

    def test_weighted_score_and_archive(self):
        raw = b'''<html lang="en"><head><title>Example title</title><meta name="robots" content="noindex"><meta http-equiv="refresh" content="0;url=https://outside.test"><script>alert(1)</script></head><body><h1>Example</h1><p>This is an observed description of the page that contains enough words to provide a concise summary.</p><img src="https://outside.test/image" onerror="alert(1)" alt=""><a href="https://outside.test">Link</a></body></html>'''
        original = evaluate(raw, True, False)
        self.assertEqual(len(original['checks']), 11)
        self.assertEqual(sum(c['weight'] for c in original['checks']), 100)
        self.assertEqual(original['score'], 25)
        pack = fix_pack(raw, original, True, False)
        self.assertEqual(pack['after']['score'] - pack['before']['score'], 23)
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(pack['zip_base64']))) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(set(archive.namelist()), {'index.before.html', 'index.patched.html', 'CHANGES.md', 'rescan-report.json'})
            patched = archive.read('index.patched.html').decode()
            class Inspect(HTMLParser):
                def handle_starttag(self, tag, attrs):
                    self.tags.append((tag, dict(attrs)))
            parser = Inspect()
            parser.tags = []
            parser.feed(patched)
            self.assertFalse(any(tag == 'script' or 'src' in attrs or 'onerror' in attrs or attrs.get('http-equiv') == 'refresh' for tag, attrs in parser.tags))
            self.assertTrue(any(attrs.get('content') == 'noindex' for _, attrs in parser.tags))
            self.assertEqual(json.loads(archive.read('rescan-report.json'))['after'], evaluate(patched, True, False))

    async def test_auth_and_invalid_origin(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            response = await client.post('/api/v1/quick/scan', json={'url': 'https://example.com'})
            self.assertEqual(response.status_code, 401)
            app.dependency_overrides[authenticated_user] = lambda: 'test-user'
            try:
                for url in ('http://example.com', 'https://127.0.0.1', 'https://example.com@other.com', 'https://example.com/path'):
                    self.assertEqual((await client.post('/api/v1/quick/scan', json={'url': url})).status_code, 422)
                with patch.dict('os.environ', {'RM_AUDIT_MODE': 'mock'}):
                    self.assertEqual((await client.post('/api/v1/quick/scan', json={'url': 'https://example.com'})).status_code, 503)
            finally:
                app.dependency_overrides.pop(authenticated_user, None)
