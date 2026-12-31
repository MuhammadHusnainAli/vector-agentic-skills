import secrets
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer
from pwdlib import PasswordHash
from sqlalchemy import select, text

from app.core.config import settings

password_hash = PasswordHash.recommended()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

app = FastAPI(max_body_size=1024 * 1024, openapi_url=settings.openapi_url)
app.add_middleware(CORSMiddleware, allow_origins=["https://app.example.com"], allow_credentials=True)


def decode(token: Annotated[str, Depends(oauth2_scheme)]) -> dict:
    try:
        return jwt.decode(token, settings.jwt_public_key, algorithms=["RS256"], audience="orders-api",
                          issuer="https://login.example.com/")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token", headers={"WWW-Authenticate": "Bearer"})


def check_key(key: Annotated[str | None, Security(api_key_header)]) -> None:
    if key is None or not secrets.compare_digest(key, settings.api_key.get_secret_value()):
        raise HTTPException(status_code=401, detail="Invalid API key")


@app.get("/users/{name}")
def find_user(name: str, db=Depends(lambda: None)):
    return db.execute(text("SELECT * FROM users WHERE name = :name"), {"name": name})
