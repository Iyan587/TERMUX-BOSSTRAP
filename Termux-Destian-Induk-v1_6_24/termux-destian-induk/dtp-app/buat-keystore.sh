#!/usr/bin/env sh
# Membuat keystore rilis (kunci unggah Play Store) + keystore.properties. Jalankan SEKALI saja.
set -e
cd "$(dirname "$0")"

KS_DIR=".signing"
KS_FILE="$KS_DIR/termux-dtp-upload.jks"
KS_ALIAS="termux-dtp-upload"

if [ -f "$KS_FILE" ] || [ -f keystore.properties ]; then
  echo "SUDAH ADA: $KS_FILE atau keystore.properties."
  echo "Dibatalkan agar kunci lama tidak tertimpa. Kunci yang hilang tidak bisa dipulihkan."
  exit 1
fi

if ! command -v keytool >/dev/null 2>&1; then
  echo "keytool tidak ditemukan. Pasang JDK 17+ (atau pakai JDK bawaan Android Studio) lalu ulangi."
  exit 1
fi

printf "Nama Anda atau organisasi (tanpa koma): "
read -r NAMA
[ -z "$NAMA" ] && NAMA="TERMUX DTP"

# Password acak 24 karakter (huruf dan angka saja)
PASS=$(head -c 18 /dev/urandom | base64 | tr '+/' 'AB')

mkdir -p "$KS_DIR"
keytool -genkeypair -v -keystore "$KS_FILE" -storetype PKCS12 \
  -alias "$KS_ALIAS" -keyalg RSA -keysize 4096 -validity 10000 \
  -storepass "$PASS" -keypass "$PASS" -dname "CN=$NAMA, C=ID"

cat > keystore.properties <<PROPS
storeFile=$KS_FILE
storePassword=$PASS
keyAlias=$KS_ALIAS
keyPassword=$PASS
PROPS
chmod 600 keystore.properties "$KS_FILE" 2>/dev/null || true

echo
echo "SELESAI. Keystore: $KS_FILE   Alias: $KS_ALIAS"
echo "Password (simpan di password manager): $PASS"
echo "WAJIB cadangkan folder $KS_DIR dan keystore.properties ke tempat aman (di luar proyek)."
echo "Jangan commit atau bagikan keduanya."
