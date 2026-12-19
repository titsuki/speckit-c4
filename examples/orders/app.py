"""Static analysis fixture. Run from the directory containing services.ini."""

import configparser
import os
from pathlib import Path

import psycopg
import requests
from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse

app = FastAPI(title="Order system")
settings = configparser.ConfigParser()
settings.read("services.ini")


@app.get("/", response_class=HTMLResponse)
def checkout():
    return Path("checkout.html").read_text(encoding="utf-8")


@app.post("/orders")
def place_order(item: str = Form()):
    with psycopg.connect(os.environ["PG_DSN"]) as conn:
        conn.execute("INSERT INTO orders (item) VALUES (%s)", (item,))
    requests.post(settings["external"]["payment"], json={"item": item}, timeout=5).raise_for_status()
    return {"accepted": True}
