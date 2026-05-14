"""
Serenova AI — Authentication
JWT-based auth with user registration and login.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from jose.exceptions import ExpiredSignatureError, JWTClaimsError
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from database import User, get_db
from models import TokenData

# ──────────────────────────────────────────────────────────────
#  Password Hashing
# ──────────────────────────────────────────────────────────────

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a plaintext password."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a hash."""
    return pwd_context.verify(plain_password, hashed_password)


# ──────────────────────────────────────────────────────────────
#  JWT Token Management
# ──────────────────────────────────────────────────────────────

def create_access_token(
    data: dict,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """
    Create a JWT access token.

    Args:
        data: Payload data (e.g., {"sub": user_id, "email": email})
        expires_delta: Custom expiry duration

    Returns:
        Encoded JWT string
    """
    settings = get_settings()
    to_encode = data.copy()
    # python-jose requires "sub" to be a string (JWT spec); int breaks jwt.decode().
    if to_encode.get("sub") is not None:
        to_encode["sub"] = str(to_encode["sub"])

    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.jwt_access_token_expire_minutes
        )

    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    return encoded_jwt


def decode_access_token(token: str) -> TokenData:
    """
    Decode and validate a JWT token.

    Returns:
        TokenData with user_id and email

    Raises:
        HTTPException if token is invalid
    """
    settings = get_settings()
    bad = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid token — use header: Authorization: Bearer <access_token> from POST /auth/login",
        headers={"WWW-Authenticate": "Bearer"},
    )
    expired = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token expired — call POST /auth/login again",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if not token or not str(token).strip():
        raise bad

    try:
        payload = jwt.decode(
            token.strip().strip('"').strip("'"),
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        raw_sub = payload.get("sub")
        if raw_sub is None:
            raise bad
        try:
            user_id = int(raw_sub) if not isinstance(raw_sub, int) else raw_sub
        except (TypeError, ValueError):
            raise bad
        email: str | None = payload.get("email")

        return TokenData(user_id=user_id, email=email)

    except ExpiredSignatureError:
        raise expired from None
    except (JWTError, JWTClaimsError):
        raise bad from None


# ──────────────────────────────────────────────────────────────
#  FastAPI Dependencies
# ──────────────────────────────────────────────────────────────

security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> Optional[User]:
    """
    FastAPI dependency: extract and validate the current user from JWT.

    Returns None if no token is provided (allows optional auth).
    Raises HTTPException if token is invalid.
    """
    if credentials is None:
        return None

    raw = credentials.credentials.strip().strip('"').strip("'")
    if not raw:
        return None

    token_data = decode_access_token(raw)

    result = await db.execute(
        select(User).where(User.id == token_data.user_id)
    )
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    return user


async def require_auth(
    user: Optional[User] = Depends(get_current_user),
) -> User:
    """
    FastAPI dependency: require authentication.
    Raises 401 if no valid token provided.
    """
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user
