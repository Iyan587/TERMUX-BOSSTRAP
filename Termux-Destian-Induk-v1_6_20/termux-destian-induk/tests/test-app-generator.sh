#!/usr/bin/env bash
# Tes cepat untuk app-generator/ (workflow jalur B sudah dihapus).
# Tidak mengunduh source upstream, tidak memakai Docker, tidak mengompilasi apa pun.
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
GEN="$ROOT/app-generator"

fail() { echo "[FAIL] $*" >&2; exit 1; }
expect_ok() { "$@" >/dev/null 2>&1 || fail "Diharapkan sukses: $*"; }
expect_fail() { if "$@" >/dev/null 2>&1; then fail "Diharapkan gagal: $*"; fi; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# 1) Sintaks seluruh script generator.
for script in "$GEN/build-termux.sh" "$GEN"/scripts/*.sh; do
  bash -n "$script" || fail "Sintaks bash salah: $script"
done

# 2) Parsing opsi CLI (tidak ada yang menjalankan build: semua berhenti saat parsing).
expect_ok bash "$GEN/build-termux.sh" --help
HELP_TEXT="$(bash "$GEN/build-termux.sh" --help)"
grep -q -- '--name' <<< "$HELP_TEXT" || fail 'Bantuan build-termux.sh tidak memuat --name'
expect_fail bash "$GEN/build-termux.sh" --opsi-tidak-ada
expect_fail bash "$GEN/build-termux.sh" --name
expect_fail bash "$GEN/build-termux.sh" --add
expect_fail bash "$GEN/build-termux.sh" --user-path
expect_fail bash "$GEN/build-termux.sh" --plugin
expect_fail bash "$GEN/build-termux.sh" --type
expect_fail bash "$GEN/build-termux.sh" --type huruf
expect_fail bash "$GEN/build-termux.sh" --architectures

# 3) Aturan nama aplikasi (check_names).
name_ok() { # nama [paket-tambahan]
  (
    TERMUX_APP__PACKAGE_NAME="$1"
    # shellcheck disable=SC2034  # dipakai oleh check_names dari skrip yang di-source
    ADDITIONAL_PACKAGES="${2:-}"
    # shellcheck disable=SC1091
    source "$GEN/scripts/termux_generator_steps.sh"
    check_names
  ) >/dev/null 2>&1
}
name_ok com.destian.termux || fail 'com.destian.termux seharusnya valid'
name_ok com.example.app || fail 'com.example.app seharusnya valid'
name_ok com.termux || fail 'com.termux (bawaan) seharusnya valid'
for bad in com.destian_termux com.destian-termux com.termux.test com.in.termux com.is.termux package; do
  if name_ok "$bad"; then fail "Nama '$bad' seharusnya ditolak"; fi
done
if name_ok com.destian.termux 'git,termux-x11-nightly'; then fail 'termux-x11-nightly di paket tambahan seharusnya ditolak'; fi

# 4) Penggantian nama dan migrasi folder pada fixture.
FX="$TMP/fixture"
mkdir -p "$FX/app/src/main/java/com/termux/app"
printf '<manifest package="com.termux"/>\n' > "$FX/app/AndroidManifest.xml"
printf 'package com.termux.app;\nclass A { String p = "/data/data/com.termux/files"; }\n' \
  > "$FX/app/src/main/java/com/termux/app/A.java"
(
  TERMUX_APP__PACKAGE_NAME=com.destian.termux
  TERMUX_APP__USER_PATH=/data/data
  # shellcheck disable=SC1091
  source "$GEN/scripts/termux_generator_utils.sh"
  replace_termux_name "$FX" "$TERMUX_APP__PACKAGE_NAME"
  migrate_termux_folder_tree "$FX" "$TERMUX_APP__PACKAGE_NAME"
) >/dev/null 2>&1 || fail 'replace_termux_name / migrate_termux_folder_tree gagal'
JAVA_NEW="$FX/app/src/main/java/com/destian/termux/app/A.java"
[[ -f "$JAVA_NEW" ]] || fail 'Folder com/termux tidak dimigrasi ke com/destian/termux'
[[ ! -e "$FX/app/src/main/java/com/termux" ]] || fail 'Folder lama com/termux seharusnya sudah dihapus'
grep -q 'package com.destian.termux.app;' "$JAVA_NEW" || fail 'Nama package di Java tidak diganti'
grep -q '/data/data/com.destian.termux/files' "$JAVA_NEW" || fail 'Path data di Java tidak diganti'
grep -q 'package="com.destian.termux"' "$FX/app/AndroidManifest.xml" || fail 'Nama package di manifest tidak diganti'

# 5) Penggantian lokasi instalasi (user path).
printf 'prefix=/data/data/com.destian.termux/files/usr\n' > "$FX/app/paths.txt"
(
  TERMUX_APP__USER_PATH=/data/user/10
  # shellcheck disable=SC1091
  source "$GEN/scripts/termux_generator_utils.sh"
  replace_termux_user_path "$FX" "$TERMUX_APP__USER_PATH"
) >/dev/null 2>&1 || fail 'replace_termux_user_path gagal'
grep -q '/data/user/10/com.destian.termux' "$FX/app/paths.txt" || fail 'Lokasi instalasi tidak diganti'

# 6) apply_patches: patch valid diterapkan, patch yang tidak cocok menghentikan build.
PT="$TMP/patches"
mkdir -p "$PT/old" "$PT/new" "$PT/series" "$TMP/target" "$TMP/target-bad"
printf 'satu\ndua\ntiga\n' > "$PT/old/hello.txt"
printf 'satu\nDUA\ntiga\n' > "$PT/new/hello.txt"
(cd "$PT" && diff -u old/hello.txt new/hello.txt > series/hello.patch || true)
cp "$PT/old/hello.txt" "$TMP/target/hello.txt"
printf 'isi lain sama sekali\n' > "$TMP/target-bad/hello.txt"
bash -c 'set -e; source "$1"; apply_patches "$2" "$3"' _ \
  "$GEN/scripts/termux_generator_utils.sh" "$PT/series" "$TMP/target" >/dev/null 2>&1 \
  || fail 'apply_patches gagal pada patch valid'
grep -q 'DUA' "$TMP/target/hello.txt" || fail 'Patch tidak mengubah file target'
if bash -c 'set -e; source "$1"; apply_patches "$2" "$3"' _ \
  "$GEN/scripts/termux_generator_utils.sh" "$PT/series" "$TMP/target-bad" >/dev/null 2>&1; then
  fail 'apply_patches seharusnya gagal bila patch tidak cocok'
fi

# 8) run_gradle: Gradle selalu --no-daemon, daemon dihentikan sesudahnya, kegagalan tetap diteruskan.
GR="$TMP/gradle-fixture"
mkdir -p "$GR"
cat > "$GR/gradlew" <<'FAKE'
#!/usr/bin/env bash
echo "$*" >> "$GRADLE_CALLS"
if [[ "$1" == "--no-daemon" && "${FAKE_GRADLE_FAIL:-}" == "1" ]]; then exit 7; fi
exit 0
FAKE
chmod +x "$GR/gradlew"
export GRADLE_CALLS="$TMP/gradle-calls.txt"
: > "$GRADLE_CALLS"
(cd "$GR" && bash -c 'set -e; source "$1"; run_gradle assembleDebug' _ "$GEN/scripts/termux_generator_steps.sh") >/dev/null 2>&1 \
  || fail 'run_gradle gagal pada build yang berhasil'
grep -qx -- '--no-daemon assembleDebug' "$GRADLE_CALLS" || fail 'run_gradle harus memakai --no-daemon'
grep -qx -- '--stop' "$GRADLE_CALLS" || fail 'run_gradle harus menghentikan daemon sesudah build'
if (cd "$GR" && FAKE_GRADLE_FAIL=1 bash -c 'set -e; source "$1"; run_gradle assembleDebug' _ "$GEN/scripts/termux_generator_steps.sh") >/dev/null 2>&1; then
  fail 'run_gradle seharusnya gagal bila Gradle gagal'
fi
if grep -nE '^[[:space:]]*\./gradlew ' "$GEN/scripts/termux_generator_steps.sh" | grep -v -e '--stop' -e '--no-daemon' >/dev/null; then
  fail 'termux_generator_steps.sh memanggil ./gradlew langsung; gunakan run_gradle'
fi

python3 "$ROOT/scripts/validate-project.py" >/dev/null
echo 'Tes app-generator lulus. Tidak ada download, Docker, atau kompilasi yang dijalankan.'
