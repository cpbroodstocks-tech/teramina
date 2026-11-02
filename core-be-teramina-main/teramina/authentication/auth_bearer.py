# pylint: disable=too-few-public-methods, W0613

from ninja.security import HttpBearer
from jwt.exceptions import InvalidTokenError

from .services.token_service import decode_token, rotate_session_tokens
from ..user.models.user_model import User


class AuthBearer(HttpBearer):
    """Django ninja HTTP bearer extender."""

    def authenticate(self, request, token):
        try:
            claims = decode_token(token, "access")
            if User.objects(id=claims["data"]["id"]).only("id").first():
                return token
        except InvalidTokenError:
            return False
        return None

    def authenticate_with_refresh_token(self, request, token):
        try:
            return rotate_session_tokens(token)
        except InvalidTokenError:
            return False

    def authenticate_returned_email(self, request, token):
        try:
            claims = decode_token(token, "access")
            user = User.objects(id=claims["data"]["id"]).only("id", "email").first()
            if user:
                return (user.email, str(user.id))
        except InvalidTokenError:
            return False
        return None
