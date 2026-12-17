"""Avvisi opzionali. Configura uno o più canali con variabili d'ambiente (secrets):
NTFY_TOPIC, TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID, DISCORD_WEBHOOK_URL."""
import os
import json
import urllib.request
import urllib.parse


def _post(url, data, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        return 200 <= resp.status < 300


def send_alert(text):
    sent = False
    topic = os.getenv("NTFY_TOPIC")
    if topic:
        try:
            sent |= _post(f"https://ntfy.sh/{topic}", text.encode("utf-8"), {"Title": "Shorts bot: coda bassa"})
        except Exception as e:
            print(f"ntfy fallito: {e}")
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if token and chat:
        try:
            body = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
            sent |= _post(f"https://api.telegram.org/bot{token}/sendMessage", body)
        except Exception as e:
            print(f"Telegram fallito: {e}")
    hook = os.getenv("DISCORD_WEBHOOK_URL")
    if hook:
        try:
            sent |= _post(hook, json.dumps({"content": text}).encode(), {"Content-Type": "application/json"})
        except Exception as e:
            print(f"Discord fallito: {e}")
    if not sent:
        print(f"[ALERT non inviato: nessun canale configurato] {text}")
    return sent
