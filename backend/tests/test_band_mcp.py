import json
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from band_mcp import Adapter, Session, origin, server
from state.auth import Verifier


class AdapterTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.session = Mock(api='https://api.example.test')
        self.session.token.return_value = 'synthetic-test-token'
        self.w, self.s, self.a = uuid4(), uuid4(), uuid4()

    async def test_quick_tools_use_authenticated_api_and_hide_archive(self):
        def respond(request):
            self.assertEqual(request.headers['Authorization'], 'Bearer synthetic-test-token')
            self.assertEqual(json.loads(request.content), {'url': 'https://example.com'})
            self.assertIn(request.url.path, ('/api/v1/quick/scan', '/api/v1/quick/fix-pack'))
            return httpx.Response(200, json={'score': 75, 'zip_base64': 'archive-payload'})
        app = server(Adapter(self.session, httpx.MockTransport(respond)))
        result = await app.call_tool('generate_fix_pack', {'url': 'https://example.com'})
        self.assertIn('75', str(result))
        self.assertNotIn('archive-payload', str(result))
        result = await app.call_tool('quick_scan', {'url': 'https://example.com'})
        self.assertIn('75', str(result))

    async def test_routes_and_provenance(self):
        requests = []
        payload = {'environment': 'test', 'sources': [{'origin': 'synthetic'}]}
        def respond(request):
            requests.append(request)
            self.assertEqual(request.headers['Authorization'], 'Bearer synthetic-test-token')
            return httpx.Response(200, json=payload)
        app = server(Adapter(self.session, httpx.MockTransport(respond)))
        tools = await app.list_tools()
        self.assertEqual(len(tools), 11)
        for tool in tools:
            if tool.name in ('list_workspaces', 'list_websites', 'compare_models', 'quick_scan', 'generate_fix_pack'):
                self.assertTrue(tool.annotations.readOnlyHint)
                continue
            args = dict(workspace_id=str(self.w), website_id=str(self.s))
            if tool.name in ('get_audit', 'generate_recommendations', 'compare_memory'):
                args['audit_id'] = str(self.a)
            result = await app.call_tool(tool.name, args)
            self.assertIn('synthetic', str(result))
            self.assertNotIn('synthetic-test-token', str(result))
            self.assertNotIn('token', json.dumps(tool.inputSchema))
            self.assertNotIn('bank', json.dumps(tool.inputSchema))
        self.assertEqual([r.method for r in requests], ['POST','GET','GET','GET','POST','POST'])
        self.assertEqual([r.url.path.rsplit('/', 1)[-1] for r in requests],
                         ['audits','audits',str(self.a),'memories','recommendations','comparison'])
        self.assertEqual(json.loads(requests[4].content), {'history':'none'})

    async def test_comparison_and_selected_model_routes(self):
        from unittest.mock import AsyncMock
        adapter = AsyncMock()
        adapter.request.return_value = {"ok": True}
        app = server(adapter)
        args = dict(workspace_id=str(self.w), website_id=str(self.s), audit_id=str(self.a))
        for name, extra, expected in [
            ("compare_models", {}, dict(kind="models", history="hindsight")),
            ("compare_memory", dict(model="kimi"), dict(kind="memory", model="kimi")),
            ("generate_recommendations", dict(history="hindsight", model="nemotron"),
             dict(history="hindsight", model="nemotron")),
        ]:
            await app.call_tool(name, args | extra)
            self.assertEqual(adapter.request.call_args.args[-1], expected)

    async def test_discovery_tools(self):
        def respond(request):
            self.assertEqual(request.method, 'GET')
            self.assertEqual(request.headers['Authorization'], 'Bearer synthetic-test-token')
            if request.url.path == '/api/v1/workspaces':
                return httpx.Response(200, json=[dict(id=str(self.w), name='Research')])
            self.assertEqual(request.url.path, f'/api/v1/workspaces/{self.w}/websites')
            return httpx.Response(200, json=dict(role='viewer', audit_mode='real', preview_mode='groq',
                                              sites=[dict(id=str(self.s), domain='example.com')]))
        app = server(Adapter(self.session, httpx.MockTransport(respond)))
        self.assertIn('Research', str(await app.call_tool('list_workspaces', {})))
        result = await app.call_tool('list_websites', dict(workspace_id=str(self.w)))
        self.assertIn('example.com', str(result))
        self.assertNotIn('synthetic-test-token', str(result))

    async def test_discovery_fails_closed(self):
        row = dict(id=str(self.w), name='Research')
        for workspace, body in [(None, [row, row]), (None, [dict(row, id='bad')]),
                                (None, [dict(row, extra='private')]), (None, {}),
                                (self.w, dict(role='owner', audit_mode='mock', preview_mode='groq',
                                              sites=[dict(id=str(self.s), domain='https://private')]))]:
            adapter = Adapter(self.session, httpx.MockTransport(lambda r: httpx.Response(200, json=body)))
            result = await adapter.discovery(workspace)
            self.assertEqual(result['status'], 502)
            self.assertNotIn('private', str(result))
        self.session.token.side_effect = PermissionError()
        for workspace in (None, self.w):
            self.assertEqual((await adapter.discovery(workspace))['status'], 401)

    async def test_failures(self):
        for status, code in [(401,'authentication_required'), (403,'access_denied'),
                             (409,'mock_snapshot_required'), (503,'recall_unavailable'), (502,'groq_timeout')]:
            adapter = Adapter(self.session, httpx.MockTransport(
                lambda r: httpx.Response(status, json={'error_code':code})))
            result = await adapter.request('GET', self.w, self.s, '/memories')
            self.assertEqual(result, dict(ok=False,status=status,error=dict(error_code=code)))
        self.session.token.side_effect = PermissionError('secret')
        transport = Mock()
        result = await Adapter(self.session, transport).request('GET',self.w,self.s,'/audits')
        self.assertEqual(result['status'],401)
        self.assertNotIn('secret', str(result))
        transport.handle_async_request.assert_not_called()

    async def test_redirect_does_not_forward_token(self):
        seen = []
        def redirect(request):
            seen.append(request)
            return httpx.Response(302, headers={'Location':'https://attacker.test'}, json={})
        result = await Adapter(self.session, httpx.MockTransport(redirect)).request('GET',self.w,self.s,'/audits')
        self.assertFalse(result['ok'])
        self.assertEqual(len(seen),1)

    async def test_real_backend_tenant_authorization(self):
        from api import app
        from tests.test_audits import Audits
        fixture = Audits()
        fixture.setUp()
        try:
            adapter = Adapter(self.session, httpx.ASGITransport(app=app))
            created = await adapter.request('POST',fixture.w,fixture.site,'/audits',{})
            self.assertTrue(created['ok'])
            self.assertEqual(created['data']['environment'],'test')
            listed = await adapter.request('GET',fixture.w,fixture.site,'/audits')
            self.assertEqual(len(listed['data']),1)
            self.assertIn(str(fixture.w), [r['id'] for r in (await adapter.discovery())['data']])
            self.assertIn(str(fixture.site), [r['id'] for r in (await adapter.discovery(fixture.w))['data']['sites']])
            fixture.actor = fixture.b.actor
            self.assertNotIn(str(fixture.w), [r['id'] for r in (await adapter.discovery())['data']])
            self.assertEqual((await adapter.discovery(fixture.w))['status'], 403)
            denied = await adapter.request('GET',fixture.w,fixture.site,'/audits')
            self.assertEqual(denied['status'],403)
            self.assertEqual(denied['error']['error_code'],'access_denied')
        finally:
            fixture.doCleanups()

    async def test_stdio_initialize_discover_invoke(self):
        params = StdioServerParameters(command=sys.executable, args=[
            str(Path(__file__).resolve().parents[1] / 'band_mcp.py'),
            '--project','https://phase8-offline-test.supabase.co'])
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as client:
                initialized = await client.initialize()
                self.assertEqual(initialized.serverInfo.name, 'RankMemory')
                listing = await client.list_tools()
                self.assertEqual(len(listing.tools), 11)
                result = await client.call_tool('list_audits', dict(workspace_id=str(self.w),website_id=str(self.s)))
                self.assertEqual(json.loads(result.content[0].text)['status'],401)

    def test_missing_expired_and_service_role(self):
        with patch('band_mcp.WinVaultKeyring') as vault:
            session = Session('http://127.0.0.1:8000','https://fixture.supabase.co')
            vault.return_value.get_password.return_value = None
            with self.assertRaises(PermissionError): session.token()
            private = ec.generate_private_key(ec.SECP256R1())
            session.verifier.keys = Mock()
            key = session.verifier.keys.get_signing_key.return_value
            key.algorithm_name, key.key = 'ES256', private.public_key()
            now = int(time.time())
            claims = dict(iss=session.verifier.issuer,aud='authenticated',sub=str(uuid4()),
                          role='authenticated',iat=now-100,exp=now+100)
            for changes in ({'exp':now-1},{'role':'service_role'}):
                vault.return_value.get_password.return_value = jwt.encode(claims|changes,private,
                    algorithm='ES256',headers={'kid':'fixture'})
                with self.assertRaises(PermissionError): session.token()

    def test_origin_restrictions(self):
        for url in ['http://example.com','https://user:pass@example.com','https://example.com/path',
                    'https://example.com?token=x']:
            with self.assertRaises(ValueError): origin(url)
