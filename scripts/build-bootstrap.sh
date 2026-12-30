#!/usr/bin/env bash
# Generate a custom Termux bootstrap for com.destian.termux via upstream Docker builder.
set -Eeuo pipefail
IFS=$'\n\t'

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
WORK_DIR="$ROOT_DIR/.work"
UPSTREAM_DIR="$WORK_DIR/termux-packages"
DIST_DIR="$ROOT_DIR/dist"

APP_PACKAGE="${TERMUX_APP_PACKAGE:-com.destian.termux}"
ARCH_INPUT="${TERMUX_ARCHITECTURES:-aarch64}"
PACKAGE_PROFILE="${TERMUX_PACKAGE_PROFILE:-standard}"
CUSTOM_PACKAGES="${TERMUX_EXTRA_PACKAGES:-}"
# 1.6.8: paket WAJIB. Ikut SETIAP build di semua profil (minimal, standard, developer, custom) tanpa diketik di input.
#   paket-wajib-inti.txt : gagal dibangun = build berhenti (tidak pernah dibuang diam-diam).
#   paket-wajib.txt      : gagal dibangun = paket itu (dan yang bergantung padanya) dikeluarkan, build lanjut, dilaporkan.
# TERMUX_MANDATORY_PACKAGES: on = kedua daftar (bawaan), core = hanya daftar inti (build lebih cepat), off = tidak ada
# (hanya untuk uji cepat; bootstrap hasilnya TIDAK lengkap).
MANDATORY_MODE="${TERMUX_MANDATORY_PACKAGES:-on}"
MANDATORY_CORE_FILE="${TERMUX_MANDATORY_CORE_FILE:-$ROOT_DIR/config/paket-wajib-inti.txt}"
MANDATORY_FILE="${TERMUX_MANDATORY_FILE:-$ROOT_DIR/config/paket-wajib.txt}"
ANDROID10="${TERMUX_ANDROID10:-false}"
# Paket khusus repo dibangun oleh scripts/build-apt-repo.sh (daftar lewat TERMUX_REPO_PACKAGES).
# inline = langsung sesudah bootstrap (bawaan); later = pemanggil menjalankannya sendiri belakangan.
REPO_PHASE="${TERMUX_REPO_PHASE:-inline}"
REPO_URL="${TERMUX_DESTIAN_REPO_URL:-}"
if [[ -z "$REPO_URL" && -n "${GITHUB_REPOSITORY:-}" ]]; then
  REPO_OWNER="${GITHUB_REPOSITORY%%/*}"
  REPO_URL="https://${REPO_OWNER,,}.github.io/${GITHUB_REPOSITORY#*/}"
fi
SKIP_UNNEEDED="${TERMUX_SKIP_UNNEEDED_SUBPACKAGES:-true}"
UPSTREAM_REPO="${TERMUX_PACKAGES_REPO:-https://github.com/agnostic-apollo/termux-packages.git}"
UPSTREAM_REF="${TERMUX_PACKAGES_REF:-infra-improvs}"
BUILD_ATTEMPTS="${TERMUX_BUILD_ATTEMPTS:-2}"
RETRY_DELAY="${TERMUX_BUILD_RETRY_DELAY:-180}"
PREFLIGHT_WAIT="${TERMUX_PREFLIGHT_WAIT_SECONDS:-600}"
PREFLIGHT_POLL="${TERMUX_PREFLIGHT_POLL_SECONDS:-30}"
# 1.6.18: mirrors.kernel.org dikeluarkan dari cek awal. Unduhannya kini punya cadangan (lihat
# patch_download_mirror di patch-destian-upstream.py), jadi satu host itu tidak boleh menahan/menghentikan build.
PREFLIGHT_HOSTS="${TERMUX_PREFLIGHT_HOSTS:-https://github.com https://codeberg.org https://git.kernel.org}"
# auto  = pakai image upstream bila NDK-nya cocok dengan source, kalau tidak build image dari Dockerfile source.
# pull  = selalu pakai image upstream apa adanya. local = selalu build image dari Dockerfile source.
BUILDER_IMAGE_MODE="${TERMUX_BUILDER_IMAGE_MODE:-auto}"
# Override checksum arsip source (lihat config/source-checksum-overrides.txt). 'off' menonaktifkan.
OVERRIDES_FILE="${TERMUX_SOURCE_CHECKSUM_OVERRIDES:-$ROOT_DIR/config/source-checksum-overrides.txt}"
APPLIED_OVERRIDES_FILE="$WORK_DIR/checksum-overrides-applied.txt"
# Override URL/versi source paket yang sudah 404 (lihat config/source-url-overrides.txt). 'off' menonaktifkan.
URL_OVERRIDES_FILE="${TERMUX_SOURCE_URL_OVERRIDES:-$ROOT_DIR/config/source-url-overrides.txt}"
APPLIED_URL_OVERRIDES_FILE="$WORK_DIR/url-overrides-applied.txt"
# Mirror cadangan source (lihat config/source-mirrors.txt). 'off' menonaktifkan. Dipakai bila server sumber tidak
# bisa diunduh (timeout/DNS/5xx/404), bukan hanya 404 seperti override URL di atas.
MIRRORS_FILE="${TERMUX_SOURCE_MIRRORS:-$ROOT_DIR/config/source-mirrors.txt}"
APPLIED_MIRRORS_FILE="$WORK_DIR/mirrors-applied.txt"
# Tambalan teks resep (lihat config/recipe-patches.txt), mis. URL docbook-xml yang sudah 404. 'off' menonaktifkan.
RECIPE_PATCHES_FILE="${TERMUX_RECIPE_PATCHES:-$ROOT_DIR/config/recipe-patches.txt}"
APPLIED_RECIPE_PATCHES_FILE="$WORK_DIR/recipe-patches-applied.txt"
# Mode lanjut-saat-error (bawaan hidup): bila sebuah paket gagal dibangun, paket itu dilewati (bila aman) lalu build
# dilanjutkan, bukan berhenti di tengah jalan. Semua yang dilewati dicatat di skipped-packages.txt dan build-info.json.
CONTINUE_ON_ERROR="${TERMUX_CONTINUE_ON_ERROR:-true}"
MAX_SKIPPED="${TERMUX_MAX_SKIPPED_PACKAGES:-20}"
SKIPPED_PACKAGES_FILE="$WORK_DIR/skipped-packages.txt"
# Host yang sumbernya sudah dialihkan ke mirror: tidak perlu ditunggu pulih sebelum percobaan ulang.
MIRRORED_HOSTS=()
MIRROR_APPLIED=false
BUILDER_IMAGE='ghcr.io/termux/package-builder:latest'
BUILDER_IMAGE_SOURCE='pulled'
IMAGE_BUILD_ATTEMPTS=4
IMAGE_BUILT_LOCALLY=false
# Build hanya diulang bila bagian akhir log memuat salah satu pola kegagalan jaringan ini.
NETWORK_FAILURE_PATTERN='Failed to download|Could not resolve host|Failed to connect|Connection timed out|Connection reset by peer|Operation timed out|Temporary failure in name resolution|TLS connect error|SSL_ERROR_SYSCALL'

usage() {
  cat <<'HELP'
Termux Destian Bootstrap Generator

Environment variables:
  TERMUX_APP_PACKAGE                  Default: com.destian.termux
  TERMUX_ARCHITECTURES                aarch64|arm|i686|x86_64|all
  TERMUX_PACKAGE_PROFILE              minimal|standard|developer|custom
  TERMUX_EXTRA_PACKAGES               Comma-separated packages (added on top of any profile AND the mandatory lists)
  TERMUX_MANDATORY_PACKAGES           on|core|off; default on. on = config/paket-wajib-inti.txt dan
                                      config/paket-wajib.txt SELALU ikut build (semua profil). Inti gagal = build
                                      berhenti; sisanya gagal = dikeluarkan dan dilaporkan. core = hanya daftar inti
                                      (build jauh lebih cepat). off = tanpa paket wajib (uji cepat; tidak lengkap)
  TERMUX_ANDROID10                    harus false (true = format apk, tanpa apt/dpkg)
  TERMUX_DESTIAN_REPO_URL             URL repo apt; default GitHub Pages repository ini
  TERMUX_REPO_PACKAGES                paket tambahan khusus repo (dipisah spasi)
  TERMUX_REPO_PHASE                   inline|later; later = lewati repo, jalankan scripts/build-apt-repo.sh sendiri
  TERMUX_SKIP_UNNEEDED_SUBPACKAGES    true|false; default true
  TERMUX_PACKAGES_REPO                Upstream git URL
  TERMUX_PACKAGES_REF                 Upstream branch or tag
  TERMUX_BUILD_ATTEMPTS               1-5; default 2. Retries only after network/download failures
  TERMUX_BUILD_RETRY_DELAY            0-3600 seconds to wait before a retry; default 180
  TERMUX_CONTINUE_ON_ERROR            true|false; default true. Paket yang gagal dilewati (bila aman) dan build
                                      lanjut, tidak berhenti di tengah jalan. Daftar: skipped-packages.txt
  TERMUX_MAX_SKIPPED_PACKAGES         0-50; batas paket yang boleh dilewati per build; default 20
  TERMUX_RECIPE_PATCHES               Path berkas tambalan resep, atau 'off'. Default: config/recipe-patches.txt
  TERMUX_PREFLIGHT_WAIT_SECONDS       0-3600; max wait for source hosts to be reachable; default 600; 0 disables
  TERMUX_PREFLIGHT_POLL_SECONDS       1-300; seconds between reachability checks; default 30
  TERMUX_PREFLIGHT_HOSTS              Space-separated https URLs checked before building (default: github.com,
                                      codeberg.org, git.kernel.org, mirrors.kernel.org). Hosts that appear in a
                                      failed download are added automatically before a retry
  TERMUX_BUILDER_IMAGE_MODE           auto|pull|local; default auto. Matches the Docker builder image to the
                                      NDK expected by the upstream source (builds the image locally if needed)
  TERMUX_SOURCE_CHECKSUM_OVERRIDES    Path to a checksum-override list, or 'off'. Default:
                                      config/source-checksum-overrides.txt (fixes source archives that the host
                                      regenerated, e.g. codeberg.org, only after the new archive is verified)
  TERMUX_SOURCE_URL_OVERRIDES         Path to a source-URL override list, or 'off'. Default:
                                      config/source-url-overrides.txt (replaces a package source that now returns
                                      HTTP 404/410, only after the replacement archive matches its pinned sha256)
  TERMUX_SOURCE_MIRRORS               Path to a source-mirror list, or 'off'. Default: config/source-mirrors.txt
                                      (points a package source at a mirror when its server is unreachable or dead,
                                      only after the mirror archive matches the sha256 already in the recipe)

Options:
  --validate-only    Validate all settings without cloning or building.
  --help             Show this help.

Examples:
  TERMUX_ARCHITECTURES=aarch64 bash scripts/build-bootstrap.sh
  TERMUX_PACKAGE_PROFILE=custom TERMUX_EXTRA_PACKAGES=7zip,git,python bash scripts/build-bootstrap.sh
HELP
}

VALIDATE_ONLY=false
case "${1:-}" in
  --validate-only) VALIDATE_ONLY=true ;;
  --help|-h) usage; exit 0 ;;
  '') ;;
  *) echo "[ERROR] Opsi tidak dikenal: $1" >&2; usage >&2; exit 2 ;;
esac

fail() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }
log() { printf '\n[%s] %s\n' "$(date -u '+%Y-%m-%d %H:%M:%S UTC')" "$*"; }

# Validate app package ID against Android/Termux package naming constraints.
[[ "$APP_PACKAGE" =~ ^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$ ]] \
  || fail "Application ID tidak valid: $APP_PACKAGE"
(( ${#APP_PACKAGE} <= 33 )) || fail 'Application ID terlalu panjang (maksimum 33 karakter untuk konfigurasi ini).'

# Normalize and validate requested architectures.
if [[ "$ARCH_INPUT" == 'all' ]]; then
  ARCH_INPUT='aarch64,arm,i686,x86_64'
fi
IFS=',' read -r -a ARCH_ARRAY <<< "$ARCH_INPUT"
((${#ARCH_ARRAY[@]} > 0)) || fail 'Daftar arsitektur kosong.'
for arch in "${ARCH_ARRAY[@]}"; do
  case "$arch" in
    aarch64|arm|i686|x86_64) ;;
    *) fail "Arsitektur tidak didukung: '$arch'. Gunakan aarch64, arm, i686, x86_64, atau all." ;;
  esac
done
mapfile -t ARCH_ARRAY < <(printf '%s\n' "${ARCH_ARRAY[@]}" | awk 'NF && !seen[$0]++')
ARCH_INPUT="$(IFS=,; echo "${ARCH_ARRAY[*]}")"

case "${ANDROID10,,}" in true|false) ;; *) fail 'TERMUX_ANDROID10 harus true atau false.' ;; esac
[[ "${ANDROID10,,}" == 'false' ]] || fail 'Android 10+ format menghasilkan bootstrap apk tanpa apt/dpkg. Matikan opsi android10.'
case "${SKIP_UNNEEDED,,}" in true|false) ;; *) fail 'TERMUX_SKIP_UNNEEDED_SUBPACKAGES harus true atau false.' ;; esac
case "${MANDATORY_MODE,,}" in on|core|off) ;; *) fail 'TERMUX_MANDATORY_PACKAGES harus on, core, atau off.' ;; esac

case "$REPO_PHASE" in inline|later) ;; *) fail 'TERMUX_REPO_PHASE harus inline atau later.' ;; esac

case "$BUILDER_IMAGE_MODE" in auto|pull|local) ;; *) fail 'TERMUX_BUILDER_IMAGE_MODE harus auto, pull, atau local.' ;; esac

check_range() {
  local name="$1" value="$2" min="$3" max="$4"
  if [[ ! "$value" =~ ^[0-9]{1,4}$ ]] || (( 10#$value < min || 10#$value > max )); then
    fail "$name harus berupa angka $min sampai $max (nilai: '$value')."
  fi
}
check_range TERMUX_BUILD_ATTEMPTS "$BUILD_ATTEMPTS" 1 5
check_range TERMUX_BUILD_RETRY_DELAY "$RETRY_DELAY" 0 3600
check_range TERMUX_PREFLIGHT_WAIT_SECONDS "$PREFLIGHT_WAIT" 0 3600
check_range TERMUX_PREFLIGHT_POLL_SECONDS "$PREFLIGHT_POLL" 1 300
check_range TERMUX_MAX_SKIPPED_PACKAGES "$MAX_SKIPPED" 0 50

# Baca berkas override: cetak "lama baru url" per baris valid; gagal bila ada baris yang formatnya salah.
read_overrides() {
  local line old new url extra n=0 IFS=$' \t'
  [[ "$OVERRIDES_FILE" != 'off' ]] || return 0
  [[ -f "$OVERRIDES_FILE" ]] || return 0
  while IFS= read -r line || [[ -n "$line" ]]; do
    n=$((n + 1))
    line="${line%%#*}"
    line="${line%$'\r'}"
    [[ "$line" =~ [^[:space:]] ]] || continue
    read -r old new url extra <<< "$line"
    [[ "$old" =~ ^[0-9a-f]{64}$ ]] || fail "$OVERRIDES_FILE baris $n: sha256 lama harus 64 karakter heksadesimal huruf kecil."
    [[ "$new" =~ ^[0-9a-f]{64}$ ]] || fail "$OVERRIDES_FILE baris $n: sha256 baru harus 64 karakter heksadesimal huruf kecil."
    [[ "$url" =~ ^https://[A-Za-z0-9.-]+(:[0-9]{1,5})?/[A-Za-z0-9._~%/+@:-]+$ ]] || fail "$OVERRIDES_FILE baris $n: URL arsip harus https yang valid."
    [[ -z "${extra:-}" ]] || fail "$OVERRIDES_FILE baris $n: kolom berlebih (format: <sha256-lama> <sha256-baru> <url>)."
    [[ "$old" != "$new" ]] || fail "$OVERRIDES_FILE baris $n: sha256 lama dan baru sama."
    printf '%s %s %s\n' "$old" "$new" "$url"
  done < "$OVERRIDES_FILE"
}
read_overrides > /dev/null
if [[ "$URL_OVERRIDES_FILE" != 'off' && -f "$URL_OVERRIDES_FILE" ]]; then
  python3 "$ROOT_DIR/scripts/source_url_overrides.py" check "$URL_OVERRIDES_FILE" > /dev/null \
    || fail "Berkas override URL source tidak valid: $URL_OVERRIDES_FILE"
fi
if [[ "$MIRRORS_FILE" != 'off' && -f "$MIRRORS_FILE" ]]; then
  python3 "$ROOT_DIR/scripts/source_mirrors.py" check "$MIRRORS_FILE" > /dev/null \
    || fail "Berkas mirror source tidak valid: $MIRRORS_FILE"
fi

HOST_PATTERN='^https://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]*)?$'
IFS=' ' read -r -a PREFLIGHT_HOST_ARRAY <<< "$PREFLIGHT_HOSTS"
for host in "${PREFLIGHT_HOST_ARRAY[@]}"; do
  [[ "$host" =~ $HOST_PATTERN ]] || fail "TERMUX_PREFLIGHT_HOSTS hanya boleh berisi URL https yang valid, ditemukan: $host"
done
# Host yang muncul di log kegagalan download; ditambahkan otomatis ke cek koneksi sebelum percobaan ulang.
EXTRA_HOSTS=()
LAST_UNREACHABLE=''

PROFILE_FILE="$ROOT_DIR/config/package-profiles/$PACKAGE_PROFILE.txt"
case "$PACKAGE_PROFILE" in
  minimal|standard|developer) [[ -f "$PROFILE_FILE" ]] || fail "File profile tidak ditemukan: $PROFILE_FILE" ;;
  custom) ;;
  *) fail "Profile tidak dikenal: $PACKAGE_PROFILE" ;;
esac

# Read package profile and optional custom additions. Comments/blank lines are ignored.
PACKAGE_CANDIDATES=()
PROTECTED_PACKAGES=()
MANDATORY_REST=()
# Baca satu berkas daftar paket (komentar # dan koma diabaikan), satu nama per baris. Dipanggil di dalam $(...)/<(...),
# jadi kegagalan berkas dicek lebih dulu di luar (fail di subshell tidak menghentikan skrip utama).
read_package_file() {
  local file="$1" line token
  local -a line_tokens=()
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line%%#*}"
    line="${line//,/ }"
    line_tokens=()
    IFS=$' \t' read -r -a line_tokens <<< "$line"
    for token in ${line_tokens[@]+"${line_tokens[@]}"}; do
      [[ -n "$token" ]] && printf '%s\n' "$token"
    done
  done < "$file"
  return 0
}
# 1.6.17 (BUG run 17, 20 Des 2026): config/paket-wajib-inti.txt tidak ikut ter-upload ke GitHub, lalu skrip ini langsung `fail`
# dan seluruh build (preflight, bootstrap, APK) gagal berantai hanya karena SATU berkas teks kecil.
# Kini berkas yang hilang DIPULIHKAN dari salinan di bawah, dengan peringatan keras. Isi salinan WAJIB sama dengan config/*.txt
# (scripts/validate-project.py menggagalkan pemeriksaan bila berbeda), jadi bootstrap hasilnya tetap 100% sama.
# Hanya jalur bawaan kit yang dipulihkan; jalur kustom dari TERMUX_MANDATORY_*_FILE yang tidak ada tetap error.
DEFAULT_MANDATORY_CORE=(
  python openssh which ca-certificates curl tar
)
DEFAULT_MANDATORY_REST=(
  git gh git-lfs ttyd python-pip wget aria2 rsync
  openssl-tool netcat-openbsd socat iproute2 traceroute whois nmap dnsutils
  sshpass lftp httping proxychains-ng lynx iperf3 rclone zip
  zstd brotli cpio unrar lz4 pigz vim micro
  tmux screen htop btop tree file bc jq
  ncdu pv fzf ripgrep fd bat zsh bash-completion
  tig mandoc ctags fdupes gnupg sqlite xmlstarlet libxml2-utils
  yq shfmt perl ruby lua54 make pkg-config patchelf
  cmake ninja binutils autoconf automake libtool m4 bison
  flex gettext texinfo proot proot-distro termux-services strace
)
ensure_list_file() {
  local file="$1" default_path="$2" name="$3"
  shift 3
  if [[ -f "$file" ]]; then return 0; fi
  [[ "$file" == "$default_path" ]] || fail "Daftar $name tidak ditemukan: $file"
  mkdir -p -- "$(dirname -- "$file")"
  {
    printf '# DIPULIHKAN OTOMATIS dari bawaan scripts/build-bootstrap.sh (kit 1.6.17); berkas ini tidak ada di repo.\n'
    printf '%s\n' "$@"
  } > "$file"
  echo "::warning::config/$name tidak ada di repo; dipulihkan dari bawaan skrip ($# paket). Kirim kit utuh dengan: bash kirim-ke-github.sh"
  log "PERINGATAN: config/$name tidak ada di repo; dipulihkan dari bawaan skrip ($# paket)."
}
if [[ "${MANDATORY_MODE,,}" != 'off' ]]; then
  ensure_list_file "$MANDATORY_CORE_FILE" "$ROOT_DIR/config/paket-wajib-inti.txt" 'paket wajib inti' "${DEFAULT_MANDATORY_CORE[@]}"
  mapfile -t PROTECTED_PACKAGES < <(read_package_file "$MANDATORY_CORE_FILE")
  if [[ "${MANDATORY_MODE,,}" == 'on' ]]; then
    ensure_list_file "$MANDATORY_FILE" "$ROOT_DIR/config/paket-wajib.txt" 'paket wajib' "${DEFAULT_MANDATORY_REST[@]}"
    mapfile -t MANDATORY_REST < <(read_package_file "$MANDATORY_FILE")
  fi
  ((${#PROTECTED_PACKAGES[@]} > 0)) || fail "Daftar paket wajib inti kosong: $MANDATORY_CORE_FILE"
  PACKAGE_CANDIDATES+=("${PROTECTED_PACKAGES[@]}")
  if ((${#MANDATORY_REST[@]} > 0)); then PACKAGE_CANDIDATES+=("${MANDATORY_REST[@]}"); fi
fi
if [[ "$PACKAGE_PROFILE" != 'custom' ]]; then
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line%%#*}"
    line="${line//,/ }"
    line_tokens=()
    IFS=$' \t' read -r -a line_tokens <<< "$line"
    for token in "${line_tokens[@]}"; do PACKAGE_CANDIDATES+=("$token"); done
  done < "$PROFILE_FILE"
fi
if [[ -n "$CUSTOM_PACKAGES" ]]; then
  [[ "$CUSTOM_PACKAGES" =~ ^[A-Za-z0-9+_.-]+(,[A-Za-z0-9+_.-]+)*$ ]] \
    || fail 'TERMUX_EXTRA_PACKAGES tidak valid. Gunakan nama paket dipisahkan koma tanpa spasi.'
  IFS=',' read -r -a CUSTOM_ARRAY <<< "$CUSTOM_PACKAGES"
  PACKAGE_CANDIDATES+=("${CUSTOM_ARRAY[@]}")
fi
# Cari elemen di dalam daftar. IFS global adalah newline, jadi "${array[*]}" tidak cocok untuk pencarian kata.
has_package() {
  local needle="$1" item
  shift
  for item in "$@"; do
    if [[ "$item" == "$needle" ]]; then return 0; fi
  done
  return 1
}
PACKAGE_ARRAY=()
for package in "${PACKAGE_CANDIDATES[@]}"; do
  [[ -z "$package" ]] && continue
  [[ "$package" =~ ^[A-Za-z0-9+_.-]+$ ]] || fail "Nama paket tidak valid: $package"
  if ((${#PACKAGE_ARRAY[@]} == 0)) || ! has_package "$package" "${PACKAGE_ARRAY[@]}"; then PACKAGE_ARRAY+=("$package"); fi
done
((${#PACKAGE_ARRAY[@]} <= 100)) || fail 'Maksimum 100 paket tambahan per build.'
PACKAGE_LIST="$(IFS=,; echo "${PACKAGE_ARRAY[*]-}")"

# Opsi skip subpackage hanya aman untuk bootstrap dasar (+ 7zip). Upstream memutuskan subpackage mana yang dibangun
# saat paket INDUK dibangun, menurut dependensi paket yang memintanya pada saat itu. Paket dasar (bash dst.) membangun
# `ncurses` lebih dulu TANPA `ncurses-ui-libs`; ketika `python` (paket tambahan) menyusul, `ncurses` sudah berstatus
# "built - skipping", jadi subpackage itu tidak pernah dibuat dan perakitan bootstrap berhenti dengan
# "No deb file found for package 'ncurses-ui-libs'" (run 16, 11 Des 2026: semua paket sukses, gagal di perakitan).
# Karena itu opsi ini dimatikan otomatis begitu ada paket di luar daftar aman. Biayanya kecil: subpackage hanya
# mengemas ulang berkas yang toh sudah dikompilasi bersama paket induknya.
SKIP_UNNEEDED="${SKIP_UNNEEDED,,}"
SKIP_UNNEEDED_REQUESTED="$SKIP_UNNEEDED"
SKIP_SAFE_PACKAGES=(7zip)
SKIP_BLOCKERS=()
if [[ "$SKIP_UNNEEDED" == 'true' ]] && ((${#PACKAGE_ARRAY[@]} > 0)); then
  for package in "${PACKAGE_ARRAY[@]}"; do
    if ! has_package "$package" "${SKIP_SAFE_PACKAGES[@]}"; then SKIP_BLOCKERS+=("$package"); fi
  done
  if ((${#SKIP_BLOCKERS[@]} > 0)); then SKIP_UNNEEDED='false'; fi
fi
# build-info.json (blok Python di akhir skrip) membaca nilai efektif ini dari environment.
export TERMUX_SKIP_UNNEEDED_SUBPACKAGES="$SKIP_UNNEEDED" TERMUX_SKIP_UNNEEDED_REQUESTED="$SKIP_UNNEEDED_REQUESTED"

log "Application ID: $APP_PACKAGE"
log "Arsitektur: $ARCH_INPUT"
log "Profil paket: $PACKAGE_PROFILE"
if [[ "${MANDATORY_MODE,,}" != 'off' ]]; then
  log "Paket WAJIB inti (gagal = build berhenti), ${#PROTECTED_PACKAGES[@]}: $(IFS=,; echo "${PROTECTED_PACKAGES[*]}")"
  if [[ "${MANDATORY_MODE,,}" == 'on' ]]; then
    log "Paket WAJIB lengkap (gagal = dikeluarkan dan dilaporkan), ${#MANDATORY_REST[@]}: $(IFS=,; echo "${MANDATORY_REST[*]-}")"
  else
    log 'Paket WAJIB lengkap DILEWATI (TERMUX_MANDATORY_PACKAGES=core): hanya paket inti yang dibangun. Bootstrap hasilnya tidak selengkap biasanya.'
  fi
else
  log 'PERINGATAN: paket wajib dimatikan (TERMUX_MANDATORY_PACKAGES=off). Bootstrap hasilnya TIDAK lengkap.'
fi
log "Paket tambahan: ${PACKAGE_LIST:-tidak ada}"
log "Format Android 10+: $ANDROID10"
if [[ "$SKIP_UNNEEDED" != "$SKIP_UNNEEDED_REQUESTED" ]]; then
  log "Skip subpackage tak terpakai: $SKIP_UNNEEDED (dimatikan otomatis; diminta: $SKIP_UNNEEDED_REQUESTED)"
  if ((${#SKIP_BLOCKERS[@]} > 8)); then
    SKIP_BLOCKERS_TEXT="${#SKIP_BLOCKERS[@]} paket, mis. $(IFS=,; echo "${SKIP_BLOCKERS[*]:0:6}")"
  else
    SKIP_BLOCKERS_TEXT="$(IFS=,; echo "${SKIP_BLOCKERS[*]}")"
  fi
  log "Alasan: ada paket tambahan selain 7zip ($SKIP_BLOCKERS_TEXT). Upstream tidak membangun ulang subpackage dependensi milik paket yang sudah terbangun (mis. ncurses-ui-libs untuk python), sehingga perakitan bootstrap gagal dengan \"No deb file found for package\"."
else
  log "Skip subpackage tak terpakai: $SKIP_UNNEEDED"
fi
log "Percobaan build maksimum: $BUILD_ATTEMPTS (jeda ${RETRY_DELAY}s; diulang hanya untuk kegagalan jaringan)"
log "Cek koneksi sumber: tunggu maksimum ${PREFLIGHT_WAIT}s untuk ${#PREFLIGHT_HOST_ARRAY[@]} host"
log "Upstream: $UPSTREAM_REPO ($UPSTREAM_REF)"
log "Mode image Docker builder: $BUILDER_IMAGE_MODE"

if [[ "$VALIDATE_ONLY" == 'true' ]]; then
  log 'VALIDASI KONFIGURASI BERHASIL. Tidak ada source yang diunduh dan tidak ada build yang dijalankan.'
  exit 0
fi

# Cetak host sumber yang tidak dapat dihubungi (satu per baris). Respons HTTP apa pun dianggap terjangkau.
unreachable_hosts() {
  local host
  local -a all_hosts=("${PREFLIGHT_HOST_ARRAY[@]}")
  if ((${#EXTRA_HOSTS[@]} > 0)); then all_hosts+=("${EXTRA_HOSTS[@]}"); fi
  for host in "${all_hosts[@]}"; do
    if ! curl -sS -o /dev/null --connect-timeout 20 --max-time 60 "$host" 2>/dev/null; then
      printf '%s\n' "$host"
    fi
  done
}

# Tunggu sampai semua host sumber dapat dihubungi. Return 1 bila batas waktu habis.
wait_for_sources() {
  local context="$1" pending host deadline
  if (( 10#$PREFLIGHT_WAIT == 0 )); then return 0; fi
  deadline=$(( SECONDS + 10#$PREFLIGHT_WAIT ))
  while :; do
    pending="$(unreachable_hosts)"
    if [[ -z "$pending" ]]; then
      log "Cek koneksi sumber ($context): semua host dapat dijangkau."
      return 0
    fi
    if (( SECONDS >= deadline )); then
      LAST_UNREACHABLE="$pending"
      log "Host berikut masih tidak dapat dijangkau ($context):"
      while IFS= read -r host; do printf '  - %s\n' "$host"; done <<< "$pending"
      return 1
    fi
    log "Menunggu host sumber ($context): ${pending//$'\n'/, }"
    sleep "$((10#$PREFLIGHT_POLL))"
  done
}

# Cetak host (tanpa skema dan port) dari baris "Failed to download <url>" dan "Could not resolve host: <host>".
failed_hosts_from_log() {
  local log_file="$1"
  [[ -s "$log_file" ]] || return 0
  {
    grep -Eo 'Failed to download https?://[A-Za-z0-9.-]+' "$log_file" || true
    grep -Eo 'Could not resolve host: [A-Za-z0-9.-]+' "$log_file" || true
  } | sed -E 's#^Failed to download https?://##; s#^Could not resolve host: ##' | awk 'NF && !seen[$0]++'
}

host_is_known() {
  local needle="$1" item
  for item in "${PREFLIGHT_HOST_ARRAY[@]}"; do
    if [[ "$item" == "$needle" ]]; then return 0; fi
  done
  if ((${#EXTRA_HOSTS[@]} > 0)); then
    for item in "${EXTRA_HOSTS[@]}"; do
      if [[ "$item" == "$needle" ]]; then return 0; fi
    done
  fi
  return 1
}

host_is_mirrored() {
  local needle="$1" item
  if ((${#MIRRORED_HOSTS[@]} > 0)); then
    for item in "${MIRRORED_HOSTS[@]}"; do
      if [[ "$item" == "$needle" ]]; then return 0; fi
    done
  fi
  return 1
}

# Dipanggil setelah sebuah percobaan build gagal karena unduhan. Untuk setiap host di log kegagalan yang punya
# mirror di config/source-mirrors.txt, resep paket dari host itu dialihkan ke mirror (arsip mirror wajib ber-sha256
# sama dengan resep, lihat scripts/source_mirrors.py). Container Docker upstream memasang folder upstream sebagai
# bind mount ($REPOROOT:/home/builder/termux-packages di scripts/run-docker.sh), jadi perubahan resep di sini
# langsung terlihat oleh percobaan berikutnya.
#
# Bug yang ditutup (run 5, 5 Des 2026): nano-editor.org timeout selama ±18 menit. Tanpa fungsi ini kit hanya bisa
# menunggu host pulih (10 menit), menyerah, dan membuang seluruh run ±55 menit.
apply_mirrors_after_failure() {
  local attempt_log="$1" hosts_csv retry_notes="$WORK_DIR/mirrors-retry.txt" host
  MIRROR_APPLIED=false
  [[ "$MIRRORS_FILE" != 'off' && -f "$MIRRORS_FILE" ]] || return 0
  hosts_csv="$(failed_hosts_from_log "$attempt_log" | paste -sd ',' - || true)"
  [[ -n "$hosts_csv" ]] || return 0
  if ! python3 "$ROOT_DIR/scripts/source_mirrors.py" apply "$MIRRORS_FILE" "$UPSTREAM_DIR" "$retry_notes" --failed-hosts "$hosts_csv"; then
    log 'Mirror source tidak diproses (lihat pesan di atas); percobaan ulang memakai sumber lama.'
    return 0
  fi
  [[ -s "$retry_notes" ]] || return 0
  cat "$retry_notes" >> "$APPLIED_MIRRORS_FILE"
  while IFS=$'\t' read -r _ host _; do
    [[ -n "$host" ]] && MIRRORED_HOSTS+=("$host")
  done < "$retry_notes"
  MIRROR_APPLIED=true
}

# Masukkan host dari log kegagalan ke daftar cek koneksi, supaya percobaan ulang tidak dilakukan
# sebelum host yang benar-benar bermasalah (misalnya codeberg.org) pulih.
register_failed_hosts() {
  local host known
  while IFS= read -r host; do
    [[ -n "$host" ]] || continue
    ((${#host} <= 253)) || continue
    [[ "$host" =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$ ]] || continue
    if host_is_mirrored "$host"; then
      log "Host $host tidak ditunggu: sumbernya sudah dialihkan ke mirror."
      continue
    fi
    known="https://$host"
    if ! host_is_known "$known"; then
      EXTRA_HOSTS+=("$known")
      log "Host dari log kegagalan ditambahkan ke cek koneksi: $host"
    fi
  done < <(failed_hosts_from_log "$1")
}

# Tulis ringkasan penyebab ke dist/failure-summary.txt (dibaca workflow untuk ringkasan run) dan ke log.
# Jenis kegagalan unduh TERAKHIR di log: "dead" bila pesan curl terakhir sebelum "Failed to download" adalah
# HTTP 404/410 (berkas sudah dihapus dari server, mengulang tidak akan membantu); "other" untuk sebab lain
# (timeout, DNS, 5xx); kosong bila log tidak memuat "Failed to download".
last_download_failure_kind() {
  local log_file="$1" n from last_curl
  n="$(grep -n 'Failed to download ' "$log_file" 2>/dev/null | tail -n 1 | cut -d: -f1 || true)"
  [[ -n "$n" ]] || return 0
  from=$(( n > 15 ? n - 15 : 1 ))
  last_curl="$(sed -n "${from},${n}p" "$log_file" | grep -E 'curl: \([0-9]+\)' | tail -n 1 || true)"
  if grep -Eq 'The requested URL returned error: (404|410)' <<< "$last_curl"; then echo dead; else echo other; fi
}

# Ukuran unduhan (byte) pada kegagalan "Wrong checksum for <url>", dibaca dari baris progress curl TERAKHIR sebelum
# pesan itu. Dicetak hanya bila angkanya polos dan di bawah 100000: curl menulis ukuran >= 100000 byte dengan akhiran
# k/M/G, dan arsip source sekecil itu hampir pasti halaman web (alamat lama dialihkan ke halaman lain yang tetap
# menjawab HTTP 200), bukan tar.gz. Kasus nyata: run 12 (9 Des 2026), dos2unix, 12477 byte. Mengulang tidak membantu.
checksum_failure_small_download() {
  tr '\r' '\n' < "$1" 2>/dev/null | awk '
    /^[[:space:]]*100[[:space:]]+[0-9]+[kMGTP]?[[:space:]]+100[[:space:]]+[0-9]+[kMGTP]?[[:space:]]/ { last = $4 }
    /Wrong checksum for / { if (last ~ /^[0-9]+$/ && last + 0 < 100000) print last; exit }
  ' || true
}

write_failure_summary() {
  mkdir -p "$DIST_DIR"
  printf '%s\n' "$@" > "$DIST_DIR/failure-summary.txt"
  printf '\n'
  printf '%s\n' "$@"
}

# Bug upstream (diamati di run 6, 6 Des 2026): scripts/build-bootstraps.sh memasang EXIT trap
# `build_bootstrap_trap` yang memanggil `build_bootstrap_killtree "" $$`. Karena sinyal kosong, perintah
# `kill "-" $$` gagal, dan di bawah `set -e` trap itu keluar dengan kode 1 SEBELUM sampai ke
# `exit $build_bootstrap_trap_exit_code`. Akibatnya upstream keluar dengan kode 1 walaupun log-nya sudah
# menulis "Finished successfully (bootstrap-<arch>.zip)". Exit code saja tidak bisa dipercaya, jadi sukses
# dibuktikan dari hal yang tidak mungkin ada pada build gagal: marker akhir upstream, marker per arsitektur,
# tidak ada "Failed to build package", dan arsip ZIP yang utuh (dibuat oleh percobaan INI, lihat rm -f di loop).
bootstrap_completed_despite_exit_code() {
  local attempt_log="$1" arch archive
  [[ -s "$attempt_log" ]] || return 1
  grep -Fq '[*] Building bootstraps completed in' "$attempt_log" || return 1
  if grep -Fq 'Failed to build package' "$attempt_log"; then return 1; fi
  for arch in "${ARCH_ARRAY[@]}"; do
    archive="$UPSTREAM_DIR/bootstrap-$arch.zip"
    [[ -s "$archive" ]] || return 1
    grep -Fq "[*] Finished successfully (bootstrap-$arch.zip)" "$attempt_log" || return 1
    unzip -tqq "$archive" >/dev/null 2>&1 || return 1
  done
  return 0
}

# Paket yang SEDANG dibangun saat gagal: baris `Building package 'X'` terakhir yang belum ditutup oleh
# `build of 'X' done` atau `X@versi built - skipping`. Tanpa penutupan itu, dependensi yang hanya dilewati terbaca
# sebagai pelaku (run 4, 26 Des 2026: yang gagal command-not-found, tetapi terbaca libc++).
current_building_package() {
  tr '\r' '\n' < "$1" 2>/dev/null | awk -v q="'" '
    function tutup(p,   i, j) {
      for (i = n; i >= 1; i--) if (s[i] == p) { for (j = i; j < n; j++) s[j] = s[j + 1]; n--; return }
    }
    /^\[\*\] (Starting to build package |Building .* exited with exit code 0)/ { n = 0; next }
    /^\[\*\] Building package / { split($0, a, q); s[++n] = a[2]; next }
    /^termux - build of / { split($0, a, q); tutup(a[2]); next }
    / built - skipping / { name = $1; sub(/@.*/, "", name); tutup(name); next }
    END { if (n > 0) print s[n] }
  '
}

# Tentukan penyebab kegagalan dari log percobaan TERAKHIR (bukan seluruh build.log), supaya pesan tidak
# menyesatkan bila percobaan sebelumnya gagal karena alasan lain.
diagnose_failure() {
  local attempt_log="$1" tail_text urls hosts_csv failed_pkg small_bytes missing_pkg swig_ver
  local mirror_hint='Cadangan: bila host ini sering gangguan dan arsip yang sama ada di mirror resmi, daftarkan di config/source-mirrors.txt (arsip mirror harus ber-sha256 sama dengan resep). Lihat docs/TROUBLESHOOTING.md.'
  local -a lines=()
  tail_text="$(tail -n 200 "$attempt_log" 2>/dev/null || true)"
  urls="$(grep -Eo 'Failed to download https?://[A-Za-z0-9._~:/?#@%&=+,;-]+' <<< "$tail_text" | sed -E 's#^Failed to download ##' | awk 'NF && !seen[$0]++' | head -n 10 || true)"
  hosts_csv="$(failed_hosts_from_log "$attempt_log" | head -n 10 | paste -sd ',' - || true)"
  if grep -Fq 'NDK not pointing at a directory' <<< "$tail_text"; then
    lines+=('Penyebab: NDK di image Docker tidak sama dengan yang diharapkan source. Lihat docs/TROUBLESHOOTING.md dan image-build.log.')
  elif grep -Fq 'No deb file found for package' <<< "$tail_text"; then
    # Pola run 16 (11 Des 2026): semua paket sukses dibangun, perakitan bootstrap berhenti karena satu .deb dependensi tidak ada.
    missing_pkg="$(grep -Eo "No deb file found for package '[^']+'" <<< "$tail_text" | tail -n 1 | sed -E "s/^No deb file found for package '//; s/'\$//" || true)"
    lines+=("Penyebab: semua paket sudah terbangun, tetapi perakitan bootstrap tidak menemukan berkas .deb${missing_pkg:+ untuk '$missing_pkg'} (dependensi paket lain, biasanya subpackage yang dilewati opsi skip subpackage). Ini bukan masalah jaringan maupun NDK.")
    if [[ "${SKIP_UNNEEDED,,}" == 'true' ]]; then
      lines+=('Tindakan: jalankan ulang dengan input Skip unneeded subpackages DIMATIKAN. Lihat docs/TROUBLESHOOTING.md.')
    else
      lines+=("Tindakan: opsi skip subpackage sudah mati pada build ini, jadi paket induk${missing_pkg:+ dari '$missing_pkg'} memang tidak menghasilkan subpackage itu. Cari baris 'Not building subpackage' dan error paket induknya di build.log.")
    fi
  elif grep -Fq 'Package name not found for path' <<< "$tail_text"; then
    lines+=('Penyebab: command-not-found gagal membuat daftar perintah (generate-db.js: "Package name not found for path"). Bukan masalah jaringan, NDK, maupun paket tambahan.')
    lines+=("Tindakan: kit 1.6.23 ke atas membungkus generate-db. Pastikan ada baris '[PATCH] command-not-found' di awal build.log; lihat docs/TROUBLESHOOTING.md.")
  elif grep -Fq "undeclared identifier '\$function'" "$attempt_log" 2>/dev/null; then
    # Pola run 20 (12 Des 2026): resep libunbound memasang swig dari PyPI tanpa batas versi; swig 4.4+ meninggalkan
    # $function mentah di libunbound_wrap.c. Dicari di seluruh log karena error-nya bisa terdorong keluar dari 200 baris terakhir.
    swig_ver="$(grep -Eo 'swig-[0-9][0-9A-Za-z.]*' "$attempt_log" | tail -n 1 | sed -E 's/^swig-//' || true)"
    lines+=("Penyebab: paket libunbound (dependensi gnupg/gpgv, jadi dibutuhkan apt) gagal dikompilasi. SWIG${swig_ver:+ $swig_ver} dari PyPI meninggalkan '\$function' mentah di libunbound_wrap.c. Resep upstream memasang swig tanpa batas versi, jadi hasil build berubah sendiri saat SWIG baru terbit. Ini bukan masalah jaringan, NDK, maupun paket tambahan.")
    lines+=("Tindakan: kit 1.6.2 ke atas menahan SWIG di seri 4.3 dan mengganti '\$function' menjadi '\$action' lewat scripts/patch-destian-upstream.py. Bila pesan ini tetap muncul di kit tersebut, cari baris '[PATCH] libunbound' di awal build.log untuk memastikan tambalannya terpasang. Lihat docs/TROUBLESHOOTING.md.")
  elif [[ "$(last_download_failure_kind "$attempt_log")" == 'dead' ]]; then
    failed_pkg="$(grep -Eo "Failed to build package '[^']+'" <<< "$tail_text" | tail -n 1 | sed -E "s/^Failed to build package '//; s/'\$//" || true)"
    lines+=("Penyebab: URL source sudah tidak ada di server (HTTP 404/410)${hosts_csv:+ ($hosts_csv)}. Ini bukan gangguan jaringan: berkasnya dihapus atau dipindah dan resep upstream belum diperbarui.")
    lines+=("Tindakan: jangan jalankan ulang, hasilnya akan sama. Tambahkan baris '<paket> <versi> <sha256> <url-baru>'${failed_pkg:+ untuk paket $failed_pkg} ke config/source-url-overrides.txt, atau pakai TERMUX_PACKAGES_REF yang resepnya sudah diperbarui. Lihat docs/TROUBLESHOOTING.md.")
  elif grep -Eqi 'Could not resolve host|Temporary failure in name resolution' <<< "$tail_text"; then
    lines+=("Penyebab: DNS tidak dapat me-resolve host sumber${hosts_csv:+ ($hosts_csv)}. Ini gangguan di sisi server/domain sumber atau jaringan runner, bukan kesalahan konfigurasi project.")
    lines+=('Tindakan: tunggu host kembali normal, lalu jalankan ulang workflow. Percobaan ulang otomatis tidak membantu selama host belum pulih.')
    lines+=("$mirror_hint")
  elif grep -Eqi "$NETWORK_FAILURE_PATTERN" <<< "$tail_text"; then
    lines+=("Penyebab: download source gagal karena jaringan atau server sumber${hosts_csv:+ ($hosts_csv)} tidak merespons.")
    lines+=('Tindakan: jalankan ulang workflow beberapa menit atau jam kemudian.')
    lines+=("$mirror_hint")
  elif grep -Eqi 'wrong checksum|checksum mismatch|checksum.*(does not match|differ)' <<< "$tail_text"; then
    small_bytes="$(checksum_failure_small_download "$attempt_log")"
    if [[ -n "$small_bytes" ]]; then
      failed_pkg="$(grep -Eo "Failed to build package '[^']+'" <<< "$tail_text" | tail -n 1 | sed -E "s/^Failed to build package '//; s/'\$//" || true)"
      lines+=("Penyebab (dugaan kuat): yang terunduh hanya $small_bytes byte, terlalu kecil untuk arsip source, jadi kemungkinan besar halaman web, bukan arsip. Biasanya server asal memindahkan atau menghapus berkasnya lalu mengalihkan alamat lama ke halaman lain yang tetap menjawab HTTP 200. Ini bukan unduhan rusak sementara.")
      lines+=("Tindakan: jangan jalankan ulang, hasilnya akan sama. Periksa isi unduhan (curl -sL <url> | head -c 300). Bila halaman web: tambahkan baris '<paket> <versi> <sha256> <url-baru>'${failed_pkg:+ untuk paket $failed_pkg} ke config/source-url-overrides.txt (atau mirror di config/source-mirrors.txt), atau pakai TERMUX_PACKAGES_REF yang resepnya sudah diperbarui. Bila ternyata arsip valid yang isinya berubah: config/source-checksum-overrides.txt. Lihat docs/TROUBLESHOOTING.md.")
    else
      lines+=('Penyebab (dugaan): checksum arsip source tidak cocok dengan resep paket, artinya isi arsip di server sumber berubah.')
      lines+=('Tindakan: cari baris yang memuat kata checksum di build.log, lalu lihat docs/TROUBLESHOOTING.md.')
    fi
  else
    lines+=('Penyebab: bukan masalah download/jaringan maupun NDK. Cari "Failed to build package" lalu baca error pertama (bukan yang terakhir) di build.log.')
    failed_pkg="$(current_building_package "$attempt_log" || true)"
    if [[ -n "$failed_pkg" ]]; then lines+=("Paket yang sedang dibangun saat gagal: $failed_pkg"); fi
  fi
  if [[ -n "$urls" ]]; then
    lines+=('URL yang gagal diunduh:')
    while IFS= read -r url; do lines+=("  - $url"); done <<< "$urls"
  fi
  write_failure_summary "${lines[@]}"
}

for cmd in git python3 docker unzip sha256sum awk tee curl tail grep tar paste sed; do
  command -v "$cmd" >/dev/null 2>&1 || fail "Perintah wajib tidak ditemukan: $cmd"
done
docker info >/dev/null 2>&1 || fail 'Docker tidak tersedia atau daemon tidak dapat diakses.'

mkdir -p "$WORK_DIR" "$DIST_DIR"
rm -f "$DIST_DIR"/bootstrap-*.zip "$DIST_DIR/SHA256SUMS" "$DIST_DIR/build-info.json" \
  "$DIST_DIR/build.log" "$DIST_DIR/clean.log" "$DIST_DIR/validation.log" "$DIST_DIR/image-build.log" \
  "$DIST_DIR/failure-summary.txt"

if ! wait_for_sources 'sebelum build'; then
  write_failure_summary \
    "Penyebab: server sumber tidak dapat dijangkau dari runner: ${LAST_UNREACHABLE//$'\n'/, }" \
    'Tindakan: build dihentikan sejak awal supaya tidak membuang waktu. Jalankan ulang setelah host tersebut kembali normal.'
  fail 'Server sumber tidak dapat dijangkau dari runner. Jalankan ulang beberapa menit lagi. Atur TERMUX_PREFLIGHT_WAIT_SECONDS=0 hanya bila pemeriksaan ini memang ingin dilewati.'
fi

if [[ -e "$UPSTREAM_DIR" ]]; then
  log 'Menghapus checkout upstream lama/parsial agar konfigurasi build bersih.'
  rm -rf "$UPSTREAM_DIR"
fi
log 'Meng-clone source termux-packages upstream...'
clone_ok=false
for clone_try in 1 2 3; do
  rm -rf "$UPSTREAM_DIR"
  if git clone --depth 1 --single-branch --branch "$UPSTREAM_REF" "$UPSTREAM_REPO" "$UPSTREAM_DIR"; then
    clone_ok=true
    break
  fi
  log "Clone gagal (percobaan $clone_try dari 3)."
  if (( clone_try < 3 )); then sleep 20; fi
done
[[ "$clone_ok" == 'true' ]] || fail "Gagal meng-clone $UPSTREAM_REPO ($UPSTREAM_REF) setelah 3 percobaan."
UPSTREAM_COMMIT="$(git -C "$UPSTREAM_DIR" rev-parse HEAD)"
export UPSTREAM_COMMIT

PROPERTIES_FILE="$UPSTREAM_DIR/scripts/properties.sh"
BUILDER_FILE="$UPSTREAM_DIR/scripts/build-bootstraps.sh"
[[ -f "$PROPERTIES_FILE" ]] || fail "properties.sh tidak ditemukan: $PROPERTIES_FILE"
[[ -f "$BUILDER_FILE" ]] || fail "build-bootstraps.sh tidak ditemukan: $BUILDER_FILE"

# Fail closed if upstream changed the expected property declaration.
python3 - "$PROPERTIES_FILE" "$APP_PACKAGE" <<'PY'
from pathlib import Path
import re
import sys

path = Path(sys.argv[1])
package_name = sys.argv[2]
content = path.read_text(encoding="utf-8")
pattern = re.compile(r'^(?P<indent>[ \t]*)TERMUX_APP__PACKAGE_NAME="com\.termux"[ \t]*$', re.MULTILINE)
updated, count = pattern.subn(lambda m: f'{m.group("indent")}TERMUX_APP__PACKAGE_NAME="{package_name}"', content)
if count != 1:
    raise SystemExit(
        f"Expected exactly one TERMUX_APP__PACKAGE_NAME=\"com.termux\" line; found {count}. "
        "Upstream changed; refusing to build for an uncertain package ID."
    )
if 'TERMUX_APP_PACKAGE="$TERMUX_APP__PACKAGE_NAME"' not in updated:
    raise SystemExit("Expected TERMUX_APP_PACKAGE compatibility alias not found; review upstream properties.sh.")
path.write_text(updated, encoding="utf-8")
print(f"Configured TERMUX_APP__PACKAGE_NAME={package_name}")
PY

# ---------------------------------------------------------------------------------------------
# Override checksum arsip source.
# Server sumber kadang membuat ulang arsip (mis. Codeberg: "archive/<tag>.tar.gz"), sehingga
# checksum berubah walau tag sama dan build berhenti dengan "Wrong checksum for <url>". Resep
# upstream tidak langsung diperbarui, jadi checksum di resep hasil clone diganti HANYA bila:
#   1. checksum lama memang ada di resep (build.sh) hasil clone, dan
#   2. arsip yang disajikan server sekarang berupa tar.gz valid dengan sha256 sama persis
#      dengan checksum baru di config/source-checksum-overrides.txt.
# Bila salah satu tidak terpenuhi, resep dibiarkan apa adanya (build tetap fail-closed).
# ---------------------------------------------------------------------------------------------
apply_source_checksum_overrides() {
  local entry old new url files file tmp actual n_applied=0 IFS=$'\n\t'
  : > "$APPLIED_OVERRIDES_FILE"
  if [[ "$OVERRIDES_FILE" == 'off' ]]; then
    log 'Override checksum arsip source dinonaktifkan (TERMUX_SOURCE_CHECKSUM_OVERRIDES=off).'
    return 0
  fi
  [[ -f "$OVERRIDES_FILE" ]] || return 0
  while IFS= read -r entry; do
    [[ -n "$entry" ]] || continue
    IFS=' ' read -r old new url <<< "$entry"
    files="$(grep -rlF --include=build.sh -- "$old" \
      "$UPSTREAM_DIR/packages" "$UPSTREAM_DIR/x11-packages" "$UPSTREAM_DIR/root-packages" 2>/dev/null || true)"
    if [[ -z "$files" ]]; then
      log "Override tidak dipakai (checksum ${old:0:12}... tidak ada di resep upstream; resep sudah berbeda atau sudah diperbarui): $url"
      continue
    fi
    tmp="$(mktemp)"
    if ! curl -fsSL --retry 3 --retry-delay 5 --connect-timeout 20 --max-time 180 -o "$tmp" "$url"; then
      rm -f "$tmp"
      log "Override TIDAK dipasang: arsip tidak dapat diunduh untuk diperiksa: $url"
      continue
    fi
    actual="$(sha256sum "$tmp" | awk '{print $1}')"
    if [[ "$actual" == "$old" ]]; then
      rm -f "$tmp"
      log "Override tidak perlu: server menyajikan arsip yang sama dengan resep ($url)."
      continue
    fi
    if [[ "$actual" != "$new" ]]; then
      rm -f "$tmp"
      log "Override TIDAK dipasang: server menyajikan arsip ber-sha256 $actual, bukan $new yang tercatat ($url). Arsip berubah lagi; periksa dahulu isinya lalu perbarui config/source-checksum-overrides.txt."
      continue
    fi
    if ! tar -tzf "$tmp" > /dev/null 2>&1; then
      rm -f "$tmp"
      log "Override TIDAK dipasang: arsip bukan tar.gz yang valid ($url)."
      continue
    fi
    rm -f "$tmp"
    while IFS= read -r file; do
      [[ -n "$file" ]] || continue
      sed -i "s/$old/$new/g" "$file"
      grep -qF -- "$new" "$file" || fail "Gagal mengganti checksum di $file"
      log "Override checksum dipasang di ${file#"$UPSTREAM_DIR"/}: ${old:0:12}... -> ${new:0:12}... ($url)"
      printf '%s %s %s %s\n' "$old" "$new" "$url" "${file#"$UPSTREAM_DIR"/}" >> "$APPLIED_OVERRIDES_FILE"
    done <<< "$files"
    n_applied=$((n_applied + 1))
  done < <(read_overrides)
  log "Override checksum arsip source terpasang: $n_applied."
}

apply_source_checksum_overrides

# ---------------------------------------------------------------------------------------------
# Override URL/versi source yang sudah mati (HTTP 404/410, atau dialihkan ke halaman web yang tetap menjawab
# HTTP 200). Contoh nyata: resep dos2unix di ref infra-improvs masih menunjuk waterlan.home.xs4all.nl, yang
# pada 5 Des 2026 menjawab 404 dan pada 9 Des 2026 (run 12) mengalihkan ke halaman web 12 KB, sehingga profil
# apa pun yang memuat 7zip gagal. Logika dan syarat keamanannya ada di scripts/source_url_overrides.py: resep
# hanya diubah bila sumber lama terbukti mati dan arsip pengganti cocok dengan sha256 yang tercatat. Selain itu
# build berjalan seperti biasa (fail-closed).
# ---------------------------------------------------------------------------------------------
apply_source_url_overrides() {
  : > "$APPLIED_URL_OVERRIDES_FILE"
  if [[ "$URL_OVERRIDES_FILE" == 'off' ]]; then
    log 'Override URL source dinonaktifkan (TERMUX_SOURCE_URL_OVERRIDES=off).'
    return 0
  fi
  [[ -f "$URL_OVERRIDES_FILE" ]] || return 0
  python3 "$ROOT_DIR/scripts/source_url_overrides.py" apply "$URL_OVERRIDES_FILE" "$UPSTREAM_DIR" "$APPLIED_URL_OVERRIDES_FILE" \
    || fail "Gagal memproses override URL source: $URL_OVERRIDES_FILE"
}

apply_source_url_overrides

# ---------------------------------------------------------------------------------------------
# Mirror cadangan source. Kasus nyata (5 Desember 2026, run 5): nano-editor.org tidak bisa dihubungi dari runner
# (curl: (28) timeout port 443 selama ±18 menit), sehingga paket `nano` (paket ke-29, ±34 menit build) gagal dan
# seluruh run terbuang. Override URL di atas SENGAJA hanya aktif untuk HTTP 404/410, jadi timeout tidak
# tertangani, dan nano-editor.org tidak ada di daftar cek koneksi awal. Logika dan syarat keamanannya ada di
# scripts/source_mirrors.py: URL resep hanya dialihkan ke mirror bila arsip mirror ber-sha256 sama persis dengan
# TERMUX_PKG_SHA256 milik resep itu sendiri. Selain itu build berjalan seperti biasa (fail-closed). Kegagalan
# unduh di TENGAH build ditangani di loop percobaan ulang lewat apply_mirrors_after_failure.
# ---------------------------------------------------------------------------------------------
apply_source_mirrors() {
  : > "$APPLIED_MIRRORS_FILE"
  if [[ "$MIRRORS_FILE" == 'off' ]]; then
    log 'Mirror source dinonaktifkan (TERMUX_SOURCE_MIRRORS=off).'
    return 0
  fi
  [[ -f "$MIRRORS_FILE" ]] || return 0
  python3 "$ROOT_DIR/scripts/source_mirrors.py" apply "$MIRRORS_FILE" "$UPSTREAM_DIR" "$APPLIED_MIRRORS_FILE" \
    || fail "Gagal memproses mirror source: $MIRRORS_FILE"
}

apply_source_mirrors

# Tambalan teks resep: untuk sumber mati yang tidak tertangkap override URL karena resepnya memakai `termux_download`
# di dalam fungsi (kasus nyata: docbook-xml, https://docbook.org/xml/4.1.2/docbkx412.zip HTTP 404 pada 14-15 Des 2026,
# sehingga `apt` gagal dibangun setelah +-2 jam). Hash resep tidak diubah, jadi isi arsip tetap diverifikasi upstream.
apply_recipe_patches() {
  : > "$APPLIED_RECIPE_PATCHES_FILE"
  if [[ "$RECIPE_PATCHES_FILE" == 'off' ]]; then
    log 'Tambalan resep dinonaktifkan (TERMUX_RECIPE_PATCHES=off).'
    return 0
  fi
  [[ -f "$RECIPE_PATCHES_FILE" ]] || return 0
  # Gagal memproses tambalan tidak boleh menghentikan build: paling buruk hasilnya sama dengan tanpa tambalan.
  python3 "$ROOT_DIR/scripts/recipe_patches.py" apply "$RECIPE_PATCHES_FILE" "$UPSTREAM_DIR" "$APPLIED_RECIPE_PATCHES_FILE" \
    || log 'PERINGATAN: tambalan resep gagal diproses; build dilanjutkan tanpa tambalan.'
}

apply_recipe_patches

# ---------------------------------------------------------------------------------------------
# Docker builder image.
# Image ghcr.io/termux/package-builder:latest selalu berisi NDK terbaru, sedangkan branch upstream
# yang dipakai bisa lebih lama dan mencari NDK versi lain. Akibatnya build berhenti seketika dengan
#   ERROR: NDK not pointing at a directory!
# Fungsi di bawah mencocokkan image dengan source. Bila perlu, image dibangun dari
# scripts/Dockerfile milik source itu sendiri dan diberi tag yang sama supaya run-docker.sh memakainya.
# ---------------------------------------------------------------------------------------------

# Cetak "MAJOR MINOR" NDK yang diharapkan source (Pkg.Revision = MAJOR.MINOR.x; huruf revisi: b=1, c=2, ...).
# Tidak mencetak apa pun bila tidak bisa dibaca.
# Nilai bawaan variabel di properties.sh, dua bentuk: VAR="x"  atau  : "${VAR:="x"}" (dipakai upstream sekarang).
ndk_property() {
  sed -nE \
    -e "s/^[[:space:]]*(export[[:space:]]+)?$1=[[:space:]]*[\"']?([A-Za-z0-9]*).*/\2/p" \
    -e "s/^[[:space:]]*:[[:space:]]*\"?\\\$\{$1:?=[[:space:]]*[\"']?([A-Za-z0-9]*).*/\1/p" \
    "$PROPERTIES_FILE" 2>/dev/null | head -n1 || true
}

expected_ndk() {
  local major letter full
  major="$(ndk_property TERMUX_NDK_VERSION_NUM | grep -oE '^[0-9]+' || true)"
  letter="$(ndk_property TERMUX_NDK_REVISION | grep -oE '^[a-z]' || true)"
  if [[ -z "$major" ]]; then
    full="$(ndk_property TERMUX_NDK_VERSION)"
    full="${full#r}"
    if [[ "$full" =~ ^([0-9]+)([a-z]?)$ ]]; then
      major="${BASH_REMATCH[1]}"
      letter="${BASH_REMATCH[2]}"
    fi
  fi
  [[ -n "$major" ]] || return 0
  case "${letter:-}" in
    ''|a) printf '%s 0\n' "$major" ;;
    b) printf '%s 1\n' "$major" ;;
    c) printf '%s 2\n' "$major" ;;
    d) printf '%s 3\n' "$major" ;;
    e) printf '%s 4\n' "$major" ;;
    *) return 0 ;;
  esac
}

# Cetak "direktori|Pkg.Revision" untuk setiap NDK yang ada di dalam image.
image_ndk_revisions() {
  # shellcheck disable=SC2016  # skrip ini sengaja dievaluasi di dalam container, bukan di host
  docker run --rm --entrypoint bash "$BUILDER_IMAGE" -c '
    find /home /opt /usr/local -maxdepth 6 -type f -name source.properties -path "*ndk*" 2>/dev/null |
    while read -r f; do
      printf "%s|%s\n" "$(dirname "$f")" "$(sed -n "s/^Pkg.Revision *= *//p" "$f")"
    done' 2>/dev/null || true
}

# Return 0 = cocok, 1 = jelas tidak cocok, 2 = tidak bisa dipastikan.
builder_image_check() {
  local expected major minor revisions row
  expected="$(expected_ndk)"
  if [[ -z "$expected" ]]; then
    log 'Versi NDK yang diharapkan source tidak terbaca dari properties.sh; kecocokan image tidak bisa dipastikan.'
    return 2
  fi
  IFS=' ' read -r major minor <<< "$expected"
  revisions="$(image_ndk_revisions)"
  log "NDK yang diharapkan source: ${major}.${minor}.x"
  log 'NDK di dalam image:'
  if [[ -n "$revisions" ]]; then
    while IFS= read -r row; do printf '  %s\n' "$row"; done <<< "$revisions"
  else
    printf '  (tidak terdeteksi)\n'
    return 2
  fi
  if grep -Eq "\\|${major}\\.${minor}\\." <<< "$revisions"; then
    return 0
  fi
  return 1
}

remove_builder_containers() {
  local ids
  ids="$(docker ps -aq --filter "ancestor=$BUILDER_IMAGE" 2>/dev/null || true)"
  if [[ -n "$ids" ]]; then
    printf '%s\n' "$ids" | xargs -r docker rm -f >/dev/null 2>&1 || true
  fi
  docker rm -f termux-package-builder >/dev/null 2>&1 || true
}

free_runner_space() {
  [[ "${GITHUB_ACTIONS:-}" == 'true' ]] || return 0
  command -v sudo >/dev/null 2>&1 || return 0
  local avail
  log 'Membersihkan paket besar bawaan runner untuk menambah ruang disk...'
  sudo rm -rf /usr/share/dotnet /opt/ghc /usr/local/.ghcup /usr/local/share/boost /usr/share/swift \
    /opt/hostedtoolcache/CodeQL /usr/local/share/powershell /opt/az 2>/dev/null || true
  avail="$(df --output=avail -BG / 2>/dev/null | tail -n1 | tr -dc '0-9' || true)"
  if [[ -n "$avail" ]] && (( 10#$avail < 30 )); then
    # Ini juga menghapus SDK Android bawaan runner. Langkah Gradle (build-dtp-apk.yml) tidak boleh mengandalkannya:
    # scripts/prepare-android-sdk.sh memasang SDK/NDK sendiri bila folder ini sudah tidak ada (kit 1.3.9, run 9).
    log 'Disk masih di bawah 30 GB: SDK Android bawaan runner ikut dihapus (dipasang ulang oleh scripts/prepare-android-sdk.sh).'
    sudo rm -rf /usr/local/lib/android /opt/hostedtoolcache 2>/dev/null || true
  fi
  df -h / | tail -n1
}

build_local_builder_image() {
  local src="$WORK_DIR/builder-image-src" dockerfile context
  log 'Membangun image Docker builder dari Dockerfile source (sekitar 15-25 menit)...'
  # Export commit asli (tanpa patch package ID) agar sama dengan image upstream.
  rm -rf "$src"
  mkdir -p "$src"
  git -C "$UPSTREAM_DIR" archive HEAD | tar -x -C "$src"
  dockerfile="$src/scripts/Dockerfile"
  [[ -f "$dockerfile" ]] || fail "Dockerfile builder tidak ditemukan di source: scripts/Dockerfile"
  if grep -Eq '^[[:space:]]*(COPY|ADD)[[:space:]]+(--[A-Za-z]+=[^[:space:]]+[[:space:]]+)*\.?/?scripts/' "$dockerfile"; then
    context="$src"
  else
    context="$src/scripts"
  fi
  log "Konteks build image: $context"
  # Container yang sudah ada tetap memakai image lamanya, jadi hapus dulu.
  remove_builder_containers
  docker image rm -f "$BUILDER_IMAGE" >/dev/null 2>&1 || true
  free_runner_space
  # 1.6.24 (run 29 Des 2026, arm & x86_64): "Could not resolve 'apt.llvm.org'" sesaat saja sudah menggagalkan seluruh
  # job. Sekarang apt di dalam image mengulang unduhannya sendiri, dan build image diulang bila gangguannya jaringan.
  awk '{ print } $1 == "FROM" && !done { print "RUN echo \047Acquire::Retries \"10\";\047 > /etc/apt/apt.conf.d/80-destian-retries"; done = 1 }' \
    "$dockerfile" > "$dockerfile.destian" && mv "$dockerfile.destian" "$dockerfile"
  local try=1 attempt_log="$WORK_DIR/image-build-attempt.log"
  local net_re="$NETWORK_FAILURE_PATTERN|Could not resolve|Unable to fetch some archives|Temporary failure resolving|Connection failed|Hash Sum mismatch|TLS handshake timeout|i/o timeout|50[234] (Bad Gateway|Service|Gateway)"
  : > "$DIST_DIR/image-build.log"
  while :; do
    if DOCKER_BUILDKIT=1 docker build --progress=plain --tag "$BUILDER_IMAGE" --file "$dockerfile" "$context" \
        > "$attempt_log" 2>&1; then
      cat "$attempt_log" >> "$DIST_DIR/image-build.log"
      break
    fi
    cat "$attempt_log" >> "$DIST_DIR/image-build.log"
    log "Build image Docker gagal (percobaan $try dari $IMAGE_BUILD_ATTEMPTS). 60 baris terakhir:"
    tail -n 60 "$attempt_log" || true
    if (( try >= IMAGE_BUILD_ATTEMPTS )) || ! grep -Eqi "$net_re" "$attempt_log"; then
      fail 'Gagal membangun image Docker builder dari Dockerfile source. Lihat image-build.log pada artifact.'
    fi
    log "Gangguan jaringan saat membangun image; diulang setelah ${RETRY_DELAY}s."
    sleep "$((10#$RETRY_DELAY))"
    try=$((try + 1))
  done
  docker image inspect "$BUILDER_IMAGE" >/dev/null 2>&1 || fail "Image $BUILDER_IMAGE tidak ada setelah build."
  rm -rf "$src"
  BUILDER_IMAGE_SOURCE='local'
  IMAGE_BUILT_LOCALLY=true
  log "Image builder lokal siap: $BUILDER_IMAGE"
}

ensure_builder_image() {
  local detected try pulled=false status=0
  detected="$(grep -hoE 'ghcr\.io/[A-Za-z0-9._-]+/package-builder' "$UPSTREAM_DIR/scripts/run-docker.sh" 2>/dev/null | head -n1 || true)"
  if [[ -n "$detected" ]]; then BUILDER_IMAGE="$detected:latest"; fi
  case "$BUILDER_IMAGE_MODE" in
    pull)
      log "Mode image 'pull': memakai $BUILDER_IMAGE apa adanya."
      return 0 ;;
    local)
      build_local_builder_image
      return 0 ;;
  esac
  log "Mengecek kecocokan image Docker builder ($BUILDER_IMAGE) dengan source..."
  for try in 1 2 3; do
    if docker pull --quiet "$BUILDER_IMAGE" >/dev/null; then pulled=true; break; fi
    log "docker pull gagal (percobaan $try dari 3)."
    if (( try < 3 )); then sleep 20; fi
  done
  if [[ "$pulled" != 'true' ]] && ! docker image inspect "$BUILDER_IMAGE" >/dev/null 2>&1; then
    fail "Image $BUILDER_IMAGE tidak dapat diunduh dan tidak ada di lokal."
  fi
  builder_image_check || status=$?
  case "$status" in
    0) log 'NDK image cocok dengan source. Image upstream dipakai.' ;;
    1)
      log 'NDK image TIDAK cocok dengan source -> membangun image dari Dockerfile source.'
      build_local_builder_image ;;
    *)
      log 'Memakai image upstream. Bila build berhenti dengan "NDK not pointing at a directory", image dibangun otomatis lalu build diulang.' ;;
  esac
}

ensure_builder_image

[[ -n "$REPO_URL" ]] || fail 'Isi TERMUX_DESTIAN_REPO_URL (URL https repo apt com.destian.termux).'
python3 "$ROOT_DIR/scripts/patch-destian-upstream.py" "$UPSTREAM_DIR" "$REPO_URL"
# 1.6.26 (run 7, 30 Des 2026): archive.hadrons.org mati dan seluruh build gagal. Bila alamat resep tidak bisa diunduh,
# arsip publik dicoba (sha256 wajib sama). Gagal memasang jaring pengaman ini tidak boleh menghentikan build.
python3 "$ROOT_DIR/scripts/patch-download-fallback.py" "$UPSTREAM_DIR" \
  || log 'PERINGATAN: cadangan unduhan umum tidak terpasang; build tetap lanjut.'

log 'Membersihkan environment Docker upstream untuk mencegah sisa build package ID lain...'
(
  cd "$UPSTREAM_DIR"
  ./scripts/run-docker.sh ./clean.sh
) 2>&1 | tee "$DIST_DIR/clean.log"

# ---------------------------------------------------------------------------------------------
# 1.6.19 - SAMBUNG PROGRES dan BATAS WAKTU.
# Paket wajib LENGKAP = ratusan resep per arsitektur, bisa melewati satu job 6 jam. Dulu job yang kehabisan waktu
# dibatalkan GitHub dan SEMUA hasilnya hilang, sehingga run berikutnya mulai dari nol. Sekarang:
#   - build dihentikan sendiri sebelum batas job (sisa waktu untuk menyimpan hasil dan membuat APK),
#   - paket yang sudah selesai (.deb + penanda versi) disimpan ke TERMUX_PROGRESS_DIR,
#   - run berikutnya (cache ditaruh workflow) memulihkannya lewat scripts/progress-container.sh dan HANYA membangun sisanya.
# Hanya untuk build SATU arsitektur: upstream menukar isi /data saat arsitektur berganti, jadi progres campuran tidak aman.
PROGRESS_DIR="${TERMUX_PROGRESS_DIR:-}"
BUILDER_CONTAINER="${CONTAINER_NAME:-termux-package-builder}"
BUILD_RESERVE_SECONDS="${TERMUX_BUILD_RESERVE_SECONDS:-1800}"
BUILD_MIN_SECONDS="${TERMUX_BUILD_MIN_SECONDS:-300}"
BUILD_TIMED_OUT=false

progress_enabled() { [[ -n "$PROGRESS_DIR" ]] && (( ${#ARCH_ARRAY[@]} == 1 )); }

restore_progress() {
  progress_enabled || return 0
  if [[ ! -d "$PROGRESS_DIR/built-packages" || ! -d "$PROGRESS_DIR/debs" ]]; then
    log 'Progres build sebelumnya: tidak ada, build dimulai dari awal.'
    return 0
  fi
  log "Memulihkan progres build sebelumnya ($(find "$PROGRESS_DIR/debs" -name '*.deb' | wc -l) berkas .deb)..."
  mkdir -p "$UPSTREAM_DIR/output" "$UPSTREAM_DIR/.destian-progress"
  rm -rf "$UPSTREAM_DIR/.destian-progress/built-packages"
  cp -a "$PROGRESS_DIR/debs/." "$UPSTREAM_DIR/output/"
  cp -a "$PROGRESS_DIR/built-packages" "$UPSTREAM_DIR/.destian-progress/built-packages"
  install -m 0755 "$ROOT_DIR/scripts/progress-container.sh" "$UPSTREAM_DIR/destian-progress.sh"
  if ! { cd "$UPSTREAM_DIR" && ./scripts/run-docker.sh ./destian-progress.sh; } 2>&1 | tee "$DIST_DIR/progress-restore.log"; then
    # Pemulihan setengah jalan = prefix tidak konsisten. Lebih aman mulai dari nol daripada membangun di atas sisa itu.
    log 'PERINGATAN: progres gagal dipulihkan. Dibuang; build dimulai dari awal.'
    rm -f "$UPSTREAM_DIR"/output/*.deb
    ( cd "$UPSTREAM_DIR" && ./scripts/run-docker.sh ./clean.sh ) 2>&1 | tee -a "$DIST_DIR/progress-restore.log" || true
  fi
  rm -rf "$UPSTREAM_DIR/.destian-progress" "$UPSTREAM_DIR/destian-progress.sh"
}

save_progress() {
  progress_enabled || return 0
  [[ -d "$UPSTREAM_DIR/output" ]] || return 0
  local tmp="${PROGRESS_DIR%/}.tmp" deb kept=0 name owner
  rm -rf "$tmp"
  mkdir -p "$tmp/debs"
  # Penanda dibaca dari container (docker cp juga bekerja pada container yang sudah berhenti).
  if ! docker cp "$BUILDER_CONTAINER:/data/data/.built-packages" "$tmp/built-packages" >/dev/null 2>&1; then
    log 'Progres tidak disimpan: penanda paket selesai tidak terbaca dari container.'
    rm -rf "$tmp"
    return 0
  fi
  for deb in "$UPSTREAM_DIR"/output/*.deb; do
    [[ -f "$deb" ]] || continue
    # .deb yang terpotong (build dihentikan saat menulis) tidak boleh ikut disimpan.
    if dpkg-deb --fsys-tarfile "$deb" 2>/dev/null | tar -t >/dev/null 2>&1; then
      cp -p "$deb" "$tmp/debs/"
      kept=$((kept + 1))
    else
      name="$(dpkg-deb -f "$deb" Package 2>/dev/null || true)"; owner="${name%-static}"
      rm -f "$deb"
      # Nama kosong (berkas bukan .deb sama sekali): jangan sentuh penanda, "$tmp/built-packages/" adalah direktori.
      if [[ -n "$name" ]]; then rm -f "$tmp/built-packages/$name" "$tmp/built-packages/$owner"; fi
      log "Progres: $deb rusak, dibuang."
    fi
  done
  rm -rf "$PROGRESS_DIR"
  mv "$tmp" "$PROGRESS_DIR"
  log "Progres disimpan: $kept berkas .deb, $(find "$PROGRESS_DIR/built-packages" -type f | wc -l) paket selesai ($(du -sh "$PROGRESS_DIR" | cut -f1))."
}

restore_progress

BUILD_ARGS=(--architectures "$ARCH_INPUT")
if [[ "${ANDROID10,,}" == 'true' ]]; then BUILD_ARGS+=(--android10); fi
if [[ "${SKIP_UNNEEDED,,}" == 'true' ]]; then BUILD_ARGS+=(--no-build-unneeded-subpackages); fi
if [[ -n "$PACKAGE_LIST" ]]; then BUILD_ARGS+=(--packages-post-additional "$PACKAGE_LIST"); fi

# ---------------------------------------------------------------------------------------------
# Mode lanjut-saat-error. Dipanggil setelah sebuah percobaan gagal. Bila paket yang gagal bisa dilewati dengan
# aman, resep diubah dan build dilanjutkan (return 0). Bila tidak (return 1), pemanggil berhenti seperti biasa.
# Aturan, berurutan:
#   0. Paket WAJIB INTI (config/paket-wajib-inti.txt) tidak pernah dibuang: build berhenti.
#   0b. (1.6.23) Paket bawaan yang hanya pelengkap (command-not-found) dikeluarkan dari build-bootstraps.sh.
#   1. Paket tambahan (wajib lengkap / profil / TERMUX_EXTRA_PACKAGES) yang gagal dibuang dari daftar; bootstrap tetap dibuat.
#   2. Paket yang hanya dipakai saat build (TERMUX_PKG_BUILD_DEPENDS, mis. docbook-xml untuk dokumen apt) dilepas
#      dari paket yang memintanya.
#   3. (1.6.8) Dependensi runtime yang gagal: paket tambahan yang memerlukannya dibuang (bukan INTI); bila yang butuh
#      adalah INTI atau bootstrap dasar, tidak pernah dilewati diam-diam (bootstrap akan rusak): build berhenti dan
#      penyebabnya dilaporkan di failure-summary.txt.
# Paket yang sama tidak dilewati dua kali, dan jumlahnya dibatasi MAX_SKIPPED.
# ---------------------------------------------------------------------------------------------
SKIPPED_COUNT=0
: > "$SKIPPED_PACKAGES_FILE"

remove_from_package_list() {
  local victim="$1" item
  local -a kept=()
  for item in "${PACKAGE_ARRAY[@]}"; do
    [[ "$item" == "$victim" ]] || kept+=("$item")
  done
  PACKAGE_ARRAY=("${kept[@]}")
  PACKAGE_LIST="$(IFS=,; echo "${PACKAGE_ARRAY[*]-}")"
  BUILD_ARGS=(--architectures "$ARCH_INPUT")
  if [[ "${ANDROID10,,}" == 'true' ]]; then BUILD_ARGS+=(--android10); fi
  if [[ "${SKIP_UNNEEDED,,}" == 'true' ]]; then BUILD_ARGS+=(--no-build-unneeded-subpackages); fi
  if [[ -n "$PACKAGE_LIST" ]]; then BUILD_ARGS+=(--packages-post-additional "$PACKAGE_LIST"); fi
}

# Paket BAWAAN upstream yang hanya pelengkap: bila gagal, boleh dikeluarkan dari daftar di build-bootstraps.sh.
# Bootstrap tetap berjalan tanpa paket ini (hanya saran "paket apa yang dipasang" saat perintah tak dikenal).
OPTIONAL_BASE_PACKAGES=('command-not-found')

drop_optional_base_package() {
  local victim="$1" script="$UPSTREAM_DIR/scripts/build-bootstraps.sh" line_re item
  local -a base=()
  has_package "$victim" "${OPTIONAL_BASE_PACKAGES[@]}" || return 1
  line_re="^([[:space:]]*)PACKAGES\\+=\\(\"$victim\"\\)[[:space:]]*(#.*)?\$"
  grep -Eq "$line_re" "$script" 2>/dev/null || return 1
  # Jangan dikeluarkan bila paket lain di bootstrap memerlukannya.
  while IFS= read -r item; do
    [[ "$item" == "$victim" ]] || base+=("$item")
  done < <(sed -n -E 's/^[[:space:]]*PACKAGES\+=\("([A-Za-z0-9+_.-]+)"\).*/\1/p' "$script")
  base+=(${PACKAGE_ARRAY[@]+"${PACKAGE_ARRAY[@]}"})
  if ((${#base[@]} > 0)) \
     && python3 "$ROOT_DIR/scripts/skip_package.py" dependents "$UPSTREAM_DIR" "$victim" "${base[@]}" >/dev/null 2>&1; then
    return 1
  fi
  sed -i -E "s/$line_re/\\1:  # destian: $victim dikeluarkan dari bootstrap (gagal dibangun)/" "$script"
  if ((${#PACKAGE_ARRAY[@]} > 0)) && has_package "$victim" "${PACKAGE_ARRAY[@]}"; then
    remove_from_package_list "$victim"
  fi
}

try_skip_failed_package() {
  local attempt_log="$1" failed_pkg changed prev_action item victim
  local -a droppable=() victims=()
  [[ "${CONTINUE_ON_ERROR,,}" == 'true' ]] || return 1
  # Pelaku sebenarnya = paket yang SEDANG dibangun saat gagal. Pesan "Failed to build package" menyebut paket
  # tingkat atas (mis. `apt`) walau yang gagal diunduh adalah dependensinya (`docbook-xml`), jadi dipakai hanya
  # sebagai cadangan.
  failed_pkg="$(current_building_package "$attempt_log" || true)"
  if [[ -z "$failed_pkg" ]]; then
    failed_pkg="$(grep -Eo "Failed to build package '[^']+'" "$attempt_log" 2>/dev/null | tail -n 1 \
      | sed -E "s/^Failed to build package '//; s/'\$//" || true)"
  fi
  if [[ -z "$failed_pkg" ]]; then
    log 'Mode lanjut: paket yang gagal tidak teridentifikasi dari log, tidak ada yang bisa dilewati.'
    return 1
  fi
  if (( SKIPPED_COUNT >= 10#$MAX_SKIPPED )); then
    log "Mode lanjut: batas $MAX_SKIPPED paket yang boleh dilewati sudah tercapai (gagal lagi: $failed_pkg)."
    return 1
  fi
  # Catatan tindakan terakhir untuk paket ini (kosong bila belum pernah). Dibaca supaya satu paket tidak dilewati dua kali
  # dengan cara yang sama (mencegah putaran tanpa akhir), tetapi pelepasan BUILD_DEPENDS yang ternyata belum cukup
  # masih boleh dilanjutkan ke aturan 3 (dependensi runtime) di bawah.
  prev_action="$(awk -F'\t' -v p="$failed_pkg" '$1 == p { a = $2 } END { print a }' "$SKIPPED_PACKAGES_FILE")"
  if [[ "$prev_action" == *'dependensi runtime'* ]] \
     || { [[ -n "$prev_action" ]] && [[ "$prev_action" != *'dilepas dari BUILD_DEPENDS'* ]] && [[ "$prev_action" != *'paket tambahan dibuang'* ]]; }; then
    log "Mode lanjut: $failed_pkg sudah pernah dilewati tetapi masih gagal; tidak ada lagi yang bisa dilewati."
    return 1
  fi
  # Aturan 0 (1.6.8): paket WAJIB INTI tidak pernah dibuang diam-diam.
  if ((${#PROTECTED_PACKAGES[@]} > 0)) && has_package "$failed_pkg" "${PROTECTED_PACKAGES[@]}"; then
    log "Mode lanjut: '$failed_pkg' adalah paket WAJIB INTI (config/paket-wajib-inti.txt), tidak dibuang. Build berhenti supaya masalahnya terlihat."
    return 1
  fi
  # Aturan 0b (1.6.23): paket bawaan yang hanya pelengkap dikeluarkan dari daftar bootstrap.
  if [[ -z "$prev_action" ]] && drop_optional_base_package "$failed_pkg"; then
    SKIPPED_COUNT=$((SKIPPED_COUNT + 1))
    printf '%s\tpaket bawaan pelengkap dikeluarkan dari bootstrap\n' "$failed_pkg" >> "$SKIPPED_PACKAGES_FILE"
    log "Mode lanjut: paket pelengkap '$failed_pkg' gagal dibangun, DIKELUARKAN dari bootstrap. Build dilanjutkan tanpa paket itu."
    printf '::warning::Paket %s gagal dibangun dan dikeluarkan dari bootstrap (hanya pelengkap).\n' "$failed_pkg"
    return 0
  fi
  if [[ -z "$prev_action" ]] && ((${#PACKAGE_ARRAY[@]} > 0)) && has_package "$failed_pkg" "${PACKAGE_ARRAY[@]}"; then
    remove_from_package_list "$failed_pkg"
    SKIPPED_COUNT=$((SKIPPED_COUNT + 1))
    printf '%s\tpaket tambahan dibuang dari daftar bootstrap\n' "$failed_pkg" >> "$SKIPPED_PACKAGES_FILE"
    log "Mode lanjut: paket tambahan '$failed_pkg' gagal dibangun, DIBUANG dari bootstrap. Build dilanjutkan tanpa paket itu."
    printf '::warning::Paket %s gagal dibangun dan dibuang dari bootstrap (mode lanjut-saat-error).\n' "$failed_pkg"
    return 0
  fi
  if [[ -z "$prev_action" ]] && changed="$(python3 "$ROOT_DIR/scripts/skip_package.py" strip "$UPSTREAM_DIR" "$failed_pkg" 2>/dev/null)"; then
    SKIPPED_COUNT=$((SKIPPED_COUNT + 1))
    printf '%s\tdilepas dari BUILD_DEPENDS: %s\n' "$failed_pkg" "$(tr '\n' ' ' <<< "$changed")" >> "$SKIPPED_PACKAGES_FILE"
    log "Mode lanjut: '$failed_pkg' hanya dipakai saat build (BUILD_DEPENDS) dan gagal dibangun; dilepas dari: $(tr '\n' ' ' <<< "$changed")"
    printf '::warning::Paket %s gagal dibangun dan dilewati (hanya dependensi build). Build dilanjutkan.\n' "$failed_pkg"
    return 0
  fi
  # Aturan 3 (1.6.8): yang gagal adalah dependensi RUNTIME, bukan paket yang diminta (mis. krb5 untuk dnsutils, libicu
  # untuk php). Bila yang memerlukannya hanya paket tambahan yang boleh dibuang, paket-paket itu dikeluarkan dan build
  # dilanjutkan, daripada seluruh build berjam-jam berhenti karena satu dependensi. Bila paket INTI (atau bootstrap
  # dasar) ikut memerlukannya, tidak ada yang bisa dibuang dan build berhenti seperti sebelumnya.
  for item in ${PACKAGE_ARRAY[@]+"${PACKAGE_ARRAY[@]}"}; do
    if ((${#PROTECTED_PACKAGES[@]} > 0)) && has_package "$item" "${PROTECTED_PACKAGES[@]}"; then continue; fi
    droppable+=("$item")
  done
  if ((${#droppable[@]} > 0)); then
    mapfile -t victims < <(python3 "$ROOT_DIR/scripts/skip_package.py" dependents "$UPSTREAM_DIR" "$failed_pkg" "${droppable[@]}" 2>/dev/null || true)
  fi
  if ((${#victims[@]} > 0)); then
    if ((${#PROTECTED_PACKAGES[@]} > 0)) \
       && python3 "$ROOT_DIR/scripts/skip_package.py" dependents "$UPSTREAM_DIR" "$failed_pkg" "${PROTECTED_PACKAGES[@]}" >/dev/null 2>&1; then
      log "Mode lanjut: '$failed_pkg' juga dibutuhkan paket WAJIB INTI, jadi tidak ada yang bisa dibuang. Build berhenti."
      return 1
    fi
    if (( SKIPPED_COUNT + ${#victims[@]} > 10#$MAX_SKIPPED )); then
      log "Mode lanjut: membuang ${#victims[@]} paket yang memerlukan '$failed_pkg' melewati batas $MAX_SKIPPED paket. Build berhenti."
      return 1
    fi
    for victim in "${victims[@]}"; do
      remove_from_package_list "$victim"
      printf '%s\tdibuang karena dependensinya (%s) gagal dibangun\n' "$victim" "$failed_pkg" >> "$SKIPPED_PACKAGES_FILE"
      printf '::warning::Paket %s dibuang dari bootstrap karena dependensinya (%s) gagal dibangun.\n' "$victim" "$failed_pkg"
    done
    SKIPPED_COUNT=$((SKIPPED_COUNT + ${#victims[@]}))
    printf '%s\tdependensi runtime yang gagal dibangun; paket yang dibuang: %s\n' "$failed_pkg" "$(IFS=' '; echo "${victims[*]}")" >> "$SKIPPED_PACKAGES_FILE"
    log "Mode lanjut: '$failed_pkg' (dependensi runtime) gagal dibangun. Paket yang memerlukannya DIBUANG dari bootstrap: $(IFS=' '; echo "${victims[*]}"). Build dilanjutkan tanpa paket itu."
    return 0
  fi
  log "Mode lanjut: '$failed_pkg' dibutuhkan saat runtime oleh bootstrap, tidak aman dilewati diam-diam. Build berhenti."
  return 1
}

# 1.6.24: paket di daftar yang TIDAK punya resep di source upstream (btop di ref infra-improvs) dikeluarkan SEBELUM
# build. Upstream hanya mengabaikan errornya saat build, lalu perakitan di AKHIR gagal dengan
# "No deb file found for package" setelah berjam-jam.
package_has_recipe() {
  local name="$1" dir
  for dir in packages root-packages x11-packages; do
    [[ -f "$UPSTREAM_DIR/$dir/$name/build.sh" ]] && return 0
    [[ "$name" == *-static && -f "$UPSTREAM_DIR/$dir/${name%-static}/build.sh" ]] && return 0
    compgen -G "$UPSTREAM_DIR/$dir/*/$name.subpackage.sh" >/dev/null && return 0
  done
  return 1
}

drop_packages_without_recipe() {
  local item
  local -a wanted=(${PACKAGE_ARRAY[@]+"${PACKAGE_ARRAY[@]}"})
  # Tanpa resep bash berarti susunan source tidak dikenal: jangan menebak.
  package_has_recipe bash || return 0
  for item in ${wanted[@]+"${wanted[@]}"}; do
    package_has_recipe "$item" && continue
    if ((${#PROTECTED_PACKAGES[@]} > 0)) && has_package "$item" "${PROTECTED_PACKAGES[@]}"; then
      fail "Paket WAJIB INTI '$item' tidak punya resep di source upstream ($UPSTREAM_REF)."
    fi
    remove_from_package_list "$item"
    printf '%s\ttidak ada resep di source upstream\n' "$item" >> "$SKIPPED_PACKAGES_FILE"
    printf '::warning::Paket %s tidak ada di source upstream (%s); dikeluarkan dari bootstrap.\n' "$item" "$UPSTREAM_REF"
  done
}
drop_packages_without_recipe

# 1.6.25 (run 6, 29 Des 2026): build-bootstraps.sh upstream, tanpa --no-clean, menjalankan clean.sh dan menghapus
# semua .deb di output/ SETIAP kali dipanggil. Akibatnya percobaan ulang (termasuk setelah satu paket dibuang)
# mengulang dari nol (±190 paket dibangun 580-785 kali sampai waktu habis), dan progres yang dipulihkan dari run
# sebelumnya langsung terhapus. Lingkungan sudah dibersihkan kit di atas, jadi --no-clean aman di sini.
# Hanya untuk SATU arsitektur (sama dengan sambung progres); build gabungan tetap memakai pembersihan upstream.
NO_CLEAN_ARGS=()
if (( ${#ARCH_ARRAY[@]} == 1 )); then
  if grep -q -- '--no-clean)' "$BUILDER_FILE"; then
    NO_CLEAN_ARGS=(--no-clean)
  else
    log 'PERINGATAN: build-bootstraps.sh tidak mengenal --no-clean; percobaan ulang dan sambung progres akan membangun dari awal.'
  fi
fi

log 'Mulai build bootstrap dari source package...'
: > "$DIST_DIR/build.log"
BUILD_OK=false
UPSTREAM_EXIT_CODE_IGNORED=0
attempt=1
while :; do
  ATTEMPT_LOG="$WORK_DIR/build-attempt-$attempt.log"
  log "Build percobaan $attempt dari $BUILD_ATTEMPTS..."
  # Buang arsip sisa percobaan sebelumnya: arsip yang ada setelah percobaan ini harus dibuat oleh percobaan ini.
  rm -f "$UPSTREAM_DIR"/bootstrap-*.zip 2>/dev/null || true
  BUILD_RC=0
  # Batas waktu: berhenti sendiri sebelum job dibatalkan GitHub, supaya progres sempat disimpan.
  limit_cmd=()
  stop_at=0
  if [[ "${DTP_JOB_DEADLINE:-}" =~ ^[0-9]+$ ]]; then
    stop_at=$(( DTP_JOB_DEADLINE - BUILD_RESERVE_SECONDS ))
    remaining=$(( stop_at - $(date +%s) ))
    # Sisa waktu sedikit TIDAK boleh menggagalkan build yang sebenarnya cepat selesai (mis. semua paket sudah dipulihkan
    # dari progres), jadi selalu diberi minimal 5 menit; bila ternyata tidak cukup, build dipotong dan progres disimpan.
    (( remaining >= BUILD_MIN_SECONDS )) || remaining="$BUILD_MIN_SECONDS"
    limit_cmd=(timeout --kill-after=60 "$remaining")
  fi
  { cd "$UPSTREAM_DIR" && ${limit_cmd[@]+"${limit_cmd[@]}"} ./scripts/run-docker.sh ./scripts/build-bootstraps.sh ${NO_CLEAN_ARGS[@]+"${NO_CLEAN_ARGS[@]}"} "${BUILD_ARGS[@]}"; } 2>&1 \
      | tee -a "$DIST_DIR/build.log" | tee "$ATTEMPT_LOG" || BUILD_RC=$?
  if (( BUILD_RC == 0 )); then
    BUILD_OK=true
    break
  fi
  # Exit code bukan nol tidak selalu berarti gagal (lihat bootstrap_completed_despite_exit_code).
  if bootstrap_completed_despite_exit_code "$ATTEMPT_LOG"; then
    log "Upstream keluar dengan kode $BUILD_RC, tetapi log-nya menyatakan semua bootstrap selesai dan arsip ZIP utuh. Dianggap BERHASIL (EXIT trap upstream melaporkan kode 1 walau build sukses)."
    UPSTREAM_EXIT_CODE_IGNORED="$BUILD_RC"
    BUILD_OK=true
    break
  fi
  # Waktu habis BUKAN kegagalan paket: jangan dibuang dari bootstrap dan jangan diulang. Hentikan container supaya
  # tidak ada proses yatim, lalu keluar dari loop; progres disimpan sesudahnya dan run berikutnya melanjutkan.
  if (( ${#limit_cmd[@]} > 0 )) && (( BUILD_RC == 124 || BUILD_RC == 137 )) && (( $(date +%s) >= stop_at - 30 )); then
    log 'Batas waktu build tercapai. Build dihentikan; paket yang sudah selesai akan disimpan.'
    BUILD_TIMED_OUT=true
    docker stop -t 30 "$BUILDER_CONTAINER" >/dev/null 2>&1 || true
    break
  fi
  # Image tidak cocok dengan source: bangun image yang cocok lalu ulangi (tidak dihitung sebagai percobaan baru).
  if [[ "$BUILDER_IMAGE_MODE" != 'pull' && "$IMAGE_BUILT_LOCALLY" != 'true' ]] \
      && grep -Fq 'NDK not pointing at a directory' "$ATTEMPT_LOG"; then
    log 'Image Docker builder tidak cocok dengan NDK yang diharapkan source. Membangun image yang cocok lalu mengulang build...'
    build_local_builder_image
    continue
  fi
  if (( attempt >= 10#$BUILD_ATTEMPTS )); then
    if try_skip_failed_package "$ATTEMPT_LOG"; then continue; fi
    break
  fi
  if [[ "$(last_download_failure_kind "$ATTEMPT_LOG")" == 'dead' ]]; then
    log 'Kegagalan permanen: URL source sudah tidak ada di server (HTTP 404/410). Mengulang build tidak akan membantu, jadi tidak diulang.'
    if try_skip_failed_package "$ATTEMPT_LOG"; then continue; fi
    break
  fi
  attempt_tail="$(tail -n 200 "$ATTEMPT_LOG")"
  if ! grep -Eqi "$NETWORK_FAILURE_PATTERN" <<< "$attempt_tail"; then
    log 'Kegagalan tidak tampak seperti masalah download/jaringan (tidak ada pola itu di 200 baris terakhir log). Build tidak diulang.'
    if try_skip_failed_package "$ATTEMPT_LOG"; then continue; fi
    break
  fi
  log 'Kegagalan terdeteksi sebagai masalah download/jaringan.'
  # Alihkan dulu ke mirror (bila ada) SEBELUM menunggu host pulih. Host yang sudah dialihkan tidak didaftarkan
  # ke cek koneksi, kalau tidak percobaan ulang tetap menunggu host yang memang sudah tidak dipakai lagi.
  apply_mirrors_after_failure "$ATTEMPT_LOG"
  register_failed_hosts "$ATTEMPT_LOG"
  if ! wait_for_sources 'sebelum percobaan ulang'; then
    log 'Server sumber belum pulih; percobaan ulang dibatalkan.'
    break
  fi
  if [[ "$MIRROR_APPLIED" == 'true' ]]; then
    log 'Sumber dialihkan ke mirror; percobaan ulang langsung dijalankan tanpa jeda.'
  else
    log "Menunggu ${RETRY_DELAY}s sebelum mencoba lagi..."
    sleep "$((10#$RETRY_DELAY))"
  fi
  attempt=$((attempt + 1))
done
save_progress
if [[ "$BUILD_TIMED_OUT" == 'true' ]]; then
  write_failure_summary \
    'Build dihentikan karena batas waktu job (bukan karena paket gagal).' \
    'Paket yang sudah selesai TERSIMPAN. Buka halaman run lalu klik "Re-run failed jobs" (atau jalankan ulang workflow dengan input yang sama): build melanjutkan dari paket yang belum selesai.'
  fail 'Batas waktu build tercapai; progres disimpan. Jalankan ulang untuk melanjutkan (Re-run failed jobs).'
fi
if [[ "$BUILD_OK" != 'true' ]]; then
  diagnose_failure "$ATTEMPT_LOG"
  fail "Build gagal setelah $attempt percobaan. Cari 'Failed to build package' dan 'Failed to download' di build.log."
fi
export BUILD_ATTEMPTS_USED="$attempt"
export SKIPPED_PACKAGES_FILE APPLIED_RECIPE_PATCHES_FILE
if [[ -s "$SKIPPED_PACKAGES_FILE" ]]; then
  cp -f "$SKIPPED_PACKAGES_FILE" "$DIST_DIR/skipped-packages.txt"
  log "PERINGATAN: $SKIPPED_COUNT paket dilewati (mode lanjut-saat-error). Bootstrap tetap dibuat tanpa paket itu:"
  sed 's/^/  - /' "$SKIPPED_PACKAGES_FILE"
fi
export UPSTREAM_EXIT_CODE_IGNORED
export BUILDER_IMAGE_SOURCE
export APPLIED_OVERRIDES_FILE APPLIED_URL_OVERRIDES_FILE APPLIED_MIRRORS_FILE

for arch in "${ARCH_ARRAY[@]}"; do
  archive="$UPSTREAM_DIR/bootstrap-$arch.zip"
  [[ -s "$archive" ]] || fail "Bootstrap tidak ditemukan atau kosong untuk arsitektur $arch: $archive"
  cp -f "$archive" "$DIST_DIR/"
done

EXPECT_7ZIP=false
if ((${#PACKAGE_ARRAY[@]} > 0)) && has_package 7zip "${PACKAGE_ARRAY[@]}"; then EXPECT_7ZIP=true; fi
EXPECTED_ARCHES="$ARCH_INPUT" EXPECT_7ZIP="$EXPECT_7ZIP" EXPECTED_APP_PACKAGE="$APP_PACKAGE" \
  bash "$ROOT_DIR/scripts/verify-bootstrap.sh" "$DIST_DIR" | tee "$DIST_DIR/validation.log"

(
  cd "$DIST_DIR"
  sha256sum bootstrap-*.zip > SHA256SUMS
)

if [[ "$REPO_PHASE" == 'inline' ]]; then
  TERMUX_ARCHITECTURES="$ARCH_INPUT" bash "$ROOT_DIR/scripts/build-apt-repo.sh"
else
  log 'Tahap repo apt ditunda (TERMUX_REPO_PHASE=later).'
fi

python3 - "$DIST_DIR/build-info.json" "$ROOT_DIR" <<'PY'
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

out = Path(sys.argv[1])
root = Path(sys.argv[2])
arch_value = os.environ.get("TERMUX_ARCHITECTURES", "aarch64")
if arch_value == "all":
    archs = ["aarch64", "arm", "i686", "x86_64"]
else:
    archs = list(dict.fromkeys(x for x in arch_value.split(",") if x))
profile = os.environ.get("TERMUX_PACKAGE_PROFILE", "standard")
profile_path = root / "config/package-profiles" / f"{profile}.txt"
packages = []
if profile_path.is_file():
    for line in profile_path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        packages.extend(x for x in line.replace(",", " ").split() if x)
custom = os.environ.get("TERMUX_EXTRA_PACKAGES", "")
packages.extend(x for x in custom.split(",") if x)
packages = list(dict.fromkeys(packages))


mandatory_mode = os.environ.get("TERMUX_MANDATORY_PACKAGES", "on").lower()


def read_list(name):
    path = root / "config" / name
    items = []
    wanted = mandatory_mode == "on" or (mandatory_mode == "core" and name == "paket-wajib-inti.txt")
    if wanted and path.is_file():
        for raw in path.read_text(encoding="utf-8").splitlines():
            items.extend(x for x in raw.split("#", 1)[0].replace(",", " ").split() if x)
    return list(dict.fromkeys(items))


mandatory_core = read_list("paket-wajib-inti.txt")
mandatory_rest = [x for x in read_list("paket-wajib.txt") if x not in mandatory_core]
overrides = []
applied = Path(os.environ.get("APPLIED_OVERRIDES_FILE", ""))
if applied.is_file():
    for line in applied.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == 4:
            overrides.append({"sha256_in_recipe": parts[0], "sha256_pinned": parts[1], "url": parts[2], "recipe": parts[3]})
url_overrides = []
applied_url = Path(os.environ.get("APPLIED_URL_OVERRIDES_FILE", ""))
if applied_url.is_file():
    for line in applied_url.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == 5:
            url_overrides.append({"package": parts[0], "version_in_recipe": parts[1], "version_pinned": parts[2], "url": parts[3], "recipe": parts[4]})
mirrors = []
applied_mirrors = Path(os.environ.get("APPLIED_MIRRORS_FILE", ""))
if applied_mirrors.is_file():
    for line in applied_mirrors.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) == 5:
            mirrors.append({"package": parts[0], "host_replaced": parts[1], "url_in_recipe": parts[2], "url_mirror": parts[3], "recipe": parts[4]})
recipe_patches = []
applied_rp = Path(os.environ.get("APPLIED_RECIPE_PATCHES_FILE", ""))
if applied_rp.is_file():
    for line in applied_rp.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) == 4:
            recipe_patches.append({"package": parts[0], "text_old": parts[1], "text_new": parts[2], "recipe": parts[3]})
skipped = []
skipped_file = Path(os.environ.get("SKIPPED_PACKAGES_FILE", ""))
if skipped_file.is_file():
    for line in skipped_file.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t", 1)
        if parts and parts[0]:
            skipped.append({"package": parts[0], "action": parts[1] if len(parts) > 1 else ""})
info = {
    "application_id": os.environ.get("TERMUX_APP_PACKAGE", "com.destian.termux"),
    "application_data_dir": "/data/data/" + os.environ.get("TERMUX_APP_PACKAGE", "com.destian.termux"),
    "termux_prefix": "/data/data/" + os.environ.get("TERMUX_APP_PACKAGE", "com.destian.termux") + "/files/usr",
    "architectures": archs,
    "package_profile": profile,
    "additional_packages": packages,
    "mandatory_packages_enabled": mandatory_mode != "off",
    "mandatory_mode": mandatory_mode,
    "mandatory_core": mandatory_core,
    "mandatory_packages": mandatory_rest,
    "android10_compatible_format": os.environ.get("TERMUX_ANDROID10", "false").lower() == "true",
    "skip_unneeded_subpackages": os.environ.get("TERMUX_SKIP_UNNEEDED_SUBPACKAGES", "true").lower() == "true",
    "skip_unneeded_subpackages_requested": os.environ.get("TERMUX_SKIP_UNNEEDED_REQUESTED", os.environ.get("TERMUX_SKIP_UNNEEDED_SUBPACKAGES", "true")).lower() == "true",
    "upstream_repository": os.environ.get("TERMUX_PACKAGES_REPO", "https://github.com/agnostic-apollo/termux-packages.git"),
    "upstream_ref": os.environ.get("TERMUX_PACKAGES_REF", "infra-improvs"),
    "upstream_commit": os.environ.get("UPSTREAM_COMMIT", "unknown"),
    "builder_image_source": os.environ.get("BUILDER_IMAGE_SOURCE", "pulled"),
    "source_checksum_overrides": overrides,
    "source_url_overrides": url_overrides,
    "source_mirrors": mirrors,
    "recipe_patches": recipe_patches,
    "skipped_packages": skipped,
    "build_attempts_used": int(os.environ.get("BUILD_ATTEMPTS_USED", "1")),
    "upstream_exit_code_ignored": int(os.environ.get("UPSTREAM_EXIT_CODE_IGNORED", "0")),
    "github_run_id": os.environ.get("GITHUB_RUN_ID", "local"),
    "github_run_number": os.environ.get("GITHUB_RUN_NUMBER", "local"),
    "created_utc": datetime.now(timezone.utc).isoformat(),
    "outputs": [f"bootstrap-{a}.zip" for a in archs],
}
out.write_text(json.dumps(info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
PY

log 'Build berhasil dan hasil lolos verifikasi.'
find "$DIST_DIR" -maxdepth 1 -type f -printf '%f (%k KB)\n' | sort
