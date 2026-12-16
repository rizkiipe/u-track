#!/usr/bin/env python3
"""
Patch U-Track 1.6.2a (susulan untuk 1.6.2, hanya mengubah www/index.html)

Celah yang ditemukan saat pengecekan SSD: aturan "akhir Shift 3 ada CIP FC = produksi berhenti,
tidak lanjut ke Shift 1" (deEndsWithCipFC) mengurutkan downtime menurut jam. Jam palsu SSD bisa
terbaca sebagai downtime TERAKHIR sehingga CIP FC yang asli terlewat. Perbaikan: baris SSD tidak
ikut dipertimbangkan di urutan itu.

Syarat: patch 1.6.2 sudah terpasang.
    python3 patch-1.6.2a.py www/index.html
"""
import shutil
import sys

A = "const ps = (e.problems || []).filter(p => String(p.start || '').trim() || String(p.desc || '').trim());"
B = "const ps = (e.problems || []).filter(p => (String(p.start || '').trim() || String(p.desc || '').trim()) && !ssdIs(p));   // SSD: jam bukan jam sebenarnya, tidak ikut urutan waktu"


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'www/index.html'
    with open(path, encoding='utf-8', newline='') as f:
        s = f.read()
    if 'ssdCount' not in s:
        sys.exit('Pasang patch 1.6.2 dulu (fungsi SSD belum ada). File TIDAK diubah.')
    if '&& !ssdIs(p));   // SSD: jam bukan jam sebenarnya' in s:
        sys.exit('Patch 1.6.2a sudah terpasang. Tidak ada yang diubah.')
    n = s.count(A)
    if n != 1:
        sys.exit(f'GAGAL: teks acuan ditemukan {n}x (seharusnya 1x). File TIDAK diubah.')
    s = s.replace(A, B, 1)
    shutil.copyfile(path, path + '.bak-1.6.2a')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(s)
    print('OK: patch 1.6.2a terpasang di', path)


if __name__ == '__main__':
    main()
