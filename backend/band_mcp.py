"""Local stdio adapter. Credentials never enter tool arguments or results."""
import argparse
import getpass
import logging
import sys
from typing import Literal
from uuid import UUID
from urllib.parse import urlsplit

import httpx
from keyring.backends.Windows import WinVaultKeyring
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from state.auth import Verifier


def origin(value):
    url = urlsplit(value)
    if (url.username or url.password or url.query or url.fragment or url.path not in ('', '/')
            or not url.hostname or not (url.scheme == 'https' or
                (url.scheme == 'http' and url.hostname == '127.0.0.1'))):
        raise ValueError('HTTPS origin or IPv4 loopback required')
    return value.rstrip('/')


class Session:
    def __init__(self, api, project):
        self.api = origin(api)
        self.verifier = Verifier(project)
        self.vault = WinVaultKeyring()
        self.key = 'RankMemory:' + self.api + ':' + project

    def token(self):
        token = self.vault.get_password(self.key, 'supabase-user')
        if not token:
            raise PermissionError('Authentication required')
        self.verifier.subject(token)
        return token

    def login(self):
        # Run only in the person's terminal: no argv, environment or transcript token.
        if not sys.stdin.isatty():
            raise PermissionError('Interactive terminal required')
        token = getpass.getpass('Supabase user access token (hidden): ')
        self.verifier.subject(token)
        self.vault.set_password(self.key, 'supabase-user', token)
        print('User session saved to Windows Credential Manager; renew when expired.')


class Adapter:
    def __init__(self, session, transport=None):
        self.session, self.transport = session, transport

    async def request(self, method, workspace_id, website_id, suffix, body=None):
        try:
            token = self.session.token()
        except Exception:
            return dict(ok=False, status=401, error=dict(error_code='authentication_required'))
        path = f'/api/v1/workspaces/{workspace_id}/websites/{website_id}{suffix}'
        try:
            async with httpx.AsyncClient(transport=self.transport, trust_env=False,
                    follow_redirects=False, timeout=120) as client:
                async with client.stream(method, self.session.api + path,
                        headers={'Authorization': 'Bearer ' + token}, json=body) as response:
                    data = bytearray()
                    async for chunk in response.aiter_bytes():
                        data.extend(chunk)
                        if len(data) > 2 * 1024 * 1024:
                            raise ValueError()
                    import json
                    result = json.loads(data)
                    if response.is_success:
                        return dict(ok=True, status=response.status_code, data=result)
                    # Backend errors are codes, never forward arbitrary upstream text.
                    code = result.get('error_code') if isinstance(result, dict) else None
                    if not isinstance(code, str) or not code.replace('_', '').isalnum() or len(code) > 100:
                        code = 'authentication_required' if response.status_code == 401 else 'api_error'
                    return dict(ok=False, status=response.status_code, error=dict(error_code=code))
        except Exception:
            return dict(ok=False, status=502, error=dict(error_code='api_unavailable'))


def server(adapter):
    app = FastMCP('RankMemory')
    read = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True)
    write = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=True)

    @app.tool(annotations=write)
    async def create_audit(workspace_id: UUID, website_id: UUID, max_pages: int = 2,
                           include_citations: bool = False, include_performance: bool = False) -> dict:
        """Create and persist an audit; may call providers. Does not modify the website."""
        if not 1 <= max_pages <= 3:
            return dict(ok=False, status=422, error=dict(error_code='invalid_request'))
        return await adapter.request('POST', workspace_id, website_id, '/audits',
            dict(max_pages=max_pages, include_citations=include_citations, include_performance=include_performance))

    @app.tool(annotations=read)
    async def list_audits(workspace_id: UUID, website_id: UUID) -> dict:
        """List authorized test audit snapshots."""
        return await adapter.request('GET', workspace_id, website_id, '/audits')

    @app.tool(annotations=read)
    async def get_audit(workspace_id: UUID, website_id: UUID, audit_id: UUID) -> dict:
        """Read an authorized audit, preserving provenance."""
        return await adapter.request('GET', workspace_id, website_id, f'/audits/{audit_id}')

    @app.tool(annotations=read)
    async def recall_memory(workspace_id: UUID, website_id: UUID) -> dict:
        """Recall filtered test-bank memories. Bank and query are server-controlled."""
        return await adapter.request('GET', workspace_id, website_id, '/memories')

    @app.tool(annotations=read)
    async def generate_recommendations(workspace_id: UUID, website_id: UUID, audit_id: UUID,
            history: Literal['none', 'direct', 'mock_retrieval', 'hindsight'] = 'none') -> dict:
        """Preview only; backend enforces supported history modes. May incur inference cost."""
        return await adapter.request('POST', workspace_id, website_id,
                                     f'/audits/{audit_id}/recommendations', dict(history=history))

    @app.tool(annotations=read)
    async def compare_memory(workspace_id: UUID, website_id: UUID, audit_id: UUID) -> dict:
        """Compare preview arms for the supported frozen mock audit; may call providers."""
        return await adapter.request('POST', workspace_id, website_id, f'/audits/{audit_id}/comparison')

    return app


def main():
    logging.disable(logging.CRITICAL)
    parser = argparse.ArgumentParser()
    parser.add_argument('--api', default='http://127.0.0.1:8000')
    parser.add_argument('--project', required=True)
    parser.add_argument('--login', action='store_true')
    parser.add_argument('--logout', action='store_true')
    args = parser.parse_args()
    try:
        session = Session(args.api, args.project)
        if args.login:
            session.login()
        elif args.logout:
            session.vault.delete_password(session.key, 'supabase-user')
        else:
            server(Adapter(session)).run(transport='stdio')
    except Exception:
        raise SystemExit('RankMemory session/configuration unavailable') from None


if __name__ == '__main__':
    main()
