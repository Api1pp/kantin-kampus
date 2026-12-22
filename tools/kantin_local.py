"""Jalankan dari root proyek dengan python tools/kantin_local.py."""
import sys
import threading
import webbrowser
from pathlib import Path
from flask import send_from_directory, request, abort
from werkzeug.serving import make_server

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
import app as backend

app = backend.app
public = root / "frontend"
origin = "http://127.0.0.1:8080"


@app.before_request
def only_local():
    if request.host != "127.0.0.1:8080":
        abort(403)
    if request.headers.get("Origin", origin) != origin:
        abort(403)


@app.get("/web/")
def home():
    return send_from_directory(public, "index.html")


@app.get("/web/<path:name>")
def files(name):
    if name not in ("app.js", "style.css") and not name.startswith("assets/"):
        abort(404)
    return send_from_directory(public, name)


if __name__ == "__main__":
    with make_server("127.0.0.1", 8080, app, threaded=True) as server:
        backend.init_db()
        backend.seed_menu()
        url = origin + "/web/"
        print("KantinKita aktif di", url, "| Tekan Ctrl+C untuk berhenti.")
        threading.Timer(0.6, webbrowser.open, args=[url]).start()
        server.serve_forever()
