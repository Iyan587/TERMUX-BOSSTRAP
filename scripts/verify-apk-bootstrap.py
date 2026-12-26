#!/usr/bin/env python3
"""Pastikan APK hasil Gradle membawa bootstrap buatan workflow (dist/bootstrap-<arch>.zip), bukan bootstrap lain.

Latar belakang (kit 1.6.1): dtp-app/app/build.gradle membandingkan ID aplikasi dengan ID RESMI Termux (com.termux) untuk
memutuskan apakah bootstrap resmi boleh diunduh. Pada kit 1.6.0 pembanding itu ikut terganti menjadi com.destian.termux saat
penggantian massal nama package, sehingga Gradle menghapus bootstrap buatan sendiri lalu menimpanya dengan bootstrap resmi
(prefix /data/data/com.termux/). Build tetap "hijau", tetapi app gagal jalan dengan
exec(".../usr/bin/login"): No such file or directory. Skrip ini memeriksa ISI APK yang sebenarnya, jadi kesalahan sejenis
tertangkap walau penyebabnya bukan di build.gradle.

Pemakaian:
  python3 scripts/verify-apk-bootstrap.py --apk-dir DIR --dist DIR [--id com.destian.termux] [--arches aarch64,arm|all]

Kode keluar 0 bila setiap libtermux-bootstrap.so di setiap APK identik (nama, CRC32, dan ukuran tiap entri) dengan
dist/bootstrap-<arch>.zip untuk arsitekturnya. Hanya memakai pustaka standar Python 3.8+.
"""
import argparse
import importlib.util
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEMUA_ARCH = ("aarch64", "arm", "i686", "x86_64")


def muat_pembantu():
    """Pakai ulang fungsi pemotong bootstrap dari dtp-app/ambil-bootstrap.py (satu sumber kebenaran)."""
    jalur = ROOT / "dtp-app" / "ambil-bootstrap.py"
    spek = importlib.util.spec_from_file_location("ambil_bootstrap", jalur)
    modul = importlib.util.module_from_spec(spek)
    spek.loader.exec_module(modul)
    return modul


def isi_zip(data):
    """{nama: (crc32, ukuran)} untuk semua berkas (bukan folder) di dalam zip."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return {i.filename: (i.CRC, i.file_size) for i in z.infolist() if not i.is_dir()}


def bandingkan(di_apk, di_dist):
    """-> (hanya_di_apk, hanya_di_dist, beda_isi) berupa daftar nama."""
    hanya_apk = sorted(set(di_apk) - set(di_dist))
    hanya_dist = sorted(set(di_dist) - set(di_apk))
    beda = sorted(n for n in set(di_apk) & set(di_dist) if di_apk[n] != di_dist[n])
    return hanya_apk, hanya_dist, beda


def periksa_apk(apk, pembantu, dist, app_id, diperiksa, galat):
    nama_so = pembantu.NAMA_SO
    try:
        zf = zipfile.ZipFile(apk)
    except (zipfile.BadZipFile, OSError) as e:
        galat.append(f"{apk.name}: bukan APK/ZIP yang valid ({e})")
        return
    with zf:
        for entri in sorted(zf.namelist()):
            bagian = entri.split("/")
            if len(bagian) != 3 or bagian[0] != "lib" or bagian[2] != nama_so:
                continue
            abi = bagian[1]
            arch = pembantu.ABI_KE_ARCH.get(abi)
            if arch is None:
                galat.append(f"{apk.name}: ABI tidak dikenal di {entri}")
                continue
            acuan = dist / f"bootstrap-{arch}.zip"
            if not acuan.is_file():
                print(f"[PERINGATAN] {apk.name}: {entri} ada, tetapi {acuan.name} tidak ada di {dist}; dilewati")
                continue
            try:
                data = pembantu.potong_zip(zf.read(entri))
            except ValueError as e:
                galat.append(f"{apk.name} ({abi}): bootstrap di dalam {nama_so} tidak bisa dibaca: {e}")
                continue
            di_apk, di_dist = isi_zip(data), isi_zip(acuan.read_bytes())
            diperiksa.add(arch)
            hanya_apk, hanya_dist, beda = bandingkan(di_apk, di_dist)
            if not (hanya_apk or hanya_dist or beda):
                baru, _ = pembantu.periksa_prefix(data, app_id)
                if baru == 0:
                    galat.append(f"{apk.name} ({abi}): bootstrap identik dengan {acuan.name}, tetapi tidak satu pun berkas "
                                 f"memuat prefix /data/data/{app_id}/ (bootstrap itu sendiri salah ID)")
                    continue
                print(f"[OK] {apk.name} ({abi}): bootstrap identik dengan dist/{acuan.name} "
                      f"({len(di_apk)} berkas, prefix /data/data/{app_id}/ ada di {baru} berkas)")
                continue
            baru, sisa = pembantu.periksa_prefix(data, app_id)
            pesan = (f"{apk.name} ({abi}): APK memuat bootstrap yang BERBEDA dari dist/{acuan.name} "
                     f"({len(beda)} berkas beda isi, {len(hanya_apk)} hanya di APK, {len(hanya_dist)} hanya di dist).")
            if baru == 0 and sisa:
                pesan += (f" Bootstrap di APK memuat prefix /data/data/com.termux/ ({len(sisa)} berkas) dan TIDAK memuat "
                          f"/data/data/{app_id}/: itu bootstrap RESMI Termux. Biasanya Gradle (downloadBootstrap di "
                          f"dtp-app/app/build.gradle) mengunduhnya dan menimpa bootstrap buatan sendiri.")
            galat.append(pesan)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--apk-dir", required=True, help="folder berisi APK hasil Gradle (dicari rekursif)")
    ap.add_argument("--dist", required=True, help="folder berisi bootstrap-<arch>.zip buatan workflow")
    ap.add_argument("--id", default="com.destian.termux", help="ID aplikasi yang diharapkan (default com.destian.termux)")
    ap.add_argument("--arches", default="", help="arsitektur yang wajib terperiksa: daftar dipisah koma atau 'all'")
    a = ap.parse_args(argv)

    apk_dir, dist = Path(a.apk_dir), Path(a.dist)
    if not apk_dir.is_dir():
        print(f"[ERROR] Folder APK tidak ada: {apk_dir}", file=sys.stderr)
        return 1
    if not dist.is_dir():
        print(f"[ERROR] Folder dist tidak ada: {dist}", file=sys.stderr)
        return 1
    wajib = SEMUA_ARCH if a.arches == "all" else tuple(x for x in a.arches.split(",") if x)
    for arch in wajib:
        if arch not in SEMUA_ARCH:
            print(f"[ERROR] Arsitektur tidak dikenal: {arch}", file=sys.stderr)
            return 1

    apks = sorted(apk_dir.rglob("*.apk"))
    if not apks:
        print(f"[ERROR] Tidak ada APK di {apk_dir}.", file=sys.stderr)
        return 1

    pembantu = muat_pembantu()
    diperiksa, galat = set(), []
    for apk in apks:
        periksa_apk(apk, pembantu, dist, a.id, diperiksa, galat)
    for arch in wajib:
        if arch not in diperiksa:
            galat.append(f"Arsitektur {arch}: tidak ada {pembantu.NAMA_SO} yang bisa dibandingkan di APK mana pun "
                         f"(APK tidak memuat bootstrap untuk arsitektur ini).")
    if not diperiksa and not galat:
        galat.append(f"Tidak ada {pembantu.NAMA_SO} di APK mana pun di {apk_dir}.")
    for g in galat:
        print(f"[ERROR] {g}", file=sys.stderr)
    if galat:
        print("[ERROR] Isi APK tidak sesuai dengan bootstrap buatan workflow. APK ini jangan dipasang.", file=sys.stderr)
        return 1
    print(f"OK: bootstrap di APK identik dengan bootstrap buatan workflow ({', '.join(sorted(diperiksa))}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
