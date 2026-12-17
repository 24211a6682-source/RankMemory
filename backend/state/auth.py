"""Shared Supabase access-token verifier. Ignore client metadata and workspace claims."""
import re
from functools import lru_cache
from uuid import UUID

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


@lru_cache(maxsize=1)
def verifier() -> Verifier:
    return Verifier(setting("SUPABASE_URL"))


def authenticated_user(credentials: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False))) -> UUID:
    if credentials:
        try:
            return verifier().subject(credentials.credentials)
        except PermissionError:
            pass
    raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Bearer"})
