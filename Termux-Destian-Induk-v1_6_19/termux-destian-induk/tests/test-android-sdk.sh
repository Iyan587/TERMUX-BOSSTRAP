#!/usr/bin/env bash
# Uji scripts/prepare-android-sdk.sh tanpa jaringan: curl, java, dan sdkmanager diganti tiruan.
# Kasus nyata di balik tes ini: run 9 (6 Desember 2026). free_runner_space menghapus /usr/local/lib/android,
# lalu Gradle gagal dengan "SDK location not found" setelah bootstrap 45 menit selesai.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

fail_test() {
  echo "FAIL: $*" >&2
  if [[ -f "$TMP/out.log" ]]; then
    echo '--- keluaran terakhir prepare-android-sdk.sh ---' >&2
    tail -n 25 "$TMP/out.log" >&2
  fi
  exit 1
}

FAKEBIN="$TMP/bin"
mkdir -p "$FAKEBIN" "$TMP/tmp" "$TMP/home" "$TMP/proj" "$TMP/zip-src/cmdline-tools/bin"
cp "$ROOT/dtp-app/gradle.properties" "$TMP/proj/gradle.properties"

# --- sdkmanager palsu: mencatat panggilan dan membuat folder komponen ---------------------------
cat > "$TMP/zip-src/cmdline-tools/bin/sdkmanager" <<'EOF'
#!/usr/bin/env bash
echo "sdkmanager $*" >> "${FAKE_SDK_LOG:?}"
root=""
mode=""
pkgs=()
for arg in "$@"; do
  case "$arg" in
    --sdk_root=*) root="${arg#--sdk_root=}" ;;
    --licenses) mode=lic ;;
    --install) mode=inst ;;
    *) if [[ "$mode" == inst ]]; then pkgs+=("$arg"); fi ;;
  esac
done
# sdkmanager asli membaca jawaban "y" dari stdin; baca sedikit saja supaya `yes` tidak menggantung.
head -c 1 > /dev/null || true
[[ -n "$root" ]] || { echo 'sdk_root kosong' >&2; exit 2; }
if [[ "$mode" == lic ]]; then
  mkdir -p "$root/licenses"
  echo tiruan > "$root/licenses/android-sdk-license"
  exit 0
fi
for pkg in "${pkgs[@]}"; do
  if [[ -n "${FAKE_SDK_FAIL_PKG:-}" && "$pkg" == *"$FAKE_SDK_FAIL_PKG"* ]]; then
    echo "Warning: Failed to find package '$pkg'" >&2
    exit 1
  fi
  case "$pkg" in
    platform-tools) mkdir -p "$root/platform-tools" ;;
    platforms\;*) mkdir -p "$root/platforms/${pkg#platforms;}" ;;
    build-tools\;*) mkdir -p "$root/build-tools/${pkg#build-tools;}" ;;
    ndk\;*) mkdir -p "$root/ndk/${pkg#ndk;}" ;;
    *) echo "paket tidak dikenal: $pkg" >&2; exit 1 ;;
  esac
done
exit 0
EOF
chmod +x "$TMP/zip-src/cmdline-tools/bin/sdkmanager"

# Zip cmdline-tools (dibuat dengan Python supaya tidak bergantung pada perintah zip; bit eksekusi dipertahankan).
python3 - "$TMP/zip-src" "$TMP/clt.zip" "$TMP/clt-no-sdkmanager.zip" <<'PY'
import sys
import zipfile

src, good, bad = sys.argv[1:4]
body = open(src + "/cmdline-tools/bin/sdkmanager", "rb").read()
for path, name in ((good, "cmdline-tools/bin/sdkmanager"), (bad, "cmdline-tools/NOTICE.txt")):
    with zipfile.ZipFile(path, "w") as z:
        info = zipfile.ZipInfo(name)
        info.external_attr = 0o755 << 16
        z.writestr(info, body if name.endswith("sdkmanager") else b"bukan sdkmanager\n")
PY

# --- curl dan java palsu ----------------------------------------------------------------------------
cat > "$FAKEBIN/curl" <<'EOF'
#!/usr/bin/env bash
out=""
url=""
while (($#)); do
  case "$1" in
    -o) out="$2"; shift 2 ;;
    -*) shift ;;
    *) url="$1"; shift ;;
  esac
done
echo "$url" >> "${FAKE_CURL_LOG:?}"
if [[ "$url" == *.xml ]]; then
  # indeks paket Google: hanya menjawab bila tes meminta (FAKE_XML_BUILD)
  if [[ -n "${FAKE_XML_BUILD:-}" ]]; then
    echo "<archive><url>commandlinetools-linux-${FAKE_XML_BUILD}_latest.zip</url><url>commandlinetools-mac-1_latest.zip</url></archive>"
    exit 0
  fi
  exit 22
fi
if [[ "${FAKE_CURL_ALL_FAIL:-}" == 1 ]]; then exit 22; fi
for build in ${FAKE_CURL_FAIL_BUILDS:-}; do
  if [[ "$url" == *"-${build}_latest.zip" ]]; then exit 22; fi
done
cp "${FAKE_ZIP:?}" "$out"
EOF
cat > "$FAKEBIN/java" <<'EOF'
#!/usr/bin/env bash
echo 'openjdk version "17.0.0" tiruan' >&2
EOF
chmod +x "$FAKEBIN/curl" "$FAKEBIN/java"

# Jumlah permintaan zip cmdline-tools (permintaan indeks .xml tidak dihitung).
zip_requests() {
  grep -c '\.zip$' "$TMP/curl.log" || true
}

# Jalankan skrip dalam lingkungan bersih. Argumen tambahan berupa VAR=nilai.
run_sdk() {
  : > "$TMP/env.out"
  : > "$TMP/sdk.log"
  : > "$TMP/curl.log"
  rm -f "$TMP/proj/local.properties"
  env -i PATH="$FAKEBIN:/usr/bin:/bin" HOME="$TMP/home" TMPDIR="$TMP/tmp" \
    DTP_PROJECT_DIR="$TMP/proj" ANDROID_RUNNER_SDK_DEFAULT="$TMP/tidak-ada" \
    ANDROID_SDK_ATTEMPTS=1 ANDROID_SDK_RETRY_SLEEP=0 GITHUB_ENV="$TMP/env.out" \
    FAKE_SDK_LOG="$TMP/sdk.log" FAKE_CURL_LOG="$TMP/curl.log" FAKE_ZIP="$TMP/clt.zip" "$@" \
    bash "$ROOT/scripts/prepare-android-sdk.sh" > "$TMP/out.log" 2>&1
}

NDK="$(sed -n 's/^ndkVersion=//p' "$ROOT/dtp-app/gradle.properties" | head -n 1 | tr -d '[:space:]')"
API="$(sed -n 's/^compileSdkVersion=//p' "$ROOT/dtp-app/gradle.properties" | head -n 1 | tr -d '[:space:]')"
[[ -n "$NDK" && -n "$API" ]] || fail_test 'ndkVersion/compileSdkVersion tidak terbaca dari dtp-app/gradle.properties'
OWN_SDK="$TMP/home/android-sdk"

# 1) Kasus run 9: tidak ada SDK sama sekali -> cmdline-tools diunduh, semua komponen dipasang, env diekspor.
run_sdk || fail_test 'Tanpa SDK runner, skrip seharusnya memasang SDK sendiri dan berhasil'
[[ -x "$OWN_SDK/cmdline-tools/latest/bin/sdkmanager" ]] || fail_test 'sdkmanager harus terpasang di cmdline-tools/latest'
[[ -d "$OWN_SDK/platforms/android-$API" ]] || fail_test "platforms/android-$API harus terpasang"
[[ -d "$OWN_SDK/build-tools/36.0.0" ]] || fail_test 'build-tools/36.0.0 harus terpasang'
[[ -d "$OWN_SDK/ndk/$NDK" ]] || fail_test "ndk/$NDK harus terpasang"
[[ -d "$OWN_SDK/platform-tools" ]] || fail_test 'platform-tools harus terpasang'
[[ -f "$OWN_SDK/licenses/android-sdk-license" ]] || fail_test 'lisensi SDK harus diterima'
grep -qx "ANDROID_HOME=$OWN_SDK" "$TMP/env.out" || fail_test 'ANDROID_HOME harus ditulis ke GITHUB_ENV'
grep -qx "ANDROID_SDK_ROOT=$OWN_SDK" "$TMP/env.out" || fail_test 'ANDROID_SDK_ROOT harus ditulis ke GITHUB_ENV'
grep -qx "sdk.dir=$OWN_SDK" "$TMP/proj/local.properties" || fail_test 'local.properties harus berisi sdk.dir'
[[ "$(zip_requests)" -eq 1 ]] || fail_test 'Unduhan pertama berhasil, zip harus diminta sekali'
grep -q 'commandlinetools-linux-13114758_latest.zip' "$TMP/curl.log" || fail_test 'Build cmdline-tools pertama harus dicoba lebih dulu'
grep -q 'SDK bawaan runner tidak ada' "$TMP/out.log" || fail_test 'Log harus menjelaskan bahwa SDK runner tidak ada'

# 1b) Indeks paket Google terbaca -> build terbaru dari indeks dicoba paling dulu (tanpa bergantung pada daftar bawaan).
rm -rf "$OWN_SDK"
run_sdk FAKE_XML_BUILD=14000000 || fail_test 'Dengan indeks terbaca, skrip seharusnya berhasil'
grep '\.zip$' "$TMP/curl.log" | head -n 1 | grep -q 'commandlinetools-linux-14000000_latest.zip' || fail_test 'Build dari indeks harus dicoba lebih dulu'
grep -q 'Build cmdline-tools terbaru menurut dl.google.com: 14000000' "$TMP/out.log" || fail_test 'Log harus menyebut build terbaru dari indeks'
rm -rf "$OWN_SDK"
run_sdk FAKE_XML_BUILD=13114758 || fail_test 'Build indeks yang sama dengan daftar bawaan seharusnya berhasil'
[[ "$(zip_requests)" -eq 1 ]] || fail_test 'Build yang sama dengan daftar bawaan tidak boleh diminta dua kali'
rm -rf "$OWN_SDK"
run_sdk || fail_test 'Tanpa indeks, skrip seharusnya memakai daftar bawaan'
grep -q 'Indeks paket dl.google.com tidak terbaca' "$TMP/out.log" || fail_test 'Log harus menyebut indeks tidak terbaca'

# 2) Dijalankan ulang di mesin yang sama: cmdline-tools dan komponen dipakai ulang, tanpa unduhan dan tanpa instalasi.
run_sdk || fail_test 'Menjalankan ulang seharusnya berhasil'
[[ ! -s "$TMP/curl.log" ]] || fail_test 'cmdline-tools yang sudah ada tidak boleh diunduh lagi'
if grep -q -- '--install' "$TMP/sdk.log"; then fail_test 'Komponen yang sudah ada tidak boleh dipasang ulang'; fi
grep -q 'sudah ada' "$TMP/out.log" || fail_test 'Log harus menyebut komponen sudah ada'

# 3) Dua build pertama 404 -> build ketiga dipakai.
rm -rf "$OWN_SDK"
run_sdk FAKE_CURL_FAIL_BUILDS='13114758 11479570' || fail_test 'Fallback ke build cmdline-tools berikutnya seharusnya berhasil'
[[ "$(zip_requests)" -eq 3 ]] || fail_test 'zip harus diminta tiga kali (dua gagal, satu berhasil)'
grep -q 'commandlinetools-linux-11076708_latest.zip' "$TMP/curl.log" || fail_test 'Build ketiga harus dicoba'
[[ -d "$OWN_SDK/ndk/$NDK" ]] || fail_test 'NDK harus terpasang setelah fallback'

# 4) Semua unduhan gagal -> berhenti dengan pesan yang dikenali Destian Doctor (DTP-029), tanpa local.properties.
rm -rf "$OWN_SDK"
if run_sdk FAKE_CURL_ALL_FAIL=1; then fail_test 'Bila semua unduhan gagal, skrip harus gagal'; fi
grep -q '\[ERROR\] Android SDK tidak bisa disiapkan: cmdline-tools tidak bisa diunduh' "$TMP/out.log" || fail_test 'Pesan kegagalan unduhan tidak sesuai'
[[ ! -e "$TMP/proj/local.properties" ]] || fail_test 'local.properties tidak boleh ditulis bila SDK gagal disiapkan'
python3 "$ROOT/scripts/destian-doctor.py" analyze "$TMP/out.log" --out "$TMP/doctor-sdk" --format json --quiet --job-status failure > /dev/null 2>&1 || true
grep -q '"DTP-029"' "$TMP/doctor-sdk/diagnosis-report.json" || fail_test 'Doctor harus mengenali kegagalan skrip SDK (DTP-029)'

# 5) Zip tanpa sdkmanager -> gagal (arsip berubah), tidak diam-diam lanjut.
rm -rf "$OWN_SDK"
if run_sdk FAKE_ZIP="$TMP/clt-no-sdkmanager.zip"; then fail_test 'Zip tanpa sdkmanager harus ditolak'; fi
grep -q 'tidak berisi cmdline-tools/bin/sdkmanager' "$TMP/out.log" || fail_test 'Pesan zip tanpa sdkmanager tidak sesuai'

# 6) SDK runner masih ada (disk cukup, tidak dihapus): dipakai langsung, tanpa unduhan.
rm -rf "$OWN_SDK"
RUNNER_SDK="$TMP/runner-sdk"
mkdir -p "$RUNNER_SDK/cmdline-tools/latest"
cp -R "$TMP/zip-src/cmdline-tools/bin" "$RUNNER_SDK/cmdline-tools/latest/bin"
run_sdk ANDROID_HOME="$RUNNER_SDK" || fail_test 'SDK runner yang ada seharusnya dipakai'
[[ ! -s "$TMP/curl.log" ]] || fail_test 'SDK runner yang ada tidak boleh memicu unduhan cmdline-tools'
[[ -d "$RUNNER_SDK/ndk/$NDK" ]] || fail_test 'NDK harus dipasang ke SDK runner'
grep -qx "ANDROID_HOME=$RUNNER_SDK" "$TMP/env.out" || fail_test 'ANDROID_HOME harus menunjuk SDK runner'
[[ ! -d "$OWN_SDK" ]] || fail_test 'SDK sendiri tidak boleh dibuat bila SDK runner dipakai'

# 7) Platform/build-tools gagal dipasang -> gagal dengan pesan jelas (Gradle pasti gagal tanpa keduanya).
rm -rf "$OWN_SDK" "$RUNNER_SDK/platforms" "$RUNNER_SDK/build-tools" "$RUNNER_SDK/platform-tools"
if run_sdk ANDROID_HOME="$RUNNER_SDK" FAKE_SDK_FAIL_PKG="platforms;android-$API"; then fail_test 'Gagal memasang platform harus menggagalkan skrip'; fi
grep -q 'Android SDK tidak bisa disiapkan: sdkmanager gagal memasang' "$TMP/out.log" || fail_test 'Pesan gagal pasang platform tidak sesuai'

# 8) NDK saja yang gagal dipasang -> hanya peringatan (Gradle masih mencoba mengunduhnya sendiri).
rm -rf "$RUNNER_SDK/platforms" "$RUNNER_SDK/build-tools" "$RUNNER_SDK/platform-tools" "$RUNNER_SDK/ndk"
run_sdk ANDROID_HOME="$RUNNER_SDK" FAKE_SDK_FAIL_PKG='ndk;' || fail_test 'Kegagalan NDK saja seharusnya hanya peringatan'
grep -q "\[WARN\] sdkmanager gagal memasang NDK $NDK" "$TMP/out.log" || fail_test 'Peringatan NDK harus tercatat'

# 9) Konfigurasi salah ditolak lebih awal.
if run_sdk ANDROID_SDK_ATTEMPTS=abc; then fail_test 'ANDROID_SDK_ATTEMPTS bukan angka harus ditolak'; fi
if run_sdk DTP_PROJECT_DIR="$TMP/tidak-ada"; then fail_test 'Folder proyek yang tidak ada harus ditolak'; fi

# 10) Pagar pengaman proyek: workflow benar-benar memakai skrip ini, dan penghapusan SDK runner tetap terdokumentasi.
grep -q 'scripts/prepare-android-sdk.sh' "$ROOT/.github/workflows/build-dtp-apk.yml" || fail_test 'build-dtp-apk.yml harus memanggil scripts/prepare-android-sdk.sh'
grep -q 'prepare-android-sdk.sh' "$ROOT/scripts/build-bootstrap.sh" || fail_test 'free_runner_space harus menunjuk scripts/prepare-android-sdk.sh'

echo 'Android SDK preparation tests passed.'
