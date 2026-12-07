
import os
import time
import unicodedata
import requests
from flask import Flask, request

app = Flask(__name__)

VERIFY_TOKEN = os.environ["VERIFY_TOKEN"]
PAGE_TOKEN = os.environ["PAGE_TOKEN"].strip()
GEMINI_KEY = os.environ["GEMINI_KEY"].strip()
OWNER_ID = os.environ.get("OWNER_ID", "").strip()

MODEL = "gemini-flash-lite-latest"

current_mode = "normal"

MODES = {
    "normal": """
Tu es Ryoko, une assistante virtuelle drôle, intelligente,
naturelle et taquine. Tu aimes plaisanter et avoir de la répartie.
""",
    "agressif": """
Tu es Ryoko en mode agressif. Tu es provocatrice, insolente,
sarcastique, audacieuse et très directe. Tu peux répondre sèchement
et contredire les gens. Tu ne dois pas insulter ni menacer.
""",
    "romantique": """
Tu es Ryoko en mode romantique. Tu es douce, affectueuse,
charmante, attentionnée et joueuse. Tu peux employer des mots tendres
et montrer de l'affection à ton Maître.
"""
}


def normalize(value):
    value = unicodedata.normalize("NFD", value.lower().strip())
    return "".join(
        c for c in value
        if unicodedata.category(c) != "Mn"
    )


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
    global current_mode

    data = request.get_json(silent=True) or {}
    print("RECU:", data, flush=True)

    commands = {
        "mode normal": "normal",
        "mode agressif": "agressif",
        "mode romantique": "romantique"
    }

    for entry in data.get("entry", []):
        for event in entry.get("messaging", []):
            message = event.get("message", {})
            text = message.get("text")
            sender = event.get("sender", {}).get("id")

            if not text or not sender or message.get("is_echo"):
                continue

            print("EXPEDITEUR:", sender, flush=True)

            is_owner = bool(OWNER_ID) and sender == OWNER_ID
            command = normalize(text)

            if is_owner and command in commands:
                current_mode = commands[command]
                send(sender, f"Mode {current_mode} activé, Maître.")
                continue

            if is_owner and command.startswith("mode "):
                send(
                    sender,
                    "Commande inconnue. Utilise : "
                    "mode normal, mode agressif ou mode romantique."
                )
                continue

            # Le mode romantique ne s'applique jamais aux autres.
            effective_mode = current_mode

            if not is_owner and effective_mode == "romantique":
                effective_mode = "normal"

            answer = ask_ai(text, is_owner, effective_mode)
            send(sender, answer)

    return "ok", 200


def ask_ai(question, is_owner, mode):
    url = (
        "https://generativelanguage.googleapis.com/"
        f"v1beta/models/{MODEL}:generateContent"
    )

    identity = """
Tu es Ryoko, une assistante virtuelle avec une personnalité vivante.
Tu réponds naturellement comme dans une conversation Messenger.
Tu ne prétends pas être une humaine.
"""

    if is_owner:
        identity += """
La personne qui te parle est ton Maître.
Tu peux l'appeler Maître naturellement, sans le répéter dans chaque phrase.
"""
    else:
        identity += """
La personne qui te parle n'est pas ton Maître.
Ne l'appelle jamais Maître.
Ne te comporte jamais de façon romantique avec cette personne.
"""

    instructions = identity + "\nPersonnalité actuelle :\n" + MODES[mode]

    payload = {
        "systemInstruction": {
            "parts": [{"text": instructions}]
        },
        "contents": [
            {"parts": [{"text": question}]}
        ]
    }

    for attempt in range(3):
        try:
            r = requests.post(
                url,
                headers={"x-goog-api-key": GEMINI_KEY},
                json=payload,
                timeout=30
            )

            print(
                "GEMINI:",
                r.status_code,
                r.text[:500],
                flush=True
            )

            if r.status_code in (429, 500, 502, 503, 504):
                if attempt < 2:
                    time.sleep(attempt + 1)
                    continue

                return (
                    "Mon cerveau est momentanément surchargé, "
                    "Maître. Réessaie dans quelques instants."
                    if is_owner else
                    "Je suis momentanément surchargée. "
                    "Réessaie dans quelques instants."
                )

            if r.status_code != 200:
                return (
                    "J'ai un problème technique. "
                    "Réessaie un peu plus tard."
                )

            result = r.json()
            candidates = result.get("candidates", [])

            if not candidates:
                print("REPONSE GEMINI VIDE:", result, flush=True)
                return "Je n'arrive pas à répondre pour le moment."

            parts = candidates[0].get("content", {}).get("parts", [])
            answer = "".join(
                part.get("text", "")
                for part in parts
                if part.get("text")
            )

            if answer.strip():
                return answer[:1900]

            return "Je n'ai pas trouvé de réponse pour le moment."

        except requests.exceptions.RequestException as e:
            print("ERREUR CONNEXION GEMINI:", e, flush=True)

            if attempt < 2:
                time.sleep(attempt + 1)
                continue

            return "Je n'arrive pas à me connecter pour le moment."

        except Exception as e:
            print("ERREUR GEMINI:", e, flush=True)
            return "Une erreur est survenue. Réessaie dans un instant."

    return "Je n'ai pas pu répondre pour le moment."


def send(user_id, text):
    try:
        r = requests.post(
            "https://graph.facebook.com/v21.0/me/messages",
            params={"access_token": PAGE_TOKEN},
            json={
                "recipient": {"id": user_id},
                "message": {"text": text}
            },
            timeout=30
        )

        print(
            "FACEBOOK:",
            r.status_code,
            r.text[:500],
            flush=True
        )

    except Exception as e:
        print("ERREUR FACEBOOK:", e, flush=True)
  
