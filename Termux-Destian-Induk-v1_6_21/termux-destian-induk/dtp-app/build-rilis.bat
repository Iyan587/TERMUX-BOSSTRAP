@echo off
setlocal
cd /d "%~dp0"
REM Build rilis: APK universal (semua ABI) + AAB untuk Play Store, ditandatangani keystore.properties.
set "TERMUX_ABI=all"
call gradlew.bat clean assembleRelease bundleRelease
if errorlevel 1 (
  echo.
  echo BUILD GAGAL. Baca pesan error di atas.
  pause
  exit /b 1
)
echo.
echo APK universal : app\build\outputs\apk\release\termux-app_apt-android-7-release_universal.apk
echo AAB Play Store: app\build\outputs\bundle\release\app-release.aab
pause
