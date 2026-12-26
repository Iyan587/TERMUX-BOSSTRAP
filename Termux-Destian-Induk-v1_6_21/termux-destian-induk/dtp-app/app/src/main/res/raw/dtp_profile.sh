# dtp-alat: dipasang otomatis oleh TERMUX DTP (ditimpa saat aplikasi dibuka; jangan diedit).
# Bila Pengaturan -> Alat Web -> Buka tautan langsung AKTIF, alat web ikut menangani $BROWSER
# (mis. gcloud, gh) di sesi terminal BARU. BROWSER yang sudah Anda atur sendiri tidak diubah.
if [ -z "${BROWSER:-}" ] && [ -x "@PREFIX@/bin/destian-open" ] \
    && grep -qx 'BUKA_LANGSUNG=1' "@PREFIX@/etc/destian/alat-web.conf" 2>/dev/null; then
    export BROWSER=destian-open
fi
