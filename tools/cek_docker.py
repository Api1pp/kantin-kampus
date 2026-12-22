"""Pemeriksaan lokal tanpa mengubah transaksi maupun data menu."""
import json
from collections import Counter
from pathlib import Path
import subprocess as sp
import time
import urllib.request as http

BASE = "http://127.0.0.1:8080"
opener = http.build_opener(http.ProxyHandler({}))


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def compose(*args):
    return sp.check_output(["docker", "compose", "-f", "docker-compose.yml", *args],
                           text=True).strip()


def verify():
    ids = compose("ps", "-q", "backend").splitlines()
    check(len(ids) == 2, "Jumlah backend aktif harus dua.")
    containers = json.loads(sp.check_output(["docker", "inspect", *ids]))
    names = set()
    for obj in containers:
        names.add(obj["Config"]["Hostname"])
        check(obj["State"]["Health"]["Status"] == "healthy", "Backend belum healthy.")
        check(not obj["HostConfig"]["PortBindings"], "Port backend dipublikasikan.")
        check(any(m.get("Name") == "canteen-orders-data" and m["Destination"] == "/data"
                  and m["RW"] for m in obj["Mounts"]), "Mount /data tidak sesuai.")
        networks = obj["NetworkSettings"]["Networks"]
        check(any(n.endswith("app-net") for n in networks), "Jaringan app-net tidak ada.")
    print("OK: dua backend sehat, app-net, dan volume canteen-orders-data.")
    compose("exec", "-T", "frontend", "nginx", "-t")
    for asset in ("index.html", "app.js", "style.css", "assets/icons/logo.svg",
                  "assets/images/hero.png", "assets/images/menu.png"):
        url = BASE + ("/" if asset == "index.html" else "/" + asset)
        with opener.open(url, timeout=8) as r:
            check(r.read() == Path("frontend", asset).read_bytes(), "Periksa " + asset)
    print("OK: halaman dan aset frontend disajikan Nginx.")
    for attempt in range(4):
        hits = Counter()
        for i in range(10):
            with opener.open(BASE + "/health", timeout=6) as r:
                tag = r.headers.get("X-Handled-By")
                data = json.load(r)
            check(data.get("status") == "healthy" and data.get("database") == "connected",
                  "Koneksi database gagal.")
            check(tag and tag == data.get("container_id"), "Identitas respons tidak sesuai.")
            print(f"GET /health {i+1:02d}   X-Handled-By = {tag}")
            hits[tag] += 1
        if set(hits) == names:
            break
        time.sleep(3)
    check(set(hits) == names, "Request belum mencapai kedua backend.")
    print("Distribusi 10 request:", dict(hits))
    with opener.open(BASE + "/api/menu", timeout=8) as r:
        menu = json.load(r)
    check(menu.get("success") and len(menu["data"]) >= 4, "Periksa menu SQLite.")
    print("OK: jumlah menu", len(menu["data"]))
    print("SUKSES TAHAP 6 DAN 7 -", BASE, flush=True)


if __name__ == "__main__":
    verify()
