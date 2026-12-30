# Add project specific ProGuard rules here.
# By default, the flags in this file are appended to flags specified
# in android-sdk/tools/proguard/proguard-android.txt
# You can edit the include path and order by changing the proguardFiles
# directive in build.gradle.
#
# For more details, see
#   http://developer.android.com/guide/developing/tools/proguard.html

-dontobfuscate
#-renamesourcefileattribute SourceFile
#-keepattributes SourceFile,LineNumberTable

# v1.6.11: build RILIS (R8). Semua kelas aplikasi dipertahankan (hanya pustaka luar yang dipangkas), karena banyak kelas
# dipanggil lewat manifest, refleksi, dan JNI. Peringatan kelas anotasi Guava yang memang tidak ada di Android diabaikan.
-keep class com.destian.termux.** { *; }
-dontwarn javax.annotation.**
-dontwarn org.codehaus.mojo.animal_sniffer.**
-dontwarn com.google.errorprone.annotations.**
-dontwarn com.google.j2objc.annotations.**
-dontwarn org.checkerframework.**
-dontwarn sun.misc.**
-dontwarn java.lang.ClassValue
