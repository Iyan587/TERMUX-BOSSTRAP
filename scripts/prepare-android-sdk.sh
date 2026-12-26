#!/usr/bin/env bash
# Menyiapkan Android SDK + NDK untuk langkah Gradle (APK TERMUX DTP).
#
# Kenapa skrip ini ada (kit 1.3.9): scripts/build-bootstrap.sh menghapus /usr/local/lib/android (SDK bawaan
# runner) bila disk runner sempit (fungsi free_runner_space). Bootstrap tetap selesai, tetapi langkah Gradle
# sesudahnya gagal dengan "SDK location not found" (run 9, 6 Desember 2026). Skrip ini tidak lagi menganggap
# SDK runner masih ada:
#   1. bila ada SDK yang bisa ditulis lengkap dengan sdkmanager, SDK itu dipakai;
#   2. bila tidak, cmdline-tools diunduh dari dl.google.com ke ANDROID_SDK_DIR;
#   3. platform, build-tools, dan NDK yang dibutuhkan dtp-app dipasang lewat sdkmanager;
#   4. ANDROID_HOME / ANDROID_SDK_ROOT diekspor ke langkah berikutnya dan dtp-app/local.properties ditulis.
#
# Variabel (semua opsional):
#   DTP_PROJECT_DIR               folder proyek Gradle (bawaan: dtp-app)
#   ANDROID_SDK_DIR               tempat SDK dipasang bila SDK runner tidak ada (bawaan: $HOME/android-sdk)
#   ANDROID_RUNNER_SDK_DEFAULT    lokasi SDK bawaan runner (bawaan: /usr/local/lib/android/sdk)
#   ANDROID_BUILD_TOOLS_VERSION   versi build-tools yang dipasang (bawaan: 36.0.0)
#   ANDROID_CMDLINE_TOOLS_URL     URL zip cmdline-tools lengkap (menggantikan daftar build di bawah)
#   ANDROID_CMDLINE_TOOLS_BUILDS  nomor build cmdline-tools cadangan, dicoba sesudah build terbaru yang ditemukan di
#                                 indeks paket dl.google.com (bila indeks tidak terbaca, hanya daftar ini yang dipakai)
#   ANDROID_SDK_ATTEMPTS          jumlah percobaan unduh/pasang (bawaan: 3)
#   ANDROID_SDK_RETRY_SLEEP       jeda antar percobaan, detik (bawaan: 10)
set -Eeuo pipefail

log() { printf '[%s] %s\n' "$(date -u '+%Y-%m-%d %H:%M:%S UTC')" "$*"; }
warn() { log "[WARN] $*"; }
fail() {
  log "[ERROR] Android SDK tidak bisa disiapkan: $*" >&2
  exit 1
}

PROJECT_DIR="${DTP_PROJECT_DIR:-dtp-app}"
SDK_DIR="${ANDROID_SDK_DIR:-$HOME/android-sdk}"
RUNNER_SDK_DEFAULT="${ANDROID_RUNNER_SDK_DEFAULT:-/usr/local/lib/android/sdk}"
BUILD_TOOLS="${ANDROID_BUILD_TOOLS_VERSION:-36.0.0}"
TOOLS_BUILDS="${ANDROID_CMDLINE_TOOLS_BUILDS:-13114758 11479570 11076708}"
ATTEMPTS="${ANDROID_SDK_ATTEMPTS:-3}"
RETRY_SLEEP="${ANDROID_SDK_RETRY_SLEEP:-10}"

[[ "$ATTEMPTS" =~ ^[1-9][0-9]*$ ]] || fail "ANDROID_SDK_ATTEMPTS harus berupa bilangan bulat positif (nilai: '$ATTEMPTS')."
[[ "$RETRY_SLEEP" =~ ^[0-9]+$ ]] || fail "ANDROID_SDK_RETRY_SLEEP harus berupa bilangan bulat (nilai: '$RETRY_SLEEP')."

props="$PROJECT_DIR/gradle.properties"
[[ -f "$props" ]] || fail "$props tidak ditemukan; jalankan skrip ini dari root repo atau set DTP_PROJECT_DIR."

read_prop() {
  sed -n "s/^$1=//p" "$props" | head -n 1 | tr -d '[:space:]'
}
NDK_VERSION="$(read_prop ndkVersion)"
COMPILE_SDK="$(read_prop compileSdkVersion)"
[[ -n "$NDK_VERSION" ]] || fail "ndkVersion tidak ada di $props."
[[ "$COMPILE_SDK" =~ ^[0-9]+$ ]] || fail "compileSdkVersion di $props bukan angka (nilai: '$COMPILE_SDK')."
log "Dibutuhkan: platform android-$COMPILE_SDK, build-tools $BUILD_TOOLS, NDK $NDK_VERSION"

# sdkmanager butuh Java 17+. Langkah ini jalan sebelum JAVA_HOME dari GITHUB_ENV berlaku, jadi atur sendiri.
if [[ -n "${JAVA_HOME_17_X64:-}" && -d "${JAVA_HOME_17_X64}" ]]; then
  export JAVA_HOME="$JAVA_HOME_17_X64"
  export PATH="$JAVA_HOME/bin:$PATH"
  if [[ -n "${GITHUB_ENV:-}" ]]; then printf 'JAVA_HOME=%s\n' "$JAVA_HOME" >> "$GITHUB_ENV"; fi
fi
command -v java >/dev/null 2>&1 || fail "java tidak ditemukan (sdkmanager butuh Java 17). Set JAVA_HOME atau pasang JDK 17."

available_gb() {
  df --output=avail -BG "${1:-$HOME}" 2>/dev/null | tail -n1 | tr -dc '0-9' || true
}

find_sdkmanager() {
  local root="$1" candidate
  [[ -n "$root" ]] || return 1
  for candidate in "$root/cmdline-tools/latest/bin/sdkmanager" "$root"/cmdline-tools/*/bin/sdkmanager "$root/tools/bin/sdkmanager"; do
    if [[ -x "$candidate" ]]; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  return 1
}

# Nomor build cmdline-tools terbaru menurut indeks paket Google (kosong bila indeks tidak terbaca).
discover_latest_build() {
  curl -fsSL --connect-timeout 20 --max-time 60 'https://dl.google.com/android/repository/repository2-3.xml' 2>/dev/null \
    | grep -o 'commandlinetools-linux-[0-9]\+_latest\.zip' \
    | sed -E 's/^commandlinetools-linux-([0-9]+)_latest\.zip$/\1/' \
    | sort -n | tail -n 1 || true
}

download_cmdline_tools() {
  local dest="$1" tmp url build attempt latest seen=" " ok=1
  local -a urls=() builds=()
  tmp="$(mktemp -d)"
  if [[ -n "${ANDROID_CMDLINE_TOOLS_URL:-}" ]]; then
    urls+=("$ANDROID_CMDLINE_TOOLS_URL")
  else
    latest="$(discover_latest_build)"
    if [[ -n "$latest" ]]; then
      log "Build cmdline-tools terbaru menurut dl.google.com: $latest"
    else
      warn "Indeks paket dl.google.com tidak terbaca; memakai daftar build cadangan: $TOOLS_BUILDS"
    fi
    read -r -a builds <<< "$latest $TOOLS_BUILDS"
    for build in "${builds[@]}"; do
      [[ "$seen" == *" $build "* ]] && continue
      seen+="$build "
      urls+=("https://dl.google.com/android/repository/commandlinetools-linux-${build}_latest.zip")
    done
  fi
  for url in "${urls[@]}"; do
    for ((attempt = 1; attempt <= ATTEMPTS; attempt++)); do
      log "Mengunduh cmdline-tools: $url (percobaan $attempt/$ATTEMPTS)"
      if curl -fsSL --connect-timeout 20 --max-time 600 -o "$tmp/cmdline-tools.zip" "$url" \
        && unzip -tq "$tmp/cmdline-tools.zip" >/dev/null 2>&1; then
        ok=0
        break 2
      fi
      rm -f "$tmp/cmdline-tools.zip"
      if ((attempt < ATTEMPTS)); then sleep "$RETRY_SLEEP"; fi
    done
    warn "Unduhan dari $url gagal; mencoba sumber berikutnya (bila ada)."
  done
  if ((ok != 0)); then
    rm -rf "$tmp"
    fail "cmdline-tools tidak bisa diunduh dari dl.google.com (sudah mencoba ${#urls[@]} sumber). Periksa koneksi runner, atau set ANDROID_CMDLINE_TOOLS_URL."
  fi
  mkdir -p "$tmp/extract"
  unzip -q "$tmp/cmdline-tools.zip" -d "$tmp/extract"
  if [[ ! -f "$tmp/extract/cmdline-tools/bin/sdkmanager" ]]; then
    rm -rf "$tmp"
    fail "zip cmdline-tools tidak berisi cmdline-tools/bin/sdkmanager; isi arsip berubah."
  fi
  chmod +x "$tmp"/extract/cmdline-tools/bin/* 2>/dev/null || true
  mkdir -p "$dest/cmdline-tools"
  rm -rf "$dest/cmdline-tools/latest"
  mv "$tmp/extract/cmdline-tools" "$dest/cmdline-tools/latest"
  rm -rf "$tmp"
  log "cmdline-tools terpasang di $dest/cmdline-tools/latest"
}

# --- 1) pilih SDK -------------------------------------------------------------------------------
SDK_ROOT=""
SDKMANAGER=""
for candidate in "${ANDROID_HOME:-}" "${ANDROID_SDK_ROOT:-}" "$RUNNER_SDK_DEFAULT"; do
  [[ -n "$candidate" && -d "$candidate" && -w "$candidate" ]] || continue
  if SDKMANAGER="$(find_sdkmanager "$candidate")"; then
    SDK_ROOT="$candidate"
    break
  fi
  SDKMANAGER=""
done

if [[ -n "$SDK_ROOT" ]]; then
  log "Memakai SDK yang sudah ada: $SDK_ROOT"
else
  log "SDK bawaan runner tidak ada atau tidak bisa dipakai (ANDROID_HOME='${ANDROID_HOME:-}'). Memasang SDK sendiri di $SDK_DIR."
  SDK_ROOT="$SDK_DIR"
  mkdir -p "$SDK_ROOT"
  if ! SDKMANAGER="$(find_sdkmanager "$SDK_ROOT")"; then
    download_cmdline_tools "$SDK_ROOT"
    SDKMANAGER="$(find_sdkmanager "$SDK_ROOT")" || fail "sdkmanager tidak ditemukan di $SDK_ROOT setelah cmdline-tools dipasang."
  fi
fi

# --- 2) pastikan disk cukup (NDK sekitar 4 GB setelah diekstrak) -------------------------------------
avail="$(available_gb "$SDK_ROOT")"
log "Ruang disk kosong: ${avail:-?} GB"
if [[ -n "$avail" ]] && ((10#$avail < 10)) && [[ "${GITHUB_ACTIONS:-}" == 'true' ]] && command -v docker >/dev/null 2>&1; then
  log "Disk kurang dari 10 GB; membersihkan image dan container Docker bekas build bootstrap (hasilnya sudah ada di dist/)."
  docker system prune -af >/dev/null 2>&1 || true
  log "Ruang disk kosong sekarang: $(available_gb "$SDK_ROOT") GB"
fi

# --- 3) pasang komponen -------------------------------------------------------------------------
sdk() { "$SDKMANAGER" --sdk_root="$SDK_ROOT" "$@"; }

accept_licenses() {
  { yes 2>/dev/null || true; } | sdk --licenses >/dev/null 2>&1 || true
}

install_packages() {
  local attempt
  for ((attempt = 1; attempt <= ATTEMPTS; attempt++)); do
    if { yes 2>/dev/null || true; } | sdk --install "$@"; then
      return 0
    fi
    warn "sdkmanager gagal memasang: $* (percobaan $attempt/$ATTEMPTS)"
    if ((attempt < ATTEMPTS)); then sleep "$RETRY_SLEEP"; fi
  done
  return 1
}

accept_licenses

required=()
[[ -d "$SDK_ROOT/platform-tools" ]] || required+=("platform-tools")
[[ -d "$SDK_ROOT/platforms/android-$COMPILE_SDK" ]] || required+=("platforms;android-$COMPILE_SDK")
[[ -d "$SDK_ROOT/build-tools/$BUILD_TOOLS" ]] || required+=("build-tools;$BUILD_TOOLS")
if ((${#required[@]} > 0)); then
  log "Memasang: ${required[*]}"
  install_packages "${required[@]}" || fail "sdkmanager gagal memasang ${required[*]} setelah $ATTEMPTS percobaan."
else
  log "platform-tools, platforms;android-$COMPILE_SDK, dan build-tools;$BUILD_TOOLS sudah ada."
fi

if [[ -d "$SDK_ROOT/ndk/$NDK_VERSION" ]]; then
  log "NDK $NDK_VERSION sudah ada."
else
  log "Memasang: ndk;$NDK_VERSION"
  if ! install_packages "ndk;$NDK_VERSION"; then
    warn "sdkmanager gagal memasang NDK $NDK_VERSION; Gradle akan mencoba mengunduhnya sendiri."
  fi
fi
accept_licenses

# --- 4) verifikasi dan ekspor ----------------------------------------------------------------------
[[ -d "$SDK_ROOT/platforms/android-$COMPILE_SDK" ]] || fail "platforms/android-$COMPILE_SDK tidak ada di $SDK_ROOT setelah instalasi."
[[ -d "$SDK_ROOT/build-tools/$BUILD_TOOLS" ]] || fail "build-tools/$BUILD_TOOLS tidak ada di $SDK_ROOT setelah instalasi."

export ANDROID_HOME="$SDK_ROOT"
export ANDROID_SDK_ROOT="$SDK_ROOT"
if [[ -n "${GITHUB_ENV:-}" ]]; then
  {
    printf 'ANDROID_HOME=%s\n' "$SDK_ROOT"
    printf 'ANDROID_SDK_ROOT=%s\n' "$SDK_ROOT"
  } >> "$GITHUB_ENV"
fi
printf 'sdk.dir=%s\n' "$SDK_ROOT" > "$PROJECT_DIR/local.properties"

log "SDK siap: $SDK_ROOT"
log "  platforms : $(find "$SDK_ROOT/platforms" -mindepth 1 -maxdepth 1 -printf '%f ' 2>/dev/null || true)"
log "  build-tools: $(find "$SDK_ROOT/build-tools" -mindepth 1 -maxdepth 1 -printf '%f ' 2>/dev/null || true)"
log "  ndk       : $(find "$SDK_ROOT/ndk" -mindepth 1 -maxdepth 1 -printf '%f ' 2>/dev/null || true)"
