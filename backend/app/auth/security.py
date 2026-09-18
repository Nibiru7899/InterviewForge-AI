from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.config import get_settings

password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().session_secret, salt="interviewforge-access")


def create_access_token(user_id: str) -> str:
    expires = datetime.now(UTC) + timedelta(minutes=get_settings().access_token_minutes)
    return _serializer().dumps({"sub": user_id, "exp": expires.isoformat()})


def read_access_token(token: str) -> str | None:
    try:
        payload = _serializer().loads(token, max_age=get_settings().access_token_minutes * 60)
    except (BadSignature, SignatureExpired):
        return None
    return payload.get("sub") if isinstance(payload, dict) else None
