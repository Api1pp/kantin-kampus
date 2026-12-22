# KantinKita · Pengujian tahap 8

Gunakan Docker Desktop Linux dan proyek tahap 7 dengan dua backend sehat. Tutup tab aplikasi yang memperbarui riwayat otomatis dan hentikan transaksi selama pengujian. Jalankan di folder kantin-kampus.

```powershell
.\.venv\Scripts\python.exe tools/tahap8.py
```

Ketik UJI saat siap. Docker mengunduh grafana/k6:1.3.0 jika belum tersedia. Tes hanya menuju http://frontend/api/menu dalam jaringan kantin-kampus_app-net. Tidak memerlukan instalasi k6 di Windows. Perintah docker run menerima isi tests/stress_test.js melalui stdin. Hasil setiap skenario dicetak setelah sekitar 50 detik. Hindari menekan Ctrl+C saat pergantian replika.

## Pengukuran

1. Uji 1 dan 3 replika secara berurutan. Periksa kesehatan dan 12 header X-Handled-By sebelum masing-masing pengujian. Nginx mengarahkan permintaan ke Gunicorn.
2. Setiap skenario menggunakan profil 1 ke 10 pengguna virtual dalam 10 detik, naik ke 30 dalam 10 detik, bertahan 20 detik, lalu turun selama 10 detik. Satu GET per iterasi dengan jeda 100 ms. Pengujian ini mengukur pembacaan menu. Nilainya tidak mengukur kapasitas tulis SQLite.
3. RPS adalah laju http_reqs, p95 diambil dari http_req_duration dalam milidetik dan error HTTP dari http_req_failed dikali 100. Target dosen p95 di bawah 300 ms dan error di bawah 1%. Skrip juga memastikan lebih dari 99% pemeriksaan respons valid dan semua replika menerima trafik. Hitung kelulusan sebelum pembulatan.
4. Hasil TINJAU tetap dilaporkan. Bandingkan kondisi mesin, distribusi, latensi dan galat. Ulangi pada kondisi konsisten jika perlu. Jangan mengasumsikan tiga replika pasti lebih cepat.

## Bukti video dan data

Rekam terminal saat skala berubah, saat k6 dijalankan dan saat bukti persistensi muncul. Skrip membuat satu pesanan sintetis per run, lalu menjalankan docker rm -f hanya pada satu backend tambahan yang dibuat saat scale-out. Dua replika lain tetap ada. Sesudah Compose membuat replika pengganti, isi pesanan dibandingkan dari ketiga replika. Pesanan uji dibiarkan sebagai bukti. Operasi ini tidak menghapus volume. Jika aplikasi dipakai orang lain, jadwalkan pengujian saat tidak ada transaksi karena sambungan dapat terputus.

Laporan per waktu eksekusi disimpan dalam hasil-tahap8. Gunakan tabel ringkasan.md untuk README.md, benchmark.csv untuk spreadsheet, k6-1.json dan k6-3.json untuk metrik, rute dan distribusi untuk bukti pembagian trafik, persistensi.json untuk bukti pesanan. Jangan ikut mengunggah data pribadi. Tidak ada commit otomatis.

## Pemulihan

Skrip mencoba kembali ke dua replika walaupun tes gagal. Bila terminal ditutup atau engine berhenti, jalankan setelah Docker siap.

```powershell
docker compose up -d --scale backend=2 --wait
docker compose ps
.\.venv\Scripts\python.exe tools/cek_docker.py
```

Jangan hapus volume canteen-orders-data. Jika ingin mengulang, gunakan perintah pengujian di atas. Setiap putaran membuat folder hasil baru.
