#!/usr/bin/env bash
# Kirim kit ini ke repo GitHub, pastikan benar-benar masuk, lalu jalankan build.
# Pakai (Cloud Shell / Termux):  bash kirim-ke-github.sh
set -Eeuo pipefail

REPO="${REPO:-Destian27/TERMUX-BOSSSTRAP}"
WORKFLOW='build-dtp-apk.yml'
# 1.6.8: paket wajib (python, openssh, git, gh, ttyd, dst) ada di config/paket-wajib*.txt dan SELALU ikut build, jadi tidak lagi
# dikirim lewat input. EXTRA hanya untuk paket di luar daftar wajib, mis.  EXTRA=nodejs-lts,php bash kirim-ke-github.sh
EXTRA="${EXTRA-}"
# 1.6.19: --lengkap (atau LENGKAP=1) = paket wajib LENGKAP untuk semua arsitektur, dibangun paralel; hasilnya satu APK per arsitektur.
LENGKAP="${LENGKAP-}"
for a in "$@"; do
  case "$a" in
    --lengkap) LENGKAP=1 ;;
    -h|--help) sed -n 2,3p "$0"; echo "Opsi: --lengkap  paket wajib LENGKAP, semua arsitektur paralel (1 APK per arsitektur)"; exit 0 ;;
    *) echo "Opsi tidak dikenal: $a" >&2; exit 2 ;;
  esac
done
KIT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

die() { echo "[GAGAL] $*" >&2; exit 1; }
for c in git gh; do command -v "$c" >/dev/null || die "Perintah '$c' belum ada (Termux: pkg install $c)."; done

gh auth status >/dev/null 2>&1 || gh auth login -h github.com -p https -w -s workflow
# Tanpa izin "workflow", GitHub menolak push berkas .github/workflows.
if ! gh auth status 2>&1 | grep -q "'workflow'"; then
  echo "Menambah izin workflow (ikuti kode yang muncul)..."
  gh auth refresh -h github.com -s workflow
fi
gh auth setup-git

tmp="$(mktemp -d)"
trap 'cd /; rm -rf "$tmp" 2>/dev/null || true' EXIT
git clone --depth 1 "https://github.com/$REPO.git" "$tmp/repo"
cp -a "$KIT/." "$tmp/repo/"
cd "$tmp/repo"
bash scripts/prune-removed-files.sh
# Buang folder pembungkus hasil upload lama (mis. "Termux-Destian-Induk-v1_6_11 (2)/termux-destian-induk/").
# Hanya folder tingkat atas yang BUKAN bagian kit dan berisi scripts/build-bootstrap.sh di dalamnya.
while IFS= read -r wrap; do
  top="${wrap#./}"; top="${top%%/*}"
  case "$top" in ''|.|.github|.git|scripts|config|docs|tests|dtp-app|app-generator|diagnosis) continue ;; esac
  echo "Menghapus folder pembungkus di repo: $top"; rm -rf -- "./$top"
done < <(find . -mindepth 3 -maxdepth 6 \( -path ./.git -o -path ./dtp-app -o -path ./app-generator \) -prune -o -type f -path '*/scripts/build-bootstrap.sh' -print | sed 's#/scripts/build-bootstrap.sh$##' | sort -u)
# ATURAN 1 MUTLAK: hanya satu workflow (build-dtp-apk.yml). Sisa workflow lama di repo dihapus di sini.
bash scripts/satu-workflow.sh --root "$tmp/repo" --repo "$REPO"
git add -A
if git diff --cached --quiet; then
  echo "Repo sudah sama dengan kit ini."
else
  git -c user.name="${GIT_NAME:-Destian27}" -c user.email="${GIT_EMAIL:-Destian27@users.noreply.github.com}" \
    commit -qm "Kit $(cat VERSION)"
  git push origin HEAD
fi

# Bukti bahwa versi di GitHub sudah benar (bukan hanya di HP / Cloud Shell).
remote() { gh api -H 'Accept: application/vnd.github.raw' "repos/$REPO/contents/$1"; }
[[ "$(remote VERSION | tr -d '[:space:]')" == "$(tr -d '[:space:]' < "$KIT/VERSION")" ]] || die 'VERSION di GitHub belum berubah.'
remote scripts/patch-destian-upstream.py | grep -F 'swig~=4.3.0' >/dev/null || die 'Perbaikan SWIG belum ada di GitHub.'
remote scripts/patch-destian-upstream.py | grep -F 'destian-mirror' >/dev/null || die 'Perbaikan cadangan unduhan belum ada di GitHub.'
remote scripts/progress-container.sh | grep -F 'DTP_DATA_ROOT' >/dev/null || die 'Skrip sambung progres belum ada di GitHub.'
remote ".github/workflows/$WORKFLOW" | grep -F 'Cek secret tanda tangan' >/dev/null || die 'Workflow di GitHub belum memuat cek secret dan build paralel (versi lama).'
# Bukti ATURAN 1 MUTLAK: di GitHub hanya boleh ada satu berkas workflow.
extra_wf="$(gh api "repos/$REPO/contents/.github/workflows" --jq '.[].name' 2>/dev/null | grep -vFx "$WORKFLOW" || true)"
[[ -z "$extra_wf" ]] || die "Masih ada workflow lain di GitHub: $(echo "$extra_wf" | tr '\n' ' ')"
remote ".github/workflows/$WORKFLOW" | grep -F 'verify-apk-bootstrap.py' >/dev/null || die 'Workflow di GitHub masih versi lama.'
remote config/paket-wajib-inti.txt | grep -Fx 'python' >/dev/null || die 'Daftar paket wajib inti belum ada di GitHub.'
remote config/paket-wajib.txt | grep -Fx 'ttyd' >/dev/null || die 'Daftar paket wajib belum ada di GitHub.'
echo "[OK] GitHub sudah memakai kit $(cat VERSION)."

# 1.6.18: dua run 20 Des 2026 sama-sama tidak bisa menghasilkan APK karena secret tanda tangan kosong, dan baru
# terlihat setelah build berjam-jam. Diperiksa di sini (hanya NAMA secret, nilainya tidak bisa dibaca siapa pun).
# Bila daftar secret tidak bisa dibaca (izin kurang / gh lama), build tetap dijalankan seperti biasa.
if names="$(gh secret list -R "$REPO" 2>/dev/null | awk '{print $1}')"; then
  missing=''
  for s in DESTIAN_KEYSTORE_B64 DESTIAN_KEYSTORE_PASSWORD DESTIAN_KEY_ALIAS; do
    grep -qxF "$s" <<< "$names" || missing+="$s "
  done
  [[ -z "$missing" ]] || die "Kit sudah terkirim, tetapi build TIDAK dijalankan. Secret belum ada di $REPO: ${missing% }. Tambahkan di Settings > Secrets and variables > Actions (atau alur kerja 6 di repo sinkron), lalu ulangi."
fi

if [[ -n "$LENGKAP" ]]; then
  args=(-f architectures=all -f package_profile=minimal -f paket_wajib_lengkap=true)
  echo "Mode LENGKAP: semua arsitektur paralel, satu APK per arsitektur (berjam-jam; bila waktu habis, Re-run failed jobs melanjutkan)."
else
  args=(-f architectures=aarch64 -f package_profile=minimal)
fi
if [[ -n "$EXTRA" ]]; then args+=(-f additional_packages="$EXTRA"); fi
gh workflow run "$WORKFLOW" -R "$REPO" "${args[@]}"
echo "[OK] Build dimulai: https://github.com/$REPO/actions"
