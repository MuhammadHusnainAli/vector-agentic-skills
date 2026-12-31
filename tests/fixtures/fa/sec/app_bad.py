import hashlib

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer
from jose import jwt
from sqlalchemy import text

SECRET_KEY = "s3cr3t-signing-key-123"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"])
mcp = app.mcp()


def decode(token: str) -> dict:
    return jwt.decode(token, SECRET_KEY)


def check_key(x_api_key: str = Header()) -> None:
    if x_api_key != SECRET_KEY:
        raise HTTPException(status_code=401)


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


@app.get("/users/{name}")
def find_user(name: str, db=Depends(lambda: None)):
    try:
        return db.execute(text(f"SELECT * FROM users WHERE name = '{name}'"))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


def fetch(client):
    return client.get("https://internal.example.com", verify=False)
