"""Entrypoint Linux untuk Gunicorn. Serialisasi proses inisialisasi antar-replika."""
import fcntl
import os
from pathlib import Path
import app as backend

path = Path(os.environ["DATABASE_PATH"])
if Path(backend.DATABASE).resolve() != path.resolve():
    raise RuntimeError("Periksa DATABASE_PATH di app.py")
with path.with_suffix(".init.lock").open("a") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    backend.init_db()
    backend.seed_menu()
app = backend.app
