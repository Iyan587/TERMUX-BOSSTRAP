#!/usr/bin/env sh
# Build rilis: APK universal (semua ABI) + AAB untuk Play Store, ditandatangani keystore.properties.
set -e
cd "$(dirname "$0")"
export TERMUX_ABI=all
./gradlew clean assembleRelease bundleRelease
echo
echo "APK universal : app/build/outputs/apk/release/termux-app_apt-android-7-release_universal.apk"
echo "AAB Play Store: app/build/outputs/bundle/release/app-release.aab"
