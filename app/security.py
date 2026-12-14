"""Password hashing and login tokens, built on the Python standard library."""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session, select

from app.database import get_session
from app.models import AuthToken, User

ITERATIONS = 600_000  # PBKDF2 rounds: slow on purpose, so brute force is expensive
TOKEN_LIFETIME = timedelta(days=7)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)  # random salt: same password -> different hash
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt_hex, digest_hex = stored.split("$")
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations))
    return hmac.compare_digest(digest.hex(), digest_hex)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_token(session: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    session.add(
        AuthToken(
            token_hash=_hash_token(token),
            user_id=user.id,
            expires_at=datetime.now(UTC) + TOKEN_LIFETIME,
        )
    )
    session.commit()
    return token  # the plain token is returned only once, to the client


def delete_token(session: Session, token: str) -> None:
    row = session.exec(select(AuthToken).where(AuthToken.token_hash == _hash_token(token))).first()
    if row:
        session.delete(row)
        session.commit()


bearer = HTTPBearer(auto_error=False)
UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Not logged in",
    headers={"WWW-Authenticate": "Bearer"},
)


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    session: Annotated[Session, Depends(get_session)],
) -> User:
    """Dependency for protected endpoints: reads 'Authorization: Bearer <token>'."""
    if credentials is None:
        raise UNAUTHORIZED
    row = session.exec(select(AuthToken).where(AuthToken.token_hash == _hash_token(credentials.credentials))).first()
    if row is None:
        raise UNAUTHORIZED
    expires = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=UTC)  # SQLite drops tz
    if expires < datetime.now(UTC):
        session.delete(row)
        session.commit()
        raise UNAUTHORIZED
    return session.get(User, row.user_id)


CurrentUser = Annotated[User, Depends(current_user)]
