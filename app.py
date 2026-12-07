import os
import requests
from flask import Flask, request

app = Flask(__name__)

VERIFY_TOKEN = os.environ["VERIFY_TOKEN"]  # mot de passe que tu inventes
PAGE_TOKEN = os.environ["PAGE_TOKEN"]      # jeton d'accès Facebook
GEMINI_KEY = os.environ["GEMINI_KEY"]      # clé Gemini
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
            json={"contents": [{"parts": [{"text": question}]}]},
            timeout=30,
        )
        return r.json()["candidates"][0]["content"]["parts"][0]["text"][:1900]
    except Exception:
        return "Désolé, je n'ai pas pu répondre."


def send(user_id, text):
    requests.post(
        "https://graph.facebook.com/v21.0/me/messages",
        params={"access_token": PAGE_TOKEN},
        json={"recipient": {"id": user_id}, "message": {"text": text}},
        timeout=30,
    )
