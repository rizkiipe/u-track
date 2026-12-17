#!/usr/bin/env python3
"""
Patch U-Track 1.6.9 (hanya mengubah www/index.html)  ·  syarat: patch 1.6.8 sudah terpasang

Durasi SSD kembali mengikuti JAM yang ditulis:
  - Menit SSD = selisih jam selesai - jam mulai (mis. 00:00 sampai 00:05 = 5 menit).
    Tidak lagi dipaku "1x = 3 menit", dan angka "Nx" / menit di deskripsi tidak lagi menimpa durasi.
  - Jam tetap hanya penanda durasi (bukan jam sebenarnya): tidak ikut pindah tanggal Shift 3, pemecahan
    lewat 00.00, pola jam, dan tidak ditampilkan sebagai jam di laporan.
  - SSD pendek dihitung selisih terdekat, jadi 23:58 -> 00:03 = 5 menit dan 00:05 -> 00:00 juga 5 menit
    (bukan 1435 menit).
  - Bila jam tidak lengkap, dipakai kolom durasi / menit dari sheet.
  - SSD tetap dikenali dari deskripsi ("SSD" / "short stop"), apa pun kategorinya.

    python3 patch-1.6.9.py www/index.html
"""
import shutil
import sys

START = '// ---- SSD (Short Stop Downtime): dikenali dari deskripsi; jam BUKAN jam sebenarnya, hanya untuk menghitung lama menit ----'
END = 'function dtMinutes(p){\n  if(ssdIs(p)) return ssdMin(p);'

NEW_BLOCK = r'''// ---- SSD (Short Stop Downtime): dikenali dari deskripsi; jam bukan jam sebenarnya, hanya selisihnya = durasi menit ----
function ssdIs(p){
  if(!p) return false;
  return dtParse(p).code.toUpperCase() === 'SSD' || /\bSSD\b|short\s*stop/i.test(String(p.desc || ''));
}
function ssdDur(p){ const m = /(\d+)/.exec(String(p.duration || '')); return m ? parseInt(m[1], 10) : 0; }
// menit dari selisih jam (jam hanya penanda durasi); null bila jam tidak lengkap
function ssdTimeMin(p){
  const a = timeToMin(p.start), b = timeToMin(p.end);
  if(a === null || b === null) return null;
  let d = (b - a + 1440) % 1440;
  if(d > 720) d = 1440 - d;   // SSD pendek: selisih terdekat (00:05 -> 00:00 = 5 menit, bukan 1435)
  return d;
}
// menit SSD = sesuai jam; bila jam tidak ada / sama, pakai durasi tertulis
function ssdMin(p){
  const t = ssdTimeMin(p); if(t) return t;
  return ssdDur(p);
}
function ssdShort(p){ return ssdMin(p) + "'"; }
function ssdLine(p){ return '(' + ssdMin(p) + "')  "; }
function ssdClock(p){ return ssdIs(p) ? Object.assign({}, p, { start: '', end: '' }) : p; }   // buang jam untuk logika berbasis jam
function dtMinR(p){ return ssdIs(p) ? ssdMin(p) : parseDurationMinutes(p.duration); }
function ssdDurRow(kat, desc, dur, start, end){
  const p = { kategori: kat, desc, duration: dur, start, end };
  return ssdIs(p) ? ssdMin(p) + "'" : dur;
}
// Entry: durasi SSD mengikuti jam mulai/selesai (selisih terdekat) setiap kolom selain Durasi diubah
function ssdSyncProblem(localId, idx, field){
  if(field === 'duration') return;   // sedang diketik manual
  const de = deEntries.find(d => d.localId === localId), p = de && de.problems[idx];
  if(!p || !ssdIs(p)) return;
  const t = ssdTimeMin(p); if(!t) return;
  const v = t + "'";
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
  if(rows) showStatus('ℹ SSD: ' + rows + ' baris = ' + mins + " menit (sesuai selisih jam, jam bukan jam sebenarnya)", 'info');
  return true;
}

'''


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'www/index.html'
    with open(path, encoding='utf-8', newline='') as f:
        s = f.read()
    if 'function ssdTimeMin' in s:
        sys.exit('Patch 1.6.9 sudah terpasang. Tidak ada yang diubah.')
    if 'function ssdDescMin' not in s or START not in s or END not in s:
        sys.exit('Pasang patch 1.6.8 dulu (blok SSD 1.6.8 tidak ditemukan utuh). File TIDAK diubah.')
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
    # sinkron sheet: durasi SSD dihitung dari jam STOP/START
    rep("duration: ssdDurRow(katApp, desc, Number.isFinite(menit) ? `${menit}'` : computeDuration(stop, start)),",
        "duration: ssdDurRow(katApp, desc, Number.isFinite(menit) ? `${menit}'` : computeDuration(stop, start), stop, start),", 'sinkron sheet')
    rep("ssdIs(x.p) ? 'SSD · jam diabaikan' :", "ssdIs(x.p) ? 'SSD · jam = durasi' :", 'label dashboard')

    if crlf:
        s = s.replace('\n', '\r\n')
    shutil.copyfile(path, path + '.bak-1.6.9')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(s)
    print('OK: patch 1.6.9 terpasang di', path, '(cadangan:', path + '.bak-1.6.9)')


if __name__ == '__main__':
    main()
