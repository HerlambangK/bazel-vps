# Monitoring VPS Herlambang

- [Beszel](https://monitor.herlambang.site/) dibuka langsung dengan login bawaan Beszel.
- [Status VPS](https://monitor.herlambang.site/status) adalah halaman HTML publik. Halaman ini membaca CPU, RAM, swap, disk, uptime, bandwidth, dan hasil pemeriksaan layanan dari `/api/status`.
- Alamat lama `/beszel/` mengarah ke halaman utama.

## Deployment

GitHub Actions memeriksa source dan memasang rute monitor saat ada push ke `main`. Workflow juga bisa dijalankan dari tab **Actions**. Deploy memeriksa revisi di origin, kemudian memverifikasi Beszel, halaman HTML, API status, pengalihan lama, dan pembatasan panel administrasi lewat HTTPS di origin. Pemeriksaan URL publik bisa dilakukan dari browser setelah deploy.

VPS memakai Caddy bersama dengan konfigurasi di `/opt/apps/taratech/Caddyfile`. Helper `deploy/caddy.py` dipasang oleh administrator sebagai `/usr/local/sbin/beszel-route-deploy`, milik root. Kunci khusus di `authorized_keys` memakai `restrict` dan forced command ke helper tersebut. Simpan kunci privat di Actions secret `BESZEL_DEPLOY_KEY`. Host key publik ada di `deploy/known_hosts`.

Helper memvalidasi konfigurasi lengkap, mencadangkan konfigurasi sebelum perubahan, dan memulihkan cadangan jika origin gagal menyajikan revisi baru. Deploy rutin ini menerapkan rute Caddy dan menyelaraskan APP_URL Beszel. File HTML dan collector yang sudah terpasang tetap disajikan oleh layanan di port 3113.

## Instalasi layanan baru

Gunakan Ubuntu dengan Python 3, systemd, Docker Compose, dan Caddy. Siapkan staging privat yang berisi source dan `credentials.env` bermode 0600 dengan `MONITOR_EMAIL` serta `BESZEL_PASSWORD`. Jalankan `bash launch.sh "$PWD"` dari staging. Data Beszel disimpan di `/var/lib/herlambang-monitor`. Konfigurasi akun dan database berada di VPS.
