# Demo KantinKita · target 7 menit 30 detik

Siapkan tab aplikasi, GitHub Recent Deliveries dan Jenkins KantinKita. Tutup notifikasi dan sembunyikan token, clipboard, URL tunnel serta informasi pribadi. Gunakan database demo tanpa data pelanggan nyata. Rekam layar ketika perintah dijalankan. Jangan jalankan deployment bersamaan dengan k6.

| Waktu | Aksi di layar | Pokok penjelasan |
|---|---|---|
| 0:00–0:35 | Tunjukkan tim, topik, diagram README dan `docker compose ps`. | Nginx melayani UI di 8080. Dua backend Flask berbagi satu volume lokal. |
| 0:35–1:55 | Pilih menu, ubah jumlah, checkout dengan NIM sintetis. Buka Pesanan Saya dan rincian. Di Pengelola pilih Mulai masak lalu Tandai siap diambil. Perlihatkan perubahan di Pesanan Saya. Hapus hanya pesanan demo itu dan cek kembali. | Jelaskan relasi pesanan dan item, subtotal, status berurutan serta operasi CRUD. |
| 1:55–2:30 | Jalankan pemeriksaan Docker di bawah. Sorot dua nilai X-Handled-By dan jumlah respons tiap backend. | Nginx memilih replika dengan round robin. ID container dapat berubah saat dibuat ulang. |
| 2:30–4:35 | Jalankan tahap 8 dan ketik UJI. Rekam perubahan skala ke satu dan tiga backend serta kedua pengujian 50 detik. | GET /api/menu berjalan hingga 30 VU. Bandingkan RPS, p95, persentase error, validitas respons dan pembagian beban. |
| 4:35–5:15 | Kamera tetap merekam terminal yang sama. Tunjukkan baris SEBELUM, docker rm -f, ID pengganti, SESUDAH dan dua backend aktif. Gulir kembali jika perlu. | Tahap 8 mengganti satu replika. Ketiga replika kemudian membaca rincian yang identik dari volume. Gunakan hasil run terbaru di layar. |
| 5:15–7:05 | Push perubahan dokumentasi yang telah diperiksa. Tampilkan event push di GitHub, penyebab GitHub push di Jenkins, SHA yang cocok, empat stage, HTTP 200 dan SUCCESS. | Jelaskan bahwa webhook memicu deployment. Jangan gunakan Build Now untuk bukti ini. |
| 7:05–7:30 | Buka kembali aplikasi dan tunjukkan status layanan. | Simpulkan hasil aktual dan batasan benchmark baca pada satu mesin. |

## Perintah dari root proyek

```powershell
docker compose ps
.\.venv\Scripts\python.exe tools/cek_docker.py
.\.venv\Scripts\python.exe tools/tahap8.py
```

Tahap 8 mengubah skala dan menyimpan satu pesanan uji. Tidak perlu menjalankan docker rm tambahan. Bila operasi lebih lama, ringkas bagian menunggu di hasil edit dan pertahankan bukti eksekusi langsung setiap uji.

## Rekam push

Untuk memakai perubahan tahap 10 sebagai bukti, simpan lokal saat menjalankan ZIP dan rekam push setelah k6 selesai. Pastikan ketiga layanan CI aktif dan URL webhook masih berlaku. Jika sudah melakukan push, gunakan perubahan nyata lain yang telah ditinjau. Jangan membuat commit kosong. GitHub menerima pengiriman webhook, sedangkan status akhir deployment diperiksa di Jenkins.

```powershell
docker compose -f ci/compose.yaml ps
git status --short
git diff -- README.md
git add -- README.md docs/demo-tahap10.md
git diff --cached --stat
git diff --cached --check
```

Periksa isi kedua file. Jika staging hanya memuat perubahan yang disetujui dan pemeriksaan bersih, lanjutkan.

```powershell
git commit -m "docs: document KantinKita architecture and live demo" -- README.md docs/demo-tahap10.md
git push origin main
git rev-parse HEAD
```

Setelah demo, nonaktifkan webhook sementara di GitHub dan hentikan CI dengan `docker compose -f ci/compose.yaml down`. Simpan volume. Saat tunnel dibuat ulang, perbarui URL dan Secret.

## Sebelum LMS

- Pastikan README berisi identitas, peran dan hasil uji yang benar. Periksa kontribusi nyata setiap anggota pada main dan akses dosen ke repo privat.
- Sertakan tautan repo, README dan video 6–8 menit. Coba akses tautan dengan akun yang diberi izin.
- Pastikan rekaman tak menampilkan kredensial atau data pelanggan. Jangan unggah database, log mentah atau folder virtual environment.
