import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Cookie, Depends, HTTPException, Response
from sqlalchemy import select

from .database import get_db
from .models import LoginSession, User

hasher = PasswordHasher()


def password_hash(password):
    return hasher.hash(password)


def password_matches(encoded, password):
    try:
        return hasher.verify(encoded, password)
    except VerificationError:
        return False


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def sign_in(db, user, response: Response):
    token = secrets.token_urlsafe(40)
    db.add(
        LoginSession(
            token_hash=digest(token),
            user_id=user.id,
            expires=datetime.now(timezone.utc) + timedelta(hours=12),
        )
    )
    response.set_cookie(
        "audit_session",
        token,
        httponly=True,
        samesite="strict",
        secure=os.getenv("COOKIE_SECURE") == "true",
        max_age=43200,
        path="/",
    )


def current_user(audit_session: str | None = Cookie(default=None), db=Depends(get_db)):
    if not audit_session:
        raise HTTPException(401, "Please sign in.")
    session = db.get(LoginSession, digest(audit_session))
    if not session:
        raise HTTPException(401, "Your session has ended. Please sign in again.")
    expires = (
        session.expires.replace(tzinfo=timezone.utc)
        if session.expires.tzinfo is None
        else session.expires
    )
    if expires <= datetime.now(timezone.utc):
        raise HTTPException(401, "Your session has expired.")
    user = db.get(User, session.user_id)
    if not user or not user.is_active:
        raise HTTPException(401, "Account access has been disabled.")
    return user


def owner(user=Depends(current_user)):
    if user.role != "owner":
        raise HTTPException(403, "Only the company owner can change these settings.")
    return user
