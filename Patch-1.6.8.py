#!/usr/bin/env python3
"""
Patch U-Track 1.6.8 (hanya mengubah www/index.html)  ·  syarat: patch 1.6.7 sudah terpasang

Aturan SSD diubah sesuai penjelasan terbaru:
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

    python3 patch-1.6.8.py www/index.html
"""
import shutil
import sys

START = '// ---- SSD (Short Stop Downtime): kolom jam bukan jam sebenarnya, hanya durasi. 1x kejadian = 3 menit ----'
END = 'function dtMinutes(p){\n  if(ssdIs(p)) return ssdMin(p);'

NEW_BLOCK = r'''// ---- SSD (Short Stop Downtime): dikenali dari deskripsi; jam BUKAN jam sebenarnya, hanya untuk menghitung lama menit ----
function ssdPer(){ return 3; }   // menit per 1x kejadian bila deskripsi hanya menulis "Nx"
function ssdIs(p){
  if(!p) return false;
  return dtParse(p).code.toUpperCase() === 'SSD' || /\bSSD\b|short\s*stop/i.test(String(p.desc || ''));
}
// menit yang ditulis di deskripsi: "12 menit", "12 mnt", "12 min", "12'" (beberapa angka dijumlah)
function ssdDescMin(p){
  const d = String(p.desc || ''); let n = 0, any = false, m;
  const re = /(\d+(?:[.,]\d+)?)\s*(?:menit|mnt|min(?![a-z])|['\u2019\u2032])/gi;
  while((m = re.exec(d))){ n += parseFloat(m[1].replace(',', '.')); any = true; }
  return any ? Math.round(n) : 0;
}
// jumlah kejadian di deskripsi: "5x", "5 x", "5 kali", "x5" (beberapa angka dijumlah)
function ssdCount(p){
  const d = String(p.desc || ''); let n = 0, m, any = false;
  const re = /(?:^|[^\d.:])(\d{1,3})\s*(?:x|kali|kl)\b/gi;
  while((m = re.exec(d))){ n += parseInt(m[1], 10); any = true; }
  if(!any){ m = /\bx\s*(\d{1,3})\b/i.exec(d); if(m){ n = parseInt(m[1], 10); any = true; } }
  return any ? n : 0;
}
function ssdDur(p){ const m = /(\d+)/.exec(String(p.duration || '')); return m ? parseInt(m[1], 10) : 0; }
// menit SSD (berapa pun): menit di deskripsi > jumlah kejadian x 3 > durasi tertulis > selisih jam
function ssdMin(p){
  const a = ssdDescMin(p); if(a) return a;
  const n = ssdCount(p); if(n) return n * ssdPer();
  const d = ssdDur(p); if(d) return d;
  const m = /(\d+)/.exec(computeDuration(p.start, p.end) || '');
  return m ? parseInt(m[1], 10) : 0;
}
function ssdShort(p){ return ssdMin(p) + "'"; }
function ssdLine(p){ return '(' + ssdMin(p) + "')  "; }
function ssdClock(p){ return ssdIs(p) ? Object.assign({}, p, { start: '', end: '' }) : p; }   // buang jam untuk logika berbasis jam
function dtMinR(p){ return ssdIs(p) ? ssdMin(p) : parseDurationMinutes(p.duration); }
function ssdDurRow(kat, desc, dur){
  const p = { kategori: kat, desc, duration: dur };
  return ssdIs(p) ? ssdMin(p) + "'" : dur;
}
// Entry: bila deskripsi SSD memuat menit / jumlah kejadian, kolom Durasi ikut; selain itu durasi dari jam dibiarkan
function ssdSyncProblem(localId, idx, field){
  if(field === 'duration') return;   // sedang diketik manual
  const de = deEntries.find(d => d.localId === localId), p = de && de.problems[idx];
  if(!p || !ssdIs(p) || !(ssdDescMin(p) || ssdCount(p))) return;
  const v = ssdMin(p) + "'";
  if(p.duration !== v){ p.duration = v; const el = document.getElementById('dur-' + localId + '-' + idx); if(el) el.value = v; }
}
// baris SSD yang isinya sama persis tetap dihitung masing-masing (bukan duplikat): beri nomor urut
function ssdKey(parts, isSsd, seen){
  const k = parts.join('|');
  if(!isSsd) return k;
  seen[k] = (seen[k] || 0) + 1;
  return seen[k] > 1 ? k + '#' + seen[k] : k;
}
function ssdSeqP(p, seen){
  if(!ssdIs(p)) return p;
  const k = [p.start, p.end, p.kategori, p.desc, p.duration].join('|');
  seen[k] = (seen[k] || 0) + 1;
  return seen[k] > 1 ? Object.assign({}, p, { seq: seen[k] }) : p;
}
// tidak meminta perbaikan/persetujuan; hanya info ringkas
function ssdConfirm(data){
  let rows = 0, mins = 0;
  (data.deEntries || []).forEach(de => (de.problems || []).forEach(p => {
    if(!(String(p.desc || '').trim() || String(p.kategori || '').trim() || String(p.start || '').trim())) return;
    if(ssdIs(p)){ rows++; mins += ssdMin(p); }
  }));
  if(rows) showStatus('ℹ SSD: ' + rows + ' baris = ' + mins + " menit (jam diabaikan, hanya lama menit)", 'info');
  return true;
}

'''


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'www/index.html'
    with open(path, encoding='utf-8', newline='') as f:
        s = f.read()
    if 'function ssdDescMin' in s:
        sys.exit('Patch 1.6.8 sudah terpasang. Tidak ada yang diubah.')
    if 'function ssdKey' not in s or START not in s or END not in s:
        sys.exit('Pasang patch 1.6.7 dulu (blok SSD 1.6.7 tidak ditemukan utuh). File TIDAK diubah.')
    crlf = '\r\n' in s
    if crlf:
        s = s.replace('\r\n', '\n')

    def rep(anchor, new, label):
        nonlocal s
        n = s.count(anchor)
        if n != 1:
            sys.exit(f'GAGAL [{label}]: teks acuan ditemukan {n}x (seharusnya 1x). File TIDAK diubah.\nAcuan: {anchor[:100]}')
        s = s.replace(anchor, new, 1)

    a, b = s.index(START), s.index(END)
    if a > b:
        sys.exit('GAGAL [blok SSD]: urutan blok tidak dikenali. File TIDAK diubah.')
    s = s[:a] + NEW_BLOCK + s[b:]
    # Dashboard Filling-DE: daftar downtime tidak menampilkan jam untuk SSD
    rep('<span class="fx-t">${escapeXml((x.p.start || \'?\')',
        '<span class="fx-t">${ssdIs(x.p) ? \'SSD · jam diabaikan\' : escapeXml((x.p.start || \'?\')', 'dashboard daftar downtime')

    if crlf:
        s = s.replace('\n', '\r\n')
    shutil.copyfile(path, path + '.bak-1.6.8')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(s)
    print('OK: patch 1.6.8 terpasang di', path, '(cadangan:', path + '.bak-1.6.8)')


if __name__ == '__main__':
    main()
