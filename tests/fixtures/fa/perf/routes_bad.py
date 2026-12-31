import subprocess
import time

import requests
from fastapi import APIRouter
from fastapi.encoders import jsonable_encoder

router = APIRouter()


@router.get("/report")
async def report(db: "Session"):
    time.sleep(1)
    rows = db.execute("SELECT 1")
    data = requests.get("https://api.example.com/rates").json()
    subprocess.run(["convert", "a.png", "b.png"])
    with open("/tmp/report.csv") as fh:
        body = fh.read()
    return jsonable_encoder({"rows": rows, "data": data, "body": body})


@router.post("/login")
async def login(password: str, stored: str):
    return password_hash.verify(password, stored)


@router.get("/ping")
async def ping():
    return {"ok": True}
