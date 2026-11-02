"""Session purpose and refresh lifecycle regression tests."""

import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from hashlib import sha256

import jwt
import pytest
from ninja.errors import AuthenticationError

from teramina.authentication.auth_bearer import AuthBearer
from teramina.authentication.controllers.authentication_controller import user_signed_with_refresh_token
from teramina.authentication.services.authentication_service import get_signed_in_user
from teramina.user.models.user_model import User
from teramina.authentication.models.refresh_session_model import RefreshSession
from teramina.authentication.services.token_service import create_session_tokens
from teramina.authentication.services.authentication_service import user_login
from teramina.authentication.schemas.authentication_schema import UserLoginSchema
from teramina.authentication.services.google_authentication_service import signed_token_using_firebase


@pytest.fixture
def session_user():
    user = User(name="Session User", email="session-contract@example.com").save()
    yield user
    RefreshSession.objects(user_id=str(user.id)).delete()
    user.delete()


def signed_claims(user, purpose="access", **overrides):
    now = datetime.now(timezone.utc)
    claims = {"exp": now + timedelta(minutes=120), "iat": now, "data": {"id": str(user.id)}, "token_type": purpose}
    claims.update(overrides)
    if purpose is None:
        claims.pop("token_type")
    return jwt.encode(claims, os.environ["JWT_SECRET_KEY"], algorithm="HS256")


def request_for(token, scheme="Bearer"):
    return SimpleNamespace(META={"HTTP_AUTHORIZATION": f"{scheme} {token}"})


@pytest.mark.parametrize("purpose", ["refresh", None])
def test_ordinary_identity_paths_reject_refresh_and_legacy(session_user, purpose):
    token = signed_claims(session_user, purpose)
    bearer = AuthBearer()
    assert not bearer.authenticate(None, token)
    assert not bearer.authenticate_returned_email(None, token)
    with pytest.raises(AuthenticationError):
        get_signed_in_user(request_for(token))


@pytest.mark.parametrize("purpose", ["access", None])
def test_refresh_rejects_access_and_legacy(session_user, purpose):
    token = signed_claims(session_user, purpose)
    assert AuthBearer().authenticate_with_refresh_token(None, token) is False


@pytest.mark.parametrize("header", ["", "Bearer garbage", "Basic garbage"])
def test_refresh_endpoint_invalid_credentials_return_401(header):
    code, response = user_signed_with_refresh_token(SimpleNamespace(META={"HTTP_AUTHORIZATION": header}))
    assert code == 401
    assert response.code == 401


def decode(token):
    return jwt.decode(token, os.environ["JWT_SECRET_KEY"], algorithms=["HS256"])


@pytest.mark.parametrize("issuer", ["firebase", "password"])
def test_issuers_type_tokens_and_preserve_lifetimes(session_user, issuer):
    if issuer == "firebase":
        with patch("teramina.authentication.services.google_authentication_service.decode_token", return_value={"email": session_user.email}), \
             patch("teramina.authentication.services.google_authentication_service.ensure_default_data_for_user"):
            code, response = signed_token_using_firebase("firebase-stub")
    else:
        with patch("teramina.authentication.services.authentication_service.authenticate", return_value=session_user):
            code, response = user_login(UserLoginSchema(email=session_user.email, password="test-password"))
    assert code == 200
    access = decode(response.payload["token"])
    assert access["token_type"] == "access"
    assert access["exp"] - access["iat"] == 120 * 60
    assert get_signed_in_user(request_for(response.payload["token"])).id == session_user.id
    if issuer == "firebase":
        refresh = decode(response.payload["refresh_token"])
        assert refresh["token_type"] == "refresh"
        assert refresh["exp"] - refresh["iat"] == 7 * 24 * 60 * 60
        session = RefreshSession.objects(id=refresh["sid"]).first()
        assert session.refresh_jti_hash == sha256(refresh["jti"].encode()).hexdigest()
        assert refresh["jti"] not in str(session.to_mongo())
    else:
        assert set(response.payload) == {"token"}


def test_refresh_rotates_once_and_preserves_other_devices(session_user):
    first, second = create_session_tokens(session_user), create_session_tokens(session_user)
    bearer = AuthBearer()
    rotated = bearer.authenticate_with_refresh_token(None, first["refresh_token"])
    assert rotated["refresh_token"] != first["refresh_token"]
    assert bearer.authenticate_with_refresh_token(None, first["refresh_token"]) is False
    assert bearer.authenticate_with_refresh_token(None, rotated["refresh_token"])
    assert bearer.authenticate_with_refresh_token(None, second["refresh_token"])
    assert RefreshSession.objects(user_id=str(session_user.id)).count() == 2
    assert decode(rotated["token"])["data"]["name"] == session_user.name


def test_same_refresh_concurrent_requests_have_only_one_winner(session_user):
    token = create_session_tokens(session_user)["refresh_token"]
    barrier = Barrier(2)
    def renew():
        barrier.wait()
        return AuthBearer().authenticate_with_refresh_token(None, token)
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: renew(), range(2)))
    assert sum(isinstance(result, dict) for result in results) == 1
    winner = next(result for result in results if isinstance(result, dict))
    assert AuthBearer().authenticate_with_refresh_token(None, winner["refresh_token"])


def test_expired_session_rejected_even_with_unexpired_jwt(session_user):
    token = create_session_tokens(session_user)["refresh_token"]
    RefreshSession.objects(id=decode(token)["sid"]).update(set__expires_at=datetime.now(timezone.utc) - timedelta(seconds=1))
    assert AuthBearer().authenticate_with_refresh_token(None, token) is False


@pytest.mark.parametrize("change", [{"exp": None}, {"data": None}, {"data": {}}, {"data": {"id": "invalid"}}, {"data": []}, {"iat": []}])
def test_malformed_identity_claims_are_denied(session_user, change):
    token = signed_claims(session_user, **change)
    assert AuthBearer().authenticate(None, token) is False
    assert AuthBearer().authenticate_returned_email(None, token) is False
    with pytest.raises(AuthenticationError):
        get_signed_in_user(request_for(token))


def test_refresh_endpoint_rejects_wrong_scheme_for_valid_refresh(session_user):
    token = create_session_tokens(session_user)["refresh_token"]
    assert user_signed_with_refresh_token(request_for(token, "Basic"))[0] == 401
    code, response = user_signed_with_refresh_token(request_for(token))
    assert code == 200
    assert set(response.payload) == {"token", "refresh_token"}
    assert user_signed_with_refresh_token(request_for(token))[0] == 401


def test_ninja_http_boundary_rejects_refresh_on_protected_route(session_user):
    from ninja.testing import TestClient
    from teramina.feeding.controllers.feed_controller import router
    tokens = create_session_tokens(session_user)
    response = TestClient(router).get("/get-feed-recommendation?cycle_id=unused&date=2026-09-27", headers={"Authorization": f"Bearer {tokens['refresh_token']}"})
    assert response.status_code == 401


def test_ninja_refresh_http_response_is_401():
    from ninja.testing import TestClient
    from teramina.authentication.controllers.authentication_controller import router
    response = TestClient(router).get("/verify-with-refresh-token", headers={"Authorization": "Bearer invalid"})
    assert response.status_code == 401
    assert response.json()["code"] == 401


@pytest.mark.parametrize("missing", ["exp", "iat", "data", "token_type"])
def test_missing_required_claim_is_denied(session_user, missing):
    claims = decode(signed_claims(session_user))
    claims.pop(missing)
    token = jwt.encode(claims, os.environ["JWT_SECRET_KEY"], algorithm="HS256")
    assert AuthBearer().authenticate(None, token) is False
    assert AuthBearer().authenticate_returned_email(None, token) is False
    with pytest.raises(AuthenticationError):
        get_signed_in_user(request_for(token))


@pytest.mark.parametrize("change", [{"sid": ""}, {"sid": []}, {"jti": ""}, {"jti": []}, {"sid": "another-session"}])
def test_invalid_refresh_session_claims_do_not_consume_valid_token(session_user, change):
    original = create_session_tokens(session_user)["refresh_token"]
    claims = decode(original)
    claims.update(change)
    token = jwt.encode(claims, os.environ["JWT_SECRET_KEY"], algorithm="HS256")
    assert AuthBearer().authenticate_with_refresh_token(None, token) is False
    assert AuthBearer().authenticate_with_refresh_token(None, original)


def test_refresh_session_cannot_be_claimed_by_another_user(session_user):
    other = User(name="Other Session", email="other-session@example.com").save()
    try:
        original = create_session_tokens(session_user)["refresh_token"]
        claims = decode(original)
        claims["data"]["id"] = str(other.id)
        token = jwt.encode(claims, os.environ["JWT_SECRET_KEY"], algorithm="HS256")
        assert AuthBearer().authenticate_with_refresh_token(None, token) is False
        assert AuthBearer().authenticate_with_refresh_token(None, original)
    finally:
        other.delete()
