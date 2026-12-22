# Monitoring VPS Herlambang

- [Beszel](https://monitor.herlambang.site/) dibuka langsung dengan login bawaan Beszel.
- [Status VPS](https://monitor.herlambang.site/status) adalah halaman HTML publik. Halaman ini membaca CPU, RAM, swap, disk, uptime, bandwidth, dan hasil pemeriksaan layanan dari `/api/status`.
- Alamat lama `/beszel/` mengarah ke halaman utama.

## Deployment

Workflow **Deploy Beszel** berjalan pada push ke `main` dan bisa dijalankan manual dari tab **Actions** dengan branch `main`. Tahapannya berurutan.

1. **Sync VPS · siapkan rute** membuat artefak konfigurasi Caddy dengan SHA commit.
2. **Build** memvalidasi Python, JavaScript, shell, Compose, dan Caddy. Runner juga menjalankan smoke test collector Linux.
3. **Deploy** mengirim artefak ke VPS lewat SSH. Helper VPS menerapkan rute dan memuat ulang Caddy.
4. **Refresh** memeriksa revisi, status HTTP, API collector, rute lama, dan blokir panel admin lewat HTTPS di origin VPS. Runner tetap memvalidasi sertifikat untuk hostname monitor. Untuk memeriksa akses melalui Cloudflare, buka URL publik dari browser.

VPS memakai Caddy bersama dengan konfigurasi di `/opt/apps/taratech/Caddyfile`. Helper `deploy/caddy.py` dipasang oleh administrator sebagai `/usr/local/sbin/beszel-route-deploy`, milik root. Kunci khusus di `authorized_keys` memakai `restrict` dan forced command ke helper tersebut. Simpan kunci privat di Actions secret `BESZEL_DEPLOY_KEY`. Host key publik ada di `deploy/known_hosts`.

Helper memvalidasi konfigurasi lengkap, mencadangkan konfigurasi sebelum perubahan, dan memulihkan cadangan jika origin gagal menyajikan revisi baru. Deploy rutin ini menerapkan rute Caddy dan menyelaraskan APP_URL Beszel. File HTML dan collector yang sudah terpasang tetap disajikan oleh layanan di port 3113.

## Administrasi Users di VPS

Panel PocketBase menggunakan akun superuser. Buka jalur privat dari terminal lokal dan biarkan terminal tetap terbuka.

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18090:127.0.0.1:8090 ubuntu@43.173.50.166
```

Buka [Users di PocketBase](http://127.0.0.1:18090/_/#/collections?collection=users) dan masuk dengan akun superuser PocketBase. Tautan Users di domain publik mengarah ke rute admin yang diblokir Caddy.

## Menjalankan dashboard di VS Code lokal

Buka folder repo di VS Code, lalu buka **Terminal → New Terminal**. Di macOS atau Windows, jalankan Docker Desktop dan ketik perintah ini dari folder repo.

```bash
docker run --rm -it -p 127.0.0.1:3113:3113 \
  --mount "type=bind,src=$PWD,dst=/app,readonly" -w /app \
  -e MONITOR_BIND=0.0.0.0 python:3.12-slim python status.py
```

Buka [http://127.0.0.1:3113/](http://127.0.0.1:3113/) dan tunggu sekitar 5 detik untuk sampel pertama. Di Windows, jalankan perintah dari terminal Bash seperti WSL dengan integrasi Docker Desktop. Di Linux, bisa langsung menjalankan `python3 status.py` dari terminal. Gunakan `MONITOR_INTERFACE=nama_interface python3 status.py` jika interface lokal berbeda dari `eth0`.

Dashboard lokal menampilkan metrik lingkungan Linux tempat collector berjalan. Probe layanan TaraTech, IHC Core, dan IHC Drive Thru bisa tampil tidak merespons jika layanan itu tidak ikut berjalan. Muat ulang browser setelah mengubah `index.html` atau `status.js`. Untuk perubahan `status.py`, hentikan proses dengan **Ctrl+C** lalu jalankan kembali.

## Instalasi layanan baru

Gunakan Ubuntu dengan Python 3, systemd, Docker Compose, dan Caddy. Siapkan staging privat yang berisi source dan `credentials.env` bermode 0600 dengan `MONITOR_EMAIL` serta `BESZEL_PASSWORD`. Jalankan `bash launch.sh "$PWD"` dari staging. Data Beszel disimpan di `/var/lib/herlambang-monitor`. Konfigurasi akun dan database berada di VPS.
