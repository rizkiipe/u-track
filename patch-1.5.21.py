#!/usr/bin/env python3
"""Patch U-Track 1.5.21: tabel "Per mesin DE" di Perbandingan Shift (Dashboard Filling-DE) diurutkan sesuai urutan kebiasaan
(52, 35, 39, 53, 45, 38, 55, 11, 13, 15, 44, ... = DE_NUMBERS), bukan urut angka. Nomor DE di luar daftar ditaruh di akhir.
Pakai:  python3 patch-1.5.21.py www/index.html
Penggantian harus cocok TEPAT 1x; bila gagal, file TIDAK diubah."""
import sys, shutil

OLD = "  const nos = [...new Set(cols.flatMap(c => c.st ? Object.keys(c.st.per) : []))].sort((a, b) => Number(a) - Number(b));\n"
NEW = ("  const dePos = n => { const i = DE_NUMBERS.indexOf(Number(n)); return i < 0 ? 1000 + Number(n) : i; };   // urutan kebiasaan: 52, 35, 39, 53, 45, ...\n"
       "  const nos = [...new Set(cols.flatMap(c => c.st ? Object.keys(c.st.per) : []))].sort((a, b) => dePos(a) - dePos(b));\n")

def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'www/index.html'
    s = open(path, encoding='utf-8').read()
    n = s.count(OLD)
    if n != 1:
        print(f'GAGAL, file tidak diubah:\n - urutan mesin: ditemukan {n}x (harus 1x)'); sys.exit(1)
    shutil.copyfile(path, path + '.bak')
    open(path, 'w', encoding='utf-8').write(s.replace(OLD, NEW))
    print(f'OK: {path} diperbarui (cadangan {path}.bak)')

if __name__ == '__main__':
    main()
