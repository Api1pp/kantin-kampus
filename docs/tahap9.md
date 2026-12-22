# Jenkins lokal untuk KantinKita

Jalankan Tahap9.zip dari root proyek di PowerShell. Docker Desktop harus memakai Linux containers. Port aplikasi 8080, port Jenkins 8090, keduanya di localhost. Gunakan hanya untuk repo dan kontributor tepercaya karena job dapat mengontrol Docker host. Lindungi main dan tinjau kode sebelum merge.

1. Buka http://127.0.0.1:8090 dan selesaikan Unlock Jenkins. Untuk melihat kunci lokal, jalankan docker compose -f ci/compose.yaml exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword. Plugin sudah ada di image. Pilih Select plugins to install, None, lalu lanjutkan pembuatan akun admin. Gunakan URL lokal di atas.
2. Buat fine-grained PAT GitHub di https://github.com/settings/personal-access-tokens/new khusus repo ini dengan Contents read-only dan masa berlaku pendek. Di Manage Jenkins > Credentials > System > Global credentials (unrestricted) > Add Credentials pilih Username with password. Masukkan username GitHub, PAT di Password, ID kantin-read, Scope Global. Jangan simpan PAT di proyek. Jika kedaluwarsa, update credential yang sama.
3. Klik profil Jenkins > Security > API Token > Add new Token > Generate. Masukkan username dan token Jenkins ke prompt lokal. Token ini hanya dipakai saat skrip berjalan. Token dapat dicabut lewat profil setelah selesai.
4. Job KantinKita membaca Jenkinsfile dari main. Build awal mendaftarkan pemicu GitHub. Build berikutnya harus berasal dari webhook. Relay memvalidasi tanda tangan SHA-256 dan hanya meneruskan push main dari repo yang ditentukan ke plugin GitHub. Cloudflare Quick Tunnel sementara hanya menuju relay. Payload push melewati Cloudflare. Jangan gunakan untuk data sensitif.
5. Settings > Webhooks di repo GitHub. Buat atau edit webhook demo, pilih application/json, isi Secret dari clipboard, SSL verification aktif, Just the push event, Active. Cek Recent Deliveries. Jika ping gagal karena DNS, tunggu lalu Redeliver. Jangan membuat banyak webhook.
6. Simpan bukti Recent Deliveries push HTTP 200, halaman build dengan penyebab GitHub push, hash commit, empat stage hijau dan Console Output health. Data dan token rahasia harus disamarkan.

## Operasi

Jenkins melakukan checkout, py_compile dan validasi Compose, deploy dua backend, lalu curl -f ke Nginx melalui jaringan aplikasi. Build menggunakan project kantin-kampus dan volume canteen-orders-data yang sama. Deployment dapat mengganggu layanan sebentar. Build gagal setelah deploy memerlukan pemeriksaan manual. Tidak ada rollback otomatis.

Setelah demo, nonaktifkan webhook GitHub dan jalankan docker compose -f ci/compose.yaml down dari root. Volume Jenkins tetap tersimpan. Jangan gunakan -v. Menjalankan ulang ZIP membuat URL dan Secret baru, jadi edit webhook lama. Untuk menguji lagi setelah commit dokumentasi sudah ada, lakukan push perubahan nyata ke main dari terminal kedua saat diminta. Jangan menjalankan benchmark bersamaan dengan deployment.
