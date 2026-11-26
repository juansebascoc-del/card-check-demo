"""Telegram demo only. No card data, no payment APIs."""
import os
import json
import hashlib
import hmac
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
BASE = os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/")
SECRET = hmac.new(TOKEN.encode(), b"demo-webhook-v1", hashlib.sha256).hexdigest() if TOKEN else ""
CASES = {
    "live": "🟢 LIVE — caso ficticio activo",
    "dead": "🔴 DEAD — caso ficticio cancelado",
    "blocked": "🟠 BLOCKED — caso ficticio bloqueado",
    "expired": "🟡 EXPIRED — caso ficticio vencido",
    "unknown": "⚪ UNKNOWN — caso ficticio sin estado confirmado",
}
NOTICE = "\n\nSIMULACIÓN: no consulta bancos ni procesa tarjetas reales."
def api(method, data):
    req = urllib.request.Request(
        "https://api.telegram.org/bot" + TOKEN + "/" + method,
        data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=12) as response:
        return json.load(response)

def handle(update):
    msg = update.get("message", {})
    cb = update.get("callback_query")
    if cb:
        api("answerCallbackQuery", {"callback_query_id": cb["id"]})
        case = cb.get("data", "")
        if case in CASES and cb.get("message"):
            api("sendMessage", {"chat_id": cb["message"]["chat"]["id"], "text": CASES[case] + NOTICE})
        return
    if not msg.get("chat"):
        return
    chat = msg["chat"]["id"]
    command = msg.get("text", "").strip().split(maxsplit=1)
    command = command[0].split("@")[0] if command else ""
    if command in ("/start", "/demo"):
        keyboard = [[{"text": text.split(" — ")[0], "callback_data": key}] for key, text in CASES.items()]
        api("sendMessage", {"chat_id": chat, "text": "Card Check Demo: elige un caso ficticio. No envíes números de tarjeta ni CVV." + NOTICE, "reply_markup": {"inline_keyboard": keyboard}})
    else:
        api("sendMessage", {"chat_id": chat, "text": "Usa /demo para ver casos ficticios. No envíes datos bancarios." + NOTICE})

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def reply(self, status, text):
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(text.encode())
    def do_GET(self):
        self.reply(200, "Card Check Demo: simulation only")
    def do_POST(self):
        if self.path != "/telegram" or not SECRET or not hmac.compare_digest(self.headers.get("X-Telegram-Bot-Api-Secret-Token", ""), SECRET):
            self.reply(403, "Forbidden")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > 1000000:
                self.reply(400, "Invalid request")
                return
            handle(json.loads(self.rfile.read(length)))
            self.reply(200, "OK")
        except Exception:
            self.reply(500, "Request failed")

if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "10000"))), Handler)
    if TOKEN and BASE:
        def register():
            try:
                api("setWebhook", {"url": BASE + "/telegram", "secret_token": SECRET, "allowed_updates": ["message", "callback_query"]})
                print("Webhook registered", flush=True)
            except Exception:
                print("Webhook registration failed; check secret configuration", flush=True)
        threading.Thread(target=register, daemon=True).start()
    else:
        print("Demo server: Telegram token or external URL not configured", flush=True)
    server.serve_forever()
