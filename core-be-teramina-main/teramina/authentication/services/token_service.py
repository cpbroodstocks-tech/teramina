"""Typed JWTs and single-use, per-session refresh rotation."""

import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from bson import ObjectId
from jwt.exceptions import InvalidTokenError

from ..models.refresh_session_model import RefreshSession
from ...user.models.user_model import User


def decode_token(token, token_type):
    try:
        claims = jwt.decode(token, os.environ["JWT_SECRET_KEY"], algorithms=["HS256"],
                            options={"require": ["exp", "iat", "data", "token_type"]})
        data = claims.get("data")
        if claims["token_type"] != token_type or not isinstance(data, dict):
            raise InvalidTokenError("Invalid token purpose or identity")
        user_id = data.get("id")
        if not isinstance(user_id, str) or not ObjectId.is_valid(user_id):
            raise InvalidTokenError("Invalid token identity")
        return claims
    except (TypeError, ValueError) as exc:
        raise InvalidTokenError("Invalid token claims") from exc


def _encode(user, token_type, now, **claims):
    lifetime = timedelta(minutes=120) if token_type == "access" else timedelta(days=7)
    return jwt.encode({"exp": now + lifetime, "iat": now, "token_type": token_type,
                       "data": {"id": str(user.id), "email": user.email, "name": user.name}, **claims},
                      os.environ["JWT_SECRET_KEY"], algorithm="HS256")


def issue_access_token(user):
    return _encode(user, "access", datetime.now(timezone.utc))


def _hash(jti):
    return hashlib.sha256(jti.encode()).hexdigest()


def _pair(user, session_id, jti, now):
    return {"token": _encode(user, "access", now),
            "refresh_token": _encode(user, "refresh", now, sid=session_id, jti=jti)}


def create_session_tokens(user):
    now = datetime.now(timezone.utc)
    session_id, jti = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    pair = _pair(user, session_id, jti, now)
    RefreshSession(id=session_id, user_id=str(user.id), refresh_jti_hash=_hash(jti),
                   expires_at=now + timedelta(days=7)).save()
    return pair


def rotate_session_tokens(token):
    claims = decode_token(token, "refresh")
    session_id, jti = claims.get("sid"), claims.get("jti")
    if not isinstance(session_id, str) or not session_id or not isinstance(jti, str) or not jti:
        raise InvalidTokenError("Invalid refresh session")
    user = User.objects(id=claims["data"]["id"]).first()
    if not user:
        raise InvalidTokenError("Invalid refresh session")
    now = datetime.now(timezone.utc)
    replacement_jti = secrets.token_urlsafe(32)
    pair = _pair(user, session_id, replacement_jti, now)
    # TTL cleanup is asynchronous; expiration is enforced in the atomic write.
    updated = RefreshSession.objects(id=session_id, user_id=str(user.id),
                                     refresh_jti_hash=_hash(jti), expires_at__gt=now).update_one(
        set__refresh_jti_hash=_hash(replacement_jti), set__expires_at=now + timedelta(days=7))
    if not updated:
        raise InvalidTokenError("Invalid refresh session")
    return pair
