# KantinKita di Docker Desktop

Gunakan Linux containers dan jalankan dari folder utama proyek. Matikan server lokal tahap 5 pada port 8080 sebelum menjalankan Compose. Instalasi ZIP hanya mengisi konfigurasi kosong atau belum ada. Perintah berikut dapat dipakai lagi setelah instalasi.

```powershell
docker compose config -q
docker compose up -d --build --scale backend=2 --wait
docker compose ps
.\.venv\Scripts\python.exe tools/cek_docker.py
```

Buka http://127.0.0.1:8080/ atau /web/. Nginx menyajikan HTML, CSS, JS dan gambar. Rute /health dan /api/ menuju upstream backend:5000 secara round robin. Nginx memperbarui daftar alamat lewat DNS internal Docker. Port host dibatasi ke loopback. API pengelola belum memiliki autentikasi. Jangan publikasikan layanan ini ke internet.

Dua replika Gunicorn memakai jaringan bridge app-net dan SQLite di /data/kantin.db pada named volume canteen-orders-data. Saat pertama kali volume kosong, aplikasi mengisi empat menu. Pesanan dari file lokal di Windows tidak disalin. Saat dijalankan ulang, pesanan Docker tetap berada di volume. Gunakan volume lokal pada satu Docker Engine, karena SQLite mengandalkan penguncian file dan penulisan dilakukan bergantian.

Pengujian tools/cek_docker.py menggunakan GET dan memeriksa dua replika sehat, mount volume, jaringan, aset dan dua identitas backend. Ambil tangkapan layar docker compose ps serta distribusi request. Ini belum membuktikan persistensi setelah penghapusan paksa maupun hasil k6. Simpan pengujian itu untuk tahap 8. Untuk skala lain gunakan docker compose up -d --scale backend=3 lalu tunggu beberapa detik. Pemeriksa tahap 7 mengharapkan tepat dua replika.

Untuk berhenti tanpa menghapus data gunakan docker compose stop. Untuk melanjutkan gunakan docker compose start. Jangan gunakan down -v jika data masih diperlukan. Jika gagal, jalankan docker compose logs --tail=30 lalu periksa port 8080, koneksi Docker Desktop dan Docker Hub. Tidak ada perintah Git yang menulis perubahan secara otomatis.
