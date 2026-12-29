#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ambil-bootstrap.py - ambil bootstrap-<arch>.zip dari APK hasil termux-generator (GitHub Actions).

Pemakaian:
  python3 ambil-bootstrap.py <artifact.zip | file.apk | folder> [...]  [--id com.destian.termux] [--ke DIR]

Cara kerja: tiap APK Termux membawa bootstrap di dalam lib/<abi>/libtermux-bootstrap.so (bagian .rodata).
Skrip ini memotong zip bootstrap dari bagian itu, memeriksa isinya (prefix harus /data/data/<ID>/),
lalu menyimpannya sebagai app/src/main/cpp/bootstrap-<arch>.zip beserta SHA256SUMS.txt.
Hanya memakai pustaka standar Python 3.8+.
"""
import argparse
import hashlib
import io
import os
import shutil
import struct
import sys
import tempfile
import zipfile

NAMA_SO = "libtermux-bootstrap.so"
ABI_KE_ARCH = {
    "arm64-v8a": "aarch64",
    "armeabi-v7a": "arm",
    "x86": "i686",
    "x86_64": "x86_64",
}
PREFIX_LAMA = b"/data/data/com.termux/"


def gagal(pesan):
    print("[!] " + pesan, file=sys.stderr)
    sys.exit(1)


def info(pesan):
    print("[*] " + pesan)


# --- ELF: cari bagian .rodata -------------------------------------------------------------
def cari_rodata(so):
    """Kembalikan (offset, ukuran) bagian .rodata, atau None bila tabel section tidak ada."""
    if so[:4] != b"\x7fELF":
        raise ValueError("bukan berkas ELF")
    kelas, endian = so[4], so[5]
    if endian != 1:
        raise ValueError("hanya ELF little-endian yang didukung")
    if kelas == 1:  # 32-bit
        (shoff,) = struct.unpack_from("<I", so, 0x20)
        shentsize, shnum, shstrndx = struct.unpack_from("<HHH", so, 0x2E)
        fmt = "<IIIIIIIIII"
    elif kelas == 2:  # 64-bit
        (shoff,) = struct.unpack_from("<Q", so, 0x28)
        shentsize, shnum, shstrndx = struct.unpack_from("<HHH", so, 0x3A)
        fmt = "<IIQQQQIIQQ"
    else:
        raise ValueError("kelas ELF tidak dikenal")
    if shoff == 0 or shnum == 0 or shstrndx >= shnum:
        return None
    ukuran_hdr = struct.calcsize(fmt)
    if shentsize < ukuran_hdr or shoff + shnum * shentsize > len(so):
        return None
    bagian = []
    for i in range(shnum):
        f = struct.unpack_from(fmt, so, shoff + i * shentsize)
        bagian.append((f[0], f[4], f[5]))  # (sh_name, sh_offset, sh_size)
    _, str_off, str_size = bagian[shstrndx]
    tabel = so[str_off:str_off + str_size]
    for nama_off, off, size in bagian:
        akhir = tabel.find(b"\x00", nama_off)
        if tabel[nama_off:akhir] == b".rodata":
            return off, size
    return None


def potong_zip(so):
    """Potong zip bootstrap dari isi libtermux-bootstrap.so. Kembalikan bytes zip yang sudah divalidasi."""
    rodata = cari_rodata(so)
    wilayah = so[rodata[0]:rodata[0] + rodata[1]] if rodata else so
    mulai = wilayah.find(b"PK\x03\x04")
    ak = wilayah.rfind(b"PK\x05\x06")  # End Of Central Directory terakhir
    if mulai < 0 or ak < mulai or ak + 22 > len(wilayah):
        raise ValueError("zip bootstrap tidak ditemukan di dalam .so")
    (komentar,) = struct.unpack_from("<H", wilayah, ak + 20)
    akhir = ak + 22 + komentar
    if akhir > len(wilayah):
        raise ValueError("akhir zip melewati batas .rodata")
    data = bytes(wilayah[mulai:akhir])
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        rusak = z.testzip()
        if rusak:
            raise ValueError("zip bootstrap rusak pada entri: " + rusak)
        if "SYMLINKS.txt" not in z.namelist():
            raise ValueError("SYMLINKS.txt tidak ada: ini bukan bootstrap Termux")
    return data


# --- Pemeriksaan isi bootstrap -------------------------------------------------------------
def periksa_prefix(data, app_id):
    """Kembalikan (jumlah berkas berisi prefix baru, daftar berkas yang masih berisi prefix lama)."""
    baru = ("/data/data/%s/" % app_id).encode()
    ada_baru, sisa = 0, []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info_z in z.infolist():
            if info_z.is_dir():
                continue
            isi = z.read(info_z)
            if baru in isi:
                ada_baru += 1
            if app_id != "com.termux" and PREFIX_LAMA in isi:
                sisa.append(info_z.filename)
    return ada_baru, sisa


# --- Pencarian APK ---------------------------------------------------------------------------
def daftar_berkas(jalur):
    for p in jalur:
        if os.path.isdir(p):
            for akar, _, nama in os.walk(p):
                for n in sorted(nama):
                    if n.lower().endswith((".apk", ".zip")):
                        yield os.path.join(akar, n)
        elif os.path.isfile(p):
            yield p
        else:
            gagal("Tidak ditemukan: " + p)


def so_dalam_zip(zf, label, temp):
    """Telusuri zip/APK (termasuk APK bersarang di dalam artifact) dan hasilkan (abi, label, bytes .so)."""
    for nama in zf.namelist():
        bagian = nama.split("/")
        if len(bagian) == 3 and bagian[0] == "lib" and bagian[2] == NAMA_SO and bagian[1] in ABI_KE_ARCH:
            yield bagian[1], label + "!" + nama, zf.read(nama)
        elif nama.lower().endswith(".apk"):
            tmp = tempfile.TemporaryFile(dir=temp)
            with zf.open(nama) as src:
                shutil.copyfileobj(src, tmp)
            tmp.seek(0)
            try:
                try:
                    dalam = zipfile.ZipFile(tmp)
                except zipfile.BadZipFile:
                    continue  # .apk yang tidak valid: lewati
                with dalam:
                    yield from so_dalam_zip(dalam, label + "!" + nama, temp)
            finally:
                tmp.close()


def main():
    akar = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Ambil bootstrap-<arch>.zip dari APK hasil termux-generator.")
    ap.add_argument("sumber", nargs="+", help="artifact .zip, berkas .apk, atau folder berisi keduanya")
    ap.add_argument("--id", default="com.destian.termux", help="ID aplikasi yang dipakai saat generate (default: %(default)s)")
    ap.add_argument("--ke", default=os.path.join(akar, "app", "src", "main", "cpp"), help="folder tujuan (default: app/src/main/cpp)")
    ap.add_argument("--arsitektur", default="aarch64,arm,i686,x86_64", help="arsitektur yang diharapkan (default: semua)")
    a = ap.parse_args()

    diharap = [x.strip() for x in a.arsitektur.split(",") if x.strip()]
    hasil = {}  # arch -> (label, data)
    with tempfile.TemporaryDirectory() as temp:
        for berkas in daftar_berkas(a.sumber):
            if not zipfile.is_zipfile(berkas):
                continue
            with zipfile.ZipFile(berkas) as zf:
                for abi, label, so in so_dalam_zip(zf, os.path.basename(berkas), temp):
                    arch = ABI_KE_ARCH[abi]
                    if arch in hasil:
                        continue  # APK pertama yang membawa arsitektur itu dipakai
                    info("%s: %s" % (arch, label))
                    try:
                        data = potong_zip(so)
                    except ValueError as e:
                        gagal("%s: %s" % (label, e))
                    ada_baru, sisa = periksa_prefix(data, a.id)
                    if ada_baru == 0:
                        gagal("%s: tidak ada berkas berprefix /data/data/%s/ . APK ini dibuat dengan nama paket lain "
                              "(%d berkas masih berprefix com.termux). Ulangi generate dengan name=%s."
                              % (arch, a.id, len(sisa), a.id))
                    print("    berkas berprefix baru: %d, ukuran: %.1f MB" % (ada_baru, len(data) / 1048576))
                    if sisa:
                        print("    [!] %d berkas masih memuat /data/data/com.termux/ (maks 20 ditampilkan):" % len(sisa))
                        for n in sisa[:20]:
                            print("        " + n)
                    hasil[arch] = (label, data)

    if not hasil:
        gagal("Tidak ada %s di sumber yang diberikan. Pastikan memakai APK aplikasi utama (universal), bukan plugin." % NAMA_SO)
    os.makedirs(a.ke, exist_ok=True)
    baris = []
    for arch in sorted(hasil):
        tujuan = os.path.join(a.ke, "bootstrap-%s.zip" % arch)
        with open(tujuan + ".tmp", "wb") as f:
            f.write(hasil[arch][1])
        os.replace(tujuan + ".tmp", tujuan)
        baris.append("%s  bootstrap-%s.zip" % (hashlib.sha256(hasil[arch][1]).hexdigest(), arch))
    with open(os.path.join(a.ke, "SHA256SUMS.txt"), "w") as f:
        f.write("\n".join(baris) + "\n")
    print("\n".join(baris))
    kurang = [x for x in diharap if x not in hasil]
    if kurang:
        print("[!] Arsitektur belum ada: %s. Build ABI 'all' butuh semuanya; atau pakai: gradlew -PtermuxAbi=arm64-v8a assembleDebug" % ", ".join(kurang))
        sys.exit(2)
    info("Selesai. Tersimpan di: " + a.ke)


if __name__ == "__main__":
    main()
