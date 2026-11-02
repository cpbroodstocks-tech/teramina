import json
import logging
import os
import re
import firebase_admin
from firebase_admin import credentials
from firebase_admin import auth
from firebase_admin._auth_utils import InvalidIdTokenError
from mongoengine.errors import DoesNotExist

from ..auth_bearer import AuthBearer
from .token_service import create_session_tokens
from ...user.models.user_model import BetaAccessRequest, User
from ...schemas.general_schema import DataErrorSchema, DataSuccessSchema

from ...helpers.default_data_updater import ensure_default_data_for_user

logger = logging.getLogger("teramina")

WHITE_LIST = [
    "anggoro.pras11@gmail.com",
    "hartono@uny.ac.id",
    "yzhang1.consultant@adb.org",
    "nghosh.contractor@adb.org",
    "aditya.mirzapahlevi@gmail.com",
    "cayurhaceum@gmail.com",
    "johnpatricksolano@gmail.com",
    "titinprihantini4@gmail.com",
    "bimagana23@gmail.com",
    "kenidaslt@gmail.com",
    "retnonuraini11@gmail.com",
]


def authenticate(email):
    """email authentication from Google's email"""
    try:
        login_valid = User.objects(email=email).only("email").first()
        if login_valid:
            return User.objects(email=email).only("email").first()

        return None
    except DoesNotExist:
        return None


def verify_user(email):
    """user verification"""
    normalized_email = email.strip().lower()
    if User.objects(email=normalized_email).first() or normalized_email in WHITE_LIST:
        return True

    allowed_domain = "teramina.io"
    try:
        pattern = r"(?<=@)\S+"
        domain = re.findall(pattern, normalized_email)
        if domain and (domain[0] == allowed_domain):
            return True
        if BetaAccessRequest.objects(email=normalized_email, status="approved").first():
            return True

        raise ValueError
    except ValueError as exc:
        raise ValueError("Sorry, your email not allowed to sign in") from exc


def decode_token(token):
    """decoded token from firebase token"""
    try:
        firebase_admin.get_app()
    except ValueError:
        cred_json = os.getenv("FIREBASE_CREDENTIALS_JSON")
        cred_path = os.getenv("FIREBASE_CREDENTIALS_PATH")
        if cred_json:
            cred = credentials.Certificate(json.loads(cred_json))
        elif cred_path:
            cred = credentials.Certificate(cred_path)
        else:
            raise ValueError("FIREBASE_CREDENTIALS_JSON or FIREBASE_CREDENTIALS_PATH env var not set")
        firebase_admin.initialize_app(cred)

    try:
        decoded_token = auth.verify_id_token(token)
        return {
            "email": decoded_token["email"],
            "photoURL": decoded_token.get("picture", ""),
            "displayName": decoded_token.get("name") or decoded_token["email"].split("@")[0],
        }
    except InvalidIdTokenError as exc:
        raise ValueError("Could not verify token signature") from exc


def signed_with_refresh_token(request, token):
    """signed with refresh token"""
    tokens = AuthBearer().authenticate_with_refresh_token(request, token)
    if not tokens:
        return 401, DataErrorSchema(code=401, message="Invalid refresh credential.")
    return 200, DataSuccessSchema(
        code=200, message="user verification success.", payload=tokens
    )


def signed_token_using_firebase(token):
    """signed token using firebase"""
    try:
        decoded_token = decode_token(token)
        user = authenticate(decoded_token["email"])

        if user is None:
            verify_user(decoded_token["email"])
            user = User(
                name=decoded_token["displayName"],
                email=decoded_token["email"],
                picture=decoded_token["photoURL"],
            )
            user.save()

        try:
            ensure_default_data_for_user(str(user.id))
        except Exception as exc:  # pylint: disable=broad-except
            logger.warning("Default data seeding skipped for user %s: %s", user.email, exc)

        tokens = create_session_tokens(user)

        return 200, DataSuccessSchema(
            code=200,
            message="user verification success.",
            payload=tokens,
        )
    except ValueError as exception:
        return 400, DataErrorSchema(code=400, message=str(exception))
    except AttributeError as exception:
        return 400, DataErrorSchema(code=400, message=str(exception))
