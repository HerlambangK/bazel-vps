# Monitoring VPS Herlambang

Halaman status menampilkan CPU, RAM, swap, disk, uptime, bandwidth eth0, dan kondisi tiga aplikasi lokal. Beszel menyimpan riwayat metrik host, Docker, dan monitor jaringan.

- Halaman status tersedia di https://monitor.herlambang.site/
- Beszel tersedia di https://monitor.herlambang.site/beszel/

## Instalasi baru

Gunakan Ubuntu dengan Python 3, systemd, Docker Compose, dan Caddy. Siapkan direktori staging lokal di VPS berisi file repo dan file privat credentials.env dengan mode 0600. Isi MONITOR_EMAIL dan BESZEL_PASSWORD dengan akun admin yang diinginkan untuk instalasi baru.

Jalankan `bash launch.sh "$PWD"` dari direktori staging. Skrip menyalin file ke /opt/apps/herlambang-monitor, menjalankan halaman status di localhost:3113, dan mendaftarkan agent lokal Beszel. Data Beszel disimpan di /var/lib/herlambang-monitor.

Gunakan Caddyfile.example sebagai rute tambahan di proxy. Ganti REPLACE_WITH_BCRYPT_HASH dengan hasil hash dari `caddy hash-password` untuk password halaman status. Validasi konfigurasi sebelum reload. Setelah login Beszel, tambahkan HTTP monitor di **Network Monitors** apabila diinginkan.

Jaga kredensial, database, dan konfigurasi produksi di luar Git. Agent Beszel memakai Docker socket untuk membaca statistik container.
