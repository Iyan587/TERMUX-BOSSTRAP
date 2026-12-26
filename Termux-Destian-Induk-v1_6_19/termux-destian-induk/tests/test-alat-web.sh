#!/usr/bin/env bash
# Uji skrip Alat Web TERMUX DTP (dtp-app/app/src/main/res/raw/dtp_*.sh) di Linux biasa.
# Perintah Android (termux-open-url, termux-open, am, termux-setup-storage) dan ttyd diganti tiruan
# yang hanya mencatat pemanggilan. Ini BUKAN uji di HP: tidak ada Android, browser, atau ttyd asli.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RAW="$ROOT/dtp-app/app/src/main/res/raw"
WORK="$(mktemp -d)"
SERVERS=()
cleanup() {
    local p
    for p in "${SERVERS[@]:-}"; do
        if [ -n "$p" ]; then kill "$p" 2>/dev/null || true; fi
    done
    # Bunuh sisa fake ttyd (dtp web --latar) milik pengujian ini.
    if [ -r "$WORK/usr/tmp/dtp-web.pid" ]; then
        kill "$(cat "$WORK/usr/tmp/dtp-web.pid")" 2>/dev/null || true
    fi
    rm -rf "$WORK"
}
trap cleanup EXIT

LULUS=0
GAGAL=0
cek() { # cek "nama" status_perintah
    if [ "$2" -eq 0 ]; then
        LULUS=$((LULUS + 1))
        printf 'LULUS  %s\n' "$1"
    else
        GAGAL=$((GAGAL + 1))
        printf 'GAGAL  %s\n' "$1"
    fi
}
sama() { # sama "nama" diharapkan aktual
    if [ "$2" = "$3" ]; then
        cek "$1" 0
    else
        printf '       diharapkan: [%s]\n       aktual    : [%s]\n' "$2" "$3"
        cek "$1" 1
    fi
}
ada_berkas() { # ada_berkas "nama" jalur
    if [ -f "$2" ]; then cek "$1" 0; else cek "$1" 1; fi
}
ada_isi() {
    if [ -s "$2" ]; then cek "$1" 0; else cek "$1" 1; fi
}
tidak_ada() {
    if [ -e "$2" ]; then cek "$1" 1; else cek "$1" 0; fi
}
proses_hidup() { # proses_hidup "nama" pid
    if kill -0 "$2" 2>/dev/null; then cek "$1" 0; else cek "$1" 1; fi
}
proses_mati() {
    if kill -0 "$2" 2>/dev/null; then cek "$1" 1; else cek "$1" 0; fi
}
memuat() { # memuat "nama" teks jarum
    case "$2" in
        *"$3"*) cek "$1" 0 ;;
        *) printf '       tidak memuat [%s] di: [%s]\n' "$3" "$2"; cek "$1" 1 ;;
    esac
}
tidak_memuat() {
    case "$2" in
        *"$3"*) printf '       seharusnya tidak memuat [%s] di: [%s]\n' "$3" "$2"; cek "$1" 1 ;;
        *) cek "$1" 0 ;;
    esac
}

# ------------------------------------------------------------ lingkungan palsu
PFX="$WORK/usr"
BIN="$PFX/bin"
mkdir -p "$BIN" "$PFX/etc/destian" "$PFX/tmp" "$WORK/home" "$WORK/Download" "$WORK/data"
LOG="$WORK/log"
: >"$LOG"

ln -s "$(command -v bash)" "$BIN/bash"
ln -s "$(command -v sh)" "$BIN/sh"

pasang() { # pasang berkas-templat nama-tujuan [sub]
    sed -e "s#@PREFIX@#$PFX#g" -e "s#@SUB@#${3:-}#g" "$RAW/$1" >"$BIN/$2"
    chmod +x "$BIN/$2"
}
pasang dtp_alat.sh dtp
pasang dtp_alias.sh destian-open open
pasang dtp_alias.sh destian-download download
pasang dtp_alias.sh destian-preview preview
pasang dtp_alias.sh destian-web web

tiruan() { # tiruan nama  (mencatat "nama argumen..." ke $LOG)
    printf '#!/bin/sh\nprintf "%s %%s\\n" "$*" >>"%s"\n' "$1" "$LOG" >"$BIN/$1"
    chmod +x "$BIN/$1"
}
tiruan termux-open-url
tiruan termux-open
tiruan am
tiruan termux-setup-storage

# ttyd palsu (program Python, jadi cmdline-nya memuat "ttyd" seperti ttyd asli): mencatat argumen
# lalu mendengarkan di port -p.
cat >"$BIN/ttyd" <<EOF
#!/usr/bin/env python3
import http.server, socketserver, sys
with open("$LOG", "a") as f:
    f.write("ttyd " + " ".join(sys.argv[1:]) + "\\n")
port = 7681
for i, a in enumerate(sys.argv):
    if a == "-p":
        port = int(sys.argv[i + 1])
socketserver.TCPServer.allow_reuse_address = True
http.server.ThreadingHTTPServer(("127.0.0.1", port), http.server.SimpleHTTPRequestHandler).serve_forever()
EOF
chmod +x "$BIN/ttyd"

export HOME="$WORK/home"
export TMPDIR="$PFX/tmp"
export PREFIX="$PFX"
export DTP_UNDUH_DIR="$WORK/Download"
export SHELL="$BIN/bash"
export PATH="$BIN:$PATH"

KONF="$PFX/etc/destian/alat-web.conf"
hidup() { printf '# uji\nBUKA_LANGSUNG=1\n' >"$KONF"; }
mati() { printf '# uji\nBUKA_LANGSUNG=0\n' >"$KONF"; }
log_bersih() { : >"$LOG"; }
log_isi() { cat "$LOG"; }

# Jalankan tanpa terminal pengendali (setsid), seperti alat yang memanggil BROWSER di latar.
tanpa_tty() { setsid -w "$@" </dev/null; }

port_bebas() {
    python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()'
}

mulai_server() { # mulai_server DIR PORT -> server HTTP di latar
    (cd "$1" && exec python3 -m http.server "$2" --bind 127.0.0.1 >/dev/null 2>&1) &
    SERVERS+=("$!")
    local i=0
    while [ "$i" -lt 50 ]; do
        ( exec 3<>"/dev/tcp/127.0.0.1/$2" ) 2>/dev/null && return 0
        sleep 0.1
        i=$((i + 1))
    done
    return 1
}

# Jalankan perintah dengan pty sungguhan; kirim JAWABAN setelah prompt "[y/N]" muncul.
dengan_pty() { # dengan_pty JAWABAN perintah...  -> cetak keluaran, status = status perintah
    python3 - "$@" <<'PY'
import os, pty, select, sys, time
jawaban = sys.argv[1]
argv = sys.argv[2:]
pid, fd = pty.fork()
if pid == 0:
    os.execvp(argv[0], argv)
keluar = b""
terkirim = False
akhir = time.time() + 20
while time.time() < akhir:
    r, _, _ = select.select([fd], [], [], 0.2)
    if r:
        try:
            data = os.read(fd, 4096)
        except OSError:
            break
        if not data:
            break
        keluar += data
        if not terkirim and b"[y/N]" in keluar:
            os.write(fd, jawaban.encode() + b"\n")
            terkirim = True
    else:
        try:
            p, st = os.waitpid(pid, os.WNOHANG)
        except ChildProcessError:
            break
        if p:
            pid = None
            sys.stdout.write(keluar.decode(errors="replace"))
            sys.exit(os.waitstatus_to_exitcode(st))
if pid:
    try:
        _, st = os.waitpid(pid, 0)
    except ChildProcessError:
        st = 0
    sys.stdout.write(keluar.decode(errors="replace"))
    sys.exit(os.waitstatus_to_exitcode(st))
sys.stdout.write(keluar.decode(errors="replace"))
sys.exit(1)
PY
}

# ------------------------------------------------------------------ 1. dasar
echo "== Dasar"
for f in dtp_alat.sh dtp_alias.sh dtp_profile.sh; do
    sed -e "s#@PREFIX@#$PFX#g" -e "s#@SUB@#open#g" "$RAW/$f" | bash -n
    cek "sintaks bash $f" $?
done
sed -e "s#@PREFIX@#$PFX#g" "$RAW/dtp_profile.sh" | sh -n
cek "sintaks sh dtp_profile.sh (dipakai /etc/profile semua shell)" $?
sama "versi" "dtp 1.5.0" "$(dtp versi)"
mati
memuat "bantuan: sakelar mati" "$(dtp bantuan)" "Buka tautan langsung: MATI"
hidup
memuat "bantuan: sakelar aktif" "$(dtp bantuan)" "Buka tautan langsung: AKTIF"
rm -f "$KONF"
memuat "bantuan: tanpa berkas konfigurasi = mati" "$(dtp bantuan)" "MATI"
rc=0; dtp ngawur 2>/dev/null || rc=$?
sama "perintah tidak dikenal -> status 2" "2" "$rc"

# -------------------------------------------------------- 2. buka tautan (ON)
echo "== Buka tautan, sakelar AKTIF"
hidup
log_bersih
rc=0; dtp open 'https://example.com/a?b=1&c=2#x' >/dev/null || rc=$?
sama "open URL: status 0" "0" "$rc"
sama "open URL: termux-open-url menerima URL utuh" "termux-open-url https://example.com/a?b=1&c=2#x" "$(log_isi)"

log_bersih
dtp open localhost:8080/x >/dev/null
sama "open localhost:8080/x -> http://" "termux-open-url http://localhost:8080/x" "$(log_isi)"
log_bersih
dtp open 127.0.0.1:3000 >/dev/null
sama "open 127.0.0.1:3000 -> http://" "termux-open-url http://127.0.0.1:3000" "$(log_isi)"
log_bersih
dtp open github.com/user/repo >/dev/null
sama "open domain polos -> https://" "termux-open-url https://github.com/user/repo" "$(log_isi)"

log_bersih
for buruk in "bukan tautan" 'javascript:alert(1)' 'file:///etc/passwd' '-x' 'intent://x#Intent;end' ''; do
    rc=0; dtp open "$buruk" >/dev/null 2>&1 || rc=$?
    sama "open menolak [$buruk]" "2" "$rc"
done
sama "penolakan tidak membuka apa pun" "" "$(log_isi)"

# Berkas dan folder
echo "isi" >"$WORK/data/catatan.txt"
mkdir -p "$WORK/data/dir"
log_bersih
(cd "$WORK/data" && dtp open catatan.txt >/dev/null)
sama "open berkas: termux-open dengan jalur mutlak" "termux-open $WORK/data/catatan.txt" "$(log_isi)"
rc=0; dtp open "$WORK/data/dir" >/dev/null 2>&1 || rc=$?
sama "open folder ditolak (status 2)" "2" "$rc"

# Cadangan: tanpa termux-open-url dipakai am start
mv "$BIN/termux-open-url" "$BIN/termux-open-url.dis"
log_bersih
dtp open https://example.org >/dev/null
sama "tanpa termux-open-url: am start --user 0 VIEW" "am start --user 0 -a android.intent.action.VIEW -d https://example.org" "$(log_isi)"
mv "$BIN/termux-open-url.dis" "$BIN/termux-open-url"

# ------------------------------------------------------ 3. buka tautan (OFF)
echo "== Buka tautan, sakelar MATI"
mati
log_bersih
rc=0; err="$(tanpa_tty dtp open https://example.com 2>&1 >/dev/null)" || rc=$?
sama "tanpa terminal: tidak dibuka (status 1)" "1" "$rc"
memuat "tanpa terminal: pesan menyebut tautan" "$err" "https://example.com"
sama "tanpa terminal: tidak ada pemanggilan" "" "$(log_isi)"

log_bersih
rc=0; out="$(dengan_pty y dtp open https://example.com)" || rc=$?
sama "pty jawab y: status 0" "0" "$rc"
memuat "pty jawab y: menampilkan tautan dan pertanyaan" "$out" "Buka di browser?"
sama "pty jawab y: dibuka" "termux-open-url https://example.com" "$(log_isi)"

log_bersih
rc=0; dengan_pty n dtp open https://example.com >/dev/null || rc=$?
sama "pty jawab n: status 1" "1" "$rc"
sama "pty jawab n: tidak dibuka" "" "$(log_isi)"

log_bersih
rc=0; dengan_pty "" dtp open https://example.com >/dev/null || rc=$?
sama "pty jawab kosong (Enter): tidak dibuka" "" "$(log_isi)"

# Berkas tidak ditahan sakelar (perintah eksplisit pada berkas lokal)
log_bersih
(cd "$WORK/data" && tanpa_tty dtp open catatan.txt >/dev/null)
sama "sakelar mati: berkas lokal tetap dibuka" "termux-open $WORK/data/catatan.txt" "$(log_isi)"

# ---------------------------------------------------------------- 4. preview
echo "== Preview port"
hidup
PORT="$(port_bebas)"
log_bersih
rc=0; dtp preview "$PORT" >/dev/null 2>&1 || rc=$?
sama "preview: port tertutup -> status 1" "1" "$rc"
sama "preview: port tertutup -> tidak membuka" "" "$(log_isi)"
mulai_server "$WORK/data" "$PORT"
cek "server uji siap di port $PORT" $?
log_bersih
dtp preview "$PORT" >/dev/null
sama "preview: membuka http://127.0.0.1:PORT/" "termux-open-url http://127.0.0.1:$PORT/" "$(log_isi)"
log_bersih
dtp preview "$PORT" admin/x >/dev/null
sama "preview: jalur tanpa / diberi /" "termux-open-url http://127.0.0.1:$PORT/admin/x" "$(log_isi)"
for buruk in abc 0 70000 -5 ''; do
    rc=0; dtp preview "$buruk" >/dev/null 2>&1 || rc=$?
    sama "preview menolak port [$buruk]" "2" "$rc"
done
rc=0; dtp preview "$PORT" '/a b' >/dev/null 2>&1 || rc=$?
sama "preview menolak jalur berspasi" "2" "$rc"
rc=0; destian-preview "$PORT" >/dev/null || rc=$?
sama "alias destian-preview jalan" "0" "$rc"

# --------------------------------------------------------------- 5. download
echo "== Download"
rm -rf "$WORK/Download"/*
printf 'halo dunia\n' >"$WORK/data/laporan.pdf"
out="$(dtp download "$WORK/data/laporan.pdf")"
rc=$?
sama "download berkas: status 0" "0" "$rc"
sama "download berkas: isi sama" "halo dunia" "$(cat "$WORK/Download/laporan.pdf")"
memuat "download berkas: laporan [OK] dan nama" "$out" "[OK] laporan.pdf (11 B)"
dtp download "$WORK/data/laporan.pdf" >/dev/null
dtp download "$WORK/data/laporan.pdf" >/dev/null
sama "bentrok nama: (1)" "halo dunia" "$(cat "$WORK/Download/laporan (1).pdf")"
sama "bentrok nama: (2)" "halo dunia" "$(cat "$WORK/Download/laporan (2).pdf")"
sama "bentrok nama: asli tidak tertimpa" "3" "$(find "$WORK/Download" -maxdepth 1 -type f | wc -l | tr -d ' ')"

printf 'rahasia\n' >"$WORK/data/.env"
dtp download "$WORK/data/.env" >/dev/null
dtp download "$WORK/data/.env" >/dev/null
ada_berkas "berkas titik (.env): salinan kedua bernama '.env (1)'" "$WORK/Download/.env (1)"
printf 'x' >"$WORK/data/arsip.tar.gz"
dtp download "$WORK/data/arsip.tar.gz" >/dev/null
dtp download "$WORK/data/arsip.tar.gz" >/dev/null
ada_berkas ".tar.gz: salinan kedua 'arsip (1).tar.gz'" "$WORK/Download/arsip (1).tar.gz"
printf 'x' >"$WORK/data/a:b?c.txt"
dtp download "$WORK/data/a:b?c.txt" >/dev/null
ada_berkas "karakter terlarang diganti _ (a_b_c.txt)" "$WORK/Download/a_b_c.txt"
printf 'tanda' >"$WORK/data/-aneh"
(cd "$WORK/data" && dtp download -- -aneh >/dev/null)
ada_berkas "nama berawalan '-' lewat --" "$WORK/Download/-aneh"
rc=0; dtp download --ngawur >/dev/null 2>&1 || rc=$?
sama "opsi tidak dikenal -> 2" "2" "$rc"
rc=0; dtp download >/dev/null 2>&1 || rc=$?
sama "tanpa argumen -> 2" "2" "$rc"

# Folder -> zip
mkdir -p "$WORK/data/proyek/sub"
printf 'a\n' >"$WORK/data/proyek/a.txt"
printf 'b\n' >"$WORK/data/proyek/sub/b.txt"
dtp download "$WORK/data/proyek" >/dev/null
ada_berkas "folder dijadikan proyek.zip" "$WORK/Download/proyek.zip"
isi_zip="$(python3 -c 'import sys,zipfile; z=zipfile.ZipFile(sys.argv[1]); print(" ".join(sorted(z.namelist())))' "$WORK/Download/proyek.zip")"
memuat "zip memuat proyek/a.txt" "$isi_zip" "proyek/a.txt"
memuat "zip memuat proyek/sub/b.txt" "$isi_zip" "proyek/sub/b.txt"
sama "zip tidak meninggalkan sampah di TMPDIR" "0" "$(find "$TMPDIR" -maxdepth 1 -name 'dtp.*' | wc -l | tr -d ' ')"

# Tanpa zip -> tar.gz (kotak peralatan tanpa zip)
KOTAK="$WORK/kotak"
mkdir -p "$KOTAK"
for alat in bash sh cp tr awk wc readlink dirname basename mktemp tar gzip grep cat rm head sleep find python3 sed mkdir; do
    p="$(command -v "$alat")" && ln -sf "$p" "$KOTAK/$alat"
done
for t in dtp termux-open termux-open-url am termux-setup-storage ttyd; do ln -sf "$BIN/$t" "$KOTAK/$t"; done
rm -f "$WORK/Download/proyek"*
PATH="$KOTAK" dtp download "$WORK/data/proyek" >/dev/null
ada_berkas "tanpa zip: proyek.tar.gz dibuat" "$WORK/Download/proyek.tar.gz"
isi_tar="$(tar -tzf "$WORK/Download/proyek.tar.gz" | sort | tr '\n' ' ')"
memuat "tar.gz memuat proyek/sub/b.txt" "$isi_tar" "proyek/sub/b.txt"

# Folder tidak boleh "/"
rc=0; dtp download / >/dev/null 2>&1 || rc=$?
sama "folder root ditolak" "1" "$rc"

# Tidak ada: sebagian gagal tidak menghentikan yang lain
rm -f "$WORK/Download"/*
rc=0; dtp download "$WORK/data/tidak-ada" "$WORK/data/laporan.pdf" >/dev/null 2>&1 || rc=$?
sama "sebagian gagal: status 1" "1" "$rc"
ada_berkas "sebagian gagal: berkas yang ada tetap tersimpan" "$WORK/Download/laporan.pdf"

# Bagikan
log_bersih
dtp download "$WORK/data/catatan.txt" --bagikan >/dev/null
memuat "--bagikan: termux-open --send ke berkas hasil" "$(log_isi)" "termux-open --send $WORK/Download/catatan.txt"

# Pemindaian media (upaya terbaik) dilakukan lewat am
memuat "salinan memicu MEDIA_SCANNER (upaya terbaik)" "$(log_isi)" "android.intent.action.MEDIA_SCANNER_SCAN_FILE"

# Folder Download tidak bisa ditulis -> minta izin
log_bersih
rc=0; err="$(DTP_UNDUH_DIR="$WORK/tidak-ada" dtp download "$WORK/data/laporan.pdf" 2>&1 >/dev/null)" || rc=$?
sama "tanpa folder Download: status 2" "2" "$rc"
memuat "tanpa folder Download: pesan izin" "$err" "izin penyimpanan"
memuat "tanpa folder Download: termux-setup-storage dipanggil" "$(log_isi)" "termux-setup-storage"

# Unduh dari tautan
mkdir -p "$WORK/web"
printf 'isi-biner-123' >"$WORK/web/data.bin"
printf 'beranda' >"$WORK/web/index.html"
WPORT="$(port_bebas)"
mulai_server "$WORK/web" "$WPORT"
cek "server unduhan siap" $?
rm -f "$WORK/Download"/*
dtp download "http://127.0.0.1:$WPORT/data.bin" >/dev/null 2>&1
sama "unduh tautan: isi benar" "isi-biner-123" "$(cat "$WORK/Download/data.bin")"
dtp download "http://127.0.0.1:$WPORT/data.bin?x=1&y=2" >/dev/null 2>&1
sama "unduh tautan berquery: bentrok -> (1)" "isi-biner-123" "$(cat "$WORK/Download/data (1).bin")"
dtp download "http://127.0.0.1:$WPORT/" >/dev/null 2>&1
sama "unduh tautan berakhiran /: bernama unduhan" "beranda" "$(cat "$WORK/Download/unduhan")"
rc=0; dtp download "http://127.0.0.1:$WPORT/tidak-ada.bin" >/dev/null 2>&1 || rc=$?
sama "unduh 404: status 1" "1" "$rc"
sama "unduh 404: tidak ada berkas baru" "0" "$(find "$WORK/Download" -name 'tidak-ada*' | wc -l | tr -d ' ')"
rc=0; destian-download "$WORK/data/catatan.txt" >/dev/null || rc=$?
sama "alias destian-download jalan" "0" "$rc"

# ------------------------------------------------------------------- 6. web
echo "== Terminal web"
hidup
# Tanpa ttyd dan tanpa terminal
mv "$BIN/ttyd" "$BIN/ttyd.dis"
rc=0; err="$(tanpa_tty dtp web 2>&1 >/dev/null)" || rc=$?
sama "tanpa ttyd & tanpa tty: status 1" "1" "$rc"
memuat "tanpa ttyd: pesan memuat 'pkg install ttyd'" "$err" "pkg install ttyd"
mv "$BIN/ttyd.dis" "$BIN/ttyd"

rc=0; dtp web --port 80 >/dev/null 2>&1 || rc=$?
sama "web menolak port < 1024" "2" "$rc"
rc=0; dtp web --port abc >/dev/null 2>&1 || rc=$?
sama "web menolak port bukan angka" "2" "$rc"
rc=0; dtp web --port >/dev/null 2>&1 || rc=$?
sama "web --port tanpa nilai" "2" "$rc"

TPORT="$(port_bebas)"
log_bersih
rc=0; out="$(dtp web --port "$TPORT" --latar)" || rc=$?
sama "web --latar: status 0" "0" "$rc"
memuat "web: menampilkan alamat" "$out" "http://127.0.0.1:$TPORT/"
memuat "web: menampilkan pengguna dtp" "$out" "Pengguna : dtp"
sandi="$(printf '%s\n' "$out" | sed -n 's/^  Sandi    : //p')"
sama "web: sandi 12 karakter alfanumerik" "12" "${#sandi}"
case "$sandi" in
    *[!A-Za-z0-9]*) cek "web: sandi hanya huruf/angka" 1 ;;
    *) cek "web: sandi hanya huruf/angka" 0 ;;
esac
sama "web: log tiruan = satu baris per pemanggilan ttyd" "1" "$(grep -c '^ttyd ' "$LOG")"
memuat "web: ttyd dipanggil writable (-W)" "$(log_isi)" "ttyd -p $TPORT -W -c dtp:$sandi -i 127.0.0.1 $BIN/bash -l"
memuat "web: browser dibuka ke alamat" "$(log_isi)" "termux-open-url http://127.0.0.1:$TPORT/"
ada_isi "web: berkas PID ada" "$PFX/tmp/dtp-web.pid"
rc=0; err="$(dtp web --port "$TPORT" --latar 2>&1 >/dev/null)" || rc=$?
sama "web: jalan dua kali ditolak" "1" "$rc"
memuat "web: pesan 'sudah berjalan'" "$err" "sudah berjalan"
rc=0; dtp web stop >/dev/null || rc=$?
sama "web stop: status 0" "0" "$rc"
sleep 0.5
tidak_ada "web stop: berkas PID dihapus" "$PFX/tmp/dtp-web.pid"
rc=0; ( exec 3<>"/dev/tcp/127.0.0.1/$TPORT" ) 2>/dev/null || rc=$?
if [ "$rc" -ne 0 ]; then cek "web stop: port tertutup lagi" 0; else cek "web stop: port tertutup lagi" 1; fi
memuat "web stop kedua kali: aman" "$(dtp web stop)" "Tidak ada terminal web"

# --lan: tanpa -i
TPORT="$(port_bebas)"
log_bersih
out="$(dtp web --port "$TPORT" --latar --lan)"
tidak_memuat "web --lan: tanpa -i 127.0.0.1" "$(log_isi)" "-i 127.0.0.1"
memuat "web --lan: peringatan HTTP polos" "$out" "HTTP polos"
dtp web stop >/dev/null
sleep 0.3

# Sakelar mati + tanpa tty: server tetap jalan, tautan tidak dibuka otomatis
mati
TPORT="$(port_bebas)"
log_bersih
rc=0; tanpa_tty dtp web --port "$TPORT" --latar >/dev/null 2>&1 || rc=$?
sama "web (sakelar mati): server tetap jalan" "0" "$rc"
tidak_memuat "web (sakelar mati): browser tidak dibuka" "$(log_isi)" "termux-open-url"
dtp web stop >/dev/null
sleep 0.3
hidup

# Port sudah dipakai
PAKAI="$(port_bebas)"
mulai_server "$WORK/data" "$PAKAI"
rc=0; err="$(dtp web --port "$PAKAI" --latar 2>&1 >/dev/null)" || rc=$?
sama "web: port terpakai ditolak" "1" "$rc"
memuat "web: pesan port terpakai" "$err" "sudah dipakai"

# ttyd yang langsung mati
mv "$BIN/ttyd" "$BIN/ttyd.dis"
printf '#!/bin/sh\necho "gagal bind interface" >&2\nexit 3\n' >"$BIN/ttyd"
chmod +x "$BIN/ttyd"
rc=0; err="$(dtp web --port "$(port_bebas)" --latar 2>&1 >/dev/null)" || rc=$?
sama "ttyd mati cepat: status 1" "1" "$rc"
memuat "ttyd mati cepat: log ditampilkan" "$err" "gagal bind interface"
memuat "ttyd mati cepat: saran DTP_WEB_IFACE" "$err" "DTP_WEB_IFACE=lo"
tidak_ada "ttyd mati cepat: PID tidak ditinggal" "$PFX/tmp/dtp-web.pid"
mv "$BIN/ttyd.dis" "$BIN/ttyd"

# DTP_WEB_IFACE
TPORT="$(port_bebas)"
log_bersih
DTP_WEB_IFACE=lo dtp web --port "$TPORT" --latar >/dev/null
memuat "DTP_WEB_IFACE=lo dipakai sebagai -i" "$(log_isi)" "-i lo"
dtp web stop >/dev/null
sleep 0.3

# stop tidak membunuh proses lain yang memakai PID tercatat
sleep 30 &
LAIN=$!
SERVERS+=("$LAIN")
printf '%s\n' "$LAIN" >"$PFX/tmp/dtp-web.pid"
memuat "stop: PID milik proses lain tidak dibunuh" "$(dtp web stop)" "bukan ttyd"
proses_hidup "stop: proses lain masih hidup" "$LAIN"
kill "$LAIN" 2>/dev/null || true

# Mode latar depan: SIGTERM ke skrip menghentikan ttyd
TPORT="$(port_bebas)"
dtp web --port "$TPORT" >"$WORK/depan.out" 2>&1 &
DEPAN=$!
i=0
while [ "$i" -lt 50 ] && ! grep -q "Tekan Ctrl+C" "$WORK/depan.out" 2>/dev/null; do
    sleep 0.2
    i=$((i + 1))
done
PID_TTYD="$(cat "$PFX/tmp/dtp-web.pid" 2>/dev/null || echo 0)"
proses_hidup "latar depan: ttyd berjalan" "$PID_TTYD"
kill -TERM "$DEPAN"
wait "$DEPAN" || true
sleep 0.3
proses_mati "latar depan: ttyd ikut berhenti" "$PID_TTYD"
memuat "latar depan: pesan dihentikan" "$(cat "$WORK/depan.out")" "Terminal web dihentikan."
tidak_ada "latar depan: berkas PID dihapus" "$PFX/tmp/dtp-web.pid"
rc=0; destian-web --help >/dev/null || rc=$?
sama "alias destian-web --help" "0" "$rc"

# ------------------------------------------------------------ 7. profile.d
echo "== profile.d (BROWSER)"
pasang dtp_profile.sh profile-uji.sh
PROFIL="$BIN/profile-uji.sh"
hidup
sama "sakelar AKTIF: BROWSER=destian-open" "destian-open" "$(env -u BROWSER sh -c ". '$PROFIL'; printf %s \"\${BROWSER:-}\"")"
mati
sama "sakelar MATI: BROWSER tidak diatur" "" "$(env -u BROWSER sh -c ". '$PROFIL'; printf %s \"\${BROWSER:-}\"")"
hidup
sama "BROWSER buatan sendiri tidak ditimpa" "firefox" "$(BROWSER=firefox sh -c ". '$PROFIL'; printf %s \"\${BROWSER:-}\"")"
mv "$BIN/destian-open" "$BIN/destian-open.dis"
sama "tanpa destian-open: BROWSER tidak diatur" "" "$(env -u BROWSER sh -c ". '$PROFIL'; printf %s \"\${BROWSER:-}\"")"
mv "$BIN/destian-open.dis" "$BIN/destian-open"
rm -f "$KONF"
sama "tanpa berkas konfigurasi: BROWSER tidak diatur" "" "$(env -u BROWSER sh -c ". '$PROFIL'; printf %s \"\${BROWSER:-}\"")"
if command -v dash >/dev/null 2>&1; then
    hidup
    sama "dash: profil jalan" "destian-open" "$(env -u BROWSER dash -c ". '$PROFIL'; printf %s \"\${BROWSER:-}\"")"
fi

echo
echo "TOTAL lulus=$LULUS gagal=$GAGAL"
[ "$GAGAL" -eq 0 ]
