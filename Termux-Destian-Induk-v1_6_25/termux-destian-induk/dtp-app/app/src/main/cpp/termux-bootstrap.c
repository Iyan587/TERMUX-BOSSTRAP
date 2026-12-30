#include <jni.h>

extern jbyte blob[];
extern int blob_size;

// 1.6.19 - BUG: dulu seluruh zip bootstrap disalin ke byte[] Java (NewByteArray + SetByteArrayRegion). Bootstrap
// "paket wajib lengkap" berukuran ratusan MB, jauh di atas batas heap aplikasi Android (tanpa largeHeap biasanya
// 256-512 MB, ditambah salinan sementara), sehingga buka pertama crash dengan OutOfMemoryError dan prefix tidak
// pernah terpasang. Perbaikan: Java membaca langsung dari memori pustaka lewat direct ByteBuffer (nol salinan,
// nol heap). Isi blob ada di segmen baca-saja; sisi Java hanya BOLEH membaca, tidak boleh menulis.
JNIEXPORT jobject JNICALL Java_com_destian_termux_app_TermuxInstaller_getZip(JNIEnv *env, __attribute__((__unused__)) jobject This)
{
    return (*env)->NewDirectByteBuffer(env, blob, (jlong) blob_size);
}
