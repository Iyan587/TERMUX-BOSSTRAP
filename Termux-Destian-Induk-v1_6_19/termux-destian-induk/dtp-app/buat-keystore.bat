@echo off
setlocal
cd /d "%~dp0"
REM Membuat keystore rilis (kunci unggah Play Store) + keystore.properties. Jalankan SEKALI saja.

if exist ".signing\termux-dtp-upload.jks" goto SUDAH_ADA
if exist "keystore.properties" goto SUDAH_ADA

set "KEYTOOL="
where keytool >nul 2>nul && set "KEYTOOL=keytool"
if not defined KEYTOOL if defined JAVA_HOME if exist "%JAVA_HOME%\bin\keytool.exe" set "KEYTOOL=%JAVA_HOME%\bin\keytool.exe"
if not defined KEYTOOL if exist "%ProgramFiles%\Android\Android Studio\jbr\bin\keytool.exe" set "KEYTOOL=%ProgramFiles%\Android\Android Studio\jbr\bin\keytool.exe"
if not defined KEYTOOL goto TANPA_KEYTOOL

set "NAMA="
set /p NAMA=Nama Anda atau organisasi (tanpa koma): 
if not defined NAMA set "NAMA=TERMUX DTP"

REM Password acak 24 karakter (huruf dan angka saja)
set "PASS="
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "$b=New-Object byte[] 18;[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b);[Convert]::ToBase64String($b).Replace('+','A').Replace('/','B')"`) do set "PASS=%%i"
if not defined PASS goto TANPA_PASSWORD

if not exist ".signing" mkdir ".signing"
"%KEYTOOL%" -genkeypair -v -keystore ".signing\termux-dtp-upload.jks" -storetype PKCS12 -alias termux-dtp-upload -keyalg RSA -keysize 4096 -validity 10000 -storepass %PASS% -keypass %PASS% -dname "CN=%NAMA%, C=ID"
if errorlevel 1 goto GAGAL

> keystore.properties echo storeFile=.signing/termux-dtp-upload.jks
>> keystore.properties echo storePassword=%PASS%
>> keystore.properties echo keyAlias=termux-dtp-upload
>> keystore.properties echo keyPassword=%PASS%

echo.
echo SELESAI. Keystore: .signing\termux-dtp-upload.jks   Alias: termux-dtp-upload
echo Password (simpan di password manager): %PASS%
echo WAJIB cadangkan folder .signing dan berkas keystore.properties ke tempat aman di luar proyek.
echo Jangan commit atau bagikan keduanya.
pause
exit /b 0

:SUDAH_ADA
echo SUDAH ADA: .signing\termux-dtp-upload.jks atau keystore.properties.
echo Dibatalkan agar kunci lama tidak tertimpa. Kunci yang hilang tidak bisa dipulihkan.
pause
exit /b 1

:TANPA_KEYTOOL
echo keytool tidak ditemukan. Pasang JDK 17 atau lebih baru, atau pakai JDK bawaan Android Studio, lalu ulangi.
pause
exit /b 1

:TANPA_PASSWORD
echo Gagal membuat password acak lewat PowerShell. Buat keystore manual, lihat BUILD_RILIS_PLAY_STORE.md.
pause
exit /b 1

:GAGAL
echo keytool gagal. Periksa pesan di atas. Berkas lama tidak ditimpa.
if exist ".signing\termux-dtp-upload.jks" del ".signing\termux-dtp-upload.jks"
pause
exit /b 1
