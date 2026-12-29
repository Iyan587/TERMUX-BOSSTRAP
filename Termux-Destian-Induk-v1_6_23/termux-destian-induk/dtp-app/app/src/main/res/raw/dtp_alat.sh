#!@PREFIX@/bin/bash
# dtp - Alat Web TERMUX DTP (v1.5.0).
# Buka tautan, unduh berkas ke folder Download HP, pratinjau port, dan terminal web.
# Dipasang otomatis oleh aplikasi dan ditimpa lagi saat aplikasi dibuka: jangan diedit di sini.
# Pemakaian: dtp bantuan
#
# "@PREFIX@" diganti aplikasi dengan prefix Termux saat memasang berkas ini.

PREFIX="${PREFIX:-@PREFIX@}"
VERSI_ALAT="1.5.0"
# Sakelar dari Pengaturan -> Alat Web ditulis aplikasi ke berkas ini (DTP_KONF hanya untuk pengujian).
KONF="${DTP_KONF:-$PREFIX/etc/destian/alat-web.conf}"
DIR_RUN="${DTP_RUN:-${TMPDIR:-$PREFIX/tmp}}"
BERKAS_PID="$DIR_RUN/dtp-web.pid"
BERKAS_LOG="$DIR_RUN/dtp-web.log"

TMP=""
bersihkan() { [ -n "$TMP" ] && rm -rf "$TMP"; }
trap bersihkan EXIT

pesan() { printf '%s\n' "$*"; }
galat() { printf 'dtp: %s\n' "$*" >&2; }

# ---------------------------------------------------------------- bantuan

bantuan() {
    cat <<EOF
Alat Web TERMUX DTP $VERSI_ALAT

  dtp open <tautan|berkas>      Buka tautan di browser HP (berkas: di aplikasi pemirsa)
  dtp download <berkas|folder|tautan> [--bagikan]
                                Simpan ke folder Download HP (folder dijadikan .zip)
  dtp preview <port> [/jalur]   Buka http://127.0.0.1:PORT di browser (seperti Web Preview)
  dtp web [--port N] [--lan] [--latar]
                                Terminal web di browser (butuh paket ttyd); dtp web stop
  dtp bantuan                   Bantuan ini

Singkatan: destian-open, destian-download, destian-preview, destian-web.

EOF
    if buka_langsung; then
        pesan "Buka tautan langsung: AKTIF (Pengaturan -> Alat Web)."
    else
        pesan "Buka tautan langsung: MATI. Tautan ditampilkan dan Anda ditanya dulu."
        pesan "Aktifkan di Pengaturan -> Alat Web -> Buka tautan langsung."
    fi
}

# ------------------------------------------------------- bantu: sakelar, tanya

buka_langsung() {
    [ -r "$KONF" ] && grep -qx 'BUKA_LANGSUNG=1' "$KONF" 2>/dev/null
}

# Ada terminal untuk bertanya? (bukan hanya stdin: BROWSER dipanggil alat lain dengan stdin dialihkan)
punya_tty() {
    { : </dev/tty; } 2>/dev/null
}

# tanya "pertanyaan" -> status 0 bila dijawab y/ya. Tanpa terminal: selalu "tidak".
tanya() {
    punya_tty || return 1
    printf '%s [y/N] ' "$1" >/dev/tty
    read -r jawab </dev/tty || return 1
    case "$jawab" in
        y|Y|ya|Ya|YA) return 0 ;;
        *) return 1 ;;
    esac
}

# --------------------------------------------------------------- buka tautan

# Ubah masukan menjadi URL http(s). Gagal (status 1) bila bukan tautan.
normalisasi_url() {
    case "$1" in
        ''|*[[:space:]]*|*[[:cntrl:]]*) return 1 ;;
        http://*|https://*) printf '%s\n' "$1"; return 0 ;;
        localhost|localhost:*|localhost/*|127.0.0.1|127.0.0.1:*|127.0.0.1/*)
            printf 'http://%s\n' "$1"; return 0 ;;
    esac
    if printf '%s\n' "$1" | grep -Eq '^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?\.[A-Za-z]{2,}(:[0-9]{1,5})?(/.*)?$'; then
        printf 'https://%s\n' "$1"
        return 0
    fi
    return 1
}

jalankan_buka_url() {
    if command -v termux-open-url >/dev/null 2>&1; then
        termux-open-url "$1"
    elif command -v am >/dev/null 2>&1; then
        am start --user 0 -a android.intent.action.VIEW -d "$1" >/dev/null
    else
        return 127
    fi
}

# buka_tautan URL: patuhi sakelar "Buka tautan langsung".
buka_tautan() {
    url="$1"
    if buka_langsung; then
        :
    elif punya_tty; then
        printf 'Tautan: %s\n' "$url" >/dev/tty
        if ! tanya "Buka di browser?"; then
            pesan "Tidak dibuka."
            return 1
        fi
    else
        galat "tautan tidak dibuka karena Buka tautan langsung masih mati (Pengaturan -> Alat Web): $url"
        return 1
    fi

    if jalankan_buka_url "$url"; then
        pesan "Dibuka di browser: $url"
        return 0
    fi
    galat "gagal membuka browser. Tautan: $url"
    return 1
}

perintah_open() {
    case "${1:-}" in
        ''|-h|--help)
            pesan "Pemakaian: dtp open <tautan|berkas>"
            pesan "Contoh: dtp open https://example.com   |   dtp open laporan.pdf   |   dtp open localhost:8080"
            [ -n "${1:-}" ] && return 0
            return 2
            ;;
    esac
    [ "$#" -eq 1 ] || { galat "beri satu tautan atau berkas saja"; return 2; }

    target="$1"
    case "$target" in
        http://*|https://*)
            buka_tautan "$target"
            return $?
            ;;
    esac

    if [ -d "$target" ]; then
        galat "'$target' adalah folder. Untuk mengambilnya ke HP: dtp download '$target'"
        return 2
    fi
    if [ -f "$target" ]; then
        mutlak="$(readlink -f -- "$target" 2>/dev/null)"
        [ -n "$mutlak" ] || { galat "tidak bisa membaca jalur '$target'"; return 1; }
        if ! command -v termux-open >/dev/null 2>&1; then
            galat "termux-open tidak ditemukan (paket termux-tools)."
            return 127
        fi
        termux-open "$mutlak" && pesan "Dibuka: $mutlak"
        return $?
    fi

    if url="$(normalisasi_url "$target")"; then
        buka_tautan "$url"
        return $?
    fi
    galat "'$target' bukan tautan dan bukan berkas yang ada."
    return 2
}

# ---------------------------------------------------------------- pratinjau

port_terbuka() {
    ( exec 3<>"/dev/tcp/127.0.0.1/$1" ) 2>/dev/null
}

port_valid() {
    case "$1" in
        ''|*[!0-9]*) return 1 ;;
    esac
    [ "$1" -ge 1 ] && [ "$1" -le 65535 ]
}

perintah_preview() {
    case "${1:-}" in
        ''|-h|--help)
            pesan "Pemakaian: dtp preview <port> [/jalur]"
            pesan "Contoh: dtp preview 8080   |   dtp preview 3000 /admin"
            pesan "Jalankan servernya dulu, mis.: python -m http.server 8080"
            [ -n "${1:-}" ] && return 0
            return 2
            ;;
    esac
    port="$1"
    jalur="${2:-/}"
    port_valid "$port" || { galat "port harus angka 1-65535: $port"; return 2; }
    case "$jalur" in
        /*) ;;
        *) jalur="/$jalur" ;;
    esac
    case "$jalur" in
        *[[:space:]]*|*[[:cntrl:]]*) galat "jalur tidak boleh berisi spasi"; return 2 ;;
    esac

    if ! port_terbuka "$port"; then
        galat "belum ada server yang mendengarkan di port $port."
        galat "Jalankan dulu servernya, mis.: python -m http.server $port"
        return 1
    fi
    buka_tautan "http://127.0.0.1:$port$jalur"
}

# ------------------------------------------------------------------- unduh

ukuran() {
    awk -v b="$1" 'BEGIN {
        if (b >= 1073741824) printf "%.1f GB", b / 1073741824;
        else if (b >= 1048576) printf "%.1f MB", b / 1048576;
        else if (b >= 1024) printf "%.1f KB", b / 1024;
        else printf "%d B", b
    }'
}

bytes_berkas() {
    wc -c <"$1" | tr -d ' '
}

# Folder Download HP yang bisa ditulis. DTP_UNDUH_DIR menimpa (dipakai pengujian).
folder_unduhan() {
    if [ -n "${DTP_UNDUH_DIR:-}" ]; then
        [ -d "$DTP_UNDUH_DIR" ] && [ -w "$DTP_UNDUH_DIR" ] || return 1
        printf '%s\n' "$DTP_UNDUH_DIR"
        return 0
    fi
    for d in "$HOME/storage/downloads" /storage/emulated/0/Download /sdcard/Download; do
        if [ -d "$d" ] && [ -w "$d" ]; then
            printf '%s\n' "$d"
            return 0
        fi
    done
    return 1
}

# Karakter yang ditolak penyimpanan Android pada nama berkas diganti "_".
nama_aman() {
    printf '%s' "$1" | tr ':*?"<>|\\' '_'
}

# nama_bebas FOLDER NAMA -> cetak nama yang belum dipakai ("a.txt" -> "a (1).txt").
nama_bebas() {
    folder="$1"
    nama="$2"
    if [ ! -e "$folder/$nama" ]; then
        printf '%s\n' "$nama"
        return 0
    fi
    dasar="$nama"
    ekstensi=""
    case "$nama" in
        *.tar.gz)
            dasar="${nama%.tar.gz}"
            ekstensi=".tar.gz"
            ;;
        *.*)
            if [ -n "${nama%.*}" ]; then
                dasar="${nama%.*}"
                ekstensi=".${nama##*.}"
            fi
            ;;
    esac
    i=1
    while [ -e "$folder/$dasar ($i)$ekstensi" ]; do
        i=$((i + 1))
    done
    printf '%s\n' "$dasar ($i)$ekstensi"
}

# simpan_berkas SUMBER NAMA_ASLI FOLDER -> salin, verifikasi ukuran, cetak hasil. Status 1 bila gagal.
simpan_berkas() {
    sumber="$1"
    nama="$(nama_aman "$2")"
    folder="$3"
    [ -n "$nama" ] || nama="berkas"
    nama="$(nama_bebas "$folder" "$nama")"
    tujuan="$folder/$nama"

    if ! cp -- "$sumber" "$tujuan" 2>/dev/null; then
        galat "gagal menyalin ke $tujuan"
        return 1
    fi
    if [ "$(bytes_berkas "$sumber")" != "$(bytes_berkas "$tujuan")" ]; then
        galat "ukuran hasil salinan tidak sama dengan sumber: $tujuan"
        rm -f -- "$tujuan"
        return 1
    fi
    # Upaya terbaik agar muncul di aplikasi Download/Galeri; diam bila tidak didukung.
    if command -v am >/dev/null 2>&1; then
        am broadcast --user 0 -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d "file://$tujuan" >/dev/null 2>&1 || true
    fi
    HASIL_TERAKHIR="$tujuan"
    pesan "[OK] $nama ($(ukuran "$(bytes_berkas "$tujuan")")) -> $(readlink -f -- "$tujuan" 2>/dev/null || printf '%s' "$tujuan")"
    return 0
}

buat_arsip() {
    # buat_arsip FOLDER_SUMBER -> cetak jalur arsip di $TMP. Status 1 bila gagal.
    sumber="$1"
    induk="$(dirname -- "$sumber")"
    dasar="$(basename -- "$sumber")"
    if command -v zip >/dev/null 2>&1; then
        ( cd -- "$induk" && zip -qr "$TMP/$dasar.zip" "./$dasar" ) || return 1
        printf '%s\n' "$TMP/$dasar.zip"
    else
        tar -czf "$TMP/$dasar.tar.gz" -C "$induk" -- "$dasar" || return 1
        printf '%s\n' "$TMP/$dasar.tar.gz"
    fi
}

unduh_url() {
    # unduh_url URL -> cetak jalur berkas yang terunduh di $TMP.
    url="$1"
    command -v curl >/dev/null 2>&1 || { galat "curl belum terpasang: pkg install curl"; return 1; }
    mkdir -p -- "$TMP/url"
    nama_url="${url%%[?#]*}"
    nama_url="${nama_url##*/}"
    if [ -n "$nama_url" ]; then
        ( cd -- "$TMP/url" && curl -fL --retry 2 -# -OJ "$url" ) || { galat "gagal mengunduh: $url"; return 1; }
    else
        ( cd -- "$TMP/url" && curl -fL --retry 2 -# -o unduhan "$url" ) || { galat "gagal mengunduh: $url"; return 1; }
    fi
    for f in "$TMP/url"/*; do
        if [ -f "$f" ]; then
            printf '%s\n' "$f"
            return 0
        fi
    done
    galat "tidak ada berkas hasil unduhan: $url"
    return 1
}

perintah_download() {
    bagikan=0
    itens=()
    while [ "$#" -gt 0 ]; do
        case "$1" in
            -h|--help)
                pesan "Pemakaian: dtp download <berkas|folder|tautan>... [--bagikan]"
                pesan "Berkas disalin ke folder Download HP. Folder dijadikan .zip dulu."
                pesan "Tautan http(s) diunduh lalu disimpan ke folder Download HP."
                pesan "--bagikan membuka menu bagikan Android untuk hasil terakhir."
                return 0
                ;;
            -b|--bagikan) bagikan=1 ;;
            --)
                shift
                itens+=("$@")
                break
                ;;
            -*) galat "opsi tidak dikenal: $1"; return 2 ;;
            *) itens+=("$1") ;;
        esac
        shift
    done
    [ "${#itens[@]}" -gt 0 ] || { galat "beri berkas, folder, atau tautan. Contoh: dtp download laporan.pdf"; return 2; }

    folder="$(folder_unduhan)" || {
        galat "folder Download HP belum bisa ditulis (izin penyimpanan belum diberikan)."
        if command -v termux-setup-storage >/dev/null 2>&1; then
            galat "Menjalankan termux-setup-storage: pilih Izinkan, lalu ulangi perintah ini."
            termux-setup-storage
        else
            galat "Jalankan termux-setup-storage lalu ulangi perintah ini."
        fi
        return 2
    }

    TMP="$(mktemp -d "${TMPDIR:-$PREFIX/tmp}/dtp.XXXXXX")" || { galat "gagal membuat folder sementara"; return 1; }

    gagal=0
    HASIL_TERAKHIR=""
    for item in "${itens[@]}"; do
        case "$item" in
            http://*|https://*)
                if berkas="$(unduh_url "$item")"; then
                    simpan_berkas "$berkas" "$(basename -- "$berkas")" "$folder" || gagal=$((gagal + 1))
                    rm -f -- "$berkas"
                else
                    gagal=$((gagal + 1))
                fi
                ;;
            *)
                if [ -d "$item" ]; then
                    mutlak="$(cd -- "$item" 2>/dev/null && pwd -P)"
                    if [ -z "$mutlak" ] || [ "$mutlak" = "/" ]; then
                        galat "folder tidak bisa dipakai: $item"
                        gagal=$((gagal + 1))
                        continue
                    fi
                    if arsip="$(buat_arsip "$mutlak")"; then
                        simpan_berkas "$arsip" "$(basename -- "$arsip")" "$folder" || gagal=$((gagal + 1))
                        rm -f -- "$arsip"
                    else
                        galat "gagal membuat arsip dari: $item"
                        gagal=$((gagal + 1))
                    fi
                elif [ -f "$item" ]; then
                    simpan_berkas "$item" "$(basename -- "$item")" "$folder" || gagal=$((gagal + 1))
                else
                    galat "tidak ditemukan: $item"
                    gagal=$((gagal + 1))
                fi
                ;;
        esac
    done

    if [ "$bagikan" -eq 1 ] && [ -n "$HASIL_TERAKHIR" ]; then
        if command -v termux-open >/dev/null 2>&1; then
            termux-open --send "$HASIL_TERAKHIR" || galat "gagal membuka menu bagikan"
        else
            galat "termux-open tidak ditemukan (paket termux-tools)."
        fi
    fi

    [ "$gagal" -eq 0 ]
}

# -------------------------------------------------------------- terminal web

berhenti_web() {
    if [ ! -r "$BERKAS_PID" ]; then
        pesan "Tidak ada terminal web dari dtp web yang tercatat berjalan."
        return 0
    fi
    pid="$(cat "$BERKAS_PID" 2>/dev/null)"
    case "$pid" in
        ''|*[!0-9]*) rm -f "$BERKAS_PID"; pesan "Catatan PID rusak; dihapus."; return 0 ;;
    esac
    if ! kill -0 "$pid" 2>/dev/null; then
        rm -f "$BERKAS_PID"
        pesan "Terminal web sudah tidak berjalan."
        return 0
    fi
    # Jangan membunuh proses lain yang kebetulan memakai PID yang sama.
    if ! tr '\0' ' ' <"/proc/$pid/cmdline" 2>/dev/null | grep -q 'ttyd'; then
        rm -f "$BERKAS_PID"
        pesan "PID $pid bukan ttyd lagi; catatan dihapus, tidak ada yang dihentikan."
        return 0
    fi
    kill "$pid" 2>/dev/null
    rm -f "$BERKAS_PID"
    pesan "Terminal web dihentikan (PID $pid)."
}

alamat_lan() {
    {
        ip -4 -o addr show 2>/dev/null | awk '{ split($4, a, "/"); print a[1] }'
        ifconfig 2>/dev/null | awk '/inet / { print $2 }'
    } | grep -v '^127\.' | sort -u | head -n 3
}

perintah_web() {
    port=7681
    lan=0
    latar=0
    while [ "$#" -gt 0 ]; do
        case "$1" in
            stop) berhenti_web; return $? ;;
            -p|--port)
                [ "$#" -gt 1 ] || { galat "--port butuh angka"; return 2; }
                port="$2"
                shift
                ;;
            --lan) lan=1 ;;
            --latar) latar=1 ;;
            -h|--help)
                pesan "Pemakaian: dtp web [--port N] [--lan] [--latar]   |   dtp web stop"
                pesan "Menjalankan terminal di browser lewat ttyd (pkg install ttyd)."
                pesan "Bawaan: port 7681, hanya bisa dibuka dari HP ini (127.0.0.1), sandi acak tiap dijalankan."
                pesan "--lan   buka untuk perangkat lain di jaringan yang sama (HTTP polos: pakai hanya di jaringan tepercaya)"
                pesan "--latar jalan di latar belakang; hentikan dengan: dtp web stop"
                return 0
                ;;
            *) galat "opsi tidak dikenal: $1"; return 2 ;;
        esac
        shift
    done
    port_valid "$port" && [ "$port" -ge 1024 ] || { galat "port harus angka 1024-65535: $port"; return 2; }

    if ! command -v ttyd >/dev/null 2>&1; then
        galat "ttyd (server terminal web) belum terpasang."
        if tanya "Pasang sekarang dengan 'pkg install ttyd'?"; then
            pkg install -y ttyd || { galat "gagal memasang ttyd"; return 1; }
            command -v ttyd >/dev/null 2>&1 || { galat "ttyd masih tidak ditemukan setelah pemasangan"; return 1; }
        else
            galat "Pasang sendiri: pkg install ttyd"
            return 1
        fi
    fi

    mkdir -p -- "$DIR_RUN" 2>/dev/null
    if [ -r "$BERKAS_PID" ]; then
        lama="$(cat "$BERKAS_PID" 2>/dev/null)"
        case "$lama" in
            ''|*[!0-9]*) ;;
            *)
                if kill -0 "$lama" 2>/dev/null; then
                    galat "terminal web sudah berjalan (PID $lama). Hentikan dulu: dtp web stop"
                    return 1
                fi
                ;;
        esac
    fi
    if port_terbuka "$port"; then
        galat "port $port sudah dipakai. Pilih port lain: dtp web --port 7682"
        return 1
    fi

    sandi="$(head -c 24 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 12)"
    [ -n "$sandi" ] || { galat "gagal membuat sandi acak"; return 1; }

    set -- ttyd -p "$port" -W -c "dtp:$sandi"
    if [ "$lan" -eq 0 ]; then
        set -- "$@" -i "${DTP_WEB_IFACE:-127.0.0.1}"
    fi
    set -- "$@" "${SHELL:-bash}" -l

    if [ "$latar" -eq 1 ]; then
        nohup "$@" >"$BERKAS_LOG" 2>&1 &
    else
        "$@" >"$BERKAS_LOG" 2>&1 &
    fi
    pid=$!
    printf '%s\n' "$pid" >"$BERKAS_PID"

    i=0
    siap=0
    while [ "$i" -lt 40 ]; do
        if ! kill -0 "$pid" 2>/dev/null; then
            galat "ttyd berhenti sebelum siap. Log terakhir:"
            tail -n 8 "$BERKAS_LOG" >&2
            galat "Jika pesannya soal interface, coba: DTP_WEB_IFACE=lo dtp web"
            rm -f "$BERKAS_PID"
            return 1
        fi
        if port_terbuka "$port"; then
            siap=1
            break
        fi
        sleep 0.25
        i=$((i + 1))
    done
    if [ "$siap" -ne 1 ]; then
        galat "ttyd belum menerima sambungan di port $port setelah 10 detik."
        kill "$pid" 2>/dev/null
        rm -f "$BERKAS_PID"
        return 1
    fi

    pesan "Terminal web aktif."
    pesan "  Alamat   : http://127.0.0.1:$port/"
    pesan "  Pengguna : dtp"
    pesan "  Sandi    : $sandi"
    if [ "$lan" -eq 1 ]; then
        pesan "  Jaringan : dibuka untuk perangkat lain (HTTP polos, sandi tidak terenkripsi)."
        for alamat in $(alamat_lan); do
            pesan "             http://$alamat:$port/"
        done
    else
        pesan "  Hanya bisa dibuka dari HP ini."
    fi
    buka_tautan "http://127.0.0.1:$port/"

    if [ "$latar" -eq 1 ]; then
        disown "$pid" 2>/dev/null
        pesan "Berjalan di latar belakang (PID $pid). Hentikan: dtp web stop"
        return 0
    fi

    pesan "Tekan Ctrl+C di sini untuk menghentikan."
    trap 'kill "$pid" 2>/dev/null' INT TERM
    wait "$pid"
    trap - INT TERM
    wait "$pid" 2>/dev/null
    rm -f "$BERKAS_PID"
    pesan "Terminal web dihentikan."
}

# ---------------------------------------------------------------- pintu masuk

sub="${1:-bantuan}"
[ "$#" -gt 0 ] && shift
case "$sub" in
    open|buka) perintah_open "$@" ;;
    download|unduh) perintah_download "$@" ;;
    preview|pratinjau) perintah_preview "$@" ;;
    web) perintah_web "$@" ;;
    bantuan|help|-h|--help) bantuan ;;
    versi|--version|-V) pesan "dtp $VERSI_ALAT" ;;
    *)
        galat "perintah tidak dikenal: $sub (coba: dtp bantuan)"
        exit 2
        ;;
esac
