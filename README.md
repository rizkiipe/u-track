# U-Track Android (Capacitor + GitHub Actions + Firebase Hosting)

Web app dibundel di dalam APK. Situs **https://laporan-de-uht-62ebd.web.app** ikut mengikuti isi APK: setiap rilis, workflow men-deploy folder `www/` yang sama persis ke Firebase Hosting. Satu rilis = satu versi untuk APK dan situs.

## Isi paket
- `www/` : aplikasi (index.html, oauth-callback.html, ikon, sw.js). Dibundel ke APK dan di-deploy ke Firebase.
- `firebase.json`, `.firebaserc` : Firebase Hosting (hanya folder `www`, URL `/index.html` tetap sama).
- `capacitor.config.json`, `package.json` : konfigurasi Capacitor 8.
- `android-overlay/` + `scripts/patch-android.py` : plugin update APK, ikon, splash, izin kamera, deep link login.
- `.github/workflows/build-apk.yml` : build, tanda tangan, rilis APK, deploy situs.
- `VERSION` : nomor versi rilis. Mengubah isinya (commit ke `main`) otomatis memicu build dan rilis.
- `tools/buat-hash.html` : pembuat hash password / daftar email login.

GitHub Pages TIDAK dipakai (tidak perlu diaktifkan).

## Setup (sekali saja)

1. Buat repo GitHub (public), upload isi paket ini ke branch `main`. Kalau `.github` gagal ter-upload, pakai paket UPLOAD-MUDAH dan rename `dot-github` jadi `.github` (lihat BACA-DULU.txt).
2. **Google Cloud Console → Credentials → OAuth 2.0 Client ID (Web) U-Track**:
   - **Authorized JavaScript origins**: `https://laporan-de-uht-62ebd.web.app` (kemungkinan sudah ada)
   - **Authorized redirect URIs**: `https://laporan-de-uht-62ebd.web.app/oauth-callback.html`  <- penting untuk login Google di APK
3. **Akun layanan Firebase untuk deploy otomatis**:
   - Firebase Console -> Project settings -> Service accounts -> **Generate new private key** (mengunduh file .json).
   - Google Cloud Console -> IAM -> cari akun `firebase-adminsdk-...@laporan-de-uht-62ebd.iam.gserviceaccount.com` -> Edit -> tambahkan peran **Firebase Hosting Admin**.
   - GitHub repo -> Settings -> Secrets and variables -> Actions -> New secret: nama `FIREBASE_SERVICE_ACCOUNT`, isi = seluruh isi file .json tadi. Jangan pernah meng-commit file .json itu.
4. **Actions -> Build & Release APK -> Run workflow**, isi versi `1.0.0`. Run pertama membuat keystore baru dan belum merilis/deploy. Dari run itu: download artifact **keystore-SIMPAN**, lalu buat secret `KEYSTORE_BASE64` (isi KEYSTORE_BASE64.txt) dan `KEYSTORE_PASSWORD` (isi KEYSTORE_PASSWORD.txt).
5. **Run workflow lagi** (versi `1.0.0`). APK terbit di tab **Releases** dan situs Firebase ter-update. Install `U-Track.apk` dari Releases (bukan dari run pertama).

PERHATIAN: deploy mengganti seluruh isi situs Firebase dengan isi `www/`. File lain yang dulu ada di situs itu akan hilang.

## Rilis update

**Cara cepat (otomatis):** edit file `VERSION` di repo (mis. isi jadi `1.4.8`), commit ke `main`. Workflow berjalan sendiri: build, tanda tangan, rilis, deploy situs. Catatan update diambil dari pesan commit. Nomor harus baru dan lebih besar dari rilis terakhir; kalau sudah pernah dirilis atau lebih kecil, workflow berhenti dengan pesan error. Kalau ikut mengubah `www/index.html`, commit di commit yang sama atau lebih dulu, karena build memakai isi `main` terbaru saat berjalan.

**Cara manual (tetap bisa):**
1. Commit perubahan di `www/index.html` seperti biasa.
2. **Actions -> Build & Release APK -> Run workflow** -> isi versi baru (mis. `1.0.1`) dan catatan update.
3. Workflow: mengisi versi, build dan menandatangani APK, merilis di GitHub, men-deploy situs Firebase, lalu menyimpan nomor versi ke repo.
4. Di HP: buka U-Track -> lembar "Update tersedia" -> **Update** -> installer Android -> pasang. Data tetap.
Naikkan nomor versi setiap rilis (1.0.1, 1.0.2, 1.1.0, ...). Nomor harus selalu lebih besar dari sebelumnya.

## Fitur 1.1
- **Batasan akun Google**: daftar `AUTH_GOOGLE_ALLOWED` di `www/index.html` berisi hash email yang boleh masuk lewat tombol Google (sudah diisi 2 email pemilik). Tambah email lain lewat `tools/buat-hash.html` bagian bawah. Login username/password tetap sebagai cadangan.
- **Draf otomatis**: isian Entry disimpan di HP tiap beberapa detik (tanpa foto) dan dipulihkan bila app tertutup (batas waktu dan pilihan halaman kosong: lihat Perubahan 1.4.4). Dihapus setelah berhasil tersimpan di Drive.
- **Antrean offline**: bila Save gagal karena tidak ada koneksi, laporan ditandai "Tertunda" dan dikirim otomatis saat online/app dibuka lagi (maks. 3 percobaan).
- **Sidik jari / wajah** (Pengaturan, ketuk ikon pengguna di pojok atas): dua sakelar terpisah, keduanya mati secara bawaan. **Kunci app** meminta sidik jari/wajah saat app dibuka dan setelah ditinggal 5 menit; **Timpa laporan** memakai sidik jari/wajah (tanpa password) saat laporan yang sama sudah ada.
- **Pengingat shift**: notifikasi harian per shift di Pengaturan; jam bisa diubah (bawaan 13:30, 21:30, 05:30).

## Fitur 1.2

**Login Google tanpa tab Chrome**
App memakai dialog login Google bawaan Android; token diperbarui diam-diam. Syarat satu kali di Google Cloud Console (proyek yang sama dengan Web client):
1. Credentials -> Create credentials -> OAuth client ID -> **Android**.
2. Package name: `com.utrack.app`. SHA-1: ambil dari **Summary** run workflow (bagian "SHA-1 sertifikat"). Simpan.
3. Selesai, kode tidak perlu diubah. Kalau Android client belum ada, app otomatis memakai tab Chrome seperti sebelumnya.
Catatan: app mengikuti satu akun Google per HP. Untuk ganti akun, cabut akses U-Track di pengaturan akun Google HP (Keamanan -> Akses pihak ketiga), lalu login lagi.

**Pencatat error**
Error JavaScript dan crash aplikasi dicatat di HP. Buka Pengaturan (ikon pengguna) -> **Log error** -> **Bagikan log** untuk mengirim ke developer.

**Firebase App Distribution** (opsional, memudahkan rekan menginstal)
1. Firebase Console -> Project settings -> Your apps -> Add app -> Android, package `com.utrack.app`. Salin **App ID** (bentuk `1:123...:android:abc...`).
2. Firebase Console -> App Distribution -> Get started -> Testers & Groups -> buat grup dengan alias `tim` dan tambahkan email rekan.
3. Google Cloud Console -> IAM -> akun `firebase-adminsdk-...` -> tambahkan peran **Firebase App Distribution Admin**.
4. GitHub: Settings -> Secrets and variables -> Actions -> secret `FIREBASE_APP_ID` berisi App ID tadi. (Opsional: variable `FIREBASE_DIST_GROUPS` bila alias grup bukan `tim`.)
Setiap rilis, APK otomatis dikirim ke grup itu. Langkah ini dilewati bila secret `FIREBASE_APP_ID` kosong.

**Dependabot + cek build**
`.github/dependabot.yml` membuat pull request mingguan untuk Capacitor/plugin dan versi GitHub Actions. `.github/workflows/build-check.yml` menjalankan build percobaan di tiap pull request sehingga pembaruan yang merusak ketahuan sebelum digabung. Menggabungkan pull request tidak merilis apa pun; rilis tetap lewat workflow Build & Release.

## Perubahan 1.2.1
- App langsung terbuka tanpa login selama sudah pernah masuk (login tersimpan di HP). Kunci sidik jari hanya aktif bila dinyalakan sendiri di Pengaturan.
- Mengganti **Group** otomatis mengganti operator mengikuti jadwal group baru (tanggal yang sama).
- Lingkaran "AD" diganti ikon pengguna.
- Pengaturan: sakelar baru untuk menimpa laporan dengan sidik jari / wajah saja.

## Perubahan 1.2.2
- Semua kolom tanggal tampil **dd/mm/yyyy** (mis. 24/11/2026) di semua perangkat; isi data tetap yyyy-mm-dd sehingga file Drive tidak berubah.

## Fitur 1.3
- **Jejak audit**: tiap laporan mencatat siapa yang menyimpan (email Google / nama login). Riwayat Laporan menampilkan "oleh ..." dari data Google Drive, dan peringatan sebelum menimpa laporan yang sudah ada menyebut siapa dan kapan terakhir menyimpan.
- **Kirim ke WhatsApp**: tombol langsung di teks laporan, gambar laporan, dan gambar efisiensi (membuka pilihan kontak/grup WhatsApp; gambar ikut terlampir).
- **Foto di draf**: foto DE ikut tersimpan di draf otomatis (foto sudah dikompres otomatis ke 900 px saat dipilih/diambil).
- **Kunci versi paket**: rilis berikutnya membuat `package-lock.json` otomatis dan menyimpannya di repo; build selanjutnya memakai `npm ci` sehingga versi paket selalu sama persis.

## Fitur 1.4
- **Ikon notifikasi**: ikon kecil di bilah status berupa huruf U putih (Android hanya memakai bentuk), ikon besar di dalam notifikasi memakai ikon aplikasi berwarna. Notifikasi lama otomatis dijadwalkan ulang dengan ikon baru saat app dibuka.
- **Antrean offline halaman lain**: selain Filling-DE, simpan **Proses** dan **Rework Tracker** yang gagal karena tidak ada koneksi ditandai "Tertunda" dan dikirim otomatis saat online (maks. 3 percobaan). Sterilizer, Proses, dan Planning sudah menyimpan isian di HP setiap berubah; Rework Tracker kini ikut punya draf (dipulihkan maks. 24 jam, hanya bila ada perubahan yang belum masuk Drive).
- **Pengingat pintar**: notifikasi dijadwalkan untuk 4 hari ke depan dan hanya untuk shift yang laporannya belum tersimpan. Setelah laporan Filling-DE shift itu berhasil tersimpan (dalam 9 jam sebelum jam pengingat), pengingatnya dibatalkan. Jadwal diperbarui setiap app dibuka atau setelah menyimpan laporan.

## Fitur 1.4.3
- **Pintasan ikon app**: tekan lama ikon U-Track untuk langsung ke Filling-DE, Sterilizer, Proses, atau Planning.
- **Pemeriksa akses Drive** (ikon pengguna -> Pengaturan -> Cek akses Drive): menampilkan pemilik dan siapa saja yang punya akses ke folder laporan, Rework Tracker, dan sheet yang dipakai app, dengan peringatan bila ada yang terbuka untuk umum ("siapa saja dengan link").

## Perubahan 1.4.4

**Sinkron Kode Box antar line (produk ke-2, ke-3, dst)**
- PB, tanggal Lot (L-DD.MM.YY), Expire, dan huruf batch hanya disinkronkan antar mesin (line) yang **berbeda** dengan sterilizer sama, SKU sama, **dan urutan produk sama**: produk ke-2 dengan produk ke-2 line lain, ke-3 dengan ke-3, dan seterusnya.
- Produk sebelumnya di mesin yang sama tidak ikut disinkronkan (ganti produk = batch baru). Produk ke-2 juga tidak lagi tertimpa Lot/PB milik produk ke-1 batch lama di line lain.
- Mengganti Tipe Sterilizer di kartu utama kini juga menarik PB dan Lot untuk produk lanjutan di mesin itu.

**Kode Box ikut shift sebelumnya**
- Acuannya adalah **produk terakhir** yang diinput shift sebelumnya di mesin yang sama (produk ke-2/ke-3 bila ada ganti produk), bukan produk ke-1. Kode Box (PB, Lot, Expire, huruf batch) ikut hanya bila SKU produk terakhir itu sama dengan SKU di shift sekarang.
- Tidak ikut bila SKU produk terakhir berbeda, atau produk terakhir sudah ada finish. Bila produk terakhir belum punya Kode Box, pencarian mundur ke shift sebelumnya lagi (maks. 3 shift). Status "Jalan Baru" dan Kode Box yang diketik manual tidak ditimpa.
- **Shift 3 -> Shift 1**: Shift 1 mengambil **Kode Box Jam 00:00** Shift 3 bila SKU sama. Tidak ikut bila ada finish produk di atas jam 00:00 (keterangan/kategori downtime atau Info Start/Finish berjam 00:00-11:59; jam tidak terbaca dianggap di atas 00:00), atau akhir Shift 3 ada kata **"CIP FC"** (downtime terakhir menurut waktu, atau Info Start/Finish), karena produksi sudah berhenti. Finish sebelum jam 00:00 tidak menghalangi.

**Kirim gambar laporan ke WhatsApp**
- Tombol Kirim ke WhatsApp hanya mengirim gambar yang sedang dipilih (tab **Laporan** atau tab **Lampiran foto**), tidak lagi dua-duanya. Teks tombol dan nama file mengikuti pilihan itu (memuat tanggal, shift, lini, dan kelompok DE).
- Resolusi gambar laporan dan lampiran naik dari 2x ke 3x (lebar 3072 px), otomatis turun minimal ke 2x bila gambar sangat panjang agar memori HP aman.
- Catatan: WhatsApp tetap mengompres gambar yang dikirim sebagai foto. Agar benar-benar tanpa kompresi, kirim lewat **📎 -> Dokumen** setelah Unduh .png.

**Draf saat app dibuka lagi**
- Draf yang terakhir diubah **2 jam atau kurang**: muncul pilihan **Lanjutkan draf** atau **Halaman kosong (laporan baru)**. Dialog harus dijawab (tidak bisa ditutup dengan tap di luar) dan menunggu layar kunci tertutup. Memilih halaman kosong menghapus draf itu.
- Draf **lebih dari 2 jam**: langsung terbuka laporan baru dan draf lama dihapus (sebelumnya dipulihkan sampai 14 jam).
- Pengecualian: laporan yang masih **antre terkirim (offline)** dipulihkan otomatis tanpa bertanya selama **6 jam** terakhir, supaya data yang belum terkirim ke Drive tidak hilang.

## Perubahan 1.4.8
Merangkum perubahan setelah 1.4.4 (termasuk 1.4.5 sampai 1.4.7).

**Efisiensi: peringatan selisih total liter**
- Peringatan "Total liter hasil baca beda dengan Total di sheet" kini menyebut selisihnya, arah selisih (hasil baca lebih besar atau lebih kecil dari sheet) beserta dugaan penyebabnya, dan menampilkan sampai 4 tanggal dengan selisih terbesar.
- Bila angka "Liter aktual" berbeda dari hasil baca, peringatan menjelaskan bahwa Liter aktual hanya menjumlah nilai positif, dan menyebut total nilai minus yang ada di sheet.

**Proses -> Planning WIP belum dimasak (terhubung ke sheet Planning)**
- **Weeks jadi dropdown** dari tab-tab Week di sheet Planning (sheet yang sama dengan menu Planning), plus pilihan "Otomatis (nomor week hari ini)". Tombol **Muat dari sheet** memperbarui manual.
- **Baris planning terisi otomatis** saat entry Proses dibuka dan saat week diganti: Produk = kolom E (Product Name), Batch planning = angka setelah garis miring di kolom I (Achivment (batch)), mis. `8.8/9` menjadi 9. Baris dengan batch 0 dilewati. Isian planning manual tidak ditimpa otomatis; aplikasi bertanya dulu bila Anda menekan Muat dari sheet.
- **Kode Masak mengikuti planning, tanpa angka ukuran**: kolom Produk di tiap Masak menyarankan kode dari kolom Code di sheet **tanpa angka** (mis. `CHM`, `PLM`, `UMP`, `BJB`), karena resepnya sama untuk semua ukuran (CHM 200 = CHM 1000). Batch yang dimasak per kode mengurangi baris-baris planning berkode sama (CHM 125, CHM 200, CHM 250, …) secara berurutan sesuai urutan di sheet. Tiap baris punya kolom kecil **Kode Masak** yang bisa diubah manual bila kode di Masak berbeda dengan sheet (mis. CHS untuk CHM).
- **Batch berkurang otomatis oleh Masak**: tiap baris menampilkan "Plan · Dimasak · Sisa" dan berubah langsung saat Masak diisi; sisa 0 tampil "Done". Teks laporan, Total kebutuhan fresh milk, dan dashboard memakai **sisa**.
- **Dihitung selama satu week**: batch yang dimasak dijumlah dari form ini, log di HP ini, dan semua laporan Proses lain di week yang sama yang tersimpan di Drive (termasuk dari HP lain). Bila laporan yang sama ada di HP dan Drive, dipakai angka terbesar (tidak dijumlah dobel). Data Drive disegarkan paling sering sekali per 5 menit, juga saat tanggal/shift/group/week berubah dan setelah laporan tersimpan.
- **Semua proses ikut** (milk, juice, tea, dll), bukan hanya Proses 1, 2, 10, 11. Total Produksi (liter) di teks laporan tetap hanya menghitung proses milk.
- Kode Masak yang tidak cocok dengan planning ditandai peringatan di kartu planning.
- **Dashboard Proses -> kartu "Sisa masakan"**: menampilkan sisa batch yang harus dimasak untuk week planning terpilih, **disatukan per kode tanpa angka ukuran** (CHM 125 + CHM 1000 = CHM). Tiap kode menampilkan bar progres, "dimasak X dari Y batch", dan sisa (atau Done), plus total sisa semua kode. Angka aktual selama satu week dari semua proses (form Entry + input Dashboard + laporan Drive). Tombol **Muat planning & Drive** memperbarui data; kartu juga dimuat otomatis saat Dashboard dibuka (bila sudah login).
- **Batas week diubah menjadi Minggu-Sabtu** (Week 48 2026 = 22-28 Nov). Sebelumnya Sabtu-Jumat, sehingga hari Sabtu terhitung masuk week berikutnya. Berlaku untuk nomor week otomatis di Entry dan untuk penghitungan batch yang sudah dimasak.
- Catatan: laporan shift sebelumnya baru ikut terhitung bila sudah tersimpan di Drive (atau sudah diinput ke Dashboard di HP yang sama). FM/batch (L) tidak terisi otomatis untuk nama produk dari sheet; isi sekali per produk dan akan diingat.

## Perubahan 1.4.12

**Riwayat Laporan (Dashboard Filling-DE): pencarian dan filter**
- **Kolom cari** untuk tanggal, shift, group, no. DE, SKU, lot, PB, dan **kode box** (boleh utuh, mis. `L-261026-42B`, atau sebagian, mis. `PB 01664`, `42B`). Beberapa kata dianggap AND. Penulisan kode box dengan atau tanpa titik sama-sama dikenali.
- **Filter**: bulan, shift, group, dan jenis file (Data .json, Teks .txt, Rekap/lainnya). Semua filter bisa digabung dengan kolom cari; tombol **Reset** membersihkan semuanya.
- **Telusuri kode box**: hasil pencarian menampilkan DE, SKU, dan kode box yang cocok langsung di baris riwayat (maks. 4 baris per file). File .txt ikut muncul lewat file .json pasangannya.
- **Indeks kode box**: isi semua file .json dibaca sekali dari Drive saat pencarian teks (3 huruf atau lebih) pertama kali dipakai, atau lewat tombol **Baca kode box semua riwayat**. Indeks disimpan di HP (maks. 600 file terbaru); berikutnya hanya file baru atau yang berubah yang dibaca ulang.
- **Tandai hasil**: menandai semua hasil filter sekaligus (semua halaman) untuk Kirim Ditandai atau Hapus Ditandai. Password hapus tetap berlaku. Daftar tampil 10 riwayat per tahap.

**Cek konflik kode box saat Simpan ke Drive**
- Sebelum laporan diunggah, kode box (termasuk Kode Box Jam 00:00 dan produk lanjutan) diperiksa:
  - No. Mc di kode box harus sama dengan No. DE-nya.
  - Kunci kode box (tanggal L + No. Mc + huruf batch, mis. `261026-42B`) yang sama di form ini atau di laporan lain di Drive harus punya **PB, Expire, dan SKU yang sama**. Laporan Drive hanya dicek mulai tanggal lot paling awal.
  - Format kode box yang tidak terbaca ikut diperingatkan.
- Bila ada temuan, muncul daftar (maks. 8 baris) dengan pilihan **Tetap simpan** atau batal. Ini peringatan, bukan penolakan, dan tidak memakai password.
- Lanjutan produksi antar shift dengan kode box yang sama tidak dianggap konflik selama PB, Expire, dan SKU sama.
- Bila pemeriksaan gagal bukan karena koneksi, simpan tetap berjalan. Bila offline, laporan tetap masuk antrean "Tertunda" seperti biasa.

## Perubahan 1.4.13

**Mode terang / gelap**
- Pengaturan (ikon pengguna) -> baris **Tampilan** -> dropdown **Mode gelap / Mode terang**. **Mode gelap tetap bawaan** dan tampilannya tidak berubah.
- Mode terang: latar putih kebiruan dengan aksen biru lembut, kartu putih berbayangan biru tipis, header gradasi putih ke biru muda, dan logo U-Track versi biru. Gaya futuristik (garis, pendar, kartu bersudut) tetap dipertahankan.
- Pilihan disimpan per HP dan diterapkan sebelum halaman tampil (tanpa kedip saat app dibuka). Di APK, warna status bar Android dan `theme-color` browser ikut berganti.
- Gambar yang dibuat untuk dibagikan (gambar laporan dan gambar grafik dashboard) tidak ikut berganti tema; hasil kiriman WhatsApp tetap sama.
- Teknis: warna tema dipusatkan di variabel CSS pada `:root` (gelap) dan `html[data-theme="light"]` (terang) di `www/index.html`. Warna baru sebaiknya memakai variabel itu (mis. `var(--panel)`, `var(--text)`, `var(--cyan)`), bukan kode hex langsung.

## Perubahan 1.4.14

**Penyempurnaan tampilan**
- **Teks contoh (placeholder)** di kolom isian, mis. `20 May 2027 L-240726-52A…`, `LASER`, `Contoh: LOT123`, kini sangat dipudarkan (opasitas 20%) dan dicetak miring di kedua mode supaya tidak terbaca seperti isian yang sudah terisi.
- Status bar Android diterapkan ulang beberapa kali saat app dibuka dan saat kembali ke app, supaya ikon jam/baterai terbaca di mode terang.

## Perubahan 1.4.15

**Dashboard Proses: kartu "Sisa masakan" memakai week sendiri**
- Sebelumnya kartu ini mengikuti **tanggal form Entry** (atau week yang dipilih manual di Entry). Bila tanggal form tertinggal di week lama, kartu menampilkan "Planning dari W44" padahal sudah W48.
- Sekarang kartu punya **dropdown Week** sendiri. Bawaannya **Minggu ini** (week berjalan dari tanggal hari ini); week lain dipilih dari daftar tab sheet Planning untuk memantau week sebelumnya. Pilihan ini tidak mengubah form Entry.
- Week dihitung **Minggu sampai Sabtu** (Week 48 2026 = 22-28 Nov). Judul kartu menampilkan rentang tanggalnya.
- Entry yang dihitung "dimasak" hanya proses **ber-tanggal di dalam week terpilih**: laporan di Drive, log "Input ke Dashboard" di perangkat, dan form Entry bila tanggalnya di week itu. Entry di luar rentang tidak ikut dihitung.
- Planning (batch per produk) dimuat dari tab week terpilih (mis. `W48`) di sheet Planning. Cache disimpan di HP; tombol **Muat planning & Drive** memuat ulang.
- Perbaikan: tombol **Muat planning & Drive** sebelumnya tidak terdaftar sehingga tidak bereaksi saat ditekan.

## Perubahan 1.4.16

**Perbaikan tombol "Muat dari sheet" dan dropdown Weeks (Entry Proses, kartu Planning WIP)**
- Tombol **Muat dari sheet** tidak terdaftar di `window`, sehingga ditekan pun tidak ada reaksi (error `pmLoadPlanFromSheet is not defined`). Sudah terdaftar.
- Dropdown **Weeks (pilih dari sheet Planning)** juga tidak terdaftar (`pmPickWk`), jadi memilih week tidak memuat planning. Sudah diperbaiki.
- Klik pertama setelah app dibuka sebelumnya hanya memuat daftar tab lalu berhenti dengan pesan "Planning dari W48 (tekan Muat dari sheet untuk memperbarui)" karena dianggap pemuatan otomatis. Kini klik tombol selalu **mengambil ulang daftar tab dan isi planning** dari sheet (termasuk tab week baru), lalu memuat ulang laporan Drive untuk perhitungan "Dimasak".
- Ada pesan status saat memuat; bila pemuatan sebelumnya masih berjalan, muncul info "Sedang memuat…" (tidak diam lagi).
- Catatan teknis: handler yang dipanggil lewat atribut `onclick` HTML wajib didaftarkan di `Object.assign(window, {...})` pada `www/index.html` karena script berjenis module.

## Perubahan 1.4.17

**Halaman Tentang**
- Pengaturan (ikon pengguna) -> tombol **Tentang & riwayat**: menampilkan versi terpasang (APK atau Web) dan **riwayat perubahan** semua versi. Versi terbaru terbuka, versi lama bisa dibuka satu per satu, dan versi yang sedang terpasang diberi tanda "terpasang".
- Isinya diambil otomatis dari bagian `## Perubahan x.y.z` di README ini oleh `scripts/inject-changelog.mjs`, jadi cukup menulis README (tidak ada catatan ganda untuk dirawat). Skrip itu dijalankan workflow saat rilis.
- Latar gelap jendela Pengaturan/Tentang kini mengikuti mode terang/gelap.

**Pengecekan otomatis sebelum rilis (mencegah tombol mati dan salah hitung)**
- `node scripts/check-handlers.mjs www/index.html`: memeriksa sintaks semua script dan memastikan setiap fungsi yang dipanggil tombol (`onclick`, `onchange`, dst., termasuk yang dilewatkan sebagai string seperti `pmBt('Label', 'fungsi()')`) sudah terdaftar di `Object.assign(window, {...})`. Bug tombol "Muat dari sheet", dropdown Weeks, dan "Muat planning & Drive" sebelumnya akan tertangkap di sini.
- `node --test tests/logic.test.mjs`: 14 tes logika murni yang mengambil fungsi langsung dari `www/index.html`: week Minggu-Sabtu (termasuk pergantian tahun dan 53 week 2026), nama tab planning, batch planning, kode produk, hitung sisa masakan (hanya entry dalam rentang week), dan parser kode box (lot, Mc, PB, expire). Bila file ada di lokasi lain, set `APP_HTML=path/index.html`.
- Keduanya tanpa dependensi (hanya Node 22) dan dijalankan workflow sebelum build APK; bila gagal, rilis berhenti.

## Perubahan 1.4.18

**Sheet Planning per tahun (siap 2027)**
- Pengaturan kini punya baris **Sheet Planning 2027** (tahun depan): tempel link atau ID Google Sheet-nya, tersimpan di HP itu. Tidak perlu menunggu update app. Bila sheet tahun berjalan belum ada di kode, barisnya juga muncul.
- Planning di Entry dan Dashboard Proses memakai sheet **tahun dari week-nya** (pergantian tahun diatur: Minggu 3 Jan 2027 = Week 1 tahun 2027, sedangkan Week 53 2026 tetap di sheet 2026). Halaman Planning memilih tahun berjalan otomatis.
- **Pengingat** mulai 15 Nov bila sheet tahun depan belum diisi (sekali per hari). Master SKU dan Cek akses Drive ikut memakai sheet tahun berjalan / semua tahun yang ada.
- Bila sheet tahun itu belum diisi, pesan error menyebut tahunnya dan menunjuk ke Pengaturan.

**Tanggal form Entry Proses dan week aktif**
- Di bawah kolom Tanggal ada **chip Week aktif** (mis. "Week 48 · 22 Nov – 28 Nov"). Bila tanggal bukan hari ini muncul tanda "bukan hari ini" dan tombol **Pakai hari ini**.
- Sekali per sesi, saat tab Entry Proses dibuka dan tanggal draft tertinggal, muncul pertanyaan **Pakai tanggal hari ini?** (isi draft tetap dipertahankan).
- Mengganti tanggal ke week lain kini ikut **memuat ulang planning** week itu (sebelumnya planning week lama tetap terpakai).

**Status muat yang jelas**
- Dashboard Proses menampilkan "Terakhir dimuat 14:23 (planning) · 14:23 (Drive)". Bila gagal memperbarui, data lama tetap tampil dengan peringatan dan **penyebab yang bisa dibaca**: tidak ada koneksi, sesi Google habis, tidak punya akses, sheet/tab tidak ditemukan, kuota penuh. Data lebih dari 6 jam diberi tanda "data lama".
- Form Entry menampilkan waktu muat laporan Drive dan penyebab bila gagal. Error HTTP dari Google kini menyertakan kode status (dipakai untuk penyebab di atas).

**Validasi planning saat simpan laporan Proses**
- Sebelum diunggah, laporan dicek terhadap planning week-nya (dengan data Drive terbaru): **Kode Masak yang tidak ada di planning**, **total dimasak melebihi plan** (selisih batch), dan **aktivitas Masak tanpa nama produk**. Temuan tampil sebagai daftar dengan pilihan **Tetap simpan** atau batal; tidak memakai password. Bila planning belum dimuat, pengecekan dilewati.

**Satu pembaca data Drive**
- Indeks kode box Filling-DE dan cache laporan Proses per week kini memakai **satu pembaca bersama** (`djRead`): 4 unduhan paralel, cache per file (id + waktu ubah) di HP, hanya file baru/berubah yang diunduh, gangguan koneksi dibedakan dari file rusak. Indeks kode box lama dibersihkan dan dibangun ulang otomatis sekali.

**Pengecekan otomatis bertambah**
- `scripts/check-handlers.mjs` kini juga menandai **fungsi yang dipanggil tetapi tidak ada definisinya** (mis. terhapus saat kode ditulis ulang).
- `tests/logic.test.mjs`: 24 tes (tahun-week dan Week 53/1, pemilihan tanggal per week-year, ID sheet dari link, penyebab gagal, temuan planning, dan pembaca Drive bersama).

## Perubahan 1.4.19

**Melihat isi Sheet Planning 2027 setelah link disimpan**
- Setelah link disimpan di Pengaturan, pilihan **2027** langsung muncul di dropdown **Tahun** halaman Planning (sebelumnya baru muncul setelah app dibuka ulang), dan app menawarkan **Buka Planning 2027 sekarang?**.
- Cara manual: tab **Planning** -> dropdown **Tahun** -> **2027** -> pilih tab week -> **Muat Planning**. Tautan "buka sheet" di halaman itu ikut menunjuk ke sheet tahun yang dipilih.
- Bila sheet 2027 belum punya tab week (W1, W2, …), daftar tab kosong sampai tab tersebut dibuat di sheet.

**Pengaturan: dropdown tahun Sheet Planning**
- Baris **Sheet Planning** di Pengaturan kini berupa **dropdown tahun** yang berisi semua tahun yang sudah ada (bertanda ✓) plus tahun berjalan dan tahun depan (bertanda "belum diisi"). Pilih tahun, lalu tempel link/ID di kolom **Link / ID sheet** untuk **menambah atau mengganti** sheet tahun itu.
- Pilihan **+ Tambah tahun lain...** untuk tahun di luar daftar (mis. 2028).
- Info di bawah judul menunjukkan 6 karakter terakhir ID dan asalnya: *bawaan app*, *diubah dari bawaan*, atau *ditambah manual*. Tombol **Buka di Planning** langsung membuka halaman Planning di tahun itu.
- Tombol **Kembalikan bawaan** (tahun bawaan yang sudah diganti) atau **Hapus tahun ini** (tahun tambahan). Pilihan pengguna kini boleh **menimpa** sheet bawaan dan hanya berlaku di HP itu.
- Mengganti atau menghapus sheet membuang cache daftar tab dan planning tahun itu, jadi Entry/Dashboard Proses langsung membaca sheet yang baru.

## Perubahan 1.5.0

**Pilihan warna aksen untuk Mode terang**
- Pengaturan -> **Tampilan** -> **Warna aksen mode terang**: 12 warna: **Biru** (bawaan, seperti sebelumnya), **Kuning**, **Merah**, **Merah muda**, **Hijau**, **Ungu**, **Tosca**, **Jingga**, **Soft orange** (apricot lembut), **Burgundy** (merah anggur), **Glacier** (biru es pucat), dan **Abu-abu**. Pilihan langsung berlaku dan diingat di HP itu.
- Satu warna mengubah seluruh suasana: latar halaman, kartu, header, tombol utama, tab, bayangan, logo U-Track, serta warna status bar Android dan `theme-color` browser. Mode gelap tidak berubah.
- Semua palet dicek kontrasnya (teks utama, teks redup, teks di atas tombol berwarna) lewat tes otomatis, supaya tetap terbaca. Warna aksen kuning, jingga, dan soft orange dibuat sedikit lebih tua dari warna contohnya agar teks tetap jelas.
- Teknis: tiap aksen adalah satu blok `html[data-theme="light"][data-accent="..."]` di CSS dan satu entri `ACCENTS` di JS. Warna lain cukup menambah keduanya; tes memastikan daftar JS dan CSS selalu sama.

**Pengaturan dirapikan menjadi halaman sendiri**
- Ikon pengguna kini membuka **halaman Pengaturan** (bukan jendela kecil) dengan tombol **Kembali** dan 4 tab (bisa digeser):
  - **Tampilan**: tema gelap/terang dan warna aksen.
  - **Database**: Sheet Planning per tahun (tambah/ganti/kembalikan), token skrip DSP, info cache di HP, tombol **Cek akses Drive** dan **Bersihkan cache** (indeks kode box, laporan Proses per week, planning; draft laporan tidak terhapus).
  - **Notifikasi**: pengingat simpan laporan per shift (APK) dan pengingat Sheet Planning tahun depan (bisa dimatikan).
  - **Lainnya**: keamanan sidik jari/wajah (APK) serta Cek update, Log error, dan Tentang & riwayat.
- Semua pengaturan lama tetap ada; hanya dikelompokkan ulang. Pengaturan khusus APK tampil dengan catatan bila dibuka di web.

## Perubahan 1.5.1

**Ikon Pengaturan bergaya futuristik**
- Ikon emoji (palet, kotak arsip, lonceng, roda gigi, dll.) di tab dan judul kartu halaman Pengaturan diganti **ikon garis SVG** bergaya sama dengan ikon tab di halaman lain (garis tipis, ujung bulat): kontras setengah-lingkaran untuk Tampilan, kubus heksagonal untuk Warna aksen, tumpukan data untuk Database, lonceng dengan sinyal untuk Notifikasi, roda gigi bercincin untuk Lainnya, serta ikon tabel, node terhubung, chip, jam, perisai, dan info pada kartu.
- Warnanya mengikuti tema dan warna aksen yang dipilih (di judul kartu memakai warna aksen), dan tajam di semua ukuran layar.

**Dashboard mode terang tidak lagi mencolok**
- Di mode terang, dashboard (Planning, Filling-DE, Sterilizer, Proses, Rework) sebelumnya memakai warna neon (cyan, hijau, kuning, ungu) yang dirancang untuk latar gelap, sehingga angka pucat dan sulit dibaca. Kini semuanya **mengikuti warna aksen yang dipilih**: cincin pencapaian, kartu angka (Planning, Actual, Sisa), kartu kategori (Milk, Jus, Tea, Health), chip, tab, garis dan siku kartu, serta judul tabel.
- Angka dan persentase memakai warna aksen yang lebih tua dengan teks gelap (kontras jelas), **tanpa efek pendar**. Bar progres memakai aksen; bar berstatus tetap hijau/kuning/merah tetapi datar dan lembut.
- Mode gelap tidak berubah sama sekali.


## Perubahan 1.5.7

**Perbaikan Cek kode box (peringatan "bentrok" saat Save ke Drive)**
- Sebelumnya, bila satu mesin DE ganti produk (produk ke-2 / ke-3) dengan kode lot yang sama tetapi PB dan SKU baru, pemeriksa menandainya "bentrok" dengan produk sebelumnya di form dan dengan laporan shift sebelumnya di Drive. Contoh: DE 52, 53, 45 dengan BLM 200 PB 2260 lalu CHM 200 PB 2261 menghasilkan 9 temuan palsu.
- Sekarang bentrok lot / PB / SKU / Expire hanya dihitung untuk **produk TERAKHIR** tiap mesin DE (produk ke-2 atau ke-3 bila ada ganti produk), baik di form maupun di laporan Drive. Urutannya sama dengan pencarian Kode Box shift sebelumnya: `fillOrder` lalu urutan input.
- **PB dan SKU yang sama-sama berbeda** pada lot yang sama dianggap ganti produk, bukan bentrok. Tetap diperingatkan: PB sama tetapi SKU beda, SKU sama tetapi PB beda, atau Expire beda.
- Pemeriksaan format kode box (`L-ddmmyy-Mc`) dan kesesuaian No. Mc dengan No. DE tetap dilakukan untuk **semua** produk, termasuk produk pertama.
- Teknis: `boxRows(entries, src, lastOnly)` dan `findBoxConflicts` di `www/index.html`.

**Unduh langsung tersimpan di HP (tanpa menu bagikan)**
- Di APK, semua tombol **Unduh** (gambar laporan dan lampiran .png, gambar efisiensi, .txt, .json, Excel rekap, .html interaktif, log) sebelumnya membuka menu bagikan Android sehingga tidak praktis. Kini file **langsung tersimpan** dan muncul pesan "✓ Tersimpan: ...".
- **Gambar .png** masuk ke **Galeri** (folder `Pictures/U-Track`), jadi langsung bisa dipilih saat kirim lewat WhatsApp. **File lain** masuk ke folder `Download/U-Track`. Nama file sama seperti sebelumnya.
- Resolusi gambar tidak berubah dan tidak dikompres saat disimpan (laporan Filling-DE lebar 3072 px, lihat 1.4.4). Catatan: WhatsApp tetap mengompres gambar yang dikirim sebagai foto; agar tanpa kompresi, kirim lewat **📎 -> Dokumen**.
- Tombol **Kirim ke WhatsApp** tidak berubah.
- Cadangan bertingkat bila penyimpanan langsung gagal (mis. APK lama atau izin ditolak): `Dokumen/U-Track`, lalu menu bagikan Android seperti sebelumnya.
- Teknis: `scripts/patch-android.py` menyisipkan fungsi `saveToGallery` (MediaStore, tanpa izin tambahan di Android 10 ke atas) ke `ApkUpdaterPlugin.java` saat build, dan menambah izin `WRITE_EXTERNAL_STORAGE` hanya untuk Android 9 ke bawah (`maxSdkVersion=28`). Bila struktur file plugin tidak dikenali, skrip hanya menulis peringatan dan build tetap jalan. Di `www/index.html`, fungsi `nativeSaveBlobUrl` memanggil `saveToGallery` lebih dulu. Cek log patch: harus ada tulisan "saveToGallery disisipkan".

**Daily Planning (submenu baru di Planning)**
- Tab **Planning -> Daily Planning** memuat file Excel **Daily planning Week NN** lewat tombol **⬆ Import Excel** (sheet `DIALY PLANNING`, `rule`, dan `est fresmilk`). Isinya dibaca di HP dan disimpan di HP itu (maks. 6 week, bisa dipilih lewat dropdown **Week tersimpan**); file Excel tidak diubah dan tidak diunggah. Mengimpor week yang sama meminta konfirmasi timpa.
- **Rencana harian**: pilih hari (Min-Sab) untuk melihat rencana per sterilizer: SKU, volume, shift mulai, FM beserta status per shift dari sheet `rule` (jalan / FW / TPMS / CBMS / OFF / INV), dan bar pemakaian kapasitas.
- **Isi Entry Filling-DE**: pilih shift lalu tekan tombolnya; tanggal dan shift form Entry ikut diubah, mesin DE yang jalan di shift itu ditambahkan, dan **SKU diisi otomatis** bila cocok dengan master SKU mesin itu (nama seperti `PLM 1000 (H)`, `TKT 500 CB8`, atau `SAS` dicocokkan ke `PLM 1000`, `TKT 500`, `SAS 250`). SKU yang sudah terisi tidak ditimpa, SKU yang tidak cocok dilewati dan disebutkan.
- **Plan vs Aktual**: tombol **Muat aktual DSP** mengambil liter per FM dari sheet DSP (sumber yang sama dengan Efisiensi Mesin), lalu menampilkan per sterilizer: rencana, aktual, persen, selisih, dan aktual per shift. Ada ringkasan week sampai hari ini dan peringatan bila ada aktual di FM yang tidak ada di rencana. Bulan DSP yang belum terdaftar diminta dibuka lewat Efisiensi Mesin dulu.
- **Cek rencana**: pemeriksa otomatis: baris tanpa filler (FM kosong), FM berstatus tidak jalan yang tetap dihitung di kapasitas, rencana melebihi kapasitas (kecepatan FM x jam jalan menurut `rule` x efisiensi dari sel Z2), nomor AT beda antar sheet atau antar baris, FM yang sterilizernya beda dengan peta app, SKU yang tidak dikenal master app, dan sel error (`#REF!`, `#N/A`). Temuan diurutkan serius, perlu dicek, info.
- **Ganti produk & CIP**: produk per shift (dari kolom shift mulai), tanda **ganti produk** di dalam hari, dan **Lanjut** bila SKU sama dengan produk terakhir kemarin di sterilizer itu (Kode Box ikut). Tiap FM menampilkan status per shift dan jam jalan beruntun; acuan jam diambil dari baris `Running hour / Cycle` di `rule` dan hanya ditampilkan, tanpa peringatan, karena arti pastinya belum dikonfirmasi.
- **Fresh milk**: kebutuhan fresh milk per hari dari sheet `est fresmilk`, per kode masak dan per SKU, plus grafik batang satu week dan tombol ke Proses. Ini estimasi; jumlah batch tetap mengikuti kartu Sisa masakan di Proses.
- **Kirim ke WhatsApp**: ringkasan rencana **hari ini**, **besok**, atau hari terpilih (per sterilizer, shift mulai, peringatan FM, dan daftar ganti produk), serta tombol **Salin teks**.
- Teknis: semua fungsi berawalan `dp` di `www/index.html` (parser `dpParse`, pemeriksa `dpCheck`, tampilan `dpView*`), data di localStorage `utrack_dp_plans`. Tidak ada perubahan Java. Pembacaan Excel memakai ExcelJS yang sudah dipakai fitur lain (perlu internet saat pertama dimuat).

**Dashboard Filling-DE: Perbandingan Shift**
- Tab **Filling-DE -> Dashboard** punya kartu baru **Perbandingan Shift**: shift yang sedang berjalan (dibaca dari form Entry) dibandingkan dengan **2 shift sebelumnya** dari laporan yang sudah tersimpan di Drive. Urutan shift mengikuti aturan yang sama dengan pencarian Kode Box (Shift 1 mundur ke Shift 3 hari sebelumnya).
- Isi kartu: tabel DE aktif, DE idle, jumlah produk, ganti produk, kejadian downtime, menit downtime, dan rata-rata downtime per DE, dengan **panah selisih** shift berjalan terhadap shift sebelumnya (downtime naik = merah). Di bawahnya ada **downtime per kategori** (batang perbandingan) dan daftar **per mesin DE** (produk dan menit downtime tiap shift, mesin idle diberi tanda IDLE).
- Daftar **Per mesin DE** juga memuat **SKU, Exp, Kode Box (Lot) dan PB** tiap mesin di tiap shift (termasuk kode Jam 00:00 di Shift 3). Tanda **↪ hijau** berarti Lot/PB sama dengan shift sebelumnya di mesin itu (lanjut); bila berbeda, tanpa tanda.
- Pemuatan: otomatis saat tab Dashboard dibuka bila sudah login Google (tidak otomatis saat berpindah tab dengan geser, supaya popup login tidak diblokir), atau lewat tombol **Muat 2 shift sebelumnya / Muat ulang**. Bila satu shift punya beberapa file laporan, tiap mesin DE diambil dari laporan terbaru yang memuatnya. Shift yang belum punya laporan di Drive ditandai peringatan dan kolomnya diberi tanda "-".
- Daftar **Per mesin DE** tetap terbuka saat dashboard menyegarkan data (kartu tidak digambar ulang bila isinya sama, dan status buka/tutup diingat).
- Teknis: fungsi berawalan `cmp` di `www/index.html` (`cmpStats`, `cmpMerge`, `cmpLoad`, `cmpRender`); data dibaca lewat `loadReportsForDate` yang sama dengan pencarian Kode Box (cache 60 detik). Tidak ada perubahan Java.

## Perubahan 1.5.12

**Perbaikan Dashboard Rework/Repair yang tidak muncul (Planning -> Rework Robot)**
- Dashboard Rework/Repair (ringkasan, chip bulan, grafik alasan/mesin/SKU, dan daftar laporan selesai) tidak tampil di bawah tombol "Add to Worksheet". Hanya chip lompat cepat ("Alasan Ditahan", "Per Mesin DE", "SKU Terbanyak") yang terlihat, tanpa isi.
- Penyebabnya salah ketik di CSS: selector `#rwDash` tertulis tanpa `.de-card` di lima aturan gaya futuristik (gradient kartu, garis `::before`, dan warna border `.lancar`, `.progress`, `.belum`). Akibatnya seluruh wadah dashboard ikut menerima gaya garis hiasan `position:absolute; height:1px; overflow:hidden`, sehingga tingginya menjadi 1 piksel dan semua isinya terpotong.
- Perbaikan: `#rwDash` yang berdiri sendiri dihapus dari kelima aturan itu. Gaya kartu tetap berlaku lewat `#rwDash .de-card` yang sudah ada di tiap aturan, jadi tampilan kartu di dalam dashboard tidak berubah.
- Cara memakai: buka Planning -> Rework Robot, tekan **Muat Laporan**. Data diambil dari `Laporan-Rework-Selesai-<tahun>.xlsx` di Drive, jadi dashboard baru terisi setelah dimuat.
- Teknis: hanya perubahan CSS di `www/index.html`, tanpa perubahan Java maupun logika JS.

## Perubahan 1.5.13

**Perbaikan scroll recovery yg jika pindah halaman akan kembali ke atas sudah diperbaiki di update ini**

## Perubahan 1.5.14

**Efisiensi Mesin: data tersimpan di HP, tidak muat ulang tiap app dibuka**
- Sebelumnya data Efisiensi Mesin hanya ada di memori, sehingga setiap APK dibuka, menu Efisiensi memuat ulang dari Google Sheet DSP (termasuk mencari file bulan di Drive dan meminta login Google). Kini hasil muat disimpan per bulan di HP (maks. 3 bulan terakhir).
- Saat menu dibuka, data tersimpan langsung tampil. Muat ulang otomatis hanya bila data lebih tua dari 10 menit; selama memperbarui, data lama tetap terlihat, dan bila gagal (offline atau sesi Google habis) data lama tidak hilang. Tombol **Muat Ulang** tetap memaksa ambil data baru.
- Pilihan tampilan ikut diingat: bulan, rentang tanggal, filter shift, dan urutan sterilizer. Daftar bulan DSP yang pernah ditemukan juga diingat, jadi bulan terbaru langsung muncul di dropdown.
- Berpindah bulan memakai cache bulan itu bila ada dan masih segar.
- Teknis: kunci localStorage `eff_cache_v1`, `eff_files`, `eff_view`; fungsi `effCacheSave`, `effCacheLoad`, `effFitRange`, `effRestore`. Hanya perubahan di `www/index.html`, tanpa perubahan Java.

## Perubahan 1.5.15

**Daily Planning dan Perbandingan Shift: data tersimpan di HP, tidak muat ulang tiap app dibuka**
- Sebelumnya hasil **Muat aktual DSP** (Plan vs Aktual) hanya ada di memori dan hilang setiap app ditutup. Impor Excel baru juga ikut mengosongkannya. Kini aktual per bulan disimpan di HP (maks. 3 bulan) dan langsung tampil saat tab dibuka.
- Pembaruan hanya bila perlu: app membaca waktu terakhir file DSP diubah di Drive dan hanya mengunduh bila file berubah. Pengecekan otomatis berjalan bila sudah login Google dan data berumur lebih dari 10 menit; bulan lampau yang sudah final tidak dicek lagi. Tombol **Periksa pembaruan DSP** tetap ada. Bila gagal (offline atau sesi Google habis), data tersimpan tetap tampil.
- Kartu **Perbandingan Shift** (Dashboard Filling-DE) juga tersimpan di HP (tanpa foto) dan baru diperbarui otomatis bila lebih dari 30 menit.
- **Bersihkan cache** di Pengaturan kini juga menghapus cache Daily Planning, Perbandingan Shift, dan Efisiensi Mesin.

**Pembersihan kode mati**
- Dihapus elemen dan gaya `#modalBg`, `#imageModalBg`, `#historyModal` yang selalu disembunyikan CSS, beserta fungsi `generateReport`, `closeModal`, `closeImageModal`. Tidak ada perubahan tampilan.
- Teknis: kunci localStorage `utrack_dp_act`, `utrack_cmp`; fungsi `dpActSave`, `dpActStale`, `dpActAuto`, `cmpPersist`, `cmpRestore`. Tanpa perubahan Java.

## Perubahan 1.5.16

**Analisis downtime lanjutan (Filling-DE → Database → Rekap Downtime Detail)**
- Bagian baru **Analisis lanjutan downtime** di bawah rekap: ringkasan kejadian, MTTR, MTBF, dan availability, plus temuan otomatis (penyumbang 80%, mesin dengan MTBF terendah, masalah berulang terbesar).
- **Pareto** per kategori dan per keterangan (10 teratas); batang merah menandai penyumbang sampai 80% total.
- **MTBF · MTTR · Availability per mesin**. MTBF = jam produktif (Eff Hr − Unplanned) ÷ jumlah kejadian; MTTR = rata-rata lama tiap kejadian.
- **Pola waktu** (per shift dan menurut jam mulai), **masalah berulang** (mesin + keterangan sama, minimal 2x), dan **5 kejadian terpanjang**.
- Hanya downtime unplanned, mengikuti periode dan filter mesin yang dipilih. Downtime yang melewati 00.00 dihitung satu kejadian.
- **Unduh Excel** menambah sheet Pareto Kategori, Pareto Keterangan, dan MTBF-MTTR.

**Draf otomatis lebih ringan**
- Draf Entry Filling-DE kini disimpan 2 detik setelah ada perubahan, bukan tiap 4 detik, dan tetap disimpan saat app ke latar belakang atau ditutup.
- Foto draf disimpan terpisah di IndexedDB (hanya saat foto berubah), sehingga draf teks kecil dan tidak menahan layar. Foto tetap ikut pulih saat draf dibuka lagi.

**Perbaikan struktur halaman**
- Dihapus elemen `pg-plan` ganda yang bersarang di halaman Planning. Ditambah `scripts/check-ids.mjs` untuk mendeteksi id ganda.
- Teknis: fungsi `dtAnalyze`, `dtAnalysisHtml`, `draftPhotosSync`, `draftHydrate`, `draftDirty`; database IndexedDB `utrack_draft`. Tanpa perubahan Java.

## Perubahan 1.5.17

**Pustaka dari CDN diganti file lokal (jalan offline, lebih cepat)**
- ExcelJS, font (Big Shoulders Display, IBM Plex Sans/Mono, Nunito, Caveat), dan mesin OCR Tesseract beserta data bahasa kini dimuat dari folder `www/vendor/` yang ikut masuk ke APK. Fitur Impor dari Foto Tabel PB (OCR), unduh Excel, dan tampilan font tidak lagi bergantung internet.
- Bila file lokal tidak ada atau gagal dimuat, app otomatis memakai CDN seperti sebelumnya (OCR lokal diberi batas 40 detik sebelum pindah ke CDN).
- ExcelJS dimuat dengan `defer` sehingga tidak menahan tampilan awal.
- Di APK, skrip Google Sign-In versi web tidak dimuat lagi, dan pengulangan `initDrive` tiap 0,3 detik dihentikan (login Google di APK memakai plugin native).
- File dibuat oleh `scripts/vendor-libs.mjs` lewat workflow `vendor-libs.yml` (Actions → Unduh pustaka offline). Daftar versi di `www/vendor/VERSIONS.txt`.

**Pengamat DOM lebih hemat (kotak angka dashboard)**
- Sebelumnya pas-angka (`fxFitInit`) mengamati seluruh halaman dan mengukur ulang semua kotak angka pada hampir setiap perubahan tampilan, dengan baca-tulis layout bergantian. Kini hanya wadah dashboard yang diamati, hanya angka yang teks atau lebarnya berubah yang diukur ulang, dan fase baca dan tulis dipisah. Pengukuran diulang saat font selesai dimuat.
- Teknis: tanpa perubahan Java.

## Perubahan 1.5.18

**Rekap downtime memakai cache (harian / mingguan / bulanan)**
- Sebelumnya setiap tekan **Tampilkan Rekap**, **Rekap Mingguan**, atau **Rekap Bulanan**, seluruh file laporan di Drive diunduh ulang. Kini isi tiap laporan disimpan di HP (dipadatkan, tanpa foto, maks. 200 laporan terbaru) dan hanya diunduh bila file baru atau berubah (id + waktu ubah). Daftar file di Drive tetap diambil segar setiap kali, jadi laporan yang baru disimpan atau ditimpa selalu ikut.
- Pemanggilan pertama mengunduh semua (paralel hingga 8 file); berikutnya hanya file baru atau berubah. Status rekap menampilkan jumlah laporan dari cache dan yang baru diunduh.
- Hasil hitungan tidak berubah (rekap Excel, diagram, tabel, performance mesin, aturan Shift 3, dan pemisahan Planned/Unplanned memakai logika yang sama).
- **Pembaca data Drive bersama**: galat sementara dari Google (429 atau 5xx) tidak lagi disimpan sebagai "bukan laporan"; proses berhenti dan bisa diulang tanpa melewatkan laporan. Berlaku juga untuk indeks kode box Riwayat dan cache laporan Proses.
- **Bersihkan cache** di Pengaturan ikut menghapus cache rekap, dan jumlah file tampil di info cache.
- Teknis: namespace cache `rc` (localStorage `dj_rc`); fungsi `rcFetchRange`, `rcCompact`. Tanpa perubahan Java.

## Perubahan 1.5.19

**Kartu Material Akhir Shift di Laporan Filling-DE**
- Kartu baru di Filling-DE → Laporan berisi stok material akhir shift per mesin (Straw atau Cap untuk DE 54/56/58, Karton, beserta lot) yang diambil dari isian Stok Material Akhir Shift di Entry, siap **Salin Semua**, **WhatsApp**, atau **Salin per mesin**.
- Mengikuti pilihan line (Tetra Pak / Combibloc / Keduanya). Format **Rinci** (2 baris per mesin) atau **Ringkas** (1 baris per mesin), pilihan diingat.
- Mesin yang stoknya belum diisi diberi peringatan; mesin yang diinput dua kali (ganti produk) digabung seperti di laporan dan memakai stok input terakhir.
- Teknis: `renderMaterialAkhir`, `matText`, `matBlock`; localStorage `utrack_mat_fmt`. Tanpa perubahan Java.

## Perubahan 1.5.20

**Material Akhir Shift dikelompokkan per SKU**
- Kartu Material Akhir Shift (Filling-DE → Laporan) kini dikelompokkan di tiap line per **SKU** (urut A–Z, lalu nomor DE) dan secara bawaan hanya menampilkan **DE yang jalan** (bukan idle, status bukan Belum jalan). Tombol **Semua mesin** menampilkan sisanya; jumlah mesin yang disembunyikan ditulis di bawah kartu.
- Mesin yang ganti produk (A → B) dikelompokkan di produk terakhir, dan tetap menampilkan "(A → B)".
- Daftar Salin per mesin mengikuti urutan yang sama; pilihan format dan cakupan mesin diingat.
- Teknis: `matSetScope`, `matSkuOf`, `matRunning`; localStorage `utrack_mat_scope`. Tanpa perubahan Java.

## Perubahan 1.5.21

**Urutan mesin di Perbandingan Shift**
- Tabel **Per mesin DE** di Dashboard Filling-DE → Perbandingan Shift kini berurutan sesuai urutan kebiasaan (52, 35, 39, 53, 45, 38, 55, 11, 13, 15, 44, …, mengikuti daftar `DE_NUMBERS`), bukan urut angka. Nomor DE di luar daftar ditaruh di akhir.
- Teknis: hanya perubahan urutan di `cmpRender`. Tanpa perubahan Java.

## Perubahan 1.5.22

**Laporan Filling (FM)**
- Filling-DE → Laporan punya pilihan jenis laporan: **Laporan DE** (bawaan) dan **Laporan Filling (FM)**. Mode FM berlaku untuk teks, gambar, tombol salin per kelompok, nama file unduhan, dan kartu Material Akhir Shift.
- Di mode FM kata **DE diganti FM** (judul, label mesin, nama grup, "FM 1 & FM 2"), kolom **operator dikosongkan** (`Opr :`; mesin 54/56/58 `Opr Box : / Cap :`) karena operator yang diinput di Entry adalah operator DE, dan **huruf tebal di baris downtime** berlaku untuk semua kategori **kecuali BM, RM, SM** (di mode DE tetap AM, BM, SM, CP).
- Isian bebas (Info Khusus, Catatan, Info Start/Finish) tidak diubah. Pilihan jenis laporan tidak disimpan (kembali ke Laporan DE saat app dibuka), dan file .txt/.json yang disimpan ke Drive selalu berformat DE.
- Teknis: `reportKind`, `setLaporanKind`, `FM_NOBOLD_CODES`; parameter baru `kind` di `buildReportText`. Tanpa perubahan Java.

## Perubahan 1.5.24

**Cek sebelum simpan (Filling-DE)**
- Sebelum diunggah ke Drive, isian diperiksa otomatis: downtime tumpang tindih, di luar jam shift, total melebihi 480 menit, durasi tidak cocok dengan jam, baris tanpa keterangan atau jam; SKU, Kode Box, operator, stok material akhir shift, dan pengawas yang kosong; serta catatan bila CIP melewati jatah 300 menit.
- Berupa peringatan (tidak memblokir) dengan pilihan **Perbaiki dulu** atau **Tetap simpan** dan tombol **Ke DE xx**. Temuan yang sudah diterima tidak ditanyakan lagi di sesi yang sama. Pengiriman otomatis dari antrean offline tidak memunculkan dialog.
- Tombol **✔ Cek laporan sebelum simpan** di Entry memeriksa kapan saja tanpa menyimpan.
- Teknis: `preSaveIssues`, `confirmPreSave`, `runPreSaveCheck`. Tanpa perubahan Java.

## Perubahan 1.5.25

**Roster operator dari Google Sheet**
- Operator tiap mesin kini bisa dibaca dari satu Google Sheet (tab **A**, **B**, **C**; kolom Mulai, Sampai, No. DE, Operator 1 (Box), Operator 2 (Cap)), sehingga roster tidak perlu lagi diubah di kode tiap sekitar 8 minggu. Pengaturan → Database → **Roster operator** punya tombol **Buat sheet dari data bawaan**, **Muat roster**, dan **Pakai roster bawaan**.
- Group yang ada di sheet memakai sheet; group lain tetap memakai roster bawaan. Roster dimuat ulang otomatis bila lebih dari 6 jam. Muncul peringatan bila tanggal laporan di luar semua periode roster.
- Teknis: `rosterLoad`, `rosterParseRows`, `rosterLive`, `rosterCreateSheet`; localStorage `utrack_roster_v1`, `utrack_roster_sheet`; konstanta `ROSTER_SHEET_BUILTIN` untuk menanam ID sheet. Tanpa perubahan Java.

**Tes otomatis aturan bisnis**
- File baru `tests/rules.test.mjs` (18 tes) menjalankan fungsi langsung dari `index.html`: aturan CIP 300 menit, efisiensi, idle, laporan DE/FM, Cek sebelum simpan, dan roster. Bagian yang belum ada otomatis dilewati. Dijalankan dengan `node --test tests/*.test.mjs`.

## Perubahan 1.6.0

**Penambahan filter utk rework dan export grafik**
- filter di rework robot utk memudahkan tracing
- export ke excel dan penambahan grafik agingnya

## Perubahan 1.6.1

**Daily Planning: total per jenis per hari**
- Plan vs Aktual: kartu **Total per jenis** (Milk, Tea, Juice, Healthy) untuk hari terpilih, berisi rencana, aktual, selisih, %, dan total, serta tabel **Total per hari** untuk satu week.
- Tab Rencana dan teks WhatsApp rencana harian juga memuat total per jenis.
- Teknis: `dpCatOf`, `dpCatTotals`, `dpCatCard`, `dpCatWeek` di `www/index.html`. Tanpa perubahan Java.

## Perubahan 1.6.2

**Downtime kategori SSD (Short Stop Downtime), terutama di mesin Combibloc**
- Kolom jam (mulai/selesai) TIDAK dianggap jam sebenarnya, hanya durasi.
- Tidak ikut aturan jam: pindah ke tanggal berikutnya (Shift 3), pemecahan lewat 00.00,
pola jam di analisis downtime.
- 1x kejadian = 3 menit. Jumlah kejadian dibaca dari keterangan ("5x", "5 x", "5 kali", "x5"),mis. 5x = 15 menit. Bila tidak ada jumlah di keterangan, dipakai durasi yang tertulis.
- Laporan teks & gambar menampilkan "5x (15')" (bukan jam palsu).
- Pengecekan saat Simpan ke Drive: SSD yang durasinya bukan kelipatan 3 menit, tanpa durasi/jumlah, atau jumlahnya tidak cocok dengan kolom durasi -> muncul daftar temuan.

## Perubahan 1.6.3

**Filling-DE → Entry: tombol "+ SKU shift lalu"**
- Tombol "Tambahkan Semua No. DE" dikecilkan jadi 75%; di sebelahnya (25%) tombol baru yang menambah mesin DE beserta SKU dari laporan shift sebelumnya di Drive, lengkap dengan Kode Box dan PB.
- Aturan sama dengan "Kode Box ikut shift sebelumnya": SKU sama dan belum finish → Kode Box, PB, Lot, Expire, huruf batch ikut; sudah finish atau akhir Shift 3 CIP FC → Jalan Baru. Mesin idle dilewati; mesin yang sudah ber-SKU tidak disentuh.
- Teknis: `addDEFromPrevShift` di `www/index.html`. Tanpa perubahan Java.

## Perubahan 1.6.4

**Perapihan data di rework data**
- Data rework yg sudah ada di data rework selesai akan dihapus
- Proses ini akan diminta persetujuan terlebih dahulu
- Integrasi ini agar data tidak tercetak double

## Perubahan 1.6.5

**Total per jenis: perbaikan atribusi aktual**
- Aktual shift sebelum "mulai S2/S3" kini mengikuti produk terakhir FM itu di hari sebelumnya (bukan "Lainnya"), sehingga Tea dan Juice tidak lagi terlihat terlalu kecil.
- Kolom Total di tabel "Total per hari" dipindah ke sebelah kolom Hari.
- Teknis: `dpCatCarry` di `www/index.html`. Tanpa perubahan Java.

## Perubahan 1.6.6

**SSD bukan jam sebenarnya, ulang patch 1.6.2a**

## Perubahan 1.6.7

**Perbaikan aturan SSD (Short Stop Downtime)**
Temuan dari pengecekan kode 1.6.2
- SSD hanya dikenali bila kolom Kategori = "SSD". Baris dari sheet yang kodenya kosong/FM, tetapi keterangannya memuat "SSD" / "short stop", tidak dikenali -> aturan tidak jalan di laporan. Sekarang keterangan "SSD" / "short stop" pada kategori FM/kosong otomatis dianggap SSD.
- Aturan menit dibuat pasti: 1x = 3 menit. Jumlah kejadian = angka "Nx" di keterangan; bila tidak ada, durasi tertulis dipakai kalau kelipatan 3 (15' = 5x); selain itu dihitung 1x = 3'. Jam diabaikan sepenuhnya.Menit SSD tidak pernah lagi "tidak valid".
- Pengecekan saat Simpan tidak lagi meminta perbaikan / persetujuan; hanya menampilkan info ringkas.
- Beberapa baris SSD yang isinya sama persis (mis. 5 baris "SSD" dengan jam sama) sebelumnya dianggap duplikat dan terhitung SEKALI di sinkron sheet dan di rekap. Sekarang tiap baris dihitung sendiri.
- Baris SSD di sheet yang kolom jamnya kosong dulu dibuang; sekarang dibaca.
- Mengetik durasi manual di Entry tidak lagi ditimpa saat sedang diketik.

## Perubahan 1.6.8

**Aturan SSD diubah**
  - SSD dikenali dari DESKRIPSI downtime: memuat kata "SSD" atau "short stop" (termasuk "short stop downtime"),
    APA PUN kategorinya (sebelumnya hanya kategori SSD / FM).
  - Jam mulai/selesai pada downtime SSD TIDAK dianggap jam sebenarnya, hanya dipakai untuk menghitung lama
    menit. Tidak lagi dibaca sebagai jam di luar shift: tidak ikut pindah tanggal (Shift 3), pemecahan
    lewat 00.00, pola jam, dan tidak ditampilkan sebagai jam di laporan / Dashboard.
  - Menit SSD bisa berapa saja (bukan hanya kelipatan 3). Urutan acuan:
      1. menit yang ditulis di deskripsi  (mis. "SSD 12 menit", "short stop 7'")
      2. jumlah kejadian "Nx" di deskripsi (1x = 3 menit; 5x = 15 menit)
      3. durasi dari kolom jam / menit
  - Laporan teks & gambar menampilkan "(12')" tanpa jam.

## Perubahan 1.6.9

**perbaikan durasi ssd yg tidak akurat**

## Perubahan 2.0.1

**Upgrade to glass theme**

## Perubahan 2.0.2
- Opacity menu kaca atas & bawah bisa diatur di Pengaturan
- Perbaikan menu geser: pilihan aktif terlihat jelas dengan border warna

## Perubahan 2.0.3
- Opacity fix di menu atas dan bawah 0-100%

## Perubahan 2.0.4
**Fix bottom menu bar**

## Perubahan 2.1.0
**Penghapusan rekap downtime yg lama**

## Perubahan 2.1.1
- Tombol save dan scroll bar mengikuti tema glass

## Perubahan 2.2.0
- Rekap downtime unduh excel sekarang dilengkapi dgn grafik.
- jumlah kejadian perkategori, perhari, permesin
- pareto kategori
- pareto 15 masalah teratas

## Perubahan 2.3.3
- Fungsi cek sblm save sekarang bersanding dengan tombol save mengikuti aturan tampilan fungsi save
- dashboard di DE skg sbg link utk edit SKU, no line, operator atau lihat downtime dgn mudah

## Perubahan 2.3.5
- perbaikan error untuk dashboard klik di no mesin dan SKU tidak sesuai
- penambahan link dashboard di menu sterilizer dan proses

## Perubahan 2.3.7
- perubahan CIP yg memuat deskripsi weekly kini planned downtime dengan maksimal waktu cip 300 menit + weekly nya 480 menit

## Perubahan 2.3.8
- penambahan generate gambar pada efisiensi mesin sesuai dengan tema yg dipakai

## Perubahan 2.4.19
- penambahan submenu kapasitas dan prediksi di submenu planning utk hitung prediksi planning weekly tercapai/tidak
- split planning dgn mesin yg sudah beres planning.an agar tercapai planning nya
- CIP realtime dan ada estimasi CIP di waktu berikutnya dgn rule CIP tiap mesin nya
- Penentuan waktu CIP ditentukan dari waktu awal jalan + durasi dari tiap mesin nya.
- Tambahan generate gambar dan unduh file excel di submenu kapasitas dan prediksi planning
- Gambar lebih tajam dan excel lengkap dgn waktu update terakhir input laporan nya.
- Penambahan kartu CIP dan perkiraan CIP selanjutnya di submenu kapasitas di menu planning
- Perbaikan matrix kartu CIP perpindahan produk A ke B hrs full CIP atau hanya intermediate atau bisa drain saja
- Perbaikan cut off hingga minggu jam 00.00
- Dashboard upgrade utk sentuh kode box jd bisa edit
- Dashboard upgrade utk sentuh SKU jd dropdown SKU line terkait
- Windows sekarang mode glass mengikuti opacity universal
- Penambahan siklus CIP tiap mesin utk fleksibelitas
- Penambahan ringkasan kejadian downtime di dashboard klik downtime
- Perbaiki perhitungan CIP utk awal jalan di hari minggu
- Perbaikan waktu CIP
- Penambahan history notifikasi yg bisa memuat sampai 100 notif
- Screen freeze pd saat start stop di kapasitas

## Perubahan 2.5.1
- Penambahan warna di mode gelap dan terang
- Penambahan pilihan font dan size dari aplikasi
## Keamanan (1.4.3)
Kode aplikasi dan situs bersifat publik, jadi tidak ada rahasia yang boleh tertulis di dalamnya.
- **Password riwayat** tidak lagi tertulis; hanya hash. Password lama tetap berlaku. Ganti lewat `tools/buat-hash.html` (bagian bawah).
- **Token skrip DSP** dihapus dari kode. Isi sekali per perangkat di Pengaturan (ikon pengguna -> Token skrip DSP). Token itu sebelumnya tertulis di kode publik, jadi **sebaiknya diganti** dengan nilai baru di Apps Script (dan di Pengaturan tiap perangkat).
- ID Google Sheet/Drive di kode bukan rahasia selama file-nya tidak dibuka untuk umum (app membacanya memakai login Google, bukan tautan umum). Pakai Cek akses Drive untuk memastikan.
- Untuk menggantikan token bersama dengan verifikasi akun, app juga mengirim token login Google (`accessToken`) ke skrip DSP. Contoh pengecekan di `doPost` Apps Script:

```js
function whoIs(accessToken){
  var r = UrlFetchApp.fetch('https://www.googleapis.com/drive/v3/about?fields=user(emailAddress)',
    { headers: { Authorization: 'Bearer ' + accessToken }, muteHttpExceptions: true });
  return r.getResponseCode() === 200 ? ((JSON.parse(r.getContentText()).user || {}).emailAddress || '') : '';
}
// di doPost(e): var body = JSON.parse(e.postData.contents);
var email = whoIs(body.accessToken);
var allowed = (PropertiesService.getScriptProperties().getProperty('ALLOWED_EMAILS') || '').split(',');
if (allowed.indexOf(email) < 0) return ContentService.createTextOutput(JSON.stringify({ ok: false, error: 'forbidden' })).setMimeType(ContentService.MimeType.JSON);
```
  Isi properti skrip `ALLOWED_EMAILS` dengan email yang boleh (pisahkan koma).

## Perilaku khas Android (hanya di APK)
- Tidak ada tombol "Install aplikasi di HP" dan tombol "Muat Ulang"; riwayat/data dimuat dengan **tarik layar ke bawah** di tab terkait.
- Tombol Back Android: menutup panel, lalu kembali ke menu utama, lalu tekan dua kali untuk keluar.
- Bottom navigation gaya Material, efek ripple, area aman status bar/gesture bar, splash gelap, tanpa highlight teks sembarangan.
- Kamera: tombol **Buka kamera** memakai kamera Android (foto DE dan foto tabel PB).
- Simpan PNG/Excel/TXT/JSON: langsung tersimpan di HP (PNG ke Galeri `Pictures/U-Track`, lainnya ke `Download/U-Track`), tanpa menu bagikan.
- Login Google lewat Chrome Custom Tab (Google melarang login di WebView), lalu kembali otomatis ke app.

## Login
Username/password disimpan sebagai hash (`AUTH_SALT`, `AUTH_HASH` di `www/index.html`). Ganti lewat `tools/buat-hash.html`. Tombol **Masuk dengan Google** bisa dibatasi dengan `AUTH_GOOGLE_ALLOWED` (kosong = semua akun Google boleh).

## Catatan
- Jangan hilangkan keystore; tanpa kunci yang sama, update di tempat tidak bisa.
- Repo harus public (Pages gratis dan unduhan APK tanpa login).
- Token Google berlaku ±1 jam; saat habis app membuka Custom Tab sebentar untuk menyegarkan token.
