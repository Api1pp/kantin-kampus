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
