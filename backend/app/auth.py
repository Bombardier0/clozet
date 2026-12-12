"""Simple accounts: username + password, bearer tokens stored in the database.

Good enough for a portfolio v1. Swap for an identity provider before real use.
"""

import hashlib
import hmac
import re
import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import AfterValidator
from sqlmodel import Session, SQLModel, func, select

from .db import get_session
from .models import AuthToken, Garment, Outfit, User

router = APIRouter(prefix="/api/auth", tags=["accounts"])

_ITERATIONS = 240_000
_USERNAME = re.compile(r"^[a-z0-9_.]{3,24}$")


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITERATIONS)
    return f"pbkdf2_sha256${_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt, digest = stored.split("$")
        check = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations))
    except ValueError:
        return False
    return hmac.compare_digest(check.hex(), digest)


def _check_username(v: str) -> str:
    v = v.strip().lower()
    if not _USERNAME.match(v):
        raise ValueError("username must be 3 to 24 letters, digits, dots or underscores")
    return v


def _check_password(v: str) -> str:
    if not 8 <= len(v) <= 128:
        raise ValueError("password must be 8 to 128 characters")
    return v


class Credentials(SQLModel):
    username: Annotated[str, AfterValidator(_check_username)]
    password: Annotated[str, AfterValidator(_check_password)]


class UserRead(SQLModel):
    id: str
    username: str


class AuthSession(SQLModel):
    token: str
    user: UserRead


def current_user(
    authorization: str = Header(default=""), session: Session = Depends(get_session)
) -> User:
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Sign in first", headers={"WWW-Authenticate": "Bearer"})
    row = session.get(AuthToken, token)
    user = session.get(User, row.user_id) if row else None
    if user is None:
        raise HTTPException(401, "Your session has ended, sign in again")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def _start_session(session: Session, user: User) -> AuthSession:
    token = AuthToken(token=secrets.token_urlsafe(32), user_id=user.id)
    session.add(token)
    session.commit()
    return AuthSession(token=token.token, user=UserRead(id=user.id, username=user.username))


@router.post("/register", response_model=AuthSession, status_code=201)
def register(body: Credentials, session: Session = Depends(get_session)) -> AuthSession:
    if session.exec(select(User).where(User.username == body.username)).first():
        raise HTTPException(409, "That username is taken")
    first_account = session.exec(select(func.count()).select_from(User)).one() == 0
    user = User(username=body.username, password_hash=hash_password(body.password))
    session.add(user)
    session.flush()
    if first_account:
        # Closets from before accounts existed belong to the first account.
        for model in (Garment, Outfit):
            for row in session.exec(select(model).where(model.owner_id.is_(None))).all():
                row.owner_id = user.id
                session.add(row)
    return _start_session(session, user)


@router.post("/login", response_model=AuthSession)
def login(body: Credentials, session: Session = Depends(get_session)) -> AuthSession:
    user = session.exec(select(User).where(User.username == body.username)).first()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong username or password")
    return _start_session(session, user)


@router.post("/logout", status_code=204)
def logout(
    user: CurrentUser, authorization: str = Header(default=""), session: Session = Depends(get_session)
) -> None:
    row = session.get(AuthToken, authorization.partition(" ")[2])
    if row:
        session.delete(row)
        session.commit()


@router.get("/me", response_model=UserRead)
def me(user: CurrentUser) -> UserRead:
    return UserRead(id=user.id, username=user.username)
