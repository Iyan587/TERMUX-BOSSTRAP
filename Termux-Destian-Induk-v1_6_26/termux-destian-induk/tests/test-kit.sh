#!/usr/bin/env bash
# Fast smoke tests. Does not download upstream sources or compile packages.
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
# 1.6.8: paket wajib (config/paket-wajib*.txt) kini ikut SETIAP build. Tes lama di bawah menguji profil, retry, skip subpackage,
# dan mirror dengan daftar paket yang sengaja kecil, jadi paket wajib dimatikan di sini. Tes 1.6.8 (di akhir berkas)
# menyalakannya kembali secara eksplisit dan menguji perilakunya sendiri.
export TERMUX_MANDATORY_PACKAGES=off

expect_ok() {
  if ! "$@" >/dev/null; then echo "[FAIL] Expected success: $*" >&2; exit 1; fi
}
expect_fail() {
  if "$@" >/dev/null 2>&1; then echo "[FAIL] Expected failure: $*" >&2; exit 1; fi
}

expect_ok env TERMUX_ARCHITECTURES=aarch64 TERMUX_PACKAGE_PROFILE=standard bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
expect_ok env TERMUX_ARCHITECTURES=all TERMUX_PACKAGE_PROFILE=minimal bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
expect_ok env TERMUX_ARCHITECTURES=aarch64,arm TERMUX_PACKAGE_PROFILE=custom TERMUX_EXTRA_PACKAGES=7zip,python bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
expect_fail env TERMUX_ARCHITECTURES=mips bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
expect_fail env TERMUX_APP_PACKAGE=com..termux bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
expect_fail env TERMUX_EXTRA_PACKAGES='7zip, bad' TERMUX_PACKAGE_PROFILE=custom bash "$ROOT/scripts/build-bootstrap.sh" --validate-only

TMP="$(mktemp -d)"
fixture_pm() { mkdir -p "$1/bin" "$1/etc/apt"; touch "$1/bin/apt" "$1/bin/dpkg" "$1/bin/pkg"; echo 'deb [trusted=yes] https://contoh.github.io/repo/ stable main' > "$1/etc/apt/sources.list"; echo 'export PREFIX=/data/data/com.destian.termux/files/usr' > "$1/etc/profile"; }
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/fixture/bin"
printf '#!/bin/sh\nexit 0\n' > "$TMP/fixture/bin/bash"
fixture_pm "$TMP/fixture"
printf '#!/bin/sh\nexit 0\n' > "$TMP/fixture/bin/7zz"
printf 'bin/bash←./bin/bash\n' > "$TMP/fixture/SYMLINKS.txt"
(
  cd "$TMP/fixture"
  zip -qr "$TMP/bootstrap-aarch64.zip" .
)
mkdir -p "$TMP/dist"
cp "$TMP/bootstrap-aarch64.zip" "$TMP/dist/"
expect_ok env EXPECTED_ARCHES=aarch64 EXPECT_7ZIP=true bash "$ROOT/scripts/verify-bootstrap.sh" "$TMP/dist"

# Validasi opsi retry / cek koneksi.
expect_ok env TERMUX_BUILD_ATTEMPTS=3 TERMUX_BUILD_RETRY_DELAY=0 TERMUX_PREFLIGHT_WAIT_SECONDS=0 bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
expect_fail env TERMUX_BUILD_ATTEMPTS=0 bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
expect_fail env TERMUX_BUILD_ATTEMPTS=6 bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
expect_fail env TERMUX_BUILD_ATTEMPTS=abc bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
expect_fail env TERMUX_BUILD_RETRY_DELAY=99999 bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
expect_fail env TERMUX_PREFLIGHT_WAIT_SECONDS=-1 bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
expect_fail env TERMUX_PREFLIGHT_POLL_SECONDS=0 bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
expect_fail env TERMUX_PREFLIGHT_HOSTS='http://tidak-aman.example' bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
expect_fail env TERMUX_PREFLIGHT_HOSTS='https://ok.example;rm' bash "$ROOT/scripts/build-bootstrap.sh" --validate-only

# Uji perilaku retry end-to-end dengan upstream palsu (tanpa jaringan, tanpa Docker sungguhan).
FAKE="$TMP/fake"
mkdir -p "$FAKE/bin" "$FAKE/upstream/scripts" "$FAKE/kit"
cp -r "$ROOT/scripts" "$ROOT/config" "$FAKE/kit/"
cat > "$FAKE/bin/docker" <<'STUB'
#!/bin/sh
# docker palsu: mencatat panggilan; "run" mencetak NDK image palsu; "build" menandai image sudah dibangun.
echo "docker $*" >> "${FAKE_DOCKER_LOG:-/dev/null}"
case "$1" in
  run) if [ -n "${FAKE_IMAGE_NDK:-}" ]; then printf '%s\n' "$FAKE_IMAGE_NDK"; fi ;;
  build) if [ -n "${FAKE_IMAGE_MARK:-}" ]; then : > "$FAKE_IMAGE_MARK"; fi ;;
  cp) case "$2" in *:/data/data/.built-packages) [ -d "${FAKE_CONTAINER:-/nonexistent}/built-packages" ] && cp -a "$FAKE_CONTAINER/built-packages" "$3" || exit 1 ;; esac ;;
esac
exit 0
STUB
# curl palsu: host 127.0.0.1:9 dan unreachable.example dianggap tidak terjangkau, lainnya terjangkau.
cat > "$FAKE/bin/curl" <<'STUB'
#!/bin/sh
# Menulis arsip palsu ke berkas -o untuk host fake-source.example (dipakai tes override). Bila ada -w
# (scripts/source_url_overrides.py) mencetak kode HTTP seperti curl sungguhan; host dead-source.example
# selalu 404 dan flaky-source.example selalu 503.
out=''; prev=''; w=0
for a in "$@"; do
  if [ "$prev" = '-o' ]; then out="$a"; fi
  if [ "$a" = '-w' ]; then w=1; fi
  prev="$a"
done
code() { if [ "$w" = 1 ]; then printf '%s' "$1"; fi; }
case "$*" in
  *127.0.0.1:9*) exit 7 ;;
  *unreachable.example*) exit 6 ;;
  *fake-source.example/ok.tar.gz*) cp "$FAKE_ARCHIVE_OK" "$out"; code 200; exit 0 ;;
  *fake-source.example/changed.tar.gz*) cp "$FAKE_ARCHIVE_OTHER" "$out"; code 200; exit 0 ;;
  *fake-source.example/broken.tar.gz*) printf 'bukan tar.gz' > "$out"; code 200; exit 0 ;;
  *dead-source.example*) code 404; exit 0 ;;
  *flaky-source.example*) code 503; exit 0 ;;
  # --- sumber yang dialihkan ke halaman web (1.5.2): curl mengikuti pengalihan lalu mendapat HTTP 200 + halaman HTML ---
  *moved-source.example*) cp "$FAKE_MOVED_PAGE" "$out"; code 200; exit 0 ;;
  # --- tes mirror (1.3.5) ---
  *slow-source.example/*) code 000; exit 28 ;;            # timeout: probe -> "unknown"
  *late-flaky.example/ok.tar.gz*) cp "$FAKE_ARCHIVE_OK" "$out"; code 200; exit 0 ;;  # sehat saat probe awal
  *late-flaky.example*) exit 6 ;;                          # tetapi host tak terjangkau saat dicek koneksi
  *fake-mirror.example/ok.tar.gz*) cp "$FAKE_ARCHIVE_OK" "$out"; code 200; exit 0 ;;
  *fake-mirror.example/changed.tar.gz*) cp "$FAKE_ARCHIVE_OTHER" "$out"; code 200; exit 0 ;;
esac
exit 0
STUB
chmod +x "$FAKE/bin/docker" "$FAKE/bin/curl"
cat > "$FAKE/upstream/scripts/properties.sh" <<'STUB'
TERMUX_APP__PACKAGE_NAME="com.termux"
TERMUX_APP_PACKAGE="$TERMUX_APP__PACKAGE_NAME"
export TERMUX_NDK_VERSION_NUM=28
export TERMUX_NDK_REVISION="c"
STUB
export TERMUX_DESTIAN_REPO_URL='https://contoh.github.io/repo'
mkdir -p "$FAKE/upstream/packages/apt" "$FAKE/upstream/packages/termux-tools"
echo 'echo "deb https://packages-cf.termux.dev/apt/termux-main/ stable main"' > "$FAKE/upstream/packages/apt/build.sh"
touch "$FAKE/upstream/packages/termux-tools/build.sh"
# Resep palsu 1.6.8 untuk tes paket wajib: dnsutils -> krb5; python dan git -> libffi.
mkdir -p "$FAKE/upstream/packages/krb5" "$FAKE/upstream/packages/dnsutils" "$FAKE/upstream/packages/libffi" "$FAKE/upstream/packages/python" "$FAKE/upstream/packages/git" "$FAKE/upstream/packages/nmap"
printf 'TERMUX_PKG_DEPENDS="openssl"\n' > "$FAKE/upstream/packages/krb5/build.sh"
printf 'TERMUX_PKG_DEPENDS="krb5, openssl"\n' > "$FAKE/upstream/packages/dnsutils/build.sh"
printf 'TERMUX_PKG_DEPENDS="zlib"\n' > "$FAKE/upstream/packages/libffi/build.sh"
printf 'TERMUX_PKG_DEPENDS="libffi"\n' > "$FAKE/upstream/packages/python/build.sh"
printf 'TERMUX_PKG_DEPENDS="libffi, libcurl"\n' > "$FAKE/upstream/packages/git/build.sh"
printf 'TERMUX_PKG_DEPENDS="libc++"\n' > "$FAKE/upstream/packages/nmap/build.sh"
# Resep libunbound palsu (1.6.1) yang meniru resep asli: swig dipasang lewat pip tanpa batas versi.
mkdir -p "$FAKE/upstream/packages/libunbound"
cat > "$FAKE/upstream/packages/libunbound/build.sh" <<'STUB'
TERMUX_PKG_VERSION="1.23.1"
TERMUX_PKG_DEPENDS="libevent, libnghttp2, openssl"
TERMUX_PKG_BUILD_DEPENDS="python, swig"
TERMUX_PKG_BUILD_IN_SRC=true
TERMUX_PKG_PYTHON_COMMON_BUILD_DEPS="wheel"
TERMUX_PKG_PYTHON_CROSS_BUILD_DEPS="swig"

termux_step_post_massage() {
	mkdir -p "$TERMUX_PKG_MASSAGEDIR/$TERMUX_PREFIX/var/run"
}
STUB
printf 'FROM scratch\nCOPY ./setup-ubuntu.sh /tmp/\n' > "$FAKE/upstream/scripts/Dockerfile"
printf '#!/usr/bin/env bash\nexec "$@"\n' > "$FAKE/upstream/scripts/run-docker.sh"
printf '#!/usr/bin/env bash\nexit 0\n' > "$FAKE/upstream/clean.sh"
cat > "$FAKE/upstream/scripts/build-bootstraps.sh" <<'STUB'
#!/usr/bin/env bash
set -eu
count=$(( $(cat "$FAKE_COUNTER" 2>/dev/null || echo 0) + 1 ))
echo "$count" > "$FAKE_COUNTER"
printf '%s\n' "$*" >> "${FAKE_ARGS_LOG:-/dev/null}"
# Upstream asli mengenal opsi ini:  --no-clean)
PACKAGES=()
PACKAGES+=("command-not-found")
case "${FAKE_MODE:-ok}" in
  cnf_generate_db)
    # 1.6.23, run 4 (26 Des 2026): dependensi libc++ hanya "skipping", yang gagal sebenarnya command-not-found.
    if [[ " ${PACKAGES[*]-} " == *' command-not-found '* ]]; then
      echo "[*] Starting to build package 'command-not-found' for arch 'aarch64'..."
      echo "[*] Building package 'command-not-found'..."
      echo "[*] Building package 'libc++'..."
      echo 'libc++@28c built - skipping (rm /data/data/.built-packages/libc++ to force rebuild)'
      echo 'Package name not found for path: bin/xfce4-session'
      echo "[*] Building 'command-not-found' exited with exit code 1"
      echo "Failed to build package 'command-not-found' for arch 'aarch64'"
      exit 1
    fi ;;
  net_once)
    if (( count == 1 )); then
      echo 'Failed to download https://git.kernel.org/pub/scm/utils/dash/dash.git/snapshot/dash-0.5.13.5.tar.gz'
      echo "[*] Building 'apt' exited with exit code 1"
      exit 1
    fi ;;
  net_always) echo 'Failed to download https://git.kernel.org/x.tar.gz'; exit 1 ;;
  compile) echo "error: use of undeclared identifier 'foo'"; exit 1 ;;
  ndk_until_image)
    if [ ! -e "$FAKE_IMAGE_MARK" ]; then echo 'ERROR: NDK not pointing at a directory!'; exit 1; fi ;;
  ndk_always) echo 'ERROR: NDK not pointing at a directory!'; exit 1 ;;
  dns_dead)
    echo 'curl: (6) Could not resolve host: unreachable.example'
    echo 'Failed to download https://unreachable.example/dnkl/foot/archive/1.23.1.tar.gz'
    echo "[*] Building 'bash' exited with exit code 1"
    exit 1 ;;
  dns_codeberg_once)
    if (( count == 1 )); then
      echo 'curl: (6) Could not resolve host: codeberg.org'
      echo 'Failed to download https://codeberg.org/dnkl/foot/archive/1.23.1.tar.gz'
      exit 1
    fi ;;
  check_override)
    # Meniru termux_download: build gagal bila checksum di resep bukan checksum arsip yang disajikan server.
    if ! grep -qF "$FAKE_EXPECT_SHA" packages/ncurses/build.sh; then
      echo 'Wrong checksum for https://fake-source.example/ok.tar.gz'
      exit 1
    fi ;;
  ndk_then_dns)
    if (( count == 1 )); then echo 'ERROR: NDK not pointing at a directory!'; exit 1; fi
    echo 'curl: (6) Could not resolve host: codeberg.org'
    echo 'Failed to download https://codeberg.org/dnkl/foot/archive/1.23.1.tar.gz'
    exit 1 ;;
  dead_404)
    # Persis pola run nyata: sumber di resep 404 permanen.
    echo 'curl: (22) The requested URL returned error: 404'
    echo 'Failed to download https://dead-source.example/dos2unix-7.5.2.tar.gz'
    echo "Failed to build package 'dos2unix' for arch 'aarch64'"
    exit 1 ;;
  html_checksum)
    # Persis pola run 12 (9-10 Des 2026): alamat lama dialihkan ke halaman web 12477 byte (HTTP 200), jadi checksum tidak cocok.
    echo 'Downloading https://moved-source.example/dos2unix-7.5.2.tar.gz'
    echo '  % Total    % Received % Xferd  Average Speed   Time    Time     Time  Current'
    echo '100   162  100   162    0     0    341      0 --:--:-- --:--:-- --:--:--   341'
    echo '100   138  100   138    0     0    146      0 --:--:-- --:--:-- --:--:--   146'
    echo '100 12477  100 12477    0     0   8362      0  0:00:01  0:00:01 --:--:--  135k'
    echo 'Wrong checksum for https://moved-source.example/dos2unix-7.5.2.tar.gz'
    echo "[*] Building 'dos2unix' exited with exit code 1"
    echo "Failed to build package 'dos2unix' for arch 'aarch64'"
    exit 1 ;;
  big_checksum)
    # Unduhan wajar (1458k) tetapi checksum beda: arsip yang dibuat ulang server, bukan halaman web.
    echo '100 1458k  100 1458k    0     0   901k      0  0:00:01  0:00:01 --:--:--  901k'
    echo 'Wrong checksum for https://fake-source.example/ok.tar.gz'
    echo "[*] Building 'foot' exited with exit code 1"
    echo "Failed to build package 'foot' for arch 'aarch64'"
    exit 1 ;;
  check_url_override)
    # Meniru termux_download: 404 selama resep dos2unix masih menunjuk versi lama yang sumbernya mati.
    if ! grep -q 'TERMUX_PKG_VERSION="7.5.7"' packages/dos2unix/build.sh; then
      echo 'curl: (22) The requested URL returned error: 404'
      echo 'Failed to download https://dead-source.example/dos2unix-7.5.2.tar.gz'
      echo "Failed to build package 'dos2unix' for arch 'aarch64'"
      exit 1
    fi ;;
  check_mirror)
    # Meniru termux_download: timeout selama resep nano masih menunjuk server yang tidak merespons.
    if ! grep -q 'fake-mirror.example/ok.tar.gz' packages/nano/build.sh; then
      echo 'curl: (28) Failed to connect to slow-source.example port 443 after 30002 ms: Timeout was reached'
      echo 'Failed to download https://slow-source.example/ok.tar.gz'
      echo "[*] Building 'nano' exited with exit code 1"
      echo "Failed to build package 'nano' for arch 'aarch64'"
      exit 1
    fi ;;
  wajib_dep_krb5)
    # 1.6.8: dependensi runtime (krb5) gagal saat membangun dnsutils; paket lain tidak terpengaruh.
    case "$*" in *dnsutils*) echo "[*] Building package 'krb5'"; echo "Failed to build package 'dnsutils' for arch 'aarch64'"; exit 1 ;; esac ;;
  wajib_extra_nmap)
    case "$*" in *nmap*) echo "[*] Building package 'nmap'"; echo "Failed to build package 'nmap' for arch 'aarch64'"; exit 1 ;; esac ;;
  wajib_core_python)
    echo "[*] Building package 'python'"; echo "Failed to build package 'python' for arch 'aarch64'"; exit 1 ;;
  wajib_dep_libffi)
    echo "[*] Building package 'libffi'"; echo "Failed to build package 'git' for arch 'aarch64'"; exit 1 ;;
  missing_deb)
    # Persis pola run 16 (11 Des 2026): semua paket sukses dibangun, tetapi perakitan bootstrap tidak menemukan .deb subpackage.
    echo "[*] Building 'ca-certificates' exited with exit code 0"
    echo '[*] libsqlite dependencies: zlib '
    echo "No deb file found for package 'ncurses-ui-libs'"
    exit 1 ;;
  swig_function)
    # Persis pola run 20 (12 Des 2026): resep libunbound memasang swig terbaru dari PyPI (4.5.1) dan libunbound_wrap.c
    # berisi $function mentah. gpgv ikut gagal karena libunbound adalah dependensi gnupg.
    echo 'Collecting swig'
    echo 'Successfully installed swig-4.5.1'
    echo "libunbound/python/libunbound_wrap.c:5641:3: error: use of undeclared identifier '\$function'"
    echo '   5641 |   $function '
    echo "[*] Building 'gpgv' exited with exit code 2"
    echo "Failed to build package 'gpgv' for arch 'aarch64'"
    exit 1 ;;
  exit_trap_bug)
    # Persis pola run 6 (6 Des 2026): arsip jadi dan upstream menulis marker sukses, tetapi EXIT trap upstream
    # (build_bootstrap_trap) membuat prosesnya keluar dengan kode 1.
    cp "$FAKE_BOOTSTRAP" bootstrap-aarch64.zip
    echo "[*] Finished successfully (bootstrap-aarch64.zip)."
    echo "[*] Building bootstrap for arch 'aarch64' completed in 0 hours 23 minutes 31 seconds"
    echo "[*] Building bootstraps completed in 0 hours 23 minutes 31 seconds"
    exit 1 ;;
  exit1_no_marker)
    # Kode 1 + arsip ada, tetapi tidak ada marker sukses upstream -> tidak boleh dipercaya.
    cp "$FAKE_BOOTSTRAP" bootstrap-aarch64.zip
    echo 'sesuatu gagal di tengah jalan'
    exit 1 ;;
  exit1_no_zip)
    # Marker sukses ada, tetapi arsipnya tidak ada.
    echo "[*] Finished successfully (bootstrap-aarch64.zip)."
    echo "[*] Building bootstraps completed in 0 hours 23 minutes 31 seconds"
    exit 1 ;;
  exit1_bad_zip)
    # Marker sukses ada, tetapi arsipnya rusak (bukan ZIP).
    printf 'bukan zip' > bootstrap-aarch64.zip
    echo "[*] Finished successfully (bootstrap-aarch64.zip)."
    echo "[*] Building bootstraps completed in 0 hours 23 minutes 31 seconds"
    exit 1 ;;
  exit1_pkg_failed)
    # Marker sukses + arsip utuh, tetapi ada paket gagal dibangun -> tidak boleh dianggap sukses.
    cp "$FAKE_BOOTSTRAP" bootstrap-aarch64.zip
    echo "Failed to build package 'nano' for arch 'aarch64'"
    echo "[*] Finished successfully (bootstrap-aarch64.zip)."
    echo "[*] Building bootstraps completed in 0 hours 23 minutes 31 seconds"
    exit 1 ;;
  slow)
    # 1.6.19: build yang tidak selesai sebelum batas waktu. Dua paket selesai (penanda + .deb), satu .deb terpotong.
    mkdir -p output
    cp "$FAKE_DEB_DIR"/*.deb output/
    printf 'bukan deb (terpotong)' > output/rusak_1.0-1_aarch64.deb
    sleep 30 ;;
  restore_check)
    [[ " $* " == *' --no-clean '* ]] || { echo 'GAGAL: tanpa --no-clean upstream menghapus progres yang dipulihkan'; exit 1; }
    # 1.6.19: paket yang sudah selesai harus dipulihkan; yang versinya beda / rusak harus dibuang agar dibangun ulang.
    [ -f output/libfoo_1.0-1_aarch64.deb ] || { echo 'GAGAL: libfoo tidak dipulihkan'; exit 1; }
    [ -f output/libfoo-static_1.0-1_aarch64.deb ] || { echo 'GAGAL: libfoo-static (ikut penanda induk) tidak dipulihkan'; exit 1; }
    [ ! -e output/bar_2.0-1_aarch64.deb ] || { echo 'GAGAL: bar versi beda seharusnya dibuang'; exit 1; }
    [ ! -e output/rusak_1.0-1_aarch64.deb ] || { echo 'GAGAL: berkas rusak seharusnya tidak pernah disimpan'; exit 1; }
    [ "$(cat "$DTP_DATA_ROOT/data/data/.built-packages/libfoo")" = '1.0-1' ] || { echo 'GAGAL: penanda libfoo tidak dipasang'; exit 1; }
    [ ! -e "$DTP_DATA_ROOT/data/data/.built-packages/bar" ] || { echo 'GAGAL: penanda bar seharusnya dibuang'; exit 1; }
    [ -f "$DTP_DATA_ROOT/data/data/com.destian.termux/files/usr/lib/libfoo.so" ] || { echo 'GAGAL: isi libfoo tidak diekstrak ke prefix'; exit 1; }
    [ -f "$DTP_DATA_ROOT/data/data/com.destian.termux/files/usr/lib/libfoo.a" ] || { echo 'GAGAL: isi libfoo-static tidak diekstrak ke prefix'; exit 1; }
    echo 'RESTORE-CHECK-OK' ;;
  mirror_after_fail)
    # Persis pola run 5: server sehat saat cek awal, lalu unduhan gagal di tengah build.
    if ! grep -q 'fake-mirror.example/ok.tar.gz' packages/nano/build.sh; then
      echo 'curl: (28) Failed to connect to late-flaky.example port 443 after 30002 ms: Timeout was reached'
      echo 'Failed to download https://late-flaky.example/ok.tar.gz'
      echo "[*] Building 'nano' exited with exit code 1"
      echo "Failed to build package 'nano' for arch 'aarch64'"
      exit 1
    fi ;;
esac
cp "$FAKE_BOOTSTRAP" bootstrap-aarch64.zip
STUB
chmod +x "$FAKE/upstream/scripts/"*.sh "$FAKE/upstream/clean.sh"
# Resep ncurses palsu dan arsip untuk tes override checksum (1.3.3).
mkdir -p "$FAKE/upstream/packages/ncurses" "$TMP/arc/foot"
OLD_SHA="$(printf '%064d' 0 | tr 0 a)"
printf 'TERMUX_PKG_SHA256=(%s)\n' "$OLD_SHA" > "$FAKE/upstream/packages/ncurses/build.sh"
printf 'foot-info\n' > "$TMP/arc/foot/foot.info"; tar -czf "$TMP/ok.tar.gz" -C "$TMP/arc" foot
printf 'lain\n' > "$TMP/arc/foot/foot.info"; tar -czf "$TMP/other.tar.gz" -C "$TMP/arc" foot
NEW_SHA="$(sha256sum "$TMP/ok.tar.gz" | awk '{print $1}')"
# Halaman web yang disajikan host moved-source.example (HTTP 200) menggantikan arsip, seperti waterlan.home.xs4all.nl pada run 12.
printf '<!DOCTYPE html>\n<html><head><title>Halaman pindah</title></head><body><p>Alamat ini sudah pindah.</p></body></html>\n' > "$TMP/moved-page.html"
PAGE_SHA="$(sha256sum "$TMP/moved-page.html" | awk '{print $1}')"
export FAKE_ARCHIVE_OK="$TMP/ok.tar.gz" FAKE_ARCHIVE_OTHER="$TMP/other.tar.gz" FAKE_EXPECT_SHA="$NEW_SHA" FAKE_MOVED_PAGE="$TMP/moved-page.html"
git -C "$FAKE/upstream" init -q
git -C "$FAKE/upstream" checkout -q -b main
git -C "$FAKE/upstream" add -A
git -C "$FAKE/upstream" -c user.name=test -c user.email=test@example.invalid commit -q -m fixture

fake_build() { # mode attempts -> exit status build; output di $FAKE/out.log
  rm -rf "$FAKE/kit/dist" "$FAKE/kit/.work" "$FAKE/counter"
  rm -f "$FAKE/image-built" "$FAKE/docker.log" "$FAKE/args.log"
  env PATH="$FAKE/bin:$PATH" FAKE_MODE="$1" FAKE_COUNTER="$FAKE/counter" FAKE_ARGS_LOG="$FAKE/args.log" FAKE_BOOTSTRAP="${FAKE_BOOTSTRAP_OVERRIDE:-$TMP/bootstrap-aarch64.zip}" \
    FAKE_DOCKER_LOG="$FAKE/docker.log" FAKE_IMAGE_MARK="$FAKE/image-built" FAKE_IMAGE_NDK="${FAKE_IMAGE_NDK-}" \
    TERMUX_PACKAGES_REPO="file://$FAKE/upstream" TERMUX_PACKAGES_REF=main \
    TERMUX_ARCHITECTURES=aarch64 TERMUX_PACKAGE_PROFILE="${FAKE_PROFILE:-minimal}" \
    TERMUX_PREFLIGHT_WAIT_SECONDS=5 TERMUX_PREFLIGHT_POLL_SECONDS=1 TERMUX_BUILD_RETRY_DELAY=0 TERMUX_BUILD_ATTEMPTS="$2" \
    bash "$FAKE/kit/scripts/build-bootstrap.sh" > "$FAKE/out.log" 2>&1
}
expect_count() {
  local got; got="$(cat "$FAKE/counter" 2>/dev/null || echo 0)"
  if [[ "$got" != "$1" ]]; then echo "[FAIL] Jumlah percobaan build: diharapkan $1, didapat $got" >&2; sed 's/^/    /' "$FAKE/out.log" >&2; exit 1; fi
}

# 1) gagal jaringan sekali lalu berhasil -> diulang, sukses, tercatat 2 percobaan
fake_build net_once 2 || { echo '[FAIL] Retry setelah gagal jaringan seharusnya berhasil' >&2; cat "$FAKE/out.log" >&2; exit 1; }
expect_count 2
[[ -s "$FAKE/kit/dist/bootstrap-aarch64.zip" ]] || { echo '[FAIL] ZIP hasil retry tidak ada' >&2; exit 1; }
grep -q '"build_attempts_used": 2' "$FAKE/kit/dist/build-info.json" || { echo '[FAIL] build-info.json tidak mencatat 2 percobaan' >&2; exit 1; }
grep -q 'Failed to download' "$FAKE/kit/dist/build.log" || { echo '[FAIL] build.log harus menyimpan log percobaan gagal' >&2; exit 1; }
# 2) kegagalan kompilasi (bukan jaringan) -> tidak diulang
if fake_build compile 3; then echo '[FAIL] Kegagalan kompilasi seharusnya gagal' >&2; exit 1; fi
expect_count 1
# 3) gagal jaringan terus -> berhenti setelah batas percobaan
if fake_build net_always 2; then echo '[FAIL] Gagal jaringan terus seharusnya gagal' >&2; exit 1; fi
expect_count 2
# 4) retry dimatikan (1 percobaan) -> tidak diulang
if fake_build net_once 1; then echo '[FAIL] Dengan 1 percobaan seharusnya gagal' >&2; exit 1; fi
expect_count 1
# 5) cek koneksi: host tak terjangkau -> gagal sebelum build dimulai
rm -rf "$FAKE/counter"
if env PATH="$FAKE/bin:$PATH" FAKE_COUNTER="$FAKE/counter" TERMUX_PREFLIGHT_HOSTS='https://127.0.0.1:9' \
   TERMUX_PREFLIGHT_WAIT_SECONDS=2 TERMUX_PREFLIGHT_POLL_SECONDS=1 TERMUX_PACKAGES_REPO="file://$FAKE/upstream" TERMUX_PACKAGES_REF=main \
   bash "$FAKE/kit/scripts/build-bootstrap.sh" > "$FAKE/out.log" 2>&1; then
  echo '[FAIL] Host tak terjangkau seharusnya menggagalkan cek koneksi' >&2; exit 1
fi
grep -q 'tidak dapat dijangkau' "$FAKE/out.log" || { echo '[FAIL] Pesan cek koneksi tidak muncul' >&2; cat "$FAKE/out.log" >&2; exit 1; }
[[ ! -e "$FAKE/counter" ]] || { echo '[FAIL] Build tidak boleh dimulai bila cek koneksi gagal' >&2; exit 1; }
grep -Fq '127.0.0.1:9' "$FAKE/kit/dist/failure-summary.txt" || { echo '[FAIL] failure-summary.txt harus menyebut host yang tidak terjangkau' >&2; exit 1; }

# Pencocokan image Docker builder dengan NDK source (penyebab "NDK not pointing at a directory").
docker_builds() { grep -c '^docker build' "$FAKE/docker.log" 2>/dev/null || true; }
expect_builds() {
  local got; got="$(docker_builds)"
  if [[ "$got" != "$1" ]]; then echo "[FAIL] Jumlah 'docker build': diharapkan $1, didapat $got" >&2; cat "$FAKE/docker.log" >&2; sed 's/^/    /' "$FAKE/out.log" >&2; exit 1; fi
}
# 6) image upstream cocok (NDK 28.2) -> tidak ada build image
FAKE_IMAGE_NDK='/home/builder/lib/android-ndk-r28c|28.2.13676358' fake_build ok 2 || { echo '[FAIL] Image cocok seharusnya sukses' >&2; cat "$FAKE/out.log" >&2; exit 1; }
expect_count 1; expect_builds 0
grep -q '"builder_image_source": "pulled"' "$FAKE/kit/dist/build-info.json" || { echo '[FAIL] builder_image_source seharusnya pulled' >&2; exit 1; }
# 7) image upstream jelas tidak cocok (NDK 29.0) -> image dibangun SEBELUM build, build berhasil percobaan pertama
FAKE_IMAGE_NDK='/home/builder/lib/android-ndk-r29|29.0.14206865' fake_build ndk_until_image 1 || { echo '[FAIL] Image tidak cocok seharusnya dipulihkan' >&2; cat "$FAKE/out.log" >&2; exit 1; }
expect_count 1; expect_builds 1
grep -q '"builder_image_source": "local"' "$FAKE/kit/dist/build-info.json" || { echo '[FAIL] builder_image_source seharusnya local' >&2; exit 1; }
[[ -f "$FAKE/kit/dist/image-build.log" ]] || { echo '[FAIL] image-build.log tidak ada' >&2; exit 1; }
# 8) image tidak bisa dideteksi, error NDK muncul -> image dibangun otomatis lalu build diulang (tidak memakai jatah percobaan)
fake_build ndk_until_image 1 || { echo '[FAIL] Pemulihan reaktif NDK seharusnya sukses' >&2; cat "$FAKE/out.log" >&2; exit 1; }
expect_count 2; expect_builds 1
grep -q '"build_attempts_used": 1' "$FAKE/kit/dist/build-info.json" || { echo '[FAIL] Pemulihan NDK tidak boleh menghabiskan percobaan' >&2; exit 1; }
# 9) error NDK tetap ada setelah image dibangun -> dipulihkan hanya SEKALI lalu gagal dengan petunjuk
if fake_build ndk_always 3; then echo '[FAIL] Error NDK permanen seharusnya gagal' >&2; exit 1; fi
expect_count 2; expect_builds 1
grep -q 'Penyebab: NDK di image Docker' "$FAKE/out.log" || { echo '[FAIL] Petunjuk penyebab NDK tidak muncul' >&2; exit 1; }
# 10) mode pull -> tidak pernah membangun image
rm -f "$FAKE/image-built" "$FAKE/docker.log" "$FAKE/counter"; rm -rf "$FAKE/kit/dist" "$FAKE/kit/.work"
if env PATH="$FAKE/bin:$PATH" FAKE_MODE=ndk_always FAKE_COUNTER="$FAKE/counter" FAKE_DOCKER_LOG="$FAKE/docker.log" FAKE_IMAGE_MARK="$FAKE/image-built" \
   TERMUX_BUILDER_IMAGE_MODE=pull TERMUX_PACKAGES_REPO="file://$FAKE/upstream" TERMUX_PACKAGES_REF=main TERMUX_ARCHITECTURES=aarch64 \
   TERMUX_PACKAGE_PROFILE=minimal TERMUX_PREFLIGHT_WAIT_SECONDS=0 TERMUX_BUILD_ATTEMPTS=1 \
   bash "$FAKE/kit/scripts/build-bootstrap.sh" > "$FAKE/out.log" 2>&1; then echo '[FAIL] Mode pull dengan error NDK seharusnya gagal' >&2; exit 1; fi
expect_count 1; expect_builds 0
# 11) mode local -> image selalu dibangun
FAKE_IMAGE_NDK='/home/builder/lib/android-ndk-r28c|28.2.13676358' TERMUX_BUILDER_IMAGE_MODE=local fake_build ok 1 || { echo '[FAIL] Mode local seharusnya sukses' >&2; cat "$FAKE/out.log" >&2; exit 1; }
expect_builds 1
expect_fail env TERMUX_BUILDER_IMAGE_MODE=bebas bash "$ROOT/scripts/build-bootstrap.sh" --validate-only

# 12) 1.6.19: batas waktu menyimpan progres; run berikutnya memulihkannya (tanpa menyentuh /data milik host).
mkdir -p "$TMP/debsrc" "$FAKE/debs" "$FAKE/container/built-packages"
mkdeb() { # nama versi berkas-isi
  local d="$TMP/debsrc/$1_$2"; rm -rf "$d"; mkdir -p "$d/DEBIAN" "$d/data/data/com.destian.termux/files/usr/lib"
  printf 'Package: %s\nVersion: %s\nArchitecture: aarch64\nMaintainer: t <t@example.invalid>\nDescription: tes\n' "$1" "$2" > "$d/DEBIAN/control"
  printf 'isi %s\n' "$3" > "$d/data/data/com.destian.termux/files/usr/lib/$3"
  dpkg-deb -Znone --build "$d" "$FAKE/debs/$1_$2_aarch64.deb" >/dev/null
}
mkdeb libfoo 1.0-1 libfoo.so; mkdeb libfoo-static 1.0-1 libfoo.a; mkdeb bar 2.0-1 bar.so
printf '1.0-1\n' > "$FAKE/container/built-packages/libfoo"; printf '1.0-1\n' > "$FAKE/container/built-packages/bar"
progress_build() { # mode deadline-offset -> status; output di $FAKE/out.log
  rm -rf "$FAKE/kit/dist" "$FAKE/kit/.work" "$FAKE/counter"
  env PATH="$FAKE/bin:$PATH" FAKE_MODE="$1" FAKE_COUNTER="$FAKE/counter" FAKE_BOOTSTRAP="$TMP/bootstrap-aarch64.zip" \
    FAKE_DEB_DIR="$FAKE/debs" FAKE_CONTAINER="$FAKE/container" DTP_DATA_ROOT="$FAKE/dataroot" \
    TERMUX_PROGRESS_DIR="$FAKE/progress" DTP_JOB_DEADLINE="$(( $(date +%s) + $2 ))" \
    TERMUX_BUILD_RESERVE_SECONDS=0 TERMUX_BUILD_MIN_SECONDS=2 \
    TERMUX_PACKAGES_REPO="file://$FAKE/upstream" TERMUX_PACKAGES_REF=main TERMUX_ARCHITECTURES=aarch64 TERMUX_PACKAGE_PROFILE=minimal \
    TERMUX_PREFLIGHT_WAIT_SECONDS=5 TERMUX_PREFLIGHT_POLL_SECONDS=1 TERMUX_BUILD_RETRY_DELAY=0 TERMUX_BUILD_ATTEMPTS=2 \
    bash "$FAKE/kit/scripts/build-bootstrap.sh" > "$FAKE/out.log" 2>&1
}
rm -rf "$FAKE/progress" "$FAKE/dataroot"
if progress_build slow 1; then echo '[FAIL] Build yang melewati batas waktu seharusnya berhenti dengan status gagal' >&2; exit 1; fi
expect_count 1   # waktu habis bukan kegagalan jaringan/paket: tidak diulang
grep -q 'Batas waktu build tercapai' "$FAKE/out.log" || { echo '[FAIL] Pesan batas waktu tidak muncul' >&2; sed 's/^/    /' "$FAKE/out.log" >&2; exit 1; }
[[ ! -e "$FAKE/kit/dist/skipped-packages.txt" ]] || { echo '[FAIL] Batas waktu tidak boleh membuang paket dari bootstrap' >&2; exit 1; }
grep -q 'TERSIMPAN' "$FAKE/kit/dist/failure-summary.txt" || { echo '[FAIL] failure-summary harus menjelaskan bahwa progres tersimpan' >&2; exit 1; }
[[ -f "$FAKE/progress/debs/libfoo_1.0-1_aarch64.deb" && -f "$FAKE/progress/debs/bar_2.0-1_aarch64.deb" ]] || { echo '[FAIL] .deb yang selesai tidak tersimpan' >&2; sed 's/^/    /' "$FAKE/out.log" >&2; exit 1; }
[[ ! -e "$FAKE/progress/debs/rusak_1.0-1_aarch64.deb" ]] || { echo '[FAIL] .deb rusak tidak boleh disimpan' >&2; exit 1; }
[[ -f "$FAKE/progress/built-packages/libfoo" ]] || { echo '[FAIL] penanda paket selesai tidak tersimpan' >&2; exit 1; }
# run berikutnya: progres dipulihkan, paket yang versinya beda dibuang, build lanjut sampai selesai
progress_build restore_check 36000 || { echo '[FAIL] Build dengan progres tersimpan seharusnya sukses' >&2; sed 's/^/    /' "$FAKE/out.log" >&2; exit 1; }
grep -q 'RESTORE-CHECK-OK' "$FAKE/kit/dist/build.log" || { echo '[FAIL] Progres tidak dipulihkan dengan benar' >&2; sed 's/^/    /' "$FAKE/kit/dist/build.log" >&2; exit 1; }
[[ -s "$FAKE/kit/dist/bootstrap-aarch64.zip" ]] || { echo '[FAIL] Bootstrap hasil build dengan progres tidak ada' >&2; exit 1; }
# tanpa progres tersimpan: build biasa, tidak error
rm -rf "$FAKE/progress" "$FAKE/dataroot"
progress_build ok 36000 || { echo '[FAIL] Build tanpa progres tersimpan seharusnya sukses' >&2; sed 's/^/    /' "$FAKE/out.log" >&2; exit 1; }
expect_ok env TERMUX_BUILDER_IMAGE_MODE=local bash "$ROOT/scripts/build-bootstrap.sh" --validate-only


# ---------------------------------------------------------------------------------------------
# Perbaikan 1.1.2. Kasus nyata: 18 November 2026 domain codeberg.org ditangguhkan registrar, sehingga
# source foot (dipakai ncurses) gagal diunduh dengan "Could not resolve host: codeberg.org".
# ---------------------------------------------------------------------------------------------
fail_test() { echo "[FAIL] $*" >&2; [[ ! -f "$FAKE/out.log" ]] || sed 's/^/    /' "$FAKE/out.log" >&2; exit 1; }
summary_has() { grep -Fq -- "$1" "$FAKE/kit/dist/failure-summary.txt"; }

# 12) host dari log gagal didaftarkan; host tetap mati -> percobaan ulang dibatalkan (tidak membuang waktu)
if fake_build dns_dead 3; then fail_test 'DNS host mati seharusnya gagal'; fi
expect_count 1
grep -q 'Host dari log kegagalan ditambahkan ke cek koneksi: unreachable.example' "$FAKE/out.log" || fail_test 'Host dari log kegagalan tidak didaftarkan'
grep -q 'percobaan ulang dibatalkan' "$FAKE/out.log" || fail_test 'Percobaan ulang seharusnya dibatalkan saat host belum pulih'
summary_has 'DNS tidak dapat me-resolve host sumber (unreachable.example)' || fail_test 'Ringkasan harus menyebut penyebab DNS dan host'
summary_has 'https://unreachable.example/dnkl/foot/archive/1.23.1.tar.gz' || fail_test 'Ringkasan harus memuat URL yang gagal diunduh'
if summary_has 'NDK'; then fail_test 'Ringkasan DNS tidak boleh menyebut NDK'; fi
# 13) host sudah terjangkau lagi pada percobaan ulang -> diulang dan sukses
fake_build dns_codeberg_once 2 || fail_test 'Gagal DNS sekali lalu pulih seharusnya sukses'
expect_count 2
# 14) regresi: percobaan 1 error NDK (image dibangun), percobaan terakhir gagal DNS -> penyebab harus DNS, bukan NDK
if fake_build ndk_then_dns 1; then fail_test 'ndk_then_dns seharusnya gagal'; fi
expect_count 2; expect_builds 1
summary_has 'DNS tidak dapat me-resolve host sumber (codeberg.org)' || fail_test 'Penyebab harus DNS codeberg.org'
if summary_has 'NDK di image Docker'; then fail_test 'Ringkasan tidak boleh menyalahkan NDK bila percobaan terakhir gagal karena DNS'; fi
if grep -q 'Penyebab: NDK' "$FAKE/out.log"; then fail_test 'Log tidak boleh menyebut penyebab NDK bila percobaan terakhir gagal karena DNS'; fi
# 15) kegagalan kompilasi: ringkasan tidak menuduh jaringan
if fake_build compile 1; then fail_test 'compile seharusnya gagal'; fi
summary_has 'bukan masalah download/jaringan' || fail_test 'Ringkasan kegagalan kompilasi tidak sesuai'

# 16) paket duplikat dibuang dan 7zip terdeteksi walau profile berisi banyak paket (IFS global = newline)
out="$(env TERMUX_PACKAGE_PROFILE=standard TERMUX_EXTRA_PACKAGES=git,7zip,curl bash "$ROOT/scripts/build-bootstrap.sh" --validate-only)"
grep -Fq 'Paket tambahan: 7zip,git,openssh,python,nano,unzip,zip,wget,curl' <<< "$out" || { echo "[FAIL] Daftar paket tidak bebas duplikat: $out" >&2; exit 1; }
# 17) profile standard + ZIP tanpa binary 7zip -> verifikasi harus gagal (dulu terlewat karena bug IFS)
mkdir -p "$TMP/no7z/bin" "$TMP/no7z-out"
printf '#!/bin/sh\nexit 0\n' > "$TMP/no7z/bin/bash"
fixture_pm "$TMP/no7z"
printf 'bin/bash←./bin/bash\n' > "$TMP/no7z/SYMLINKS.txt"
(cd "$TMP/no7z" && zip -qr "$TMP/no7z-out/bootstrap-aarch64.zip" .)
if FAKE_PROFILE=standard FAKE_BOOTSTRAP_OVERRIDE="$TMP/no7z-out/bootstrap-aarch64.zip" fake_build ok 1; then fail_test 'ZIP tanpa 7zip pada profile standard seharusnya gagal verifikasi'; fi
grep -q 'Binary 7zip' "$FAKE/out.log" || fail_test 'Pesan verifikasi 7zip tidak muncul'
# 18) 7zip hanya sebagai symlink (tercatat di SYMLINKS.txt) -> lolos
mkdir -p "$TMP/sym7z/bin" "$TMP/sym7z-out"
printf '#!/bin/sh\nexit 0\n' > "$TMP/sym7z/bin/bash"
fixture_pm "$TMP/sym7z"
printf 'bin/7zz←./bin/7z\nbin/bash←./bin/bash\n' > "$TMP/sym7z/SYMLINKS.txt"
(cd "$TMP/sym7z" && zip -qr "$TMP/sym7z-out/bootstrap-aarch64.zip" .)
FAKE_PROFILE=standard FAKE_BOOTSTRAP_OVERRIDE="$TMP/sym7z-out/bootstrap-aarch64.zip" fake_build ok 1 || fail_test '7zip sebagai symlink seharusnya lolos verifikasi'
# 19) verifikasi harus stabil pada ZIP besar (regresi gagal palsu akibat pipefail + SIGPIPE pada "printf | grep -q")
mkdir -p "$TMP/big/bin" "$TMP/big/share/doc" "$TMP/big-out"
printf '#!/bin/sh\nexit 0\n' > "$TMP/big/bin/bash"
fixture_pm "$TMP/big"
printf '#!/bin/sh\nexit 0\n' > "$TMP/big/bin/7zz"
printf 'bin/bash←./bin/bash\n' > "$TMP/big/SYMLINKS.txt"
python3 - "$TMP/big/share/doc" <<'PY'
import os, sys
for i in range(12000):
    with open(os.path.join(sys.argv[1], f"dokumen-contoh-panjang-nama-berkas-nomor-{i:06d}.txt"), "w") as fh:
        fh.write("x")
PY
(cd "$TMP/big" && zip -qr "$TMP/big-out/bootstrap-aarch64.zip" .)
for round in 1 2 3 4 5 6 7 8 9 10 11 12; do
  env EXPECTED_ARCHES=aarch64 EXPECT_7ZIP=true bash "$ROOT/scripts/verify-bootstrap.sh" "$TMP/big-out" >/dev/null 2>&1 \
    || { echo "[FAIL] verify-bootstrap.sh gagal palsu pada ZIP besar (putaran $round)" >&2; exit 1; }
done

# 20) scripts/wait-for-sources.sh (jalur B)
expect_ok env PATH="$FAKE/bin:$PATH" TERMUX_PREFLIGHT_WAIT_SECONDS=3 TERMUX_PREFLIGHT_POLL_SECONDS=1 bash "$ROOT/scripts/wait-for-sources.sh"
expect_ok env TERMUX_PREFLIGHT_WAIT_SECONDS=0 bash "$ROOT/scripts/wait-for-sources.sh"
expect_fail env PATH="$FAKE/bin:$PATH" TERMUX_PREFLIGHT_HOSTS='https://127.0.0.1:9' TERMUX_PREFLIGHT_WAIT_SECONDS=2 TERMUX_PREFLIGHT_POLL_SECONDS=1 bash "$ROOT/scripts/wait-for-sources.sh"
expect_fail env TERMUX_PREFLIGHT_HOSTS='http://tidak-aman.example' bash "$ROOT/scripts/wait-for-sources.sh"
expect_fail env TERMUX_PREFLIGHT_WAIT_SECONDS=abc bash "$ROOT/scripts/wait-for-sources.sh"
wait_out="$(env PATH="$FAKE/bin:$PATH" TERMUX_PREFLIGHT_HOSTS='https://github.com https://unreachable.example' TERMUX_PREFLIGHT_WAIT_SECONDS=2 TERMUX_PREFLIGHT_POLL_SECONDS=1 bash "$ROOT/scripts/wait-for-sources.sh" 2>&1 || true)"
grep -Fq 'https://unreachable.example' <<< "$wait_out" || { echo "[FAIL] wait-for-sources.sh tidak menyebut host yang gagal: $wait_out" >&2; exit 1; }
if grep -Fq -- '- https://github.com' <<< "$wait_out"; then echo '[FAIL] wait-for-sources.sh menuduh host yang sehat' >&2; exit 1; fi

# 21) Destian Doctor membaca log NYATA skrip ini dan menunjuk penyebab yang sama dengan ringkasan kit
doctor_primary() { # berkas-log -> "ATURAN|jumlah" penyebab utama, atau "-|0"
  python3 "$ROOT/scripts/destian-doctor.py" analyze "$1" --out "$FAKE/diag" --format json --quiet --inputs none >/dev/null \
    || fail_test 'destian-doctor.py analyze gagal dijalankan'
  python3 - "$FAKE/diag/diagnosis-report.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1], encoding="utf-8"))
p = next((d for d in r["findings"] if d["id"] == r["primary"]), None)
print("%s|%d" % (p["rule"], p["count"]) if p else "-|0")
PY
}
if fake_build dns_dead 3; then fail_test 'DNS mati seharusnya gagal'; fi
[[ "$(doctor_primary "$FAKE/out.log")" == 'NET-001|'* ]] || fail_test 'Detektor harus menunjuk DNS (NET-001) sebagai penyebab utama pada DNS mati'
if fake_build ndk_then_dns 1; then fail_test 'NDK lalu DNS seharusnya gagal'; fi
[[ "$(doctor_primary "$FAKE/out.log")" == 'NET-001|'* ]] || fail_test 'Detektor harus menunjuk DNS, bukan NDK, bila percobaan terakhir gagal karena DNS'
if fake_build ndk_always 3; then fail_test 'NDK permanen seharusnya gagal'; fi
[[ "$(doctor_primary "$FAKE/out.log")" == 'DTP-002|2' ]] || fail_test 'Detektor harus menunjuk NDK (DTP-002, 2 kali) pada NDK permanen'
if fake_build compile 1; then fail_test 'Kompilasi gagal seharusnya gagal'; fi
[[ "$(doctor_primary "$FAKE/out.log")" == 'GEN-002|'* ]] || fail_test 'Detektor harus menunjuk error kompilasi, bukan jaringan'
fake_build net_once 2 || fail_test 'Gagal jaringan sekali seharusnya pulih'
[[ "$(doctor_primary "$FAKE/out.log")" == '-|0' ]] || fail_test 'Build yang berhasil setelah retry tidak boleh punya penyebab utama'

python3 "$ROOT/scripts/validate-project.py"

# ---------------------------------------------------------------------------------------------
# Override checksum arsip source (1.3.3). Kasus nyata: 5 Desember 2026, Codeberg menyajikan arsip
# foot-1.23.1.tar.gz dengan checksum berbeda dari resep ncurses -> "Wrong checksum".
# ---------------------------------------------------------------------------------------------
write_overrides() { # old new url -> $TMP/overrides.txt
  printf '# komentar\n%s %s %s\n' "$1" "$2" "$3" > "$TMP/overrides.txt"
}
overrides_in_info() { python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["source_checksum_overrides"]))' "$FAKE/kit/dist/build-info.json"; }

# 21) berkas override bawaan valid dan memuat kasus foot
expect_ok env TERMUX_SOURCE_CHECKSUM_OVERRIDES="$ROOT/config/source-checksum-overrides.txt" bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
grep -Fq 'https://codeberg.org/dnkl/foot/archive/1.23.1.tar.gz' "$ROOT/config/source-checksum-overrides.txt" || fail_test 'Override foot tidak ada di berkas bawaan'
# 22) format salah ditolak saat validasi
write_overrides abc "$NEW_SHA" https://fake-source.example/ok.tar.gz
expect_fail env TERMUX_SOURCE_CHECKSUM_OVERRIDES="$TMP/overrides.txt" bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
write_overrides "$OLD_SHA" "$NEW_SHA" http://tidak-aman.example/x.tar.gz
expect_fail env TERMUX_SOURCE_CHECKSUM_OVERRIDES="$TMP/overrides.txt" bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
write_overrides "$OLD_SHA" "$OLD_SHA" https://fake-source.example/ok.tar.gz
expect_fail env TERMUX_SOURCE_CHECKSUM_OVERRIDES="$TMP/overrides.txt" bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
# 23) tanpa override, resep dengan checksum lama -> build gagal "Wrong checksum" (perilaku sebelum 1.3.3)
TERMUX_SOURCE_CHECKSUM_OVERRIDES=off fake_build check_override 1 && fail_test 'Tanpa override seharusnya gagal checksum' || true
grep -q 'dinonaktifkan' "$FAKE/out.log" || fail_test 'Log harus menyebut override dinonaktifkan'
# 24) override terpasang: server menyajikan arsip ber-checksum baru yang tercatat -> resep diganti, build sukses
write_overrides "$OLD_SHA" "$NEW_SHA" https://fake-source.example/ok.tar.gz
TERMUX_SOURCE_CHECKSUM_OVERRIDES="$TMP/overrides.txt" fake_build check_override 1 || fail_test 'Override terverifikasi seharusnya membuat build sukses'
grep -q 'Override checksum dipasang di packages/ncurses/build.sh' "$FAKE/out.log" || fail_test 'Log harus menyebut resep yang diubah'
[[ "$(overrides_in_info)" == '1' ]] || fail_test 'build-info.json harus mencatat 1 override yang terpasang'
git -C "$FAKE/kit/.work/termux-packages" diff --stat | grep -q 'packages/ncurses/build.sh' || fail_test 'Perubahan harus berupa diff pada resep hasil clone'
# 25) server menyajikan arsip LAIN dari yang tercatat -> override tidak dipasang, build tetap gagal (fail-closed)
write_overrides "$OLD_SHA" "$NEW_SHA" https://fake-source.example/changed.tar.gz
if TERMUX_SOURCE_CHECKSUM_OVERRIDES="$TMP/overrides.txt" fake_build check_override 1; then fail_test 'Arsip berbeda dari yang tercatat seharusnya tidak lolos'; fi
grep -q 'Override TIDAK dipasang: server menyajikan arsip' "$FAKE/out.log" || fail_test 'Log harus menjelaskan arsip berubah lagi'
# 26) arsip bukan tar.gz valid -> tidak dipasang
BROKEN_SHA="$(printf 'bukan tar.gz' | sha256sum | awk '{print $1}')"
write_overrides "$OLD_SHA" "$BROKEN_SHA" https://fake-source.example/broken.tar.gz
if TERMUX_SOURCE_CHECKSUM_OVERRIDES="$TMP/overrides.txt" fake_build check_override 1; then fail_test 'Arsip rusak seharusnya tidak lolos'; fi
grep -q 'bukan tar.gz yang valid' "$FAKE/out.log" || fail_test 'Log harus menyebut arsip tidak valid'
# 27) checksum lama tidak ada di resep (upstream sudah diperbarui) -> override diabaikan tanpa mengunduh, build biasa sukses
OTHER_OLD="$(printf '%064d' 0 | tr 0 b)"
write_overrides "$OTHER_OLD" "$NEW_SHA" https://fake-source.example/ok.tar.gz
printf 'TERMUX_PKG_SHA256=(%s)\n' "$NEW_SHA" > "$FAKE/upstream/packages/ncurses/build.sh"
git -C "$FAKE/upstream" add -A
git -C "$FAKE/upstream" -c user.name=test -c user.email=test@example.invalid commit -q -m 'resep sudah diperbarui'
TERMUX_SOURCE_CHECKSUM_OVERRIDES="$TMP/overrides.txt" fake_build check_override 1 || fail_test 'Resep upstream yang sudah diperbarui seharusnya tetap sukses'
grep -q 'Override tidak dipakai' "$FAKE/out.log" || fail_test 'Log harus menyebut override tidak dipakai'
[[ "$(overrides_in_info)" == '0' ]] || fail_test 'build-info.json tidak boleh mencatat override yang tidak terpasang'

# ---------------------------------------------------------------------------------------------
# 28-37) override URL source yang sudah 404 (1.3.4). Kasus nyata: `dos2unix` pada run GitHub Actions 5 Des 2026.
# ---------------------------------------------------------------------------------------------
write_url_overrides() { # sha url -> $TMP/url-overrides.txt
  printf '# komentar\ndos2unix 7.5.7 %s %s\n' "$1" "$2" > "$TMP/url-overrides.txt"
}
set_dos2unix_recipe() { # srcurl [sha-line] -> resep dos2unix palsu di upstream (versi lama 7.5.2)
  mkdir -p "$FAKE/upstream/packages/dos2unix"
  printf 'TERMUX_PKG_VERSION="7.5.2"\nTERMUX_PKG_SRCURL=%s\nTERMUX_PKG_SHA256=%s\n' "$1" "${2:-$OLD_SHA}" > "$FAKE/upstream/packages/dos2unix/build.sh"
  git -C "$FAKE/upstream" add -A
  git -C "$FAKE/upstream" -c user.name=test -c user.email=test@example.invalid commit -q --allow-empty -m 'resep dos2unix'
}
url_overrides_in_info() { python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["source_url_overrides"]))' "$FAKE/kit/dist/build-info.json"; }
DEAD_SRC='https://dead-source.example/dos2unix-${TERMUX_PKG_VERSION}.tar.gz'

# 28) berkas override URL bawaan valid dan cocok dengan resep dos2unix di snapshot dtp-app/termux-packages
expect_ok env TERMUX_SOURCE_URL_OVERRIDES="$ROOT/config/source-url-overrides.txt" bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
python3 - "$ROOT" <<'PY' || fail_test 'Baris dos2unix di config/source-url-overrides.txt tidak cocok dengan resep di dtp-app/termux-packages'
import re, sys
root = sys.argv[1]
rows = [l.split() for l in open(root + "/config/source-url-overrides.txt", encoding="utf-8") if l.strip() and not l.lstrip().startswith("#")]
row = next(r for r in rows if r[0] == "dos2unix")
recipe = open(root + "/dtp-app/termux-packages/packages/dos2unix/build.sh", encoding="utf-8").read()
ver = re.search(r'^TERMUX_PKG_VERSION="?([^"\n]+)"?', recipe, re.M).group(1)
sha = re.search(r"^TERMUX_PKG_SHA256=(\S+)", recipe, re.M).group(1).strip('"')
url = re.search(r"^TERMUX_PKG_SRCURL=(\S+)", recipe, re.M).group(1).strip('"').replace("${TERMUX_PKG_VERSION}", ver)
assert row[1:] == [ver, sha, url], (row, ver, sha, url)
PY
# 29) format salah ditolak saat validasi
printf 'dos2unix 7.5.7 abc https://x.example/a.tar.gz\n' > "$TMP/url-overrides.txt"
expect_fail env TERMUX_SOURCE_URL_OVERRIDES="$TMP/url-overrides.txt" bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
write_url_overrides "$NEW_SHA" http://tidak-aman.example/a.tar.gz
expect_fail env TERMUX_SOURCE_URL_OVERRIDES="$TMP/url-overrides.txt" bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
printf 'dos2unix 7.5.7 %s\n' "$NEW_SHA" > "$TMP/url-overrides.txt"
expect_fail env TERMUX_SOURCE_URL_OVERRIDES="$TMP/url-overrides.txt" bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
printf 'dos2unix 7.5.7 %s https://x.example/a.tar.gz\ndos2unix 7.5.8 %s https://x.example/b.tar.gz\n' "$NEW_SHA" "$NEW_SHA" > "$TMP/url-overrides.txt"
expect_fail env TERMUX_SOURCE_URL_OVERRIDES="$TMP/url-overrides.txt" bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
# 30) HTTP 404 permanen tidak diulang (dulu: 2 percobaan + jeda 180 detik), ringkasan menyebut penyebab yang benar
set_dos2unix_recipe "$DEAD_SRC"
if TERMUX_SOURCE_URL_OVERRIDES=off fake_build dead_404 3; then fail_test 'dead_404 seharusnya gagal'; fi
expect_count 1
grep -q 'Kegagalan permanen' "$FAKE/out.log" || fail_test 'Log harus menyebut kegagalan permanen'
grep -q 'Override URL source dinonaktifkan' "$FAKE/out.log" || fail_test 'Log harus menyebut override URL dinonaktifkan'
summary_has 'HTTP 404/410' || fail_test 'Ringkasan harus menyebut HTTP 404/410'
summary_has 'bukan gangguan jaringan' || fail_test 'Ringkasan harus menyatakan ini bukan gangguan jaringan'
summary_has 'dos2unix' || fail_test 'Ringkasan harus menyebut paket yang gagal'
summary_has 'config/source-url-overrides.txt' || fail_test 'Ringkasan harus menunjuk berkas override'
# 31) Destian Doctor membaca log kit yang sama dan menunjuk 404 (NET-005), bukan jaringan
[[ "$(doctor_primary "$FAKE/out.log")" == NET-005\|* ]] || fail_test "Doctor harus menunjuk NET-005 untuk 404 permanen, dapat: $(doctor_primary "$FAKE/out.log")"
# 32) override terpasang: sumber lama 404, arsip pengganti cocok dengan sha256 tercatat -> resep diganti, build sukses
write_url_overrides "$NEW_SHA" https://fake-source.example/ok.tar.gz
TERMUX_SOURCE_URL_OVERRIDES="$TMP/url-overrides.txt" fake_build check_url_override 1 || fail_test 'Override URL terverifikasi seharusnya membuat build sukses'
grep -q 'Override sumber dipasang di packages/dos2unix/build.sh' "$FAKE/out.log" || fail_test 'Log harus menyebut resep yang diubah'
[[ "$(url_overrides_in_info)" == '1' ]] || fail_test 'build-info.json harus mencatat 1 override URL yang terpasang'
git -C "$FAKE/kit/.work/termux-packages" diff --stat | grep -q 'packages/dos2unix/build.sh' || fail_test 'Perubahan harus berupa diff pada resep hasil clone'
grep -q 'TERMUX_PKG_SRCURL="https://fake-source.example/ok.tar.gz"' "$FAKE/kit/.work/termux-packages/packages/dos2unix/build.sh" || fail_test 'SRCURL resep harus diganti'
# 33) arsip pengganti ber-sha256 LAIN dari yang tercatat -> tidak dipasang (fail-closed)
write_url_overrides "$NEW_SHA" https://fake-source.example/changed.tar.gz
if TERMUX_SOURCE_URL_OVERRIDES="$TMP/url-overrides.txt" fake_build check_url_override 1; then fail_test 'Arsip pengganti berbeda dari yang tercatat seharusnya tidak lolos'; fi
grep -q 'Override URL TIDAK dipasang untuk dos2unix: arsip pengganti ber-sha256' "$FAKE/out.log" || fail_test 'Log harus menjelaskan sha256 pengganti berbeda'
# 34) arsip pengganti tidak bisa diunduh -> tidak dipasang
write_url_overrides "$NEW_SHA" https://dead-source.example/pengganti.tar.gz
if TERMUX_SOURCE_URL_OVERRIDES="$TMP/url-overrides.txt" fake_build check_url_override 1; then fail_test 'Arsip pengganti yang 404 seharusnya tidak lolos'; fi
grep -q 'arsip pengganti tidak dapat diunduh' "$FAKE/out.log" || fail_test 'Log harus menyebut arsip pengganti tidak dapat diunduh'
# 35) sumber di resep gagal karena sebab sementara (503), bukan 404/410 -> resep tidak disentuh
set_dos2unix_recipe 'https://flaky-source.example/dos2unix-${TERMUX_PKG_VERSION}.tar.gz'
write_url_overrides "$NEW_SHA" https://fake-source.example/ok.tar.gz
if TERMUX_SOURCE_URL_OVERRIDES="$TMP/url-overrides.txt" fake_build check_url_override 1; then fail_test 'Gangguan sementara tidak boleh memicu penggantian sumber'; fi
grep -q 'belum bisa dipastikan mati' "$FAKE/out.log" || fail_test 'Log harus menyebut sumber belum dipastikan mati'
# 36) sumber di resep masih bisa diunduh -> resep tidak disentuh (upstream sudah memperbaiki resepnya)
set_dos2unix_recipe 'https://fake-source.example/changed.tar.gz'
write_url_overrides "$NEW_SHA" https://fake-source.example/ok.tar.gz
if TERMUX_SOURCE_URL_OVERRIDES="$TMP/url-overrides.txt" fake_build check_url_override 1; then fail_test 'Sumber yang masih hidup tidak boleh diganti'; fi
grep -q 'masih bisa diunduh' "$FAKE/out.log" || fail_test 'Log harus menyebut sumber masih bisa diunduh'
# 37) resep bentuk array/tidak sederhana -> tidak dipasang
mkdir -p "$FAKE/upstream/packages/dos2unix"
printf 'TERMUX_PKG_VERSION="7.5.2"\nTERMUX_PKG_SRCURL=(%s)\nTERMUX_PKG_SHA256=(%s)\n' "$DEAD_SRC" "$OLD_SHA" > "$FAKE/upstream/packages/dos2unix/build.sh"
git -C "$FAKE/upstream" add -A
git -C "$FAKE/upstream" -c user.name=test -c user.email=test@example.invalid commit -q -m 'resep array'
write_url_overrides "$NEW_SHA" https://fake-source.example/ok.tar.gz
if TERMUX_SOURCE_URL_OVERRIDES="$TMP/url-overrides.txt" fake_build check_url_override 1; then fail_test 'Resep bentuk array tidak boleh diganti'; fi
grep -q 'tidak memakai bentuk sederhana' "$FAKE/out.log" || fail_test 'Log harus menyebut bentuk resep tidak didukung'

# ---------------------------------------------------------------------------------------------
# 37a-37i) sumber lama dialihkan ke halaman web yang menjawab HTTP 200 (1.5.2). Kasus nyata: run 12 (9-10 Des 2026).
# `waterlan.home.xs4all.nl` tidak lagi 404; curl mengikuti pengalihan dan mengunduh halaman 12477 byte. Sebelum 1.5.2 override
# URL tidak dipasang ("masih bisa diunduh") dan build gagal "Wrong checksum" setelah ±40 menit.
# ---------------------------------------------------------------------------------------------
MOVED_SRC="${DEAD_SRC/dead-source.example/moved-source.example}"   # sama dengan DEAD_SRC, hanya hostnya yang lain
# 37a) HTTP 200 + halaman HTML bernama .tar.gz -> dianggap mati, override terpasang, build sukses
set_dos2unix_recipe "$MOVED_SRC"
write_url_overrides "$NEW_SHA" https://fake-source.example/ok.tar.gz
TERMUX_SOURCE_URL_OVERRIDES="$TMP/url-overrides.txt" fake_build check_url_override 1 || fail_test 'Sumber yang dialihkan ke halaman web seharusnya diganti oleh override (kasus run 12)'
grep -q 'menjawab HTTP 200' "$FAKE/out.log" || fail_test 'Log harus menyebut sumber menjawab HTTP 200'
grep -q 'BUKAN arsip' "$FAKE/out.log" || fail_test 'Log harus menyebut isinya bukan arsip'
grep -q 'URL lama menjawab halaman web, bukan arsip' "$FAKE/out.log" || fail_test 'Log pemasangan harus menyebut alasan sumber lama dianggap mati'
grep -q 'Override sumber dipasang di packages/dos2unix/build.sh' "$FAKE/out.log" || fail_test 'Log harus menyebut resep yang diubah'
[[ "$(url_overrides_in_info)" == '1' ]] || fail_test 'build-info.json harus mencatat 1 override URL yang terpasang'
grep -q 'TERMUX_PKG_SRCURL="https://fake-source.example/ok.tar.gz"' "$FAKE/kit/.work/termux-packages/packages/dos2unix/build.sh" || fail_test 'SRCURL resep harus diganti'
# 37b) berkas teks biasa bernama .tar.gz (tanpa tanda tangan gzip) juga bukan arsip -> dianggap mati
set_dos2unix_recipe 'https://fake-source.example/broken.tar.gz'
write_url_overrides "$NEW_SHA" https://fake-source.example/ok.tar.gz
TERMUX_SOURCE_URL_OVERRIDES="$TMP/url-overrides.txt" fake_build check_url_override 1 || fail_test 'Berkas non-arsip bernama .tar.gz seharusnya dianggap mati'
grep -q 'BUKAN arsip' "$FAKE/out.log" || fail_test 'Log harus menyebut isinya bukan arsip'
# 37c) halaman web di URL TANPA ekstensi arsip tidak dinilai (tidak bisa dipastikan) -> resep tidak disentuh (fail-closed)
set_dos2unix_recipe 'https://moved-source.example/unduh'
if TERMUX_SOURCE_URL_OVERRIDES="$TMP/url-overrides.txt" fake_build check_url_override 1; then fail_test 'URL tanpa ekstensi arsip tidak boleh dinilai sebagai sumber mati'; fi
grep -q 'masih bisa diunduh' "$FAKE/out.log" || fail_test 'Log harus menyebut sumber masih bisa diunduh'
if grep -q 'BUKAN arsip' "$FAKE/out.log"; then fail_test 'URL tanpa ekstensi arsip tidak boleh disebut bukan arsip'; fi
# 37d) isi halaman web SAMA dengan checksum di resep -> sehat (cocok dengan resep), resep tidak disentuh
set_dos2unix_recipe "$MOVED_SRC" "$PAGE_SHA"
write_url_overrides "$NEW_SHA" https://fake-source.example/ok.tar.gz
if TERMUX_SOURCE_URL_OVERRIDES="$TMP/url-overrides.txt" fake_build check_url_override 1; then fail_test 'Sumber yang cocok dengan checksum resep tidak boleh diganti'; fi
grep -q 'arsipnya cocok dengan checksum resep' "$FAKE/out.log" || fail_test 'Log harus menyebut arsip cocok dengan checksum resep'
# 37e) arsip pengganti juga halaman web -> tidak dipasang (fail-closed)
set_dos2unix_recipe "$MOVED_SRC"
write_url_overrides "$NEW_SHA" https://moved-source.example/pengganti.tar.gz
if TERMUX_SOURCE_URL_OVERRIDES="$TMP/url-overrides.txt" fake_build check_url_override 1; then fail_test 'Pengganti yang juga halaman web seharusnya tidak lolos'; fi
grep -q 'arsip pengganti juga bukan arsip' "$FAKE/out.log" || fail_test 'Log harus menyebut arsip pengganti bukan arsip'
# 37f) arsip VALID ber-sha256 lain (arsip dibuat ulang server) tetap bukan "mati": itu urusan override checksum (lihat tes 36)
set_dos2unix_recipe 'https://fake-source.example/changed.tar.gz'
write_url_overrides "$NEW_SHA" https://fake-source.example/ok.tar.gz
if TERMUX_SOURCE_URL_OVERRIDES="$TMP/url-overrides.txt" fake_build check_url_override 1; then fail_test 'Arsip valid ber-checksum lain tidak boleh memicu penggantian sumber'; fi
if grep -q 'BUKAN arsip' "$FAKE/out.log"; then fail_test 'Arsip valid tidak boleh disebut bukan arsip'; fi
# 37g) override dimatikan: kegagalan "Wrong checksum" dengan unduhan 12477 byte -> ringkasan menyebut halaman web, bukan "isi arsip berubah"
if TERMUX_SOURCE_URL_OVERRIDES=off fake_build html_checksum 3; then fail_test 'html_checksum seharusnya gagal'; fi
expect_count 1   # bukan kegagalan jaringan: tidak diulang
summary_has 'yang terunduh hanya 12477 byte' || fail_test 'Ringkasan harus menyebut ukuran unduhan 12477 byte'
summary_has 'halaman web' || fail_test 'Ringkasan harus menyebut halaman web'
summary_has 'jangan jalankan ulang' || fail_test 'Ringkasan harus melarang menjalankan ulang'
summary_has 'untuk paket dos2unix' || fail_test 'Ringkasan harus menyebut paket yang gagal'
summary_has 'config/source-url-overrides.txt' || fail_test 'Ringkasan harus menunjuk berkas override'
if summary_has 'isi arsip di server sumber berubah'; then fail_test 'Ringkasan tidak boleh menyebut isi arsip berubah untuk unduhan sekecil itu'; fi
# 37h) Destian Doctor membaca log kit yang sama dan menunjuk DTP-027 versi "halaman web", bukan saran jalankan ulang
[[ "$(doctor_primary "$FAKE/out.log")" == DTP-027\|* ]] || fail_test "Doctor harus menunjuk DTP-027 untuk unduhan 12477 byte, dapat: $(doctor_primary "$FAKE/out.log")"
python3 - "$FAKE/diag/diagnosis-report.json" <<'PY' || fail_test 'Doctor harus menyebut unduhan 12477 byte sebagai halaman web dan melarang jalankan ulang'
import json, sys
r = json.load(open(sys.argv[1], encoding="utf-8"))
p = next(d for d in r["findings"] if d["id"] == r["primary"])
assert "12477 byte" in p["title"] and "bukan arsip" in p["title"], p["title"]
assert any("Jangan jalankan ulang" in f for f in p["fixes"]), p["fixes"]
PY
# 37i) unduhan wajar (1458k) tetapi checksum beda -> ringkasan lama (arsip berubah), tanpa tuduhan halaman web
if TERMUX_SOURCE_URL_OVERRIDES=off fake_build big_checksum 3; then fail_test 'big_checksum seharusnya gagal'; fi
expect_count 1
summary_has 'isi arsip di server sumber berubah' || fail_test 'Ringkasan unduhan wajar harus tetap menyebut isi arsip berubah'
if summary_has 'halaman web'; then fail_test 'Unduhan 1458k tidak boleh dituduh halaman web'; fi

# ---------------------------------------------------------------------------------------------
# Mirror cadangan source (1.3.5). Kasus nyata: run 5 (5 Des 2026), `nano` gagal karena nano-editor.org timeout
# ±18 menit. Override URL tidak membantu karena sengaja hanya aktif untuk HTTP 404/410.
# ---------------------------------------------------------------------------------------------
write_mirrors() { # url-mirror... -> $TMP/mirrors.txt (semuanya untuk paket nano)
  : > "$TMP/mirrors.txt"
  local u; for u in "$@"; do printf 'nano %s\n' "$u" >> "$TMP/mirrors.txt"; done
}
set_nano_recipe() { # srcurl [sha] -> resep nano palsu (versi 8.5) di upstream
  mkdir -p "$FAKE/upstream/packages/nano"
  printf 'TERMUX_PKG_VERSION="8.5"\nTERMUX_PKG_SRCURL=%s\nTERMUX_PKG_SHA256=%s\n' "$1" "${2:-$NEW_SHA}" > "$FAKE/upstream/packages/nano/build.sh"
  git -C "$FAKE/upstream" add -A
  git -C "$FAKE/upstream" -c user.name=test -c user.email=test@example.invalid commit -q --allow-empty -m 'resep nano'
}
nano_recipe() { cat "$FAKE/kit/.work/termux-packages/packages/nano/build.sh"; }
mirrors_in_info() { python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["source_mirrors"]))' "$FAKE/kit/dist/build-info.json"; }
run_mirror_build() { TERMUX_SOURCE_MIRRORS="$TMP/mirrors.txt" fake_build "$@"; }

# 38) berkas mirror bawaan valid, hanya untuk paket yang dikenal (nano, less), nama berkasnya cocok dengan resep di snapshot,
#     dan tidak ada mirror di host yang sama dengan sumber bermasalah
expect_ok env TERMUX_SOURCE_MIRRORS="$ROOT/config/source-mirrors.txt" bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
python3 - "$ROOT" <<'PY' || fail_test 'Mirror di config/source-mirrors.txt tidak cocok dengan resep di dtp-app/termux-packages'
import re, sys
root = sys.argv[1]
rows = [l.split() for l in open(root + "/config/source-mirrors.txt", encoding="utf-8") if l.strip() and not l.lstrip().startswith("#")]
bad_hosts = {"nano": "nano-editor.org", "less": "greenwoodsoftware.com"}
assert rows and {r[0] for r in rows} == set(bad_hosts), rows
for pkg, bad_host in bad_hosts.items():
    recipe = open(root + "/dtp-app/termux-packages/packages/%s/build.sh" % pkg, encoding="utf-8").read()
    url = re.search(r'^TERMUX_PKG_SRCURL="?([^"\n]+)"?', recipe, re.M).group(1)
    base = url.rsplit("/", 1)[-1].replace("${TERMUX_PKG_VERSION}", "${VERSION}").replace("$TERMUX_PKG_VERSION", "${VERSION}")
    mine = [r for r in rows if r[0] == pkg]
    assert len(mine) >= 2, (pkg, mine)
    for r in mine:
        assert r[1].rsplit("/", 1)[-1] == base, (r, base)
        assert bad_host not in r[1], r   # mirror tidak boleh di host yang sama dengan sumber bermasalah
PY
# 39) format salah ditolak saat validasi
for bad in 'nano' 'nano http://tidak-aman.example/nano.tar.xz' 'nano https://x.example/${HOME}/nano.tar.xz' 'nano https://x.example/a.tar.xz tambahan' $'nano https://x.example/a.tar.xz\nnano https://x.example/a.tar.xz'; do
  printf '%s\n' "$bad" > "$TMP/mirrors.txt"
  expect_fail env TERMUX_SOURCE_MIRRORS="$TMP/mirrors.txt" bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
done
# 40) SEBELUM build: sumber utama timeout, mirror menyajikan arsip ber-sha256 sama dengan resep -> dialihkan, build sukses
set_nano_recipe 'https://slow-source.example/ok.tar.gz'
write_mirrors https://fake-mirror.example/ok.tar.gz
run_mirror_build check_mirror 1 || fail_test 'Mirror terverifikasi seharusnya membuat build sukses'
grep -q 'Mirror dipasang di packages/nano/build.sh' "$FAKE/out.log" || fail_test 'Log harus menyebut resep yang dialihkan'
grep -q 'tidak dapat diunduh (timeout/DNS/gangguan server)' "$FAKE/out.log" || fail_test 'Log harus menyebut sumber utama tidak dapat diunduh'
[[ "$(mirrors_in_info)" == '1' ]] || fail_test 'build-info.json harus mencatat 1 mirror yang terpasang'
nano_recipe | grep -q 'TERMUX_PKG_SRCURL="https://fake-mirror.example/ok.tar.gz"' || fail_test 'SRCURL resep harus diganti ke mirror'
nano_recipe | grep -q "TERMUX_PKG_SHA256=$NEW_SHA" || fail_test 'sha256 resep tidak boleh berubah'
nano_recipe | grep -q 'TERMUX_PKG_VERSION="8.5"' || fail_test 'Versi resep tidak boleh berubah'
# 41) tanpa mirror (TERMUX_SOURCE_MIRRORS=off) build gagal seperti sebelumnya
if TERMUX_SOURCE_MIRRORS=off fake_build check_mirror 1; then fail_test 'Tanpa mirror seharusnya gagal'; fi
grep -q 'Mirror source dinonaktifkan' "$FAKE/out.log" || fail_test 'Log harus menyebut mirror dinonaktifkan'
# 42) sumber utama 404/410 juga memicu mirror (arsip pengganti tetap wajib cocok dengan sha256 resep)
set_nano_recipe 'https://dead-source.example/ok.tar.gz'
run_mirror_build check_mirror 1 || fail_test 'Sumber 404 + mirror terverifikasi seharusnya sukses'
grep -q 'sumber di resep mati (HTTP 404/410)' "$FAKE/out.log" || fail_test 'Log harus menyebut sumber mati'
# 43) arsip mirror ber-sha256 LAIN dari resep -> ditolak (fail-closed)
set_nano_recipe 'https://slow-source.example/changed.tar.gz'
write_mirrors https://fake-mirror.example/changed.tar.gz
if run_mirror_build check_mirror 1; then fail_test 'Mirror dengan sha256 berbeda seharusnya ditolak'; fi
grep -q 'Mirror DITOLAK untuk nano: sha256 arsip' "$FAKE/out.log" || fail_test 'Log harus menjelaskan sha256 mirror berbeda'
nano_recipe | grep -q 'slow-source.example/changed.tar.gz' || fail_test 'Resep tidak boleh diubah bila mirror ditolak'
# 44) nama berkas mirror berbeda dari resep -> dilewati
set_nano_recipe 'https://slow-source.example/ok.tar.gz'
write_mirrors https://fake-mirror.example/changed.tar.gz
if run_mirror_build check_mirror 1; then fail_test 'Mirror dengan nama berkas berbeda seharusnya dilewati'; fi
grep -q 'nama berkas changed.tar.gz berbeda dari resep' "$FAKE/out.log" || fail_test 'Log harus menyebut nama berkas berbeda'
# 45) mirror di host yang sama dengan sumber utama -> dilewati
write_mirrors https://slow-source.example/mirror/ok.tar.gz
if run_mirror_build check_mirror 1; then fail_test 'Mirror di host yang sama seharusnya dilewati'; fi
grep -q 'berada di host yang sama' "$FAKE/out.log" || fail_test 'Log harus menyebut host yang sama'
# 46) sumber utama masih sehat dan cocok dengan resep -> mirror TIDAK dipakai, resep tidak disentuh
set_nano_recipe 'https://fake-source.example/ok.tar.gz'
write_mirrors https://fake-mirror.example/ok.tar.gz
run_mirror_build ok 1 || fail_test 'Build dengan sumber sehat seharusnya sukses'
grep -q 'sumber utama masih bisa diunduh dan cocok dengan resep' "$FAKE/out.log" || fail_test 'Log harus menyebut mirror tidak dipakai'
nano_recipe | grep -q 'TERMUX_PKG_SRCURL=https://fake-source.example/ok.tar.gz' || fail_test 'Resep sumber sehat tidak boleh diubah'
[[ "$(mirrors_in_info)" == '0' ]] || fail_test 'build-info.json tidak boleh mencatat mirror'
# 46a) (1.5.2) sumber utama dialihkan ke halaman web (HTTP 200, bukan arsip) -> sama seperti mati: mirror dipakai
set_nano_recipe 'https://moved-source.example/ok.tar.gz'
write_mirrors https://fake-mirror.example/ok.tar.gz
run_mirror_build check_mirror 1 || fail_test 'Sumber yang dialihkan ke halaman web + mirror terverifikasi seharusnya sukses'
grep -q 'menjawab HTTP 200 tetapi isinya bukan arsip' "$FAKE/out.log" || fail_test 'Log harus menyebut sumber utama menjawab 200 tetapi bukan arsip'
grep -q 'Mirror dipasang di packages/nano/build.sh' "$FAKE/out.log" || fail_test 'Log harus menyebut resep yang dialihkan'
nano_recipe | grep -q "TERMUX_PKG_SHA256=$NEW_SHA" || fail_test 'sha256 resep tidak boleh berubah'
# 46b) (1.5.2) mirror yang menyajikan halaman web (bukan arsip) -> dilewati, resep tidak diubah
set_nano_recipe 'https://slow-source.example/ok.tar.gz'
write_mirrors https://moved-source.example/ok.tar.gz
if run_mirror_build check_mirror 1; then fail_test 'Mirror yang menyajikan halaman web seharusnya dilewati'; fi
grep -q 'server mirror menyajikan halaman web, bukan arsip' "$FAKE/out.log" || fail_test 'Log harus menyebut mirror menyajikan halaman web'
nano_recipe | grep -q 'slow-source.example/ok.tar.gz' || fail_test 'Resep tidak boleh diubah bila mirror ditolak'
# 47) sumber utama bisa diunduh tetapi checksumnya beda dari resep -> itu urusan override checksum, mirror tidak dipakai
set_nano_recipe 'https://fake-source.example/changed.tar.gz'
write_mirrors https://fake-mirror.example/changed.tar.gz
run_mirror_build ok 1 || fail_test 'Build seharusnya tetap berjalan'
grep -q 'checksumnya berbeda dari resep' "$FAKE/out.log" || fail_test 'Log harus menyebut checksum berbeda'
nano_recipe | grep -q 'fake-source.example/changed.tar.gz' || fail_test 'Resep tidak boleh diubah'
# 48) resep bentuk array -> tidak dipasang
mkdir -p "$FAKE/upstream/packages/nano"
printf 'TERMUX_PKG_VERSION="8.5"\nTERMUX_PKG_SRCURL=(https://slow-source.example/ok.tar.gz)\nTERMUX_PKG_SHA256=(%s)\n' "$NEW_SHA" > "$FAKE/upstream/packages/nano/build.sh"
git -C "$FAKE/upstream" add -A
git -C "$FAKE/upstream" -c user.name=test -c user.email=test@example.invalid commit -q -m 'resep nano array'
write_mirrors https://fake-mirror.example/ok.tar.gz
if run_mirror_build check_mirror 1; then fail_test 'Resep bentuk array tidak boleh dialihkan'; fi
grep -q 'tidak memakai bentuk sederhana' "$FAKE/out.log" || fail_test 'Log harus menyebut bentuk resep tidak didukung'
# 49) SESUDAH gagal (pola run 5): server sehat saat cek awal, unduhan gagal di tengah build, host tak terjangkau.
#     Dengan mirror: resep dialihkan, host tidak ditunggu, percobaan ke-2 langsung sukses.
set_nano_recipe 'https://late-flaky.example/ok.tar.gz'
write_mirrors https://fake-mirror.example/ok.tar.gz
run_mirror_build mirror_after_fail 2 || fail_test 'Mirror sesudah gagal seharusnya membuat percobaan ke-2 sukses'
expect_count 2
grep -q 'Mirror dipasang di packages/nano/build.sh' "$FAKE/out.log" || fail_test 'Log harus menyebut mirror dipasang sesudah gagal'
grep -q 'Host late-flaky.example tidak ditunggu' "$FAKE/out.log" || fail_test 'Host yang sudah dialihkan tidak boleh ditunggu'
grep -q 'percobaan ulang langsung dijalankan tanpa jeda' "$FAKE/out.log" || fail_test 'Log harus menyebut percobaan ulang tanpa jeda'
! grep -q 'Server sumber belum pulih' "$FAKE/out.log" || fail_test 'Tidak boleh menyerah menunggu host yang sudah dialihkan'
[[ "$(mirrors_in_info)" == '1' ]] || fail_test 'build-info.json harus mencatat mirror dari percobaan ulang'
grep -q '"build_attempts_used": 2' "$FAKE/kit/dist/build-info.json" || fail_test 'build-info.json harus mencatat 2 percobaan'
# 50) hal yang sama TANPA mirror mereproduksi run 5: menunggu host, menyerah, hanya 1 percobaan
if TERMUX_SOURCE_MIRRORS=off fake_build mirror_after_fail 2; then fail_test 'Tanpa mirror seharusnya gagal seperti run 5'; fi
expect_count 1
grep -q 'Server sumber belum pulih; percobaan ulang dibatalkan' "$FAKE/out.log" || fail_test 'Tanpa mirror kit harus menyerah menunggu host (perilaku lama)'
summary_has 'config/source-mirrors.txt' || fail_test 'Ringkasan kegagalan harus menunjuk config/source-mirrors.txt'

# ---------------------------------------------------------------------------------------------
# 51-57) Kode keluar upstream tidak bisa dipercaya sendirian (1.3.6). Kasus nyata: run 6 (6 Des 2026), bootstrap aarch64
# selesai dibangun ("Finished successfully (bootstrap-aarch64.zip)", 23 menit) tetapi EXIT trap upstream membuat proses
# keluar dengan kode 1, sehingga kit melaporkan gagal dan langkah APK dilewati.
# ---------------------------------------------------------------------------------------------
# 51) pola run 6: kode 1 + marker sukses + arsip utuh -> BERHASIL, tanpa percobaan ulang, ZIP sampai di dist/
fake_build exit_trap_bug 2 || fail_test 'Kode keluar 1 setelah bootstrap selesai seharusnya dianggap berhasil'
expect_count 1
[[ -s "$FAKE/kit/dist/bootstrap-aarch64.zip" ]] || fail_test 'ZIP bootstrap harus sampai di dist/'
grep -q 'Dianggap BERHASIL' "$FAKE/out.log" || fail_test 'Log harus menyebut kode keluar upstream diabaikan'
grep -q '"upstream_exit_code_ignored": 1' "$FAKE/kit/dist/build-info.json" || fail_test 'build-info.json harus mencatat kode keluar yang diabaikan'
grep -q '"build_attempts_used": 1' "$FAKE/kit/dist/build-info.json" || fail_test 'build-info.json harus mencatat 1 percobaan'
[[ ! -e "$FAKE/kit/dist/failure-summary.txt" ]] || fail_test 'Tidak boleh ada failure-summary.txt pada build yang berhasil'
# 52) build normal (kode 0) mencatat tidak ada kode yang diabaikan
fake_build ok 1 || fail_test 'Build normal seharusnya berhasil'
grep -q '"upstream_exit_code_ignored": 0' "$FAKE/kit/dist/build-info.json" || fail_test 'Build normal harus mencatat upstream_exit_code_ignored = 0'
! grep -q 'Dianggap BERHASIL' "$FAKE/out.log" || fail_test 'Build normal tidak boleh memuat pesan kode keluar diabaikan'
# 53) kode 1 + arsip ada tetapi TANPA marker sukses -> tetap gagal (fail-closed)
if fake_build exit1_no_marker 1; then fail_test 'Tanpa marker sukses upstream build harus tetap gagal'; fi
expect_count 1
! grep -q 'Dianggap BERHASIL' "$FAKE/out.log" || fail_test 'Tanpa marker sukses tidak boleh dianggap berhasil'
# 54) marker sukses ada tetapi arsip tidak ada -> tetap gagal
if fake_build exit1_no_zip 1; then fail_test 'Tanpa arsip ZIP build harus tetap gagal'; fi
! grep -q 'Dianggap BERHASIL' "$FAKE/out.log" || fail_test 'Tanpa arsip tidak boleh dianggap berhasil'
# 55) marker sukses ada tetapi arsip rusak -> tetap gagal
if fake_build exit1_bad_zip 1; then fail_test 'Arsip rusak seharusnya gagal'; fi
! grep -q 'Dianggap BERHASIL' "$FAKE/out.log" || fail_test 'Arsip rusak tidak boleh dianggap berhasil'
# 56) ada "Failed to build package" di log percobaan -> tetap gagal walau arsip dan marker ada
if fake_build exit1_pkg_failed 1; then fail_test 'Paket gagal dibangun seharusnya membuat build gagal'; fi
! grep -q 'Dianggap BERHASIL' "$FAKE/out.log" || fail_test 'Paket gagal tidak boleh dianggap berhasil'
# 57) Destian Doctor membaca log kit yang SAMA (kasus 51) dan mencatatnya sebagai INFO, bukan error
fake_build exit_trap_bug 2 || fail_test 'Kasus 51 harus berhasil'
DOCTOR_OUT="$TMP/doctor-exit-trap"
python3 "$ROOT/scripts/destian-doctor.py" analyze "$FAKE/out.log" --out "$DOCTOR_OUT" --format json --quiet --job-status success >/dev/null 2>&1 || true
grep -q '"DTP-028"' "$DOCTOR_OUT/diagnosis-report.json" || fail_test 'Doctor harus mengenali pesan kode keluar upstream diabaikan (DTP-028)'
if grep -q '"DTP-020"' "$DOCTOR_OUT/diagnosis-report.json"; then fail_test 'Build yang berhasil tidak boleh dilaporkan sebagai gagal (DTP-020)'; fi

# ---------------------------------------------------------------------------------------------
# 58-66) Berkas sisa versi lama dihapus sebelum build (1.5.3). Kasus nyata: run 13 (10 Des 2026, kit 1.5.2):
# AnimasiLatarView.java sudah dihapus dari kit sejak 1.4.0 tetapi masih ada di repo GitHub (push hanya menimpa berkas),
# sehingga javac gagal di R.string.animasi_memuat, satu-satunya error kompilasi.
# ---------------------------------------------------------------------------------------------
PRUNE="$ROOT/scripts/prune-removed-files.sh"
PR="$TMP/prune"
PR_JAVA='dtp-app/app/src/main/java/x'
prune_reset() {
  rm -rf "$PR"
  mkdir -p "$PR/repo/$PR_JAVA" "$PR/repo/config" "$PR/outside"
  printf 'class Old {}\n' > "$PR/repo/$PR_JAVA/Old.java"
  printf 'class Keep {}\n' > "$PR/repo/$PR_JAVA/Keep.java"
  printf 'rahasia\n' > "$PR/outside/secret.txt"
}
prune_list() { printf '%b' "$1" > "$PR/repo/config/removed-files.txt"; }
prune_run() { bash "$PRUNE" --root "$PR/repo" "$@" > "$FAKE/out.log" 2>&1; }
# 58) daftar sah (komentar, baris kosong, CRLF, spasi, komentar di akhir baris): berkas terdaftar terhapus, lainnya utuh
prune_reset
prune_list '# komentar\n\n  dtp-app/app/src/main/java/x/Old.java  \r\ndtp-app/app/src/main/java/x/Tidak-Ada.java # sudah tidak ada\n'
prune_run || fail_test 'Daftar yang sah seharusnya berhasil'
[[ ! -e "$PR/repo/$PR_JAVA/Old.java" ]] || fail_test 'Berkas yang terdaftar harus terhapus'
[[ -f "$PR/repo/$PR_JAVA/Keep.java" ]] || fail_test 'Berkas yang tidak terdaftar tidak boleh tersentuh'
grep -q "Dihapus berkas sisa versi lama: $PR_JAVA/Old.java" "$FAKE/out.log" || fail_test 'Log harus menyebut berkas yang dihapus'
grep -q 'Selesai: 1 berkas sisa dihapus, 1 sudah tidak ada' "$FAKE/out.log" || fail_test 'Ringkasan harus menghitung yang dihapus dan yang sudah tidak ada'
# 59) dijalankan ulang (idempoten): semuanya sudah tidak ada, tetap berhasil
prune_run || fail_test 'Menjalankan ulang seharusnya tetap berhasil'
grep -q 'Selesai: 0 berkas sisa dihapus, 2 sudah tidak ada' "$FAKE/out.log" || fail_test 'Jalan ulang harus melaporkan semuanya sudah tidak ada'
# 60) --dry-run hanya melapor
prune_reset
prune_list 'dtp-app/app/src/main/java/x/Old.java\n'
prune_run --dry-run || fail_test 'Dry-run seharusnya berhasil'
[[ -f "$PR/repo/$PR_JAVA/Old.java" ]] || fail_test 'Dry-run tidak boleh menghapus apa pun'
grep -q 'dry-run' "$FAKE/out.log" || fail_test 'Dry-run harus menyebut dirinya di log'
# 61) entri tidak sah ditolak, dan SATU entri tidak sah berarti tidak ada yang dihapus (fail-closed)
for bad in '/etc/passwd' 'dtp-app/../config/removed-files.txt' 'scripts/build-bootstrap.sh' 'dtp-app/*.java' \
           'dtp-app/app/src/main/java/x/[Oo]ld.java' 'dtp-app\app\Old.java' 'dtp-app/app/src/main/java/x/' 'dtp-app' \
           './dtp-app/app/src/main/java/x/Old.java' 'dtp-app//app/src/main/java/x/Old.java' 'dtp-app/app/./src/Old.java' \
           'dtp-app/a?b.java'; do
  prune_reset
  printf '%s\n%s\n' "$PR_JAVA/Old.java" "$bad" > "$PR/repo/config/removed-files.txt"
  if prune_run; then fail_test "Entri tidak sah seharusnya ditolak: $bad"; fi
  [[ -f "$PR/repo/$PR_JAVA/Old.java" ]] || fail_test "Satu entri tidak sah = tidak ada yang dihapus: $bad"
done
# 62) entri yang ternyata folder: ditolak, tidak ada yang dihapus
prune_reset
printf '%s\n%s\n' "$PR_JAVA/Old.java" "$PR_JAVA" > "$PR/repo/config/removed-files.txt"
if prune_run; then fail_test 'Folder tidak boleh dihapus'; fi
[[ -f "$PR/repo/$PR_JAVA/Old.java" && -f "$PR/repo/$PR_JAVA/Keep.java" ]] || fail_test 'Entri folder = tidak ada yang dihapus'
# 63) folder induk berupa tautan simbolik ke luar repo: ditolak, berkas di luar tetap utuh
prune_reset
ln -s "$PR/outside" "$PR/repo/dtp-app/link"
prune_list 'dtp-app/link/secret.txt\n'
if prune_run; then fail_test 'Tautan simbolik yang keluar dari repo harus ditolak'; fi
[[ -f "$PR/outside/secret.txt" ]] || fail_test 'Berkas di luar repo tidak boleh terhapus lewat tautan simbolik'
# 64) entri berupa tautan simbolik ke berkas: yang dihapus tautannya, bukan targetnya
prune_reset
ln -s "$PR/outside/secret.txt" "$PR/repo/dtp-app/tautan.java"
prune_list 'dtp-app/tautan.java\n'
prune_run || fail_test 'Tautan simbolik ke berkas seharusnya boleh dihapus'
[[ ! -e "$PR/repo/dtp-app/tautan.java" && ! -L "$PR/repo/dtp-app/tautan.java" ]] || fail_test 'Tautan harus terhapus'
[[ -f "$PR/outside/secret.txt" ]] || fail_test 'Target tautan tidak boleh ikut terhapus'
# 65) daftar tidak ada dan opsi tidak dikenal ditolak
prune_reset
if prune_run --list "$PR/tidak-ada.txt"; then fail_test 'Daftar yang tidak ada seharusnya gagal'; fi
if prune_run --tidak-dikenal; then fail_test 'Opsi tidak dikenal seharusnya ditolak'; fi
# 66) daftar BAWAAN kit sah dan menyelesaikan kasus run 13; LatarTerminal.java (milik kit) tidak tersentuh
prune_reset
TAMPILAN='dtp-app/app/src/main/java/com/destian/termux/app/tampilan'
mkdir -p "$PR/repo/$TAMPILAN"
LAMA='dtp-app/app/src/main/java/com/termux/app/tampilan'
mkdir -p "$PR/repo/$LAMA"
printf 'class AnimasiLatarView { int t = R.string.animasi_memuat; }\n' > "$PR/repo/$LAMA/AnimasiLatarView.java"
printf 'class LatarTerminal {}\n' > "$PR/repo/$TAMPILAN/LatarTerminal.java"
prune_run --list "$ROOT/config/removed-files.txt" || fail_test 'Daftar bawaan kit harus sah'
[[ ! -e "$PR/repo/$LAMA/AnimasiLatarView.java" ]] || fail_test 'AnimasiLatarView.java (run 13) harus terhapus oleh daftar bawaan kit'
[[ -f "$PR/repo/$TAMPILAN/LatarTerminal.java" ]] || fail_test 'LatarTerminal.java milik kit tidak boleh terhapus'

# 67-72) Skip subpackage dimatikan otomatis bila ada paket tambahan selain 7zip (1.5.4).
# Kasus nyata: run 16 (11 Des 2026, kit 1.5.3, profile minimal + python,openssh,curl,tar,which,ca-certificates):
# SEMUA paket sukses dibangun, tetapi perakitan bootstrap berhenti dengan "No deb file found for package
# 'ncurses-ui-libs'". Penyebab: `ncurses` dibangun lebih dulu untuk bash dengan --no-build-unneeded-subpackages, jadi
# subpackage `ncurses-ui-libs` dilewati; saat `python` menyusul, `ncurses` sudah "built - skipping".
NOSKIP_FLAG='--no-build-unneeded-subpackages'
skip_build() { # profile extra skip-diminta -> status build; argumen yang diterima upstream ada di $FAKE/args.log
  FAKE_PROFILE="$1" TERMUX_EXTRA_PACKAGES="$2" TERMUX_SKIP_UNNEEDED_SUBPACKAGES="$3" fake_build ok 1
}
args_log() { cat "$FAKE/args.log" 2>/dev/null || true; }
info_flag() { python3 -c 'import json,sys; print(str(json.load(open(sys.argv[1]))[sys.argv[2]]).lower())' "$FAKE/kit/dist/build-info.json" "$1"; }
# 67) bootstrap dasar (hanya 7zip): skip TETAP aktif dan flag diteruskan ke upstream
skip_build minimal '' true || { cat "$FAKE/out.log" >&2; fail_test 'Build minimal tanpa paket tambahan seharusnya berhasil'; }
args_log | grep -Fq -- "$NOSKIP_FLAG" || fail_test 'Profile minimal (hanya 7zip) harus tetap meneruskan --no-build-unneeded-subpackages'
if grep -Fq 'dimatikan otomatis' "$FAKE/out.log"; then fail_test 'Tidak boleh ada pesan dimatikan otomatis bila hanya 7zip'; fi
[[ "$(info_flag skip_unneeded_subpackages)" == 'true' ]] || fail_test 'build-info.json: skip_unneeded_subpackages harus true untuk profile minimal'
# 68) input PERSIS run 16: flag tidak boleh dikirim, alasannya tercatat di log dan build-info.json
skip_build minimal 'python,openssh,curl,tar,which,ca-certificates' true || { cat "$FAKE/out.log" >&2; fail_test 'Build dengan paket tambahan seharusnya berhasil'; }
if args_log | grep -Fq -- "$NOSKIP_FLAG"; then fail_test 'Dengan python di daftar paket, --no-build-unneeded-subpackages TIDAK boleh dikirim (kasus run 16)'; fi
args_log | grep -Fq -- '--packages-post-additional 7zip,python,openssh,curl,tar,which,ca-certificates' || fail_test 'Daftar paket tambahan harus tetap diteruskan utuh'
grep -Fq 'Skip subpackage tak terpakai: false (dimatikan otomatis; diminta: true)' "$FAKE/out.log" || fail_test 'Log harus menyatakan skip dimatikan otomatis'
grep -Fq 'Alasan: ada paket tambahan selain 7zip (python,openssh,curl,tar,which,ca-certificates)' "$FAKE/out.log" || fail_test 'Log harus menyebut paket yang memicu pemadaman skip'
[[ "$(info_flag skip_unneeded_subpackages)" == 'false' ]] || fail_test 'build-info.json: nilai efektif skip_unneeded_subpackages harus false'
[[ "$(info_flag skip_unneeded_subpackages_requested)" == 'true' ]] || fail_test 'build-info.json: skip_unneeded_subpackages_requested harus true (yang diminta pengguna)'
# 69) satu paket tambahan apa pun (bukan hanya python) sudah cukup; nilai huruf besar dikenali
skip_build minimal 'nano' TRUE || fail_test 'Build dengan satu paket tambahan seharusnya berhasil'
if args_log | grep -Fq -- "$NOSKIP_FLAG"; then fail_test 'Satu paket tambahan selain 7zip sudah cukup untuk mematikan skip (nilai TRUE huruf besar)'; fi
# 70) profile standard (memuat python) juga terdampak, tanpa paket tambahan dari input
skip_build standard '' true || fail_test 'Build profile standard seharusnya berhasil'
if args_log | grep -Fq -- "$NOSKIP_FLAG"; then fail_test 'Profile standard memuat python: skip harus dimatikan otomatis'; fi
# 71) skip=false diminta eksplisit: tetap false, tanpa pesan "dimatikan otomatis" (tidak ada yang diubah kit)
skip_build minimal 'python' false || fail_test 'Build skip=false seharusnya berhasil'
if args_log | grep -Fq -- "$NOSKIP_FLAG"; then fail_test 'skip=false: flag tidak boleh dikirim'; fi
if grep -Fq 'dimatikan otomatis' "$FAKE/out.log"; then fail_test 'skip=false dari pengguna bukan "dimatikan otomatis"'; fi
[[ "$(info_flag skip_unneeded_subpackages_requested)" == 'false' ]] || fail_test 'build-info.json: requested harus false bila pengguna memintanya false'
# 72) --validate-only menampilkan keputusan yang sama (tanpa clone/build)
out="$(env TERMUX_PACKAGE_PROFILE=minimal TERMUX_EXTRA_PACKAGES=python,openssh,curl,tar,which,ca-certificates bash "$ROOT/scripts/build-bootstrap.sh" --validate-only)"
grep -Fq 'dimatikan otomatis; diminta: true' <<< "$out" || { echo "[FAIL] --validate-only harus menampilkan skip dimatikan otomatis: $out" >&2; exit 1; }
out="$(env TERMUX_PACKAGE_PROFILE=minimal bash "$ROOT/scripts/build-bootstrap.sh" --validate-only)"
grep -Fq 'Skip subpackage tak terpakai: true' <<< "$out" || { echo "[FAIL] profile minimal murni harus mempertahankan skip: $out" >&2; exit 1; }

# 73-74) Ringkasan kegagalan untuk "No deb file found for package" (pola run 16): bukan jaringan, bukan NDK, dan
# dulu hanya ditutup dengan kalimat umum "Cari 'Failed to build package'" padahal tidak ada paket yang gagal dibangun.
# 73) skip aktif (hanya 7zip): ringkasan menyuruh mematikan opsi skip dan tidak mengulang build
if FAKE_PROFILE=minimal TERMUX_EXTRA_PACKAGES='' TERMUX_SKIP_UNNEEDED_SUBPACKAGES=true fake_build missing_deb 2; then fail_test 'missing_deb seharusnya gagal'; fi
expect_count 1
summary_has "tidak menemukan berkas .deb untuk 'ncurses-ui-libs'" || fail_test 'Ringkasan harus menyebut subpackage yang hilang'
summary_has 'Skip unneeded subpackages DIMATIKAN' || fail_test 'Ringkasan harus menyuruh mematikan skip subpackage'
if summary_has 'Failed to build package'; then fail_test 'Ringkasan tidak boleh menyuruh mencari "Failed to build package": tidak ada paket yang gagal dibangun'; fi
grep -Fq 'Kegagalan tidak tampak seperti masalah download/jaringan' "$FAKE/out.log" || fail_test 'Kegagalan ini tidak boleh diulang sebagai masalah jaringan'
# 74) skip sudah dimatikan otomatis (ada python): ringkasan tidak menyuruh mematikan lagi, tetapi menunjuk paket induk
if FAKE_PROFILE=minimal TERMUX_EXTRA_PACKAGES=python TERMUX_SKIP_UNNEEDED_SUBPACKAGES=true fake_build missing_deb 2; then fail_test 'missing_deb (skip mati otomatis) seharusnya gagal'; fi
summary_has 'opsi skip subpackage sudah mati pada build ini' || fail_test 'Ringkasan harus menyatakan skip sudah mati'
if summary_has 'jalankan ulang dengan input Skip unneeded subpackages DIMATIKAN'; then fail_test 'Skip sudah mati: jangan menyuruh mematikannya lagi'; fi

# ---------------------------------------------------------------------------------------------
# 1.6.1: run 20 (12 Des 2026) gagal di libunbound. Resep memasang swig dari PyPI tanpa batas versi; swig 4.5.1
# meninggalkan "$function" mentah di libunbound_wrap.c ("use of undeclared identifier '$function'").
# ---------------------------------------------------------------------------------------------
# 75) build-bootstrap.sh menjalankan tambalan pada resep hasil clone dan mencatatnya di log
fake_build ok 1 || fail_test 'Build ok seharusnya berhasil'
grep -Fq '[PATCH] libunbound: swig ditahan di 4.3.x -> 1 token dipin' "$FAKE/out.log" || fail_test 'Log harus mencatat pin swig'
grep -Eq '\[PATCH\] libunbound: [$]function -> [$]action pada libunbound/python/[*]\.i -> dipasang' "$FAKE/out.log" || fail_test 'Log harus mencatat penggantian function -> action'
RECIPE="$FAKE/kit/.work/termux-packages/packages/libunbound/build.sh"
grep -Fq "TERMUX_PKG_PYTHON_CROSS_BUILD_DEPS=\"swig~=4.3.0\"" "$RECIPE" || fail_test 'Resep hasil clone harus memuat batas swig~=4.3.0'
bash -n "$RECIPE" || fail_test 'Resep libunbound hasil tambalan harus lolos bash -n'
grep -Fq 'TERMUX_PKG_PYTHON_COMMON_BUILD_DEPS="wheel"' "$RECIPE" || fail_test 'Dependensi lain (wheel) tidak boleh berubah'

# 76) ringkasan kegagalan pola run 20: penyebab disebut spesifik, bukan kalimat umum, dan build tidak diulang
if fake_build swig_function 2; then fail_test 'swig_function seharusnya gagal'; fi
expect_count 1
summary_has 'paket libunbound' || fail_test 'Ringkasan harus menyebut paket libunbound'
summary_has 'SWIG 4.5.1' || fail_test 'Ringkasan harus menyebut versi SWIG dari log'
summary_has 'bukan masalah jaringan, NDK, maupun paket tambahan' || fail_test 'Ringkasan harus menyatakan ini bukan jaringan/NDK/paket tambahan'
summary_has 'scripts/patch-destian-upstream.py' || fail_test 'Ringkasan harus menunjuk skrip tambalan'
if summary_has 'Cari "Failed to build package"'; then fail_test 'Ringkasan tidak boleh memakai kalimat umum bila penyebabnya sudah diketahui'; fi
grep -Fq 'Kegagalan tidak tampak seperti masalah download/jaringan' "$FAKE/out.log" || fail_test 'Kegagalan ini tidak boleh diulang sebagai masalah jaringan'

# 77-83) skrip tambalan langsung, pada pohon upstream minimal.
swig_tree() { # nama isi-resep (kosong = tanpa resep libunbound) -> mencetak folder pohon
  local d="$TMP/swig-$1"
  rm -rf "$d"; mkdir -p "$d/scripts" "$d/packages/apt" "$d/packages/termux-tools"
  printf 'TERMUX_APP__NAMESPACE="com.termux"\n' > "$d/scripts/properties.sh"
  echo 'echo "deb https://packages-cf.termux.dev/apt/termux-main/ stable main"' > "$d/packages/apt/build.sh"
  : > "$d/packages/termux-tools/build.sh"
  if [[ -n "${2-}" ]]; then mkdir -p "$d/packages/libunbound"; printf '%s' "$2" > "$d/packages/libunbound/build.sh"; fi
  printf '%s' "$d"
}
swig_patch() { python3 "$ROOT/scripts/patch-destian-upstream.py" "$1" https://contoh.github.io/repo; }
swig_src() { # folder-sumber palsu: libunbound.i memakai function polos; doc/x.i di luar libunbound/python
  local d="$TMP/swig-src-$1"
  rm -rf "$d"; mkdir -p "$d/libunbound/python" "$d/doc"
  cat > "$d/libunbound/python/libunbound.i" <<'EOI'
%exception ub_ctx::resolve %{
  try {
    $function
  } catch (...) { }
%}
// $functionality tidak boleh berubah
EOI
  cat > "$d/doc/x.i" <<'EOI'
luar libunbound/python: $function tetap
EOI
  printf '%s' "$d"
}
swig_hook() { # folder-resep folder-sumber -> menjalankan termux_step_post_get_source dari resep, seperti build upstream
  bash -c 'set -eu; TERMUX_PREFIX=/p; TERMUX_PKG_SRCDIR="$1"; . "$2"; termux_step_post_get_source' _ "$2" "$1/packages/libunbound/build.sh"
}
REAL_RECIPE="$(cat <<'EOR'
TERMUX_PKG_BUILD_DEPENDS="python, swig"
TERMUX_PKG_PYTHON_COMMON_BUILD_DEPS="wheel"
TERMUX_PKG_PYTHON_CROSS_BUILD_DEPS="swig"
termux_step_post_massage() {
	mkdir -p "$TERMUX_PKG_MASSAGEDIR/$TERMUX_PREFIX/var/run"
}
EOR
)"
# 77) resep bentuk asli: swig dipin, hook terpasang, sintaks valid, dan hook BENAR-BENAR mengganti function di .i
d="$(swig_tree real "$REAL_RECIPE")"
swig_patch "$d" > "$TMP/swig.out" || fail_test 'Tambalan pada resep bentuk asli seharusnya berhasil'
grep -Fq "TERMUX_PKG_PYTHON_CROSS_BUILD_DEPS=\"swig~=4.3.0\"" "$d/packages/libunbound/build.sh" || fail_test 'swig harus dipin ke 4.3.x'
grep -Fq 'TERMUX_PKG_BUILD_DEPENDS="python, swig"' "$d/packages/libunbound/build.sh" || fail_test 'Paket swig (apt) di BUILD_DEPENDS tidak boleh berubah'
bash -n "$d/packages/libunbound/build.sh" || fail_test 'Resep hasil tambalan harus lolos bash -n'
src="$(swig_src real)"
swig_hook "$d" "$src" || fail_test 'Hook post_get_source seharusnya berjalan tanpa error'
grep -Eq '^    [$]action$' "$src/libunbound/python/libunbound.i" || fail_test 'Hook harus mengganti function polos menjadi action'
grep -Fq 'tidak boleh berubah' "$src/libunbound/python/libunbound.i" || fail_test 'Isi libunbound.i lainnya harus tetap ada'
grep -Eq '^// [$]functionality tidak boleh berubah$' "$src/libunbound/python/libunbound.i" || fail_test 'Kata lain yang diawali function tidak boleh berubah'
if grep -Eq '[$]function([^[:alnum:]_]|$)' "$src/libunbound/python/libunbound.i"; then fail_test 'function polos tidak boleh tersisa di libunbound/python/*.i'; fi
grep -Eq '[$]function tetap' "$src/doc/x.i" || fail_test 'Berkas .i di luar libunbound/python tidak boleh disentuh'
# 78) dijalankan dua kali: tidak berubah (idempoten), dan log menyatakan sudah terpasang
cp "$d/packages/libunbound/build.sh" "$TMP/swig-real.first"
swig_patch "$d" > "$TMP/swig.out" || fail_test 'Tambalan kedua seharusnya berhasil'
cmp -s "$TMP/swig-real.first" "$d/packages/libunbound/build.sh" || fail_test 'Tambalan kedua tidak boleh mengubah resep (idempoten)'
grep -Eq '[$]function -> [$]action pada libunbound/python/[*]\.i -> sudah' "$TMP/swig.out" || fail_test 'Log tambalan kedua harus menyatakan hook sudah terpasang'
# 79) resep sudah punya termux_step_post_get_source (bentuk baku): hook masuk DI DALAMNYA, isi aslinya tetap jalan
HASFN_RECIPE="$(cat <<'EOR'
TERMUX_PKG_PYTHON_CROSS_BUILD_DEPS="wheel, swig"
termux_step_post_get_source() {
	echo ASLI > "$TERMUX_PKG_SRCDIR/asli-jalan"
}
EOR
)"
d="$(swig_tree hasfn "$HASFN_RECIPE")"
swig_patch "$d" > /dev/null || fail_test 'Tambalan pada resep yang sudah punya post_get_source seharusnya berhasil'
grep -Fq "TERMUX_PKG_PYTHON_CROSS_BUILD_DEPS=\"wheel, swig~=4.3.0\"" "$d/packages/libunbound/build.sh" || fail_test 'swig di tengah daftar harus dipin tanpa merusak "wheel, "'
[[ "$(grep -c '^termux_step_post_get_source()' "$d/packages/libunbound/build.sh")" == 1 ]] || fail_test 'Tidak boleh ada definisi termux_step_post_get_source kedua (akan menimpa yang asli)'
bash -n "$d/packages/libunbound/build.sh" || fail_test 'Resep harus lolos bash -n'
src="$(swig_src hasfn)"
swig_hook "$d" "$src" || fail_test 'Hook di dalam fungsi yang sudah ada seharusnya berjalan'
[[ -f "$src/asli-jalan" ]] || fail_test 'Isi asli termux_step_post_get_source harus tetap dijalankan'
grep -Eq '^    [$]action$' "$src/libunbound/python/libunbound.i" || fail_test 'Hook di dalam fungsi yang sudah ada harus tetap bekerja'
# 80) fungsi post_get_source satu baris (bentuk tak dikenali): hook DILEWATI, fungsi asli tidak ditimpa, pin tetap dipasang
d="$(swig_tree oneline 'TERMUX_PKG_PYTHON_CROSS_BUILD_DEPS="swig"
termux_step_post_get_source() { echo ASLI; }
')"
swig_patch "$d" > "$TMP/swig.out" || fail_test 'Tambalan pada fungsi satu baris tidak boleh menggagalkan build'
grep -Fq 'termux_step_post_get_source() { echo ASLI; }' "$d/packages/libunbound/build.sh" || fail_test 'Fungsi satu baris milik resep tidak boleh diubah'
if grep -Fq 'destian: libunbound' "$d/packages/libunbound/build.sh"; then fail_test 'Hook tidak boleh dipasang bila fungsi asli tak dikenali (akan menimpanya)'; fi
grep -Fq "swig~=4.3.0" "$d/packages/libunbound/build.sh" || fail_test 'Pin swig tetap harus terpasang walau hook dilewati'
grep -Fq -- '-> dilewati' "$TMP/swig.out" || fail_test 'Log harus menyatakan hook dilewati'
# 81) batas versi milik resep sendiri (swig>=4.2): tidak disentuh
OWNED_RECIPE="$(cat <<'EOR'
TERMUX_PKG_PYTHON_CROSS_BUILD_DEPS="'swig>=4.2'"
EOR
)"
d="$(swig_tree owned "$OWNED_RECIPE")"
swig_patch "$d" > "$TMP/swig.out" || fail_test 'Tambalan pada resep dengan batas sendiri seharusnya berhasil'
grep -Fq "TERMUX_PKG_PYTHON_CROSS_BUILD_DEPS=\"'swig>=4.2'\"" "$d/packages/libunbound/build.sh" || fail_test 'Batas versi milik resep tidak boleh diubah'
grep -Fq 'swig ditahan di 4.3.x -> tidak ada token swig polos' "$TMP/swig.out" || fail_test 'Log harus menyatakan tidak ada token swig polos'
# 82) resep yang SUDAH rusak sintaksnya: tambalan dibatalkan, resep asli dipertahankan, kode keluar 0
d="$(swig_tree broken 'TERMUX_PKG_PYTHON_CROSS_BUILD_DEPS="swig"
foo() {
')"
cp "$d/packages/libunbound/build.sh" "$TMP/swig-broken.orig"
swig_patch "$d" > "$TMP/swig.out" || fail_test 'Resep rusak tidak boleh membuat skrip tambalan gagal'
cmp -s "$TMP/swig-broken.orig" "$d/packages/libunbound/build.sh" || fail_test 'Resep rusak harus dikembalikan persis seperti aslinya'
grep -Fq '[PATCH AVISO] libunbound: tambalan SWIG dibatalkan' "$TMP/swig.out" || fail_test 'Log harus memberi aviso pembatalan'
# 83) tanpa resep libunbound (upstream berubah): dilewati, bukan gagal; tambalan lain tetap jalan
d="$(swig_tree absent '')"
swig_patch "$d" > "$TMP/swig.out" || fail_test 'Tanpa resep libunbound skrip tambalan tidak boleh gagal'
grep -Fq '[PATCH] libunbound tidak ada di source ini; tambalan SWIG dilewati' "$TMP/swig.out" || fail_test 'Log harus menyatakan libunbound tidak ada'
grep -Fq 'TERMUX_APP__NAMESPACE: 1 baris diubah' "$TMP/swig.out" || fail_test 'Tambalan namespace tetap harus berjalan'

# 95-99) v1.6.6: prefix literal /data/data/com.termux di resep upstream diganti ke ID aplikasi; ID plugin, berkas biner,
# berkas non-UTF-8, properties.sh, dan folder di luar resep tidak disentuh; hasilnya idempoten.
d="$(swig_tree lit '')"
mkdir -p "$d/packages/foo" "$d/packages/dpkg" "$d/packages/bin" "$d/packages/latin" "$d/x11-packages/bar" \
         "$d/scripts/build" "$d/disabled-packages/x"
printf '+\texecl("/data/data/com.termux/files/usr/bin/sh", "sh");\n am start -n com.termux.api/.TermuxApiReceiver\n X11 "/data/data/com.termux.x11/"\n' > "$d/packages/foo/a.patch"
printf '# lihat /data/data/com.termux/files/usr/lib\necho ok\n' > "$d/packages/foo/build.sh"
printf "       '/data/data/com.termux.dpkg-tmp'\n       '/data/data/com.termux/files.dpkg-tmp'\n" > "$d/packages/dpkg/p.patch"
printf 'PREFIX="${PREFIX:-/data/data/com.termux/files/usr}"\n' > "$d/x11-packages/bar/t.sh"
printf 'local P="data/data/com.termux/files/usr/glibc"\n' > "$d/scripts/build/cgct.sh"
printf 'a\0/data/data/com.termux/files\n' > "$d/packages/bin/blob.dat"
printf '\xff\xfe /data/data/com.termux/files\n' > "$d/packages/latin/x.txt"
printf 'TERMUX_REPO_APP__PACKAGE_NAME="com.termux"\nTERMUX_REPO__PREFIX="/data/data/com.termux/files/usr"\n' >> "$d/scripts/properties.sh"
printf '"/data/data/com.termux/files/usr/bin/am"\n' > "$d/disabled-packages/x/y.c"
cp "$d/packages/bin/blob.dat" "$TMP/lit-blob.orig"; cp "$d/packages/latin/x.txt" "$TMP/lit-latin.orig"
cp "$d/scripts/properties.sh" "$TMP/lit-props.orig"; cp "$d/disabled-packages/x/y.c" "$TMP/lit-disabled.orig"
swig_patch "$d" > "$TMP/lit.out" || fail_test 'Penggantian prefix literal tidak boleh menggagalkan skrip tambalan'
grep -Fq '"/data/data/com.destian.termux/files/usr/bin/sh"' "$d/packages/foo/a.patch" || fail_test 'Path literal di .patch harus diganti'
grep -Fq 'com.termux.api/.TermuxApiReceiver' "$d/packages/foo/a.patch" || fail_test 'ID plugin com.termux.api tidak boleh berubah'
grep -Fq '"/data/data/com.termux.x11/"' "$d/packages/foo/a.patch" || fail_test 'ID plugin com.termux.x11 tidak boleh berubah'
grep -Fq '/data/data/com.destian.termux/files/usr/lib' "$d/packages/foo/build.sh" || fail_test 'Komentar di build.sh ikut diganti'
bash -n "$d/packages/foo/build.sh" || fail_test 'build.sh harus tetap valid sintaksnya'
grep -Fq "'/data/data/com.destian.termux.dpkg-tmp'" "$d/packages/dpkg/p.patch" || fail_test 'Path dpkg-tmp harus diganti'
grep -Fq "'/data/data/com.destian.termux/files.dpkg-tmp'" "$d/packages/dpkg/p.patch" || fail_test 'Path files.dpkg-tmp harus diganti'
grep -Fq '${PREFIX:-/data/data/com.destian.termux/files/usr}' "$d/x11-packages/bar/t.sh" || fail_test 'x11-packages harus ikut diganti'
grep -Fq '"data/data/com.destian.termux/files/usr/glibc"' "$d/scripts/build/cgct.sh" || fail_test 'Bentuk tanpa garis miring awal (cgct) harus diganti'
cmp -s "$TMP/lit-blob.orig" "$d/packages/bin/blob.dat" || fail_test 'Berkas biner tidak boleh disentuh'
cmp -s "$TMP/lit-latin.orig" "$d/packages/latin/x.txt" || fail_test 'Berkas non-UTF-8 tidak boleh disentuh'
grep -Fq 'TERMUX_REPO_APP__PACKAGE_NAME="com.termux"' "$d/scripts/properties.sh" || fail_test 'TERMUX_REPO_APP__PACKAGE_NAME harus tetap com.termux'
grep -Fq 'TERMUX_REPO__PREFIX="/data/data/com.termux/files/usr"' "$d/scripts/properties.sh" || fail_test 'TERMUX_REPO__PREFIX harus tetap milik repo resmi'
cmp -s "$TMP/lit-disabled.orig" "$d/disabled-packages/x/y.c" || fail_test 'disabled-packages tidak boleh disentuh'
grep -Fq 'prefix literal /data/data/com.termux -> /data/data/com.destian.termux:' "$TMP/lit.out" || fail_test 'Log harus melaporkan penggantian prefix literal'
swig_patch "$d" > "$TMP/lit2.out" || fail_test 'Jalan kedua tidak boleh gagal'
grep -Fq ': 0 kemunculan di 0 berkas' "$TMP/lit2.out" || fail_test 'Jalan kedua harus idempoten (0 kemunculan)'
if grep -rIl 'destian.com.destian\|com\.destian\.com\.destian' "$d" > /dev/null 2>&1; then fail_test 'Penggantian tidak boleh berlipat ganda'; fi

# ---------------------------------------------------------------------------------------------
# 1.6.1: gerbang prefix bootstrap. Prefix lama (/data/data/com.termux/) di berkas inti = bootstrap untuk ID lain:
# app gagal dengan exec(".../usr/bin/login"): No such file or directory. Dulu hanya peringatan.
# ---------------------------------------------------------------------------------------------
vb_case() { # nama mode -> mencetak folder dist berisi bootstrap-aarch64.zip dari fixture + isi tambahan sesuai mode
  local d="$TMP/vb-$1" out="$TMP/vb-$1-out"
  rm -rf "$d" "$out"; mkdir -p "$out"; fixture_pm "$d"
  printf '#!/bin/sh\nexit 0\n' > "$d/bin/bash"; printf 'bin/bash←./bin/bash\n' > "$d/SYMLINKS.txt"
  case "$1" in
    corelogin) printf '#!/data/data/com.termux/files/usr/bin/sh\n' > "$d/bin/login" ;;
    coresyml) printf 'bin/sh←/data/data/com.termux/files/usr/bin/bash\n' >> "$d/SYMLINKS.txt" ;;
    coreapt) printf 'Dir::Etc "/data/data/com.termux/files/usr/etc/apt";\n' > "$d/etc/apt/apt.conf" ;;
    doconly) mkdir -p "$d/share/doc/contoh"; printf 'Contoh lama: /data/data/com.termux/files/home\n' > "$d/share/doc/contoh/README" ;;
    nonew) rm -f "$d/etc/profile" ;;
    otherid) echo 'export PREFIX=/data/data/com.contoh.app/files/usr' > "$d/etc/profile" ;;
    *) echo "mode vb_case tidak dikenal: $1" >&2; return 1 ;;
  esac
  (cd "$d" && zip -qr "$out/bootstrap-aarch64.zip" .)
  printf '%s' "$out"
}
vb_run() { env EXPECTED_ARCHES=aarch64 EXPECT_7ZIP=false "$@" bash "$ROOT/scripts/verify-bootstrap.sh" "$VB_OUT" > "$TMP/vb.out" 2>&1; }
# 84) prefix lama di berkas inti (bin/login) -> GAGAL, dengan nama berkasnya
VB_OUT="$(vb_case corelogin)"
if vb_run; then fail_test 'bin/login berprefix com.termux seharusnya menggagalkan verifikasi'; fi
grep -Fq 'bin/login' "$TMP/vb.out" || fail_test 'Pesan harus menyebut berkas inti yang bermasalah (bin/login)'
grep -Fq 'berprefix com.termux, bukan com.destian.termux' "$TMP/vb.out" || fail_test 'Pesan harus menyatakan bootstrap berprefix com.termux'
# 85) SYMLINKS.txt dengan target absolut berprefix lama -> GAGAL
VB_OUT="$(vb_case coresyml)"
if vb_run; then fail_test 'SYMLINKS.txt berprefix com.termux seharusnya menggagalkan verifikasi'; fi
# 86) etc/apt/* berprefix lama -> GAGAL
VB_OUT="$(vb_case coreapt)"
if vb_run; then fail_test 'etc/apt berprefix com.termux seharusnya menggagalkan verifikasi'; fi
# 87) sebutan prefix lama hanya di dokumentasi -> LULUS dengan peringatan (tidak menggagalkan build berjam-jam)
VB_OUT="$(vb_case doconly)"
vb_run || fail_test 'Sebutan prefix lama hanya di share/doc tidak boleh menggagalkan verifikasi'
grep -Fq '[PERINGATAN] berkas non-inti masih menyebut /data/data/com.termux/' "$TMP/vb.out" || fail_test 'Sebutan di dokumentasi harus tetap diberi peringatan'
grep -Fq 'share/doc/contoh/README' "$TMP/vb.out" || fail_test 'Peringatan harus menyebut berkas dokumentasinya'
# 88) tidak ada satu pun sebutan prefix baru -> GAGAL (bootstrap bukan untuk ID ini)
VB_OUT="$(vb_case nonew)"
if vb_run; then fail_test 'Bootstrap tanpa prefix com.destian.termux seharusnya gagal'; fi
grep -Fq 'bukan untuk com.destian.termux' "$TMP/vb.out" || fail_test 'Pesan harus menyatakan bootstrap bukan untuk com.destian.termux'
# 89) ID lain lewat EXPECTED_APP_PACKAGE: bootstrap berprefix com.contoh.app lulus untuk com.contoh.app, gagal untuk bawaan
VB_OUT="$(vb_case otherid)"
vb_run EXPECTED_APP_PACKAGE=com.contoh.app || fail_test 'Bootstrap com.contoh.app seharusnya lulus untuk EXPECTED_APP_PACKAGE=com.contoh.app'
if vb_run; then fail_test 'Bootstrap com.contoh.app seharusnya gagal untuk ID bawaan com.destian.termux'; fi

# 90-94) scripts/verify-apk-bootstrap.py: isi APK harus identik dengan dist/bootstrap-<arch>.zip
APKT="$TMP/apkt"; rm -rf "$APKT"; mkdir -p "$APKT/ok" "$APKT/resmi" "$APKT/dist" "$APKT/kosong"
python3 - "$APKT" <<'PY'
import io, sys, zipfile
root = sys.argv[1]
def make_zip(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in files.items(): z.writestr(n, d)
    return b.getvalue()
def make_so(zb): return b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8) + bytes(48) + b"\0" * 100 + zb + b"\0" * 37
def make_apk(path, libs):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("AndroidManifest.xml", b"x")
        for abi, zb in libs.items(): z.writestr(f"lib/{abi}/libtermux-bootstrap.so", make_so(zb))
ours = make_zip({"SYMLINKS.txt": "bin/sh←./bin/bash\n", "bin/bash": "#!/data/data/com.destian.termux/files/usr/bin/sh\n"})
resmi = make_zip({"SYMLINKS.txt": "bin/sh←./bin/bash\n", "bin/bash": "#!/data/data/com.termux/files/usr/bin/sh\n"})
open(f"{root}/dist/bootstrap-aarch64.zip", "wb").write(ours)
open(f"{root}/dist/bootstrap-arm.zip", "wb").write(ours)
make_apk(f"{root}/ok/app.apk", {"arm64-v8a": ours})
make_apk(f"{root}/resmi/app.apk", {"arm64-v8a": resmi})
PY
VAPK="$ROOT/scripts/verify-apk-bootstrap.py"
# 90) APK memuat bootstrap yang sama persis -> lulus
python3 "$VAPK" --apk-dir "$APKT/ok" --dist "$APKT/dist" --arches aarch64 > "$TMP/vapk.out" 2>&1 || { cat "$TMP/vapk.out" >&2; fail_test 'APK dengan bootstrap identik seharusnya lulus'; }
grep -Fq 'bootstrap identik dengan dist/bootstrap-aarch64.zip' "$TMP/vapk.out" || fail_test 'Keluaran harus menyatakan bootstrap identik'
# 91) APK memuat bootstrap RESMI (persis kasus bug build.gradle 1.6.0) -> gagal dengan penjelasan
if python3 "$VAPK" --apk-dir "$APKT/resmi" --dist "$APKT/dist" --arches aarch64 > "$TMP/vapk.out" 2>&1; then fail_test 'APK dengan bootstrap resmi seharusnya gagal'; fi
grep -Fq 'BERBEDA dari dist/bootstrap-aarch64.zip' "$TMP/vapk.out" || fail_test 'Pesan harus menyatakan bootstrap berbeda'
grep -Fq 'bootstrap RESMI Termux' "$TMP/vapk.out" || fail_test 'Pesan harus mengenali bootstrap resmi com.termux'
grep -Fq 'jangan dipasang' "$TMP/vapk.out" || fail_test 'Pesan harus melarang memasang APK ini'
# 92) arsitektur wajib yang tidak ada di APK -> gagal
if python3 "$VAPK" --apk-dir "$APKT/ok" --dist "$APKT/dist" --arches aarch64,arm > "$TMP/vapk.out" 2>&1; then fail_test 'Arsitektur arm tidak ada di APK, seharusnya gagal'; fi
grep -Fq 'Arsitektur arm: tidak ada libtermux-bootstrap.so' "$TMP/vapk.out" || fail_test 'Pesan harus menyebut arsitektur yang hilang'
# 93) tanpa APK, arsitektur tak dikenal -> gagal
if python3 "$VAPK" --apk-dir "$APKT/kosong" --dist "$APKT/dist" > "$TMP/vapk.out" 2>&1; then fail_test 'Folder tanpa APK seharusnya gagal'; fi
if python3 "$VAPK" --apk-dir "$APKT/ok" --dist "$APKT/dist" --arches mips > "$TMP/vapk.out" 2>&1; then fail_test 'Arsitektur tak dikenal seharusnya gagal'; fi
# 94) bootstrap identik tetapi salah ID (tidak memuat prefix ID yang diharapkan) -> gagal
if python3 "$VAPK" --apk-dir "$APKT/ok" --dist "$APKT/dist" --arches aarch64 --id com.contoh.app > "$TMP/vapk.out" 2>&1; then fail_test 'Bootstrap tanpa prefix com.contoh.app seharusnya gagal untuk --id com.contoh.app'; fi
grep -Fq 'bootstrap itu sendiri salah ID' "$TMP/vapk.out" || fail_test 'Pesan harus menyatakan bootstrap salah ID'

# 95-97) v1.6.3: tahap repo apt. Upstream palsu tidak punya build-package.sh, jadi paket repo "gagal" (hanya peringatan).
FAKE_IMAGE_NDK='/home/builder/lib/android-ndk-r28c|28.2.13676358' fake_build ok 1 || fail_test 'Build inline seharusnya sukses'
grep -Fq 'Tahap repo apt selesai' "$FAKE/out.log" || fail_test 'Bawaan (inline) harus tetap menjalankan tahap repo apt'
TERMUX_REPO_PHASE=later FAKE_IMAGE_NDK='/home/builder/lib/android-ndk-r28c|28.2.13676358' fake_build ok 1 || fail_test 'Build later seharusnya sukses'
grep -Fq 'Tahap repo apt ditunda' "$FAKE/out.log" || fail_test 'Mode later harus menunda tahap repo apt'
if grep -Fq 'Build paket repo:' "$FAKE/out.log"; then fail_test 'Mode later tidak boleh membangun paket repo'; fi
: > "$FAKE/github-output"
env GITHUB_OUTPUT="$FAKE/github-output" TERMUX_ARCHITECTURES=aarch64 TERMUX_REPO_PACKAGES=git bash "$FAKE/kit/scripts/build-apt-repo.sh" > "$FAKE/out.log" 2>&1 \
  || fail_test 'Kegagalan paket repo tidak boleh menggagalkan skrip'
grep -Fxq 'complete=false' "$FAKE/github-output" || fail_test 'Repo yang tidak lengkap tidak boleh ditandai lengkap (tidak boleh masuk cache)'
expect_fail env TERMUX_REPO_PHASE=nanti bash "$ROOT/scripts/build-bootstrap.sh" --validate-only

# 98-99) v1.6.4: pengumpul log tidak boleh gagal saat berkas tidak ada, dan ringkasan memuat baris error.
LOGT="$TMP/logt"
mkdir -p "$LOGT/rt/diag"
env RUNNER_TEMP="$LOGT/kosong" bash "$FAKE/kit/scripts/kumpulkan-log.sh" "$LOGT/out0" > /dev/null || fail_test 'Tanpa log apa pun skrip tetap harus sukses'
[[ -s "$LOGT/out0/RINGKASAN-ERROR-lokal.txt" ]] || fail_test 'Ringkasan harus tetap dibuat walau tanpa log'
printf 'checking gpg-error: ok\n\033[31mfoo.c:1: error: rusak\033[0m\nselesai\n' > "$LOGT/rt/diag/script-output.log"
env RUNNER_TEMP="$LOGT/rt" GITHUB_RUN_NUMBER=7 bash "$FAKE/kit/scripts/kumpulkan-log.sh" "$LOGT/out1" > /dev/null || fail_test 'Pengumpulan log seharusnya sukses'
grep -Fq 'script-output.log: 1 baris cocok' "$LOGT/out1/RINGKASAN-ERROR-7.txt" || fail_test 'Hanya baris error sungguhan yang dihitung'
grep -Fq '2:foo.c:1: error: rusak' "$LOGT/out1/RINGKASAN-ERROR-7.txt" || fail_test 'Baris error harus bernomor dan tanpa kode warna'
[[ -f "$LOGT/out1/script-output.log" ]] || fail_test 'Log mentah harus ikut disalin'

# 100-103) v1.6.5: tambalan resep (docbook-xml 404) dan pelepasan paket yang gagal (mode tetap jalan).
RPT="$TMP/rp"
mkdir -p "$RPT/up/packages/apt" "$RPT/up/packages/docbook-xml"
printf 'TERMUX_PKG_DEPENDS="zlib"\nTERMUX_PKG_BUILD_DEPENDS="docbook-xsl, docbook-xml,\n  libdb"\n' > "$RPT/up/packages/apt/build.sh"
printf 'termux_download "https://docbook.org/xml/4.1.2/docbkx412.zip" x y\n' > "$RPT/up/packages/docbook-xml/build.sh"
python3 "$ROOT/scripts/recipe_patches.py" apply "$ROOT/config/recipe-patches.txt" "$RPT/up" "$RPT/note.txt" > /dev/null \
  || fail_test 'recipe_patches.py seharusnya sukses'
grep -Fq 'https://archive.docbook.org/xml/4.1.2/docbkx412.zip' "$RPT/up/packages/docbook-xml/build.sh" \
  || fail_test 'URL docbook.org harus dialihkan ke archive.docbook.org'
python3 "$ROOT/scripts/recipe_patches.py" apply "$ROOT/config/recipe-patches.txt" "$RPT/up" "$RPT/note2.txt" > /dev/null
[[ ! -s "$RPT/note2.txt" ]] || fail_test 'Tambalan kedua kali tidak boleh mengubah apa pun (idempoten)'
python3 "$ROOT/scripts/skip_package.py" strip "$RPT/up" docbook-xml > /dev/null || fail_test 'docbook-xml harus bisa dilepas dari BUILD_DEPENDS'
if grep -Fq 'docbook-xml' "$RPT/up/packages/apt/build.sh"; then fail_test 'docbook-xml harus hilang dari BUILD_DEPENDS apt'; fi
grep -Fq 'docbook-xsl, libdb' "$RPT/up/packages/apt/build.sh" || fail_test 'Dependensi lain harus tetap utuh'
if python3 "$ROOT/scripts/skip_package.py" strip "$RPT/up" zlib > /dev/null; then fail_test 'Dependensi runtime (zlib) tidak boleh dilepas'; fi
grep -Fq 'TERMUX_PKG_DEPENDS="zlib"' "$RPT/up/packages/apt/build.sh" || fail_test 'TERMUX_PKG_DEPENDS tidak boleh berubah'

# ---------------------------------------------------------------------------------------------
# 1.6.8: paket WAJIB. Permintaan pemilik: paket "super lengkap" bukan lagi input yang diketik, tetapi ikut SETIAP build; dan
# satu paket yang gagal tidak boleh menghabiskan build berjam-jam. Tes memakai upstream palsu (tanpa jaringan/Docker).
# ---------------------------------------------------------------------------------------------
wajib_build() { TERMUX_MANDATORY_PACKAGES=on fake_build "$@"; }
info_check() { python3 - "$FAKE/kit/dist/build-info.json"; }

# 104) bawaan (tanpa input apa pun): paket wajib masuk di depan, 7zip dari profil di belakang, build-info mencatatnya
out="$(env -u TERMUX_MANDATORY_PACKAGES TERMUX_PACKAGE_PROFILE=minimal bash "$ROOT/scripts/build-bootstrap.sh" --validate-only)"
grep -Fq 'Paket WAJIB inti (gagal = build berhenti), 6: python,openssh,which,ca-certificates,curl,tar' <<< "$out" || { echo "[FAIL] Paket wajib inti tidak tampil pada pemakaian bawaan: $out" >&2; exit 1; }
wajib_build ok 1 || fail_test 'Build bawaan dengan paket wajib seharusnya sukses'
args_log | grep -Fq -- '--packages-post-additional python,openssh,which,ca-certificates,curl,tar,git,gh,' || fail_test 'Paket wajib harus diteruskan ke upstream, inti lebih dulu'
args_log | grep -Eq -- ',7zip$' || fail_test '7zip dari profil minimal harus tetap ikut (di belakang paket wajib)'
info_check <<'PYEOF' || fail_test 'build-info.json tidak mencatat paket wajib dengan benar'
import json, sys
d = json.load(open(sys.argv[1]))
assert d["mandatory_packages_enabled"] is True
assert d["mandatory_core"] == ["python", "openssh", "which", "ca-certificates", "curl", "tar"], d["mandatory_core"]
assert "git" in d["mandatory_packages"] and "ttyd" in d["mandatory_packages"] and "gh" in d["mandatory_packages"]
assert not set(d["mandatory_core"]) & set(d["mandatory_packages"])
assert d["skipped_packages"] == [], d["skipped_packages"]
PYEOF
# 105) tidak ada duplikat bila pemilik tetap mengetik paket yang sudah wajib; paket baru dari input ikut di belakang
out="$(env -u TERMUX_MANDATORY_PACKAGES TERMUX_PACKAGE_PROFILE=minimal TERMUX_EXTRA_PACKAGES=git,nodejs-lts,python bash "$ROOT/scripts/build-bootstrap.sh" --validate-only)"
python3 - "$out" <<'PYEOF' || { echo "[FAIL] Daftar paket gabungan tidak sesuai: $out" >&2; exit 1; }
import sys
line = [l for l in sys.argv[1].splitlines() if "Paket tambahan:" in l][0].split("Paket tambahan:", 1)[1].strip().split(",")
assert len(line) == len(set(line)), "duplikat"
assert line[:3] == ["python", "openssh", "which"] and line[-2:] == ["7zip", "nodejs-lts"], line[-3:]
assert len(line) <= 100
PYEOF
# 106) batas 100 paket tetap berlaku setelah paket wajib digabung
extra100="$(python3 -c "print(','.join(f'paket-uji-{i}' for i in range(30)))")"
expect_fail env -u TERMUX_MANDATORY_PACKAGES TERMUX_EXTRA_PACKAGES="$extra100" bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
# 107) daftar wajib hilang/rusak atau mode salah -> gagal jelas; mode off hanya 7zip
expect_fail env TERMUX_MANDATORY_PACKAGES=mungkin bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
expect_fail env TERMUX_MANDATORY_PACKAGES=on TERMUX_MANDATORY_FILE="$TMP/tidak-ada.txt" bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
printf 'python\nnama buruk!\n' > "$TMP/wajib-rusak.txt"
expect_fail env TERMUX_MANDATORY_PACKAGES=on TERMUX_MANDATORY_FILE="$TMP/wajib-rusak.txt" bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
TERMUX_MANDATORY_PACKAGES=off fake_build ok 1 || fail_test 'Mode wajib off seharusnya tetap membangun'
args_log | grep -Fq -- '--packages-post-additional 7zip' || fail_test 'Mode off hanya membawa 7zip'
if args_log | grep -Fq 'python'; then fail_test 'Mode off tidak boleh membawa paket wajib'; fi
# 108) satu paket wajib (nmap) gagal dikompilasi: DIBUANG, build lanjut, dicatat
wajib_build wajib_extra_nmap 2 || fail_test 'Paket wajib lengkap yang gagal seharusnya dibuang dan build lanjut'
expect_count 2
head -n1 "$FAKE/args.log" | grep -Fq 'nmap' || fail_test 'Percobaan pertama masih membawa nmap'
if tail -n1 "$FAKE/args.log" | grep -Fq 'nmap'; then fail_test 'Percobaan kedua tidak boleh membawa nmap'; fi
tail -n1 "$FAKE/args.log" | grep -Fq 'git' || fail_test 'Paket wajib lain harus tetap ada setelah satu dibuang'
info_check <<'PYEOF' || fail_test 'nmap harus tercatat dibuang di build-info.json'
import json, sys
d = json.load(open(sys.argv[1]))
assert [s["package"] for s in d["skipped_packages"]] == ["nmap"], d["skipped_packages"]
PYEOF
grep -Fq '::warning::Paket nmap gagal dibangun' "$FAKE/out.log" || fail_test 'Peringatan kuning untuk paket yang dibuang harus tercetak'
# 109) dependensi runtime (krb5) gagal: paket yang memerlukannya (dnsutils) dibuang, bukan seluruh build berhenti
wajib_build wajib_dep_krb5 2 || fail_test 'Dependensi runtime yang gagal seharusnya hanya membuang paket yang memerlukannya'
expect_count 2
if tail -n1 "$FAKE/args.log" | grep -Fq 'dnsutils'; then fail_test 'dnsutils harus dibuang karena krb5 gagal'; fi
tail -n1 "$FAKE/args.log" | grep -Fq 'nmap' || fail_test 'Paket yang tidak bergantung pada krb5 harus tetap ada'
grep -Fq 'Paket yang memerlukannya DIBUANG dari bootstrap: dnsutils' "$FAKE/out.log" || fail_test 'Log harus menyebut paket yang dibuang'
info_check <<'PYEOF' || fail_test 'dnsutils dan krb5 harus tercatat di skipped_packages'
import json, sys
d = json.load(open(sys.argv[1]))
got = {s["package"]: s["action"] for s in d["skipped_packages"]}
assert set(got) == {"dnsutils", "krb5"}, got
assert "krb5" in got["dnsutils"] and "dependensi runtime" in got["krb5"], got
PYEOF
# 110) paket INTI gagal: build BERHENTI (tidak dibuang diam-diam)
if wajib_build wajib_core_python 3; then fail_test 'Paket wajib INTI yang gagal seharusnya menghentikan build'; fi
expect_count 1
grep -Fq 'paket WAJIB INTI' "$FAKE/out.log" || fail_test 'Log harus menyebut bahwa yang gagal paket WAJIB INTI'
# 111) dependensi gagal yang JUGA dibutuhkan paket INTI (libffi untuk python dan git): tidak ada yang dibuang, build berhenti
if wajib_build wajib_dep_libffi 3; then fail_test 'Dependensi bersama paket INTI yang gagal seharusnya menghentikan build'; fi
expect_count 1
grep -Fq 'juga dibutuhkan paket WAJIB INTI' "$FAKE/out.log" || fail_test 'Log harus menjelaskan mengapa tidak ada yang dibuang'
# 112) mode lanjut-saat-error dimatikan: paket wajib lengkap yang gagal tidak dibuang
if TERMUX_CONTINUE_ON_ERROR=false wajib_build wajib_extra_nmap 2; then fail_test 'Dengan lanjut-saat-error mati, kegagalan seharusnya menghentikan build'; fi
expect_count 1
# 113) skip_package.py dependents/closure (rantai DEPENDS, alternatif a|b, versi, subpackage, BUILD_DEPENDS)
DPT="$TMP/dep"
mkdir -p "$DPT/up/packages/a" "$DPT/up/packages/b" "$DPT/up/packages/libx" "$DPT/up/packages/e" "$DPT/up/packages/c" "$DPT/up/packages/d"
printf 'TERMUX_PKG_DEPENDS="b, c | d"\n' > "$DPT/up/packages/a/build.sh"
printf 'TERMUX_PKG_DEPENDS="libx (>= 1.0)"\n' > "$DPT/up/packages/b/build.sh"
printf 'TERMUX_PKG_DEPENDS="zlib"\n' > "$DPT/up/packages/libx/build.sh"
printf 'TERMUX_SUBPKG_DESCRIPTION="alat"\nTERMUX_SUBPKG_DEPENDS="libz"\n' > "$DPT/up/packages/libx/libx-tools.subpackage.sh"
printf 'TERMUX_PKG_DEPENDS="libx-tools"\n' > "$DPT/up/packages/e/build.sh"
printf 'TERMUX_PKG_BUILD_DEPENDS="libbuilt"\n' > "$DPT/up/packages/c/build.sh"
printf 'TERMUX_PKG_DEPENDS="$TERMUX_VAR_TAK_DIKENAL"\n' > "$DPT/up/packages/d/build.sh"
got="$(python3 "$ROOT/scripts/skip_package.py" dependents "$DPT/up" libx a b e c | tr '\n' ' ')"
[[ "$got" == 'a b e ' ]] || fail_test "dependents libx seharusnya 'a b e', didapat '$got'"
got="$(python3 "$ROOT/scripts/skip_package.py" dependents "$DPT/up" libbuilt a b c | tr '\n' ' ')"
[[ "$got" == 'a c ' ]] || fail_test "BUILD_DEPENDS ikut dihitung: seharusnya 'a c', didapat '$got'"
if python3 "$ROOT/scripts/skip_package.py" dependents "$DPT/up" d a >/dev/null; then fail_test 'Alternatif kedua (c | d) tidak dipakai build, jadi a tidak bergantung pada d'; fi
if python3 "$ROOT/scripts/skip_package.py" dependents "$DPT/up" libx libx >/dev/null; then fail_test 'Paket tidak boleh dianggap bergantung pada dirinya sendiri'; fi
got="$(python3 "$ROOT/scripts/skip_package.py" closure "$DPT/up" a | tr '\n' ' ')"
[[ "$got" == 'a b c libbuilt libx zlib ' ]] || fail_test "closure a tidak sesuai: '$got'"

# 114) mode core (tombol "paket wajib lengkap" dimatikan di workflow): hanya inti + 7zip, build-info mencatat modenya
TERMUX_MANDATORY_PACKAGES=core fake_build ok 1 || fail_test 'Mode core seharusnya sukses'
args_log | grep -Fq -- '--packages-post-additional python,openssh,which,ca-certificates,curl,tar,7zip' || fail_test 'Mode core hanya membawa paket inti dan 7zip'
if args_log | grep -Fq 'git'; then fail_test 'Mode core tidak boleh membawa paket wajib lengkap'; fi
info_check <<'PYEOF' || fail_test 'build-info.json mode core tidak sesuai'
import json, sys
d = json.load(open(sys.argv[1]))
assert d["mandatory_mode"] == "core" and d["mandatory_packages_enabled"] is True
assert len(d["mandatory_core"]) == 6 and d["mandatory_packages"] == [], d
PYEOF
expect_ok env TERMUX_MANDATORY_PACKAGES=core bash "$ROOT/scripts/build-bootstrap.sh" --validate-only
# 115) tahap repo apt: sisa waktu job kurang dari 10 menit -> paket repo DILEWATI (bukan dimulai lalu dibunuh job), build tetap sukses
DTP_JOB_DEADLINE=$(( $(date +%s) + 60 )) fake_build ok 1 || fail_test 'Waktu job hampir habis tidak boleh menggagalkan bootstrap yang sudah jadi'
grep -Fq 'DILEWATI: sisa waktu job kurang dari 10 menit' "$FAKE/out.log" || fail_test 'Paket repo harus dilewati saat sisa waktu job tipis'
if grep -Fq 'Build paket repo:' "$FAKE/out.log"; then fail_test 'Tidak boleh memulai paket repo saat sisa waktu job tipis'; fi
# 116) sisa waktu cukup: paket repo dibangun, ringan lebih dulu dan nodejs-lts TERAKHIR
DTP_JOB_DEADLINE=$(( $(date +%s) + 36000 )) fake_build ok 1 || fail_test 'Build dengan sisa waktu cukup seharusnya sukses'
order="$(grep -o 'Build paket repo: [a-z0-9-]*' "$FAKE/out.log" | sed 's/Build paket repo: //' | tr '\n' ' ')"
[[ "$order" == 'git openssh python proot-distro nodejs-lts ' ]] || fail_test "Urutan paket repo salah: '$order'"

# 117) run 4 (26 Des 2026): pelaku harus command-not-found (bukan libc++ yang hanya dilewati); paket pelengkap itu
#      dikeluarkan dari daftar bawaan lalu build berhasil.
fake_build cnf_generate_db 1 || fail_test 'command-not-found yang gagal seharusnya dikeluarkan dan build lanjut'
expect_count 2
grep -Fq "paket pelengkap 'command-not-found' gagal dibangun" "$FAKE/out.log" || fail_test 'Log harus menyebut command-not-found sebagai pelaku'
if grep -Fq "Mode lanjut: 'libc++'" "$FAKE/out.log"; then fail_test 'libc++ tidak boleh dituduh sebagai pelaku'; fi
grep -Fq '"package": "command-not-found"' "$FAKE/kit/dist/build-info.json" || fail_test 'build-info.json harus mencatat paket yang dikeluarkan'
# 118) mode lanjut dimatikan: build berhenti dan ringkasan menyebut penyebabnya
if TERMUX_CONTINUE_ON_ERROR=false fake_build cnf_generate_db 1; then fail_test 'Tanpa mode lanjut seharusnya gagal'; fi
expect_count 1
summary_has 'generate-db.js' || fail_test 'Ringkasan harus menyebut generate-db'

# 119) patch-destian-upstream: command-not-found dibungkus; percobaan pertama memakai prefix repo resmi.
d="$(swig_tree cnf)"
mkdir -p "$d/packages/command-not-found"
printf 'termux_step_pre_configure() {\n\texport TERMUX_PREFIX\n\texport TERMUX_SCRIPTDIR\n\ttermux_setup_nodejs\n}\n' > "$d/packages/command-not-found/build.sh"
swig_patch "$d" > "$TMP/cnf.out" || fail_test 'Tambalan command-not-found seharusnya berhasil'
grep -Fq 'command-not-found: pembungkus generate-db -> dipasang' "$TMP/cnf.out" || fail_test 'Log tambalan command-not-found tidak ada'
cp "$d/packages/command-not-found/build.sh" "$TMP/cnf.first"
swig_patch "$d" > "$TMP/cnf.out" || fail_test 'Tambalan kedua command-not-found seharusnya berhasil'
cmp -s "$TMP/cnf.first" "$d/packages/command-not-found/build.sh" || fail_test 'Tambalan command-not-found harus idempoten'
src="$TMP/cnf-src"; rm -rf "$src"; mkdir -p "$src"
echo 'add_custom_target(generate-db COMMAND ./generate-db.js WORKING_DIRECTORY ${CMAKE_SOURCE_DIR})' > "$src/CMakeLists.txt"
printf '%s\n' '#!/usr/bin/env bash' \
  '[[ "$TERMUX_PREFIX" == /data/data/com.termux/files/usr || ! -d "$TERMUX_SCRIPTDIR/packages/zile" ]] || { echo "Package name not found for path: bin/zile" >&2; exit 1; }' \
  'printf "%s %s\n" "$TERMUX_PREFIX" "$TERMUX_SCRIPTDIR" > hasil' > "$src/generate-db.js"
chmod +x "$src/generate-db.js"
TERMUX_PKG_SRCDIR="$src" TERMUX_PKG_BUILDER_DIR="$d/packages/command-not-found" TERMUX_PREFIX=/data/data/com.destian.termux/files/usr TERMUX_SCRIPTDIR="$d" \
  bash -c 'set -eu; termux_setup_nodejs() { :; }; . "$TERMUX_PKG_BUILDER_DIR/build.sh"; termux_step_pre_configure' || fail_test 'Hook pre_configure command-not-found gagal'
grep -Fq 'COMMAND bash ${CMAKE_CURRENT_SOURCE_DIR}/destian-generate-db.sh' "$src/CMakeLists.txt" || fail_test 'Target generate-db harus memanggil pembungkus'
cnf_run() { (cd "$src" && rm -f hasil && TERMUX_PREFIX=/data/data/com.destian.termux/files/usr TERMUX_SCRIPTDIR="$d" bash ./destian-generate-db.sh >/dev/null 2>&1); }
cnf_run || fail_test 'Pembungkus seharusnya berhasil'
[[ "$(cat "$src/hasil")" == "/data/data/com.termux/files/usr $d" ]] || fail_test 'Percobaan pertama harus memakai prefix repo resmi'
# 120) bila prefix resmi pun tidak cukup, diulang tanpa .alternatives (folder tiruan berisi repo.json saja)
printf '{}\n' > "$d/repo.json"; mkdir -p "$d/packages/zile"
sed -i 's#"\$TERMUX_PREFIX" == /data/data/com.termux/files/usr || ##' "$src/generate-db.js"
cnf_run || fail_test 'Pembungkus seharusnya jatuh ke percobaan tanpa .alternatives'
if grep -Fq " $d" "$src/hasil"; then fail_test 'Percobaan kedua harus memakai folder tanpa .alternatives'; fi

# 121-126) 1.6.26 (run 7): archive.hadrons.org mati. libmd punya cadangan sendiri, dan paket lain punya jaring pengaman
#          arsip publik yang HANYA menerima isi ber-sha256 sama dengan resep. Semua unduhan di sini tiruan (tanpa internet).
UD="$TMP/unduh"; rm -rf "$UD"; mkdir -p "$UD/bin" "$UD/tmp" "$UD/dl" "$UD/up/scripts/build"
cp "$ROOT/dtp-app/termux-packages/scripts/build/termux_download.sh" "$UD/up/scripts/build/"
python3 - "$ROOT/scripts/patch-destian-upstream.py" "$UD/up" > /dev/null <<'PY'
import importlib.util, pathlib, sys
spec = importlib.util.spec_from_file_location("tambalan", sys.argv[1])
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
mod.patch_download_mirror(pathlib.Path(sys.argv[2]))
PY
python3 "$ROOT/scripts/patch-download-fallback.py" "$UD/up" > /dev/null || fail_test 'Cadangan umum seharusnya terpasang'
cp "$UD/up/scripts/build/termux_download.sh" "$UD/first"
python3 "$ROOT/scripts/patch-download-fallback.py" "$UD/up" > /dev/null
cmp -s "$UD/first" "$UD/up/scripts/build/termux_download.sh" || fail_test 'Cadangan umum harus idempoten'
bash -n "$UD/up/scripts/build/termux_download.sh" || fail_test 'termux_download hasil tambalan tidak valid'
cat > "$UD/bin/curl" <<'EOC'
#!/usr/bin/env bash
out=''; url="${!#}"
while (( $# )); do [[ "$1" == --output ]] && { out="$2"; shift; }; shift; done
echo "$url" >> "$UD/curl.log"
if [[ -n "${SIM_OK:-}" && "$url" == "$SIM_OK"* ]]; then printf 'ARSIP-ASLI' > "$out"; exit 0; fi
if [[ -n "${SIM_WRONG:-}" && "$url" == "$SIM_WRONG"* ]]; then printf 'ISI-PALSU' > "$out"; exit 0; fi
echo 'curl: (28) simulasi timeout' >&2; exit 28
EOC
printf '#!/bin/sh\nexit 0\n' > "$UD/bin/sleep"; chmod +x "$UD/bin/curl" "$UD/bin/sleep"
UD_SHA="$(printf 'ARSIP-ASLI' | sha256sum | cut -d' ' -f1)"
unduh() { # url sha -> menjalankan termux_download hasil tambalan seperti build upstream
  : > "$UD/curl.log"; rm -f "$UD"/dl/*
  PATH="$UD/bin:$PATH" UD="$UD" TERMUX_PKG_TMPDIR="$UD/tmp" bash -c 'set -euo pipefail; . "$UD/up/scripts/build/termux_download.sh"; termux_download "$1" "$UD/dl/f" "$2"' _ "$@" > "$UD/out.log" 2>&1
}
HADRONS='https://archive.hadrons.org/software/libmd/libmd-1.1.0.tar.xz'
SIM_OK='https://libbsd.freedesktop.org/' unduh "$HADRONS" "$UD_SHA" || fail_test 'libmd harus bisa diunduh walau hadrons mati'
if grep -q 'archive.hadrons.org' "$UD/curl.log"; then fail_test 'Cadangan libmd harus dicoba sebelum hadrons'; fi
SIM_OK='http://archive.ubuntu.com/' unduh "$HADRONS" "$UD_SHA" || fail_test 'libmd harus bisa diambil dari Ubuntu'
SIM_OK='https://tarballs.nixos.org/' unduh 'https://mati.example/foo-2.0.tar.gz' "$UD_SHA" || fail_test 'Paket lain harus tertolong arsip publik'
grep -q 'BERHASIL dari https://tarballs.nixos.org/' "$UD/out.log" || fail_test 'Log harus menyebut arsip publik yang berhasil'
if SIM_WRONG='https://tarballs.nixos.org/' unduh 'https://mati.example/foo-2.0.tar.gz' "$UD_SHA"; then fail_test 'Isi palsu dari mirror harus ditolak'; fi
[[ ! -e "$UD/dl/f" ]] || fail_test 'Berkas palsu tidak boleh tersimpan'
[[ "$(grep -c '^Failed to download https://mati.example/' "$UD/out.log")" == '1' ]] || fail_test 'Kegagalan akhir harus tetap dilaporkan sekali'
SIM_OK='https://sehat.example/' unduh 'https://sehat.example/a-1.tar.gz' "$UD_SHA" || fail_test 'Sumber sehat harus sukses'
[[ "$(wc -l < "$UD/curl.log")" == '1' ]] || fail_test 'Sumber sehat tidak boleh menyentuh mirror'
if SIM_OK='https://tarballs.nixos.org/' unduh 'https://mati.example/a-1.tar.gz' SKIP_CHECKSUM; then fail_test 'Tanpa sha256 mirror tidak boleh dipakai'; fi

echo 'All smoke tests passed. No Docker build was started.'
