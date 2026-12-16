#!/usr/bin/env python3
"""
Patch U-Track 1.6.5 (hanya mengubah www/index.html)  ·  syarat: patch 1.6.1 sudah terpasang

Daily Planning -> Plan vs Aktual -> "Total per jenis" / "Total per hari":
  1. PERBAIKAN ATRIBUSI AKTUAL. Bila rencana menulis produk "mulai S3" (atau S2), aktual shift sebelum
     itu (S1/S2) dulu masuk ke "Lainnya" padahal mesin masih menjalankan produk dari hari sebelumnya.
     Akibatnya Tea / Juice terlihat sangat rendah dibanding rencana. Sekarang shift tanpa produk
     terencana memakai produk TERAKHIR FM itu di hari sebelumnya (dalam week yang sama); bila tidak ada,
     memakai produk pertama yang direncanakan di hari itu; baru bila keduanya tidak ada masuk "Lainnya".
  2. Tabel "Total per hari": kolom Total dipindah ke sebelah kolom Hari supaya tidak tersembunyi di layar HP
     (kolom paling kanan, mis. Lainnya dan Total, sebelumnya harus digeser ke samping).

    python3 patch-1.6.5.py www/index.html
"""
import shutil
import sys

CARRY_FN = r'''// shift tanpa produk terencana (sebelum "mulai S2/S3" pertama): ikut produk terakhir FM itu di hari sebelumnya
// (dalam week yang sama); bila tidak ada, ikut produk pertama yang direncanakan hari itu
function dpCatCarry(p, date, fmNo, tl){
  for(let d = dpAddDays(date, -1); d >= p.start; d = dpAddDays(d, -1)){
    const g = dpGroups(p, d).find(x => x.fms.some(f => f.no === fmNo));
    if(!g) continue;
    const t = dpTimeline(g);
    for(let s = 2; s >= 0; s--) if(t[s].length) return t[s][t[s].length - 1];
  }
  for(let s = 0; s < 3; s++) if(tl[s] && tl[s].length) return tl[s][0];
  return null;
}
function dpCatLines(p, date){'''


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'www/index.html'
    with open(path, encoding='utf-8', newline='') as f:
        s = f.read()
    if 'dpCatTotals' not in s:
        sys.exit('Pasang patch 1.6.1 dulu (dpCatTotals belum ada). File TIDAK diubah.')
    if 'dpCatCarry' in s:
        sys.exit('Patch 1.6.5 sudah terpasang. Tidak ada yang diubah.')
    crlf = '\r\n' in s
    if crlf:
        s = s.replace('\r\n', '\n')

    def rep(anchor, new, label):
        nonlocal s
        n = s.count(anchor)
        if n != 1:
            sys.exit(f'GAGAL [{label}]: teks acuan ditemukan {n}x (seharusnya 1x). File TIDAK diubah.\nAcuan: {anchor[:100]}')
        s = s.replace(anchor, new, 1)

    rep('function dpCatLines(p, date){', CARRY_FN, 'fungsi carry')
    A = "else if(rows.length) row = rows.find(r => { const sk = dpSkuApp(r.sku, r.ml); return sk && (DE_SKU_MAP[f.no] || []).includes(sk); }) || rows.slice().sort((x, y) => y.vol - x.vol)[0];"
    rep(A, A + "\n        else row = dpCatCarry(p, date, f.no, tl);", 'atribusi aktual')
    # Total dipindah ke kolom kedua
    rep("const heads = [['Hari'], ...cols.map(c => [c[1], 'right']), ['Total', 'right']];",
        "const heads = [['Hari'], ['Total', 'right'], ...cols.map(c => [c[1], 'right'])];", 'kepala tabel')
    rep("return [x.d.date === DP.day ? '<b>' + nm + '</b>' : nm, ...cols.map(c => cell(x.t.plan[c[0]] || 0, ha ? (x.t.act[c[0]] || 0) : 0, ha)), cell(x.t.planTot, x.t.actTot, ha)];",
        "return [x.d.date === DP.day ? '<b>' + nm + '</b>' : nm, cell(x.t.planTot, x.t.actTot, ha), ...cols.map(c => cell(x.t.plan[c[0]] || 0, ha ? (x.t.act[c[0]] || 0) : 0, ha))];", 'baris hari')
    rep("rows.push(['<b>Total week</b>', ...cols.map(c => cell(sumP[c[0]] || 0, sumA[c[0]] || 0, anyAct)), cell(totP, totA, anyAct)]);",
        "rows.push(['<b>Total week</b>', cell(totP, totA, anyAct), ...cols.map(c => cell(sumP[c[0]] || 0, sumA[c[0]] || 0, anyAct))]);", 'baris total')

    if crlf:
        s = s.replace('\n', '\r\n')
    shutil.copyfile(path, path + '.bak-1.6.5')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(s)
    print('OK: patch 1.6.5 terpasang di', path, '(cadangan:', path + '.bak-1.6.5)')


if __name__ == '__main__':
    main()
