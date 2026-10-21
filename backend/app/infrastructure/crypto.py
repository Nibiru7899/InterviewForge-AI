import json

from app.config import get_settings


def encrypt_text(value: str) -> str:
    return get_settings().fernet().encrypt(value.encode()).decode()


def decrypt_text(value: str) -> str:
    return get_settings().fernet().decrypt(value.encode()).decode()


def encrypt_bound(value: str, context: str) -> str:
    """Authenticate field/owner identity inside the encrypted envelope."""
    return encrypt_text(json.dumps({"context": context, "value": value}))


def decrypt_bound(value: str, context: str) -> str:
    payload = json.loads(decrypt_text(value))
    if payload["context"] != context:
        raise ValueError("Encrypted field context mismatch")
    return str(payload["value"])
