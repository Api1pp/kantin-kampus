<!-- kk10:start -->
# KantinKita

**Studi kasus 6 · Pre-Order Menu Kantin Kampus**

Mahasiswa memesan sebelum istirahat, melihat rincian harga dan mengikuti status pesanan melalui NIM. Pengelola memproses pesanan dari **Diterima → Dimasak → Siap Diambil**. Satu transaksi pada `orders` dapat memiliki beberapa baris `order_items` yang merujuk ke `menu`. Harga satuan tersimpan pada rincian transaksi.

## Tim dan kontribusi

| Nama | NIM | Peran dan pekerjaan |
|---|---|---|
| Afif Alim Mufid | 101012430020 | Backend &amp; Docker |
| Faris Nadhif Ashari | 101012400108 | CI/CD Jenkins |
| Ahmad Faisal Hafidz | 101012300379 | Frontend &amp; Testing |

## Arsitektur jaringan dan penyimpanan

```mermaid
flowchart TB
    U["Browser lokal"] -->|"127.0.0.1:8080"| N
    subgraph NET["kantin-kampus_app-net · bridge"]
      N["Nginx · frontend:80 · HTML, CSS, JS"]
      N -->|"Round Robin"| A["Flask + Gunicorn · replika 1"]
      N -->|"Round Robin"| B["Flask + Gunicorn · replika 2"]
    end
    A --> V[("canteen-orders-data · /data/kantin.db")]
    B --> V
    G["Push GitHub main"] --> T["Cloudflare Tunnel dan relay"]
    T -->|"Webhook tervalidasi"| J["Jenkins lokal · 8090"]
    J -->|"Docker Compose"| NET
```

Nginx melayani aset dan meneruskan `/api/` serta `/health` ke `backend:5000` melalui DNS Docker. Header `X-Handled-By` dan atribut JSON `container_id` menunjukkan replika yang merespons. Port backend hanya tersedia di jaringan internal. Kedua replika menggunakan file SQLite yang sama pada satu Docker Engine. Operasi tulis bergantian dan volume ini tidak melindungi dari kegagalan disk host.

## Menjalankan di Windows

Siapkan Git, Docker Desktop dengan Linux containers, Compose dan Python 3.13. Gunakan akun dengan akses repositori. Untuk salinan yang sudah ada, mulai di direktori proyek dan lewati dua baris pertama. Lewati pembuatan venv jika sudah tersedia.

```powershell
git clone https://github.com/Api1pp/kantin-kampus.git
Set-Location kantin-kampus
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s backend -p test_app.py -b
docker compose config -q
docker compose up -d --build --scale backend=2 --wait
docker compose ps
.\.venv\Scripts\python.exe tools/cek_docker.py
```

Buka [KantinKita](http://127.0.0.1:8080/). Pastikan port 8080 bebas sebelum menjalankan Compose. Gunakan data simulasi karena fitur pengelola belum dilindungi autentikasi. Gunakan `docker compose stop` lalu `docker compose start` untuk menjeda dan melanjutkan. Pertahankan volume pesanan.

## Endpoint melalui Nginx

| Metode | Jalur | Fungsi |
|---|---|---|
| GET | `/` | Menampilkan halaman KantinKita |
| GET | `/health` atau `/api/health` | Memeriksa layanan dan koneksi database |
| GET | `/api/menu` | Menampilkan daftar menu |
| POST | `/api/orders` | Membuat pesanan dari nama, NIM dan daftar item |
| GET | `/api/orders` | Menampilkan pesanan, dengan filter opsional `?nim=00123` |
| GET | `/api/orders/{id}` | Membaca rincian transaksi |
| PUT atau PATCH | `/api/orders/{id}/status` | Memajukan status satu tahap atau mengulang status saat ini |
| DELETE | `/api/orders/{id}` | Menghapus pesanan dan rinciannya secara permanen |

Contoh isi POST untuk data simulasi dengan menu ID 1 yang tersedia

```json
{"customer_name":"Demo Kantin","nim":"000000000001","items":[{"menu_id":1,"quantity":2}]}
```

Status di luar daftar menghasilkan HTTP 400, lompatan atau langkah mundur menghasilkan 409, dan ID pesanan yang tidak ditemukan menghasilkan 404.

## Deploy otomatis dan pengujian

[Jenkinsfile](Jenkinsfile) melakukan checkout, memeriksa sintaks Python dan konfigurasi Compose, membangun serta menjalankan dua backend, lalu memanggil `curl -f` melalui Nginx. [Panduan Jenkins](docs/tahap9.md) menjelaskan akun, kredensial dan webhook. Hanya gunakan repositori tepercaya karena Jenkins mengendalikan Docker host.

Pada 22 Desember 2026, Jenkins KantinKita #2 menerima push GitHub untuk commit `31c328e` dan selesai dengan SUCCESS. Nginx merespons HTTP 200, database terhubung dan 10 permintaan pemeriksaan terbagi 5 dan 5. Ini adalah hasil pengujian tersebut. Untuk reproduksi, periksa pemicu dan SHA pada build baru.

Lihat [panduan demo](docs/demo-tahap10.md) dan [uji k6](docs/tahap8.md). Jalankan pengujian skala saat tidak ada transaksi atau deployment. Skrip tahap 8 membuat satu pesanan sintetis, mengubah jumlah replika, mengganti satu backend dan mengembalikan skala ke dua.
<!-- kk10:end -->

# kantin-kampus
Cloud-native campus canteen pre-order application using Flask, Docker, Nginx, Grafana k6, and Jenkins CI/CD.

<!-- kantin-benchmark-8 -->
## KantinKita | Pengujian k6

[Konfigurasi Docker](docs/tahap67.md) · [Metode uji](docs/tahap8.md) · [CSV](docs/benchmark.csv)

Run 20261222-174928 melalui Nginx, GET /api/menu. Grafana k6 1.3.0, 50 detik per skenario, 1 sampai 30 VU, jeda 100 ms per iterasi.

| Backend | Request | RPS | p95 (ms) | Error HTTP | Valid |
|---:|---:|---:|---:|---:|---:|
| 1 | 9698 | 193.794 | 6.853 | 0% | 100% |
| 3 | 9733 | 194.477 | 5.523 | 0% | 100% |

Kedua skenario memenuhi p95 < 300 ms dan error HTTP < 1%. Pada tiga replika, RPS naik 0,35% dan p95 turun 1,330 ms (19,41%). Distribusi 3242, 3246, dan 3245 request. Satu kali pengujian per skenario pada host yang sama hanya menggambarkan beban baca ini. Kapasitas maksimum dan performa tulis belum diuji.

Setelah satu backend diganti, ketiga replika membaca rincian pesanan uji yang identik dari volume canteen-orders-data. Sistem dikembalikan ke dua backend.
