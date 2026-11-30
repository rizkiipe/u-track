#!/usr/bin/env python3
"""Dijalankan workflow setelah `npx cap add android`: salin overlay + tambahkan izin/intent-filter."""
import glob, os, re, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANDROID = os.path.join(ROOT, "android")
OVER = os.path.join(ROOT, "android-overlay")
MAIN = os.path.join(ANDROID, "app", "src", "main")

def die(msg):
    print("GAGAL:", msg); sys.exit(1)

# Fungsi simpan langsung ke Galeri/Download (MediaStore). Disisipkan ke ApkUpdaterPlugin.java setelah disalin.
# Semua kelas ditulis lengkap (fully-qualified) supaya tidak bergantung pada import di file aslinya.
SAVE_METHOD = r'''
    @com.getcapacitor.PluginMethod
    public void saveToGallery(com.getcapacitor.PluginCall call) {
        try {
            String name = call.getString("name", "file");
            String data = call.getString("data");
            String mime = call.getString("mime", "application/octet-stream");
            if (data == null || data.length() == 0) { call.reject("Data file kosong"); return; }
            byte[] bytes = android.util.Base64.decode(data, android.util.Base64.DEFAULT);
            boolean image = mime.startsWith("image/");
            String where;
            if (android.os.Build.VERSION.SDK_INT >= 29) {
                android.content.ContentResolver resolver = getContext().getContentResolver();
                android.content.ContentValues v = new android.content.ContentValues();
                v.put(android.provider.MediaStore.MediaColumns.DISPLAY_NAME, name);
                v.put(android.provider.MediaStore.MediaColumns.MIME_TYPE, mime);
                v.put(android.provider.MediaStore.MediaColumns.RELATIVE_PATH, image ? "Pictures/U-Track" : "Download/U-Track");
                v.put(android.provider.MediaStore.MediaColumns.IS_PENDING, 1);
                android.net.Uri collection = image
                    ? android.provider.MediaStore.Images.Media.getContentUri(android.provider.MediaStore.VOLUME_EXTERNAL_PRIMARY)
                    : android.provider.MediaStore.Downloads.getContentUri(android.provider.MediaStore.VOLUME_EXTERNAL_PRIMARY);
                android.net.Uri uri = resolver.insert(collection, v);
                if (uri == null) { call.reject("Gagal membuat file di penyimpanan"); return; }
                try {
                    java.io.OutputStream os = resolver.openOutputStream(uri);
                    if (os == null) throw new java.io.IOException("Tidak bisa menulis file");
                    try { os.write(bytes); } finally { os.close(); }
                    android.content.ContentValues done = new android.content.ContentValues();
                    done.put(android.provider.MediaStore.MediaColumns.IS_PENDING, 0);
                    resolver.update(uri, done, null, null);
                } catch (Exception e) {
                    try { resolver.delete(uri, null, null); } catch (Exception ignore) {}
                    throw e;
                }
                where = (image ? "Pictures/U-Track/" : "Download/U-Track/") + name;
            } else {
                java.io.File base = android.os.Environment.getExternalStoragePublicDirectory(
                    image ? android.os.Environment.DIRECTORY_PICTURES : android.os.Environment.DIRECTORY_DOWNLOADS);
                java.io.File dir = new java.io.File(base, "U-Track");
                if (!dir.exists() && !dir.mkdirs()) { call.reject("Gagal membuat folder U-Track"); return; }
                java.io.File f = new java.io.File(dir, name);
                java.io.FileOutputStream fos = new java.io.FileOutputStream(f);
                try { fos.write(bytes); } finally { fos.close(); }
                android.media.MediaScannerConnection.scanFile(getContext(), new String[]{ f.getAbsolutePath() }, new String[]{ mime }, null);
                where = (image ? "Pictures/U-Track/" : "Download/U-Track/") + name;
            }
            com.getcapacitor.JSObject ret = new com.getcapacitor.JSObject();
            ret.put("path", where);
            ret.put("image", image);
            call.resolve(ret);
        } catch (Exception e) {
            call.reject("Gagal menyimpan: " + e.getMessage());
        }
    }
'''

# 1) Java: MainActivity + plugin updater
java_dir = os.path.join(MAIN, "java", "com", "utrack", "app")
os.makedirs(java_dir, exist_ok=True)
for f in ("MainActivity.java", "ApkUpdaterPlugin.java"):
    shutil.copy(os.path.join(OVER, "java", f), os.path.join(java_dir, f))
found = glob.glob(os.path.join(MAIN, "java", "**", "MainActivity.java"), recursive=True)
if len(found) != 1:
    die("MainActivity ganda/hilang: %s" % found)

# 1b) Sisipkan saveToGallery ke ApkUpdaterPlugin.java (bila belum ada). Bila gagal, app tetap jalan (JS punya cadangan).
pj = os.path.join(java_dir, "ApkUpdaterPlugin.java")
src = open(pj, encoding="utf-8").read()
if "saveToGallery" in src:
    print("saveToGallery sudah ada di ApkUpdaterPlugin.java")
else:
    idx = src.rstrip().rfind("}")
    if "class ApkUpdaterPlugin" not in src or idx < 0:
        print("PERINGATAN: struktur ApkUpdaterPlugin.java tidak dikenali, saveToGallery tidak disisipkan")
    else:
        open(pj, "w", encoding="utf-8").write(src[:idx] + SAVE_METHOD + "\n}\n")
        print("saveToGallery disisipkan ke ApkUpdaterPlugin.java")

# 2) file_paths.xml (untuk FileProvider)
os.makedirs(os.path.join(MAIN, "res", "xml"), exist_ok=True)
shutil.copy(os.path.join(OVER, "res", "xml", "file_paths.xml"), os.path.join(MAIN, "res", "xml", "file_paths.xml"))

# 2b) Pintasan ikon app (tekan lama ikon U-Track)
os.makedirs(os.path.join(MAIN, "res", "values"), exist_ok=True)
shutil.copy(os.path.join(OVER, "res", "xml", "shortcuts.xml"), os.path.join(MAIN, "res", "xml", "shortcuts.xml"))
shutil.copy(os.path.join(OVER, "res", "values", "shortcut_strings.xml"), os.path.join(MAIN, "res", "values", "shortcut_strings.xml"))

# 3) Ikon launcher (PNG) dan hapus ikon adaptif bawaan
shutil.rmtree(os.path.join(MAIN, "res", "mipmap-anydpi-v26"), ignore_errors=True)
for d in ("mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi"):
    os.makedirs(os.path.join(MAIN, "res", "mipmap-" + d), exist_ok=True)
    for f in ("ic_launcher.png", "ic_launcher_round.png"):
        shutil.copy(os.path.join(OVER, "res", "mipmap-" + d, f), os.path.join(MAIN, "res", "mipmap-" + d, f))

# 3b) Ikon notifikasi (huruf U putih + ikon besar berwarna)
for d in glob.glob(os.path.join(OVER, "res", "drawable-*")):
    target = os.path.join(MAIN, "res", os.path.basename(d))
    os.makedirs(target, exist_ok=True)
    for f in os.listdir(d):
        shutil.copy(os.path.join(d, f), os.path.join(target, f))

# 4) Splash screen gelap
n = 0
for p in glob.glob(os.path.join(MAIN, "res", "drawable*", "splash.png")):
    shutil.copy(os.path.join(OVER, "res", "splash.png"), p); n += 1
print("splash diganti:", n)

# 5) AndroidManifest: izin + deep link login Google
mp = os.path.join(MAIN, "AndroidManifest.xml")
m = open(mp, encoding="utf-8").read()
if m.count("</activity>") != 1 or "</manifest>" not in m:
    die("Struktur AndroidManifest tidak dikenali")
perm = (
    '    <uses-permission android:name="android.permission.USE_BIOMETRIC" />\n'
    '    <uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES" />\n'
    '    <uses-permission android:name="android.permission.CAMERA" />\n'
    '    <uses-permission android:name="android.permission.WRITE_EXTERNAL_STORAGE" android:maxSdkVersion="28" />\n'
    '    <uses-feature android:name="android.hardware.camera" android:required="false" />\n'
    '    <queries>\n'
    '        <package android:name="com.whatsapp" />\n'
    '        <package android:name="com.whatsapp.w4b" />\n'
    '    </queries>\n'
)
intent = (
    '            <intent-filter>\n'
    '                <action android:name="android.intent.action.VIEW" />\n'
    '                <category android:name="android.intent.category.DEFAULT" />\n'
    '                <category android:name="android.intent.category.BROWSABLE" />\n'
    '                <data android:scheme="com.utrack.app" android:host="oauth" />\n'
    '                <data android:scheme="com.utrack.app" android:host="open" />\n'
    '            </intent-filter>\n'
    '            <meta-data android:name="android.app.shortcuts" android:resource="@xml/shortcuts" />\n'
)
m = m.replace("</activity>", intent + "        </activity>")
m = m.replace("</manifest>", perm + "</manifest>")
open(mp, "w", encoding="utf-8").write(m)

# 6) Nomor versi dari workflow
version = os.environ.get("VERSION"); code = os.environ.get("VCODE")
if not version or not code:
    die("VERSION/VCODE belum diset")
bg = os.path.join(ANDROID, "app", "build.gradle")
g = open(bg, encoding="utf-8").read()
g, n1 = re.subn(r'versionCode\s+\d+', 'versionCode ' + code, g, count=1)
g, n2 = re.subn(r'versionName\s+"[^"]*"', 'versionName "%s"' % version, g, count=1)
if n1 != 1 or n2 != 1:
    die("versionCode/versionName tidak ditemukan di build.gradle")
# Dependensi sidik jari/wajah (androidx.biometric)
g, n3 = re.subn(r'(\ndependencies\s*\{\n)', r'\1    implementation "androidx.biometric:biometric:1.1.0"\n    implementation "com.google.android.gms:play-services-auth:21.2.0"\n', g, count=1)
if n3 != 1:
    die("blok dependencies tidak ditemukan di build.gradle")
open(bg, "w", encoding="utf-8").write(g)
print("OK versi", version, code)
