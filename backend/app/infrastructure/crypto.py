from app.config import get_settings


def encrypt_text(value: str) -> str:
    return get_settings().fernet().encrypt(value.encode()).decode()


def decrypt_text(value: str) -> str:
    return get_settings().fernet().decrypt(value.encode()).decode()
