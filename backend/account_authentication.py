"""Local accounts, revocable browser sessions and external sign-in providers."""

import hashlib
import os
import secrets
import time
from collections import deque
from datetime import timedelta
from threading import Lock

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from authlib.integrations.starlette_client import OAuth, OAuthError
from fastapi import APIRouter, HTTPException, Request, Response
from httpx import HTTPError
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import Column, DateTime, ForeignKey, String
from sqlalchemy.exc import IntegrityError
from starlette.responses import RedirectResponse

from case_database import Base, Session, now

router = APIRouter(prefix="/api/auth")
origin = os.getenv("RELAY_PUBLIC_URL", "http://127.0.0.1:8000").rstrip("/")
secure = origin.startswith("https://")
cookie_name = "relay_account"
passwords = PasswordHasher()
dummy_password = passwords.hash(secrets.token_urlsafe(32))
oauth = OAuth()
providers = {
    "google": dict(
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={
            "scope": "openid profile email",
            "code_challenge_method": "S256",
        },
    ),
    "linkedin": dict(
        server_metadata_url="https://www.linkedin.com/oauth/.well-known/openid-configuration",
        client_kwargs={"scope": "openid profile email"},
    ),
    "github": dict(
        authorize_url="https://github.com/login/oauth/authorize",
        access_token_url="https://github.com/login/oauth/access_token",
        api_base_url="https://api.github.com/",
        client_kwargs={
            "scope": "read:user user:email",
            "code_challenge_method": "S256",
        },
    ),
}


def configuration(provider):
    return (
        os.getenv(provider.upper() + "_CLIENT_ID"),
        os.getenv(provider.upper() + "_CLIENT_SECRET"),
    )


for provider, settings in providers.items():
    client_id, client_secret = configuration(provider)
    if client_id and client_secret:
        oauth.register(
            provider, client_id=client_id, client_secret=client_secret, **settings
        )


class Account(Base):
    __tablename__ = "accounts"
    id = Column(String, primary_key=True, default=lambda: secrets.token_hex(16))
    name = Column(String, nullable=False)
    email = Column(String, unique=True)
    password_hash = Column(String)
    external_identity = Column(String, unique=True)
    role = Column(String, nullable=False, default="Requester")


class LoginSession(Base):
    __tablename__ = "login_sessions"
    digest = Column(String, primary_key=True)
    account_id = Column(ForeignKey("accounts.id"), nullable=False, index=True)
    expires = Column(DateTime(timezone=True), nullable=False)


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class Registration(Credentials):
    name: str = Field(min_length=1, max_length=100, pattern=r"\S")
    password: str = Field(min_length=12, max_length=256)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def public(account):
    return {"name": account.name, "email": account.email, "role": account.role}


def current_account(request):
    value = request.cookies.get(cookie_name)
    if not value:
        return None
    with Session() as db:
        account = (
            db.query(Account)
            .join(LoginSession)
            .filter(LoginSession.digest == digest(value), LoginSession.expires > now())
            .first()
        )
        return public(account) if account else None


def start_session(db, account, response, request):
    previous = request.cookies.get(cookie_name)
    if previous:
        db.query(LoginSession).filter_by(digest=digest(previous)).delete()
    value = secrets.token_urlsafe(32)
    db.add(
        LoginSession(
            digest=digest(value),
            account_id=account.id,
            expires=now() + timedelta(days=7),
        )
    )
    response.set_cookie(
        cookie_name,
        value,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=7 * 86400,
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"


attempts = {}
attempt_lock = Lock()


def limit_attempts(request):
    host = request.client.host if request.client else "local"
    current = time.monotonic()
    with attempt_lock:
        for key in list(attempts):
            if not attempts[key] or attempts[key][-1] < current - 60:
                del attempts[key]
        recent = attempts.setdefault(host, deque())
        while recent and recent[0] < current - 60:
            recent.popleft()
        if len(recent) >= 20:
            raise HTTPException(429, "Please wait a minute before trying again.")
        recent.append(current)


@router.post("/signup", status_code=201)
def signup(body: Registration, request: Request, response: Response):
    limit_attempts(request)
    try:
        with Session.begin() as db:
            account = Account(
                email=str(body.email).casefold(),
                name=body.name.strip(),
                password_hash=passwords.hash(body.password),
            )
            db.add(account)
            db.flush()
            start_session(db, account, response, request)
            return public(account)
    except IntegrityError as exc:
        raise HTTPException(
            409, "That address is already registered. Use your original sign-in method."
        ) from exc


@router.post("/signin")
def signin(body: Credentials, request: Request, response: Response):
    limit_attempts(request)
    with Session.begin() as db:
        account = db.query(Account).filter_by(email=str(body.email).casefold()).first()
        stored = (
            account.password_hash
            if account and account.password_hash
            else dummy_password
        )
        try:
            passwords.verify(stored, body.password)
        except VerifyMismatchError:
            raise HTTPException(401, "Email or password is incorrect.")
        if not account or not account.password_hash:
            raise HTTPException(401, "Email or password is incorrect.")
        start_session(db, account, response, request)
        return public(account)


@router.post("/signout")
def signout(request: Request, response: Response):
    value = request.cookies.get(cookie_name, "")
    with Session.begin() as db:
        db.query(LoginSession).filter_by(digest=digest(value)).delete()
    response.delete_cookie(
        cookie_name, path="/", httponly=True, secure=secure, samesite="lax"
    )
    return {"signed_out": True}


@router.get("/{provider}/start")
async def begin(provider: str, request: Request):
    if provider not in providers or not all(configuration(provider)):
        raise HTTPException(503, "This sign-in provider has not been configured.")
    return await oauth.create_client(provider).authorize_redirect(
        request, origin + "/api/auth/" + provider + "/callback"
    )


async def read_identity(provider, request):
    client = oauth.create_client(provider)
    # Authlib checks the returned state and validates OIDC token signatures, issuer,
    # audience and nonce using provider discovery. GitHub identifies users by numeric ID.
    token = await client.authorize_access_token(request)
    if provider == "github":
        profile = await client.get("user", token=token)
        profile.raise_for_status()
        info = profile.json()
        emails = await client.get("user/emails", token=token)
        emails.raise_for_status()
        email = next(
            (
                e["email"]
                for e in emails.json()
                if e.get("verified") and e.get("primary")
            ),
            None,
        )
        return str(info["id"]), info.get("name") or info["login"], email
    info = token["userinfo"]
    return (
        info["sub"],
        info.get("name") or provider.title() + " member",
        info.get("email") if info.get("email_verified") in (True, "true") else None,
    )


@router.get("/{provider}/callback")
async def callback(provider: str, request: Request):
    if provider not in providers or not all(configuration(provider)):
        raise HTTPException(503, "This sign-in provider has not been configured.")
    try:
        subject, name, email = await read_identity(provider, request)
        external_id = provider + ":" + subject
        with Session.begin() as db:
            account = db.query(Account).filter_by(external_identity=external_id).first()
            if account is None:
                account = Account(
                    external_identity=external_id,
                    name=name[:100],
                    email=email.casefold() if email else None,
                )
                db.add(account)
                db.flush()
            response = RedirectResponse(origin + "/", 303)
            start_session(db, account, response, request)
        return response
    except IntegrityError:
        return RedirectResponse(origin + "/?signin_error=existing_account", 303)
    except (OAuthError, HTTPError, KeyError, ValueError):
        return RedirectResponse(origin + "/?signin_error=provider_failed", 303)
