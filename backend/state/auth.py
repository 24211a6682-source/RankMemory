"""Shared Supabase access-token verifier and restricted server-issued demo session."""
from datetime import UTC, datetime
import os
import re
from functools import lru_cache
import time
from urllib.parse import urlsplit
from uuid import UUID, uuid5, NAMESPACE_URL

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
import httpx
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from state.database import setting


class Verifier:
    def __init__(self, project: str):
        if not re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co", project):
            raise ValueError("Expected a hosted Supabase project origin")
        self.issuer = project + "/auth/v1"
        self.keys = jwt.PyJWKClient(self.issuer + "/.well-known/jwks.json", timeout=5, lifespan=300)

    def subject(self, token: str) -> UUID:
        try:
            if len(token) > 16384:
                raise ValueError
            header = jwt.get_unverified_header(token)
            kid = header.get("kid")
            if (header.get("alg") not in ("ES256", "RS256") or not isinstance(kid, str)
                    or not kid or len(kid) > 128 or "crit" in header):
                raise ValueError
            key = self.keys.get_signing_key(kid)
            if key.algorithm_name != header["alg"]:
                raise ValueError
            claims = jwt.decode(token, key.key, algorithms=[key.algorithm_name],
                                audience="authenticated", issuer=self.issuer,
                                options={"require": ["exp", "iat", "iss", "aud", "sub", "role"],
                                         "strict_aud": True})
            if (claims["role"] != "authenticated" or claims.get("is_anonymous", False) is not False
                    or type(claims["exp"]) is not int or type(claims["iat"]) is not int
                    or claims["exp"] <= claims["iat"] or not isinstance(claims["sub"], str)):
                raise ValueError
            user = UUID(claims["sub"])
            if not user.int or str(user) != claims["sub"]:
                raise ValueError
            return user
        except (jwt.PyJWTError, ValueError, TypeError, OverflowError, KeyError, OSError):
            pass
        raise PermissionError("Invalid access token")


class DemoSessionManager:
    """Issues and verifies restricted server-signed ES256 demo tokens without exposing secrets."""

    ISSUER = "rankmemory-demo"
    AUDIENCE = "rankmemory-demo"
    TTL_SECONDS = 1800

    def __init__(self) -> None:
        raw_pem = os.getenv("RM_DEMO_PRIVATE_KEY", "").strip()
        if raw_pem:
            self._private = serialization.load_pem_private_key(
                raw_pem.replace("\\n", "\n").encode("utf-8"), password=None
            )
        else:
            self._private = ec.generate_private_key(ec.SECP256R1())
        self._public = self._private.public_key()
        self._kid = "rm-demo-es256"

    @staticmethod
    def enabled() -> bool:
        return os.getenv("RM_DEMO_ENABLED", "1") != "0"

    @staticmethod
    def demo_subject() -> UUID:
        explicit = os.getenv("RM_DEMO_USER_ID", "").strip()
        if explicit:
            parsed = UUID(explicit)
            if not parsed.int:
                raise ValueError("Invalid RM_DEMO_USER_ID")
            return parsed
        try:
            origin = setting("SUPABASE_URL")
        except RuntimeError:
            origin = "https://local.rankmemory.invalid"
        return uuid5(NAMESPACE_URL, f"{origin}:rankmemory-restricted-demo")

    def issue(self) -> dict:
        if not self.enabled():
            raise PermissionError("Demo sessions disabled")
        demo_email = os.getenv("RM_DEMO_EMAIL", "").strip()
        demo_password = os.getenv("RM_DEMO_PASSWORD", "").strip()
        pub_key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "").strip()
        if demo_email and demo_password and pub_key:
            supabase_url = setting("SUPABASE_URL")
            if urlsplit(supabase_url).scheme != "https":
                raise ValueError("Invalid Supabase URL")
            with httpx.Client(trust_env=False, timeout=10) as client:
                resp = client.post(
                    f"{supabase_url}/auth/v1/token?grant_type=password",
                    headers={"apikey": pub_key, "Content-Type": "application/json"},
                    json={"email": demo_email, "password": demo_password},
                )
            if resp.status_code != 200:
                raise PermissionError("Demo session upstream authentication failed")
            payload = resp.json()
            expires_in = int(payload.get("expires_in") or self.TTL_SECONDS)
            return {
                "access_token": payload["access_token"],
                "token_type": "bearer",
                "expires_at": int(time.time()) + expires_in,
                "mode": "demo",
                "restricted": True,
                "environment": "test",
            }

        now = int(time.time())
        sub = self.demo_subject()
        claims = {
            "iss": self.ISSUER,
            "aud": self.AUDIENCE,
            "sub": str(sub),
            "role": "demo",
            "scope": "restricted_demo",
            "iat": now,
            "exp": now + self.TTL_SECONDS,
        }
        token = jwt.encode(claims, self._private, algorithm="ES256", headers={"kid": self._kid})
        return {
            "access_token": token,
            "token_type": "bearer",
            "expires_at": now + self.TTL_SECONDS,
            "mode": "demo",
            "restricted": True,
            "environment": "test",
        }

    def verify(self, token: str) -> UUID:
        if not self.enabled():
            raise PermissionError("Demo sessions disabled")
        try:
            if len(token) > 16384:
                raise ValueError
            header = jwt.get_unverified_header(token)
            if header.get("alg") != "ES256" or header.get("kid") != self._kid or "crit" in header:
                raise ValueError
            claims = jwt.decode(
                token,
                self._public,
                algorithms=["ES256"],
                audience=self.AUDIENCE,
                issuer=self.ISSUER,
                options={"require": ["exp", "iat", "iss", "aud", "sub", "role", "scope"], "strict_aud": True},
            )
            if (
                claims["role"] != "demo"
                or claims["scope"] != "restricted_demo"
                or type(claims["exp"]) is not int
                or type(claims["iat"]) is not int
                or claims["exp"] <= claims["iat"]
                or not isinstance(claims["sub"], str)
            ):
                raise ValueError
            user = UUID(claims["sub"])
            if not user.int or str(user) != claims["sub"]:
                raise ValueError
            return user
        except (jwt.PyJWTError, ValueError, TypeError, OverflowError, KeyError):
            pass
        raise PermissionError("Invalid demo access token")


@lru_cache(maxsize=1)
def verifier() -> Verifier:
    return Verifier(setting("SUPABASE_URL"))


@lru_cache(maxsize=1)
def demo_sessions() -> DemoSessionManager:
    return DemoSessionManager()


def is_demo_subject(subject: UUID) -> bool:
    return DemoSessionManager.enabled() and subject == DemoSessionManager.demo_subject()


def authenticated_user(credentials: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False))) -> UUID:
    if credentials:
        token = credentials.credentials
        try:
            return verifier().subject(token)
        except PermissionError:
            pass
        try:
            return demo_sessions().verify(token)
        except PermissionError:
            pass
    raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Bearer"})
