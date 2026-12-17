import time
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from state.auth import Verifier, authenticated_user
from state.database import engine


class TokenTests(unittest.TestCase):
    def setUp(self):
        self.verifier = Verifier("https://fixture.supabase.co")
        self.private = ec.generate_private_key(ec.SECP256R1())
        self.verifier.keys = Mock()
        self.key = self.verifier.keys.get_signing_key.return_value
        self.key.algorithm_name = "ES256"
        self.key.key = self.private.public_key()
        now = int(time.time())
        self.subject = uuid4()
        self.claims = dict(iss=self.verifier.issuer, aud="authenticated", sub=str(self.subject),
                           role="authenticated", exp=now+300, iat=now)

    def sign(self, **changes):
        return jwt.encode(self.claims | changes, self.private, algorithm="ES256", headers={"kid": "fixture"})

    def test_valid_token(self):
        self.assertEqual(self.verifier.subject(self.sign(user_metadata={"role": "owner"})), self.subject)
        self.verifier.keys.get_signing_key.assert_called_once_with("fixture")

    def test_rsa(self):
        private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.key.algorithm_name, self.key.key = "RS256", private.public_key()
        token = jwt.encode(self.claims, private, algorithm="RS256", headers={"kid": "fixture"})
        self.assertEqual(self.verifier.subject(token), self.subject)

    def test_invalid_claims(self):
        for change in (dict(exp=1), dict(iss="https://other.supabase.co/auth/v1"),
                       dict(aud="other"), dict(sub="invalid"), dict(role="service_role"),
                       dict(is_anonymous=True), dict(sub=None), dict(exp=None),
                       dict(nbf=int(time.time())+300), dict(aud=["authenticated", "other"])):
            with self.subTest(change=change), self.assertRaises(PermissionError):
                self.verifier.subject(self.sign(**change))

    def test_wrong_signature(self):
        self.private = ec.generate_private_key(ec.SECP256R1())
        with self.assertRaises(PermissionError):
            self.verifier.subject(self.sign())

    def test_no_shared_or_unsigned_tokens(self):
        for token in ("malformed", jwt.encode(self.claims, "a"*40, algorithm="HS256", headers={"kid": "fake"}),
                      jwt.encode(self.claims, None, algorithm="none")):
            with self.assertRaises(PermissionError):
                self.verifier.subject(token)
        self.verifier.keys.get_signing_key.assert_not_called()

    def test_jwks_outage(self):
        self.verifier.keys.get_signing_key.side_effect = jwt.PyJWKClientError("sensitive")
        with self.assertRaisesRegex(PermissionError, "^Invalid access token$"):
            self.verifier.subject(self.sign())

    def test_http_dependency(self):
        with self.assertRaises(HTTPException) as caught:
            authenticated_user(None)
        self.assertEqual(caught.exception.status_code, 401)
        with patch("state.auth.verifier", return_value=self.verifier):
            credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=self.sign())
            self.assertEqual(authenticated_user(credentials), self.subject)

    def test_configuration(self):
        for host in ("http://fixture.supabase.co", "https://fixture.supabase.co.attacker.org"):
            with self.assertRaises(ValueError):
                Verifier(host)
        with patch("state.database.setting", return_value="postgresql://user:dummy@localhost/db?sslmode=disable"):
            with self.assertRaises(RuntimeError):
                engine()
