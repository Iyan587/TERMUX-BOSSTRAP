#!/data/data/com.destian.termux/files/usr/bin/sh
# destian-kecepatan - uji koneksi dari dalam Termux (TERMUX DTP v7.6).
# Dipasang otomatis oleh aplikasi. Hanya membaca: tidak mengubah pengaturan apa pun.

PREFIX="${PREFIX:-/data/data/com.destian.termux/files/usr}"

if ! command -v curl >/dev/null 2>&1; then
    echo "curl belum terpasang. Jalankan: pkg install curl"
    exit 1
fi

mbps() { awk -v b="$1" 'BEGIN { printf "%.1f", b * 8 / 1000000 }'; }
milidetik() { awk -v t="$1" 'BEGIN { printf "%.0f", t * 1000 }'; }

echo "== Uji koneksi TERMUX DTP =="

# 1) Waktu respons sumber paket (mirror) yang dipakai apt/pkg.
URL="$(grep -E '^deb ' "$PREFIX/etc/apt/sources.list" 2>/dev/null | head -n 1 | tr ' ' '\n' | grep -E '^https?://' | head -n 1)"
if [ -n "$URL" ]; then
    echo "Sumber paket : $URL"
    HASIL="$(curl -sS -L -o /dev/null --max-time 20 \
        -w '%{time_namelookup} %{time_connect} %{time_starttransfer} %{time_total} %{http_code}' \
        "$URL/dists/stable/InRelease" 2>/dev/null)"
    set -- $HASIL
    if [ "$5" = "200" ]; then
        echo "  DNS        : $(milidetik "$1") ms"
        echo "  Sambung    : $(milidetik "$2") ms"
        echo "  Respons    : $(milidetik "$3") ms"
        echo "  Total      : $(milidetik "$4") ms"
    else
        echo "  Gagal menghubungi sumber paket (kode: ${5:-tidak ada})."
        echo "  Coba: termux-change-repo (pilih mirror lain)."
    fi
else
    echo "Sumber paket tidak terbaca dari $PREFIX/etc/apt/sources.list"
fi

# 2) Kecepatan unduh mentah (5 MB dari server uji Cloudflare).
echo
echo "Kecepatan unduh (5 MB uji, maks. 40 detik)..."
HASIL="$(curl -sS -L -o /dev/null --max-time 40 \
    -w '%{speed_download} %{time_total} %{http_code}' \
    'https://speed.cloudflare.com/__down?bytes=5000000' 2>/dev/null)"
set -- $HASIL
if [ "$3" = "200" ]; then
    echo "  Kecepatan  : $(mbps "$1") Mbps"
    echo "  Waktu      : $(awk -v t="$2" 'BEGIN { printf "%.1f", t }') detik"
else
    echo "  Uji unduh gagal (kode: ${3:-tidak ada}). Periksa koneksi internet."
fi

echo
echo "Jika lambat: coba pindah Wi-Fi/data, jalankan termux-change-repo,"
echo "dan aktifkan Wakelock di notifikasi Termux untuk unduhan yang lama."
