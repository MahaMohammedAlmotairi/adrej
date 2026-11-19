"""Encryption at rest for company document content (Fernet, from the cryptography library).

The only module that touches the key or Fernet. Everything else calls these functions:
- storage.py encrypts the uploaded PDF before it is written to backend/uploads/;
- EncryptedText encrypts database columns that hold document content (extracted text, page text,
  quotes, evidence, and the model's notes, gaps and recommendations) when a row is written,
  and decrypts them in memory when it is read.

Fernet is AES-128-CBC with an HMAC-SHA256 tag: modified data or a wrong key raises InvalidToken,
which is turned into DecryptionError. The key comes from FILE_ENCRYPTION_KEY (backend/.env) and is
never logged or put in an error message. One key for all data; losing it means losing the data.
"""

import os
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken
from dotenv import load_dotenv
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

from app.settings import ENV_PATH

KEY_ENV_VAR = "FILE_ENCRYPTION_KEY"
# Every Fernet token starts with these characters (version byte 0x80, then the timestamp), base64-encoded.
TOKEN_PREFIX = "gAAAAA"
GENERATE_KEY_COMMAND = 'python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'


class EncryptionKeyError(RuntimeError):
    """FILE_ENCRYPTION_KEY is missing or not a valid Fernet key. The message never contains the key."""


class DecryptionError(Exception):
    """Stored data could not be decrypted: it was modified, or it was encrypted with another key."""

    def __init__(self):
        super().__init__(
            "Stored document data could not be decrypted: the encryption key is wrong or the data was modified."
        )


@lru_cache
def _fernet() -> Fernet:
    load_dotenv(ENV_PATH)  # real environment variables win over values in .env
    key = os.getenv(KEY_ENV_VAR, "").strip()
    if not key:
        raise EncryptionKeyError(
            f"{KEY_ENV_VAR} is not set. Add it to backend/.env; generate a key with:\n  {GENERATE_KEY_COMMAND}"
        )
    try:
        return Fernet(key)
    except (ValueError, TypeError):
        # `from None`: the original exception could carry the key's value.
        raise EncryptionKeyError(
            f"{KEY_ENV_VAR} is not a valid Fernet key (32 url-safe base64-encoded bytes). "
            f"Generate one with:\n  {GENERATE_KEY_COMMAND}"
        ) from None


def check_key() -> None:
    """Raise EncryptionKeyError when the key is missing or invalid. Called first at server start-up."""
    _fernet()


def reset_key_cache() -> None:
    """Read FILE_ENCRYPTION_KEY again on the next use (tests that change the key)."""
    _fernet.cache_clear()


def encrypt_bytes(data: bytes) -> bytes:
    return _fernet().encrypt(data)


def decrypt_bytes(token: bytes) -> bytes:
    """Decrypt in memory. Raises DecryptionError when the data was modified or the key is wrong."""
    try:
        return _fernet().decrypt(token)
    except InvalidToken:
        raise DecryptionError() from None


def encrypt_text(text: str) -> str:
    """The text as a Fernet token (url-safe base64, ASCII), ready for a TEXT column."""
    return encrypt_bytes(text.encode("utf-8")).decode("ascii")


def decrypt_text(token: str) -> str:
    return decrypt_bytes(token.encode("ascii")).decode("utf-8")


def looks_encrypted(value: str | bytes) -> bool:
    """True when the value has the form of a Fernet token (used by the migration of older data)."""
    prefix = TOKEN_PREFIX.encode() if isinstance(value, bytes) else TOKEN_PREFIX
    return value.startswith(prefix)


class EncryptedText(TypeDecorator):
    """A TEXT column stored encrypted and decrypted in memory when read.

    The stored value is a Fernet token, so the SQL type stays TEXT (SQLite has no length limit) and no column
    type change is needed. Never filter or measure these columns in SQL (WHERE, LENGTH): the database only sees
    ciphertext, and two encryptions of the same text differ.
    """

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else encrypt_text(value)

    def process_result_value(self, value, dialect):
        return None if value is None else decrypt_text(value)
