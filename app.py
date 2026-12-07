import os
import requests
from flask import Flask, request

app = Flask(__name__)

VERIFY_TOKEN = os.environ["VERIFY_TOKEN"]
PAGE_TOKEN = os.environ["PAGE_TOKEN"].strip()
GEMINI_KEY = os.environ["GEMINI_KEY"].strip()
MODEL = "gemini-flash-lite-latest"


@app.get("/")
def home():
    return "Le bot tourne."


@app.get("/webhook")
def verify():
    if request.args.get("hub.verify_token") == VERIFY_TOKEN:
        return request.args.get("hub.challenge", ""), 200
    return "Erreur", 403


@app.post("/webhook")
def receive():
    data = request.get_json(silent=True) or {}
    print("RECU:", data, flush=True)
    for entry in data.get("entry", []):
        for event in entry.get("messaging", []):
            message = event.get("message", {})
            text = message.get("text")
            sender = event.get("sender", {}).get("id")
            if text and sender and not message.get("is_echo"):
                send(sender, ask_ai(text))
    return "ok", 200


def ask_ai(question):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    try:
        r = requests.post(
            url,
            headers={"x-goog-api-key": GEMINI_KEY},
