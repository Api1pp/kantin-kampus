"""Uji lokal tahap 8. Tidak melakukan commit, push, atau penghapusan volume."""
import csv
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import time
from datetime import datetime
from urllib.request import Request, build_opener, ProxyHandler
from uuid import uuid4

DC = ["docker","compose","-f","docker-compose.yml"]
IMAGE = "grafana/k6:1.3.0"
URL = "http://127.0.0.1:8080"
opener = build_opener(ProxyHandler({}))
OUT = Path("hasil-tahap8") / datetime.now().strftime("%Y%m%d-%H%M%S")
SCRIPT = Path("tests/stress_test.js")


def need(value, reason):
    if not value:
        raise RuntimeError(reason)


def read(*cmd):
    return sp.check_output(cmd, text=True, encoding="utf8", errors="replace").strip()


def run(*cmd):
    print(">", *cmd, flush=True)
    sp.run(cmd, check=True)


def save(name, data):
    (OUT / name).write_text(json.dumps(data, indent=2), encoding="utf8")


def api(path, payload=None):
    req = Request(URL + path, data=None if payload is None else json.dumps(payload).encode(),
                  headers={"Content-Type":"application/json"})
    with opener.open(req,timeout=6) as res:
        data = json.load(res)
        who = res.headers.get("X-Handled-By")
        need(who and data.get("container_id")==who, "Identitas backend berbeda.")
        return data, who


def containers(n):
    ids = read(*DC,"ps","-q","backend").splitlines()
    need(len(ids)==n, f"Harus ada {n} backend aktif. Periksa docker compose ps.")
    result = {}
    for c in json.loads(read("docker","inspect",*ids)):
        labels = c["Config"]["Labels"]
        need(labels.get("com.docker.compose.project")=="kantin-kampus" and
             labels.get("com.docker.compose.service")=="backend", "Proyek tidak sesuai.")
        need(c["State"]["Health"]["Status"]=="healthy", "Backend belum sehat.")
        need(any(m.get("Type")=="volume" and m.get("Name")=="canteen-orders-data"
                 and m["Destination"]=="/data" and m["RW"] for m in c["Mounts"]),
             "Mount database tidak sesuai. Tes dibatalkan.")
        need("kantin-kampus_app-net" in c["NetworkSettings"]["Networks"], "Periksa app-net.")
        result[c["Config"]["Hostname"]] = c["Id"]
    need(len(result)==n,"Hostname replika tidak unik.")
    return result


def routes(nodes):
    last = ""
    for _ in range(20):
        try:
            hits = []
            for i in range(12):
                obj, tag = api("/health")
                need(obj.get("status")=="healthy" and obj.get("database")=="connected","Health gagal")
                hits.append(tag)
            if set(hits)==set(nodes):
                print("X-Handled-By:", " ".join(hits),flush=True)
                return hits
            last = str(hits)
        except (OSError,ValueError,RuntimeError) as exc:
            last = str(exc)
        time.sleep(1)
    raise RuntimeError("Rute Nginx belum stabil: "+last)


def scale(n):
    run(*DC,"up","-d","--no-build","--no-recreate","--scale",f"backend={n}",
        "--wait","--wait-timeout","150")
    run(*DC,"ps")
    nodes = containers(n)
    time.sleep(4)
    hits = routes(nodes)
    return nodes,hits


def benchmark(n,nodes,hits):
    print(f"Uji {n} replika | GET /api/menu | 1 > 10 > 30 > 30 > 0 VU | 50 detik",flush=True)
    save(f"rute-{n}.json",hits)
    cmd = ["docker","run","--rm","-i","--network","kantin-kampus_app-net",
           "-e","BACKEND_IDS="+",".join(nodes),IMAGE,"run","--quiet","--no-usage-report","-"]
    print(">",*cmd,flush=True)
    with (OUT/f"k6-{n}.json").open("wb") as dest:
        p = sp.run(cmd,input=SCRIPT.read_bytes(),stdout=dest)
    need(p.returncode in (0,99),f"k6 berhenti dengan kode {p.returncode}.")
    raw = json.loads((OUT/f"k6-{n}.json").read_bytes())
    need(raw["ids"]==list(nodes),"Daftar ID k6 berbeda.")
    m = raw["metrics"]
    def val(key,field):
        return m[key]["values"][field]
    count = val("http_reqs","count")
    rate = val("http_reqs","rate")
    p95 = val("http_req_duration","p(95)")
    err = 100*val("http_req_failed","rate")
    checks = 100*val("checks","rate")
    dist = {tag:m.get(f"backend_{i}",{}).get("values",{}).get("count",0)
            for i,tag in enumerate(nodes,1)}
    need(count>0,"Tidak ada data k6.")
    good = p.returncode==0 and p95<300 and err<1 and checks>99 and all(dist.values())
    row = dict(replika=n, requests=count, RPS=round(rate,3), p95_ms=round(p95,3),
               error_pct=round(err,5), cek_valid_pct=round(checks,5),
               hasil="LULUS" if good else "TINJAU")
    print(row,flush=True)
    print("Distribusi selama k6:",dist,flush=True)
    save(f"distribusi-{n}.json",dist)
    return row


def immunity(nodes,original):
    marker = str(uuid4().int)[:12]
    menu = api("/api/menu")[0]["data"]
    item = next((x for x in menu if x["available"]),None)
    need(item,"Tidak ada menu tersedia.")
    payload = dict(customer_name="Uji Persistensi "+marker[-5:],nim=marker,
                   items=[dict(menu_id=item["id"],quantity=1)])
    created,_ = api("/api/orders",payload)
    path = "/api/orders/"+str(created["order_id"])
    before,tag = api(path)
    order = before["data"]
    need(order["nim"]==marker and order["total_price"]==item["price"] and order["items"],
         "Pesanan uji belum dapat diverifikasi.")
    print("SEBELUM:",path,order["status"],order["total_price"],"dari",tag,flush=True)
    need(containers(3)==nodes,"Replika berubah saat pengujian.")
    victim = next(h for h in nodes if nodes[h] not in original.values())
    proof = dict(pesanan=order, id_sebelum=list(nodes), dihapus=victim, volume="canteen-orders-data")
    save("persistensi.json",proof)
    run("docker","rm","-f",nodes[victim])
    after,_ = scale(3)
    new = set(after)-set(nodes)
    need(len(new)==1 and victim not in after,"Container pengganti belum teridentifikasi.")
    replacement = new.pop()
    seen = set()
    for _ in range(24):
        data,who = api(path)
        need(data["data"]==order,"Rincian pesanan berbeda setelah pergantian container.")
        seen.add(who)
        if seen==set(after):
            break
    need(seen==set(after),"Pesanan belum terverifikasi dari ketiga replika.")
    proof.update(id_sesudah=list(after),pengganti=replacement,sesudah=data["data"],identik=True)
    save("persistensi.json",proof)
    print("SESUDAH:",path,order["status"],order["total_price"],"pengganti",replacement)
    print("PERSISTENSI LULUS: rincian identik dari semua replika. Pesanan uji disimpan.",flush=True)
    return proof


def report(rows,proof=None):
    with (OUT/"benchmark.csv").open("w",newline="",encoding="utf-8-sig") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    lines=["# Benchmark KantinKita", "", "Run "+OUT.name+" · "+IMAGE,
           "", "GET /api/menu melalui Nginx. Ramp 1 ke 10 VU (10 dtk), ke 30 (10 dtk), tahan 30 (20 dtk), turun ke 0 (10 dtk). Jeda 100 ms per iterasi.",
           "", "| Replika | Request | RPS | p95 (ms) | Error HTTP (%) | Cek valid (%) | Hasil |",
           "|---:|---:|---:|---:|---:|---:|---|"]
    for r in rows:
        lines.append("| "+" | ".join(map(str,r.values()))+" |")
    lines+=["","Target p95 < 300 ms dan error HTTP < 1%. Pemeriksaan tambahan memerlukan > 99% respons valid dan setiap backend menerima request.",""]
    if len(rows)==2:
        a,b=rows
        if a["RPS"]:
            lines.append(f'Perubahan RPS (3 vs 1) {100*(b["RPS"]/a["RPS"]-1):+.2f}%. Selisih p95 {b["p95_ms"]-a["p95_ms"]:+.3f} ms.')
        lines+=["", "Satu percobaan per skenario pada mesin yang sama. Hasil berlaku untuk beban baca ini. Penambahan replika tidak menjamin RPS naik.",""]
    for r in rows:
        n=r["replika"]
        d=json.loads((OUT/f"distribusi-{n}.json").read_text())
        lines.append(f"- {n} replika: "+", ".join(f"{k} ({v} request)" for k,v in d.items()))
    if proof:
        lines+=["","## Persistensi SQLite","",f"Pesanan uji nomor {proof['pesanan']['id']} tetap identik di ketiga replika setelah {proof['dihapus']} diganti {proof['pengganti']}. Volume: canteen-orders-data."]
    (OUT/"ringkasan.md").write_text("\n".join(lines)+"\n",encoding="utf8")


def main():
    need(Path("docker-compose.yml").is_file() and SCRIPT.is_file(),"Jalankan di folder kantin-kampus.")
    if os.name=="nt":
        endpoint=os.getenv("DOCKER_HOST") or read("docker","context","inspect","--format","{{.Endpoints.docker.Host}}")
        need(endpoint.startswith("npipe:"),"Gunakan Docker Desktop lokal.")
    cfg=json.loads(read(*DC,"config","--format","json"))
    need(cfg["name"]=="kantin-kampus" and set(cfg["services"])=={"backend","frontend"},
         "Konfigurasi berbeda dari tahap 6-7.")
    original=containers(2)
    routes(original)
    print("Satu pesanan uji akan disimpan. Skala 2 > 1 > 3, hapus paksa satu backend baru, buat ulang, kembali ke 2. Volume tetap ada.")
    if input("Ketik UJI untuk mulai: ").strip()!="UJI":
        print("Pengujian dibatalkan.")
        return
    if sp.run(["docker","image","inspect",IMAGE],stdout=sp.DEVNULL,stderr=sp.DEVNULL).returncode:
        run("docker","pull",IMAGE)
    OUT.mkdir(parents=True)
    print("Folder laporan:",OUT.resolve(),flush=True)
    rows=[]
    try:
        for n in (1,3):
            nodes,hits=scale(n)
            rows.append(benchmark(n,nodes,hits))
            report(rows)
        proof=immunity(nodes,original)
        report(rows,proof)
    finally:
        print("Mengembalikan dua replika...",flush=True)
        scale(2)
    print((OUT/"ringkasan.md").read_text(encoding="utf8").replace("·","-"))
    print("Laporan:",(OUT/"ringkasan.md").resolve())
    if not all(r["hasil"]=="LULUS" for r in rows):
        sys.exit("Uji selesai. Ada target yang belum tercapai. Lihat baris TINJAU.")
    print("TAHAP 8 LULUS - 2 backend aktif.")


if __name__=="__main__":
    try:
        main()
    except (RuntimeError,OSError,ValueError,KeyError,sp.CalledProcessError,KeyboardInterrupt) as exc:
        sys.exit(f"Pengujian berhenti: {exc}. Periksa docker compose ps. Pemulihan: docker compose up -d --scale backend=2 --wait")
