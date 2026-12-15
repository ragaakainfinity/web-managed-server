WEB NETWORK MANAGER - TAHAP 1 (READ ONLY)

Target:
- Host: serverapi
- Bind: 10.10.172.233:8765
- LAN: 10.10.172.0/24
- Tidak menyediakan endpoint untuk mengubah konfigurasi.

PENTING:
1. Jangan menjalankan instalasi sebelum memeriksa apakah port 8765 sudah dipakai.
2. Jangan mengubah atau flush iptables/nftables.
3. Jangan menambahkan rule UFW secara otomatis. Periksa rule yang sudah ada terlebih dahulu.
4. Basic Auth pada HTTP bukan enkripsi transport. Gunakan hanya di LAN tepercaya; tahap berikutnya sebaiknya pasang HTTPS/reverse proxy.

INSTALASI DI serverapi:

A. Salin folder ini ke /opt/web-network-manager, lalu:
   sudo useradd --system --home /opt/web-network-manager --shell /usr/sbin/nologin wnm
   sudo chown -R root:root /opt/web-network-manager
   sudo python3 -m venv /opt/web-network-manager/venv
   sudo /opt/web-network-manager/venv/bin/pip install -r /opt/web-network-manager/requirements.txt

B. Buat kredensial:
   sudo sh -c 'umask 077; printf "WNM_USER=admin\\nWNM_PASSWORD=%s\\n" "$(openssl rand -hex 24)" > /etc/web-network-manager.env'
   sudo chmod 600 /etc/web-network-manager.env
   sudo cat /etc/web-network-manager.env
   Simpan password yang ditampilkan. Jangan kirim password ke chat.

C. Pasang sudoers terbatas:
   sudo install -o root -g root -m 0440 wnm.sudoers /etc/sudoers.d/web-network-manager
   sudo visudo -cf /etc/sudoers.d/web-network-manager

D. Pasang service:
   sudo install -o root -g root -m 0644 web-network-manager.service /etc/systemd/system/web-network-manager.service
   sudo systemctl daemon-reload
   sudo systemctl enable --now web-network-manager
   sudo systemctl status web-network-manager --no-pager

E. Cek port dan akses:
   sudo ss -lntp | grep ':8765'
   Dari PC LAN buka http://10.10.172.233:8765

F. Firewall:
   Sebelum menambah rule, periksa:
   sudo ufw status numbered
   Pastikan tidak ada rule allow 8765 dari anywhere. Jika belum ada rule untuk 8765,
   izinkan hanya LAN dengan:
   sudo ufw allow from 10.10.172.0/24 to 10.10.172.233 port 8765 proto tcp
   Jangan menambah rule tersebut jika ada rule global yang lebih luas; tinjau rule existing dahulu.

TROUBLESHOOT:
   sudo journalctl -u web-network-manager -n 100 --no-pager
   sudo systemctl restart web-network-manager

Catatan:
- Interface, routing, forwarding, NAT, UFW, dan status dua service VPN ditampilkan.
- NAT memerlukan sudo iptables-save. Rule firewall hanya dibaca melalui UFW status.
- Tahap selanjutnya baru menambahkan fungsi perubahan konfigurasi dengan validasi, backup, audit dan rollback.
