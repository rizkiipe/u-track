#!/usr/bin/env python3
"""
Patch U-Track 1.6.7 (hanya mengubah www/index.html)  ·  syarat: patch 1.6.2 sudah terpasang

Perbaikan aturan SSD (Short Stop Downtime). Temuan dari pengecekan kode 1.6.2:
  1. SSD hanya dikenali bila kolom Kategori = "SSD". Baris dari sheet yang kodenya kosong/FM, tetapi
     keterangannya memuat "SSD" / "short stop", tidak dikenali -> aturan tidak jalan di laporan.
     Sekarang keterangan "SSD" / "short stop" pada kategori FM/kosong otomatis dianggap SSD.
  2. Aturan menit dibuat pasti: 1x = 3 menit. Jumlah kejadian = angka "Nx" di keterangan; bila tidak ada,
     durasi tertulis dipakai kalau kelipatan 3 (15' = 5x); selain itu dihitung 1x = 3'. Jam diabaikan sepenuhnya.
     Menit SSD tidak pernah lagi "tidak valid".
  3. Pengecekan saat Simpan tidak lagi meminta perbaikan / persetujuan; hanya menampilkan info ringkas.
  4. Beberapa baris SSD yang isinya sama persis (mis. 5 baris "SSD" dengan jam sama) sebelumnya dianggap
     duplikat dan terhitung SEKALI di sinkron sheet dan di rekap. Sekarang tiap baris dihitung sendiri.
  5. Baris SSD di sheet yang kolom jamnya kosong dulu dibuang; sekarang dibaca.
  6. Mengetik durasi manual di Entry tidak lagi ditimpa saat sedang diketik.

    python3 patch-1.6.7.py www/index.html
"""
import shutil
import sys

START = '// ---- SSD (Short Stop Downtime): kolom jam bukan jam sebenarnya, hanya durasi. 1x kejadian = 3 menit ----'
END = 'function dtMinutes(p){\n  if(ssdIs(p)) return ssdMin(p);'

NEW_BLOCK = r'''// ---- SSD (Short Stop Downtime): kolom jam bukan jam sebenarnya, hanya durasi. 1x kejadian = 3 menit ----
function ssdPer(){ return 3; }   // menit per 1x kejadian SSD
function ssdIs(p){ return !!p && dtParse(p).code.toUpperCase() === 'SSD'; }
// jumlah kejadian dari keterangan: "5x", "5 x", "5 kali", "x5" (beberapa angka dijumlah)
function ssdCount(p){
  const d = String(p.desc || ''); let n = 0, m, any = false;
  const re = /(?:^|[^\d.:])(\d{1,3})\s*(?:x|kali|kl)\b/gi;
  while((m = re.exec(d))){ n += parseInt(m[1], 10); any = true; }
  if(!any){ m = /\bx\s*(\d{1,3})\b/i.exec(d); if(m){ n = parseInt(m[1], 10); any = true; } }
  return any ? n : 0;
}
function ssdDur(p){ const m = /(\d+)/.exec(String(p.duration || '')); return m ? parseInt(m[1], 10) : 0; }
// jumlah kejadian: angka "Nx" di keterangan; bila tidak ada, durasi tertulis yang kelipatan 3 (15' = 5x); selain itu 1x
function ssdN(p){
  const n = ssdCount(p); if(n) return n;
  const d = ssdDur(p), per = ssdPer();
  return d > 0 && d % per === 0 ? d / per : 1;
}
function ssdMin(p){ return ssdN(p) * ssdPer(); }
function ssdShort(p){ const n = ssdN(p); return n + "x (" + (n * ssdPer()) + "')"; }
function ssdLine(p){ return ssdShort(p) + '  '; }
function ssdClock(p){ return ssdIs(p) ? Object.assign({}, p, { start: '', end: '' }) : p; }   // buang jam palsu untuk logika berbasis jam
function dtMinR(p){ return ssdIs(p) ? ssdMin(p) : parseDurationMinutes(p.duration); }
function ssdDurRow(kat, desc, dur){
  const p = { kategori: kat, desc, duration: dur };
  return ssdIs(p) ? ssdMin(p) + "'" : dur;
}
// Entry: durasi SSD dinormalkan (jumlah x 3) setiap kolom selain Durasi diubah
function ssdSyncProblem(localId, idx, field){
  if(field === 'duration') return;   // sedang diketik manual
  const de = deEntries.find(d => d.localId === localId), p = de && de.problems[idx];
  if(!p || !ssdIs(p)) return;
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
// tidak lagi meminta perbaikan/persetujuan; hanya info ringkas
function ssdConfirm(data){
  let rows = 0, mins = 0;
  (data.deEntries || []).forEach(de => (de.problems || []).forEach(p => {
    if(!(String(p.desc || '').trim() || String(p.kategori || '').trim() || String(p.start || '').trim())) return;
    if(ssdIs(p)){ rows++; mins += ssdMin(p); }
  }));
  if(rows) showStatus('ℹ SSD: ' + rows + ' baris = ' + mins + " menit (1x = " + ssdPer() + " menit, jam diabaikan)", 'info');
  return true;
}

'''


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'www/index.html'
    with open(path, encoding='utf-8', newline='') as f:
        s = f.read()
    if 'function ssdKey' in s:
        sys.exit('Patch 1.6.7 sudah terpasang. Tidak ada yang diubah.')
    if 'function ssdCount' not in s or START not in s or END not in s:
        sys.exit('Pasang patch 1.6.2 dulu (blok SSD 1.6.2 tidak ditemukan utuh). File TIDAK diubah.')
    crlf = '\r\n' in s
    if crlf:
        s = s.replace('\r\n', '\n')

    def rep(anchor, new, label):
        nonlocal s
        n = s.count(anchor)
        if n != 1:
            sys.exit(f'GAGAL [{label}]: teks acuan ditemukan {n}x (seharusnya 1x). File TIDAK diubah.\nAcuan: {anchor[:100]}')
        s = s.replace(anchor, new, 1)

    # 1. ganti seluruh blok SSD lama (1.6.2) dengan blok baru
    a, b = s.index(START), s.index(END)
    if a > b:
        sys.exit('GAGAL [blok SSD]: urutan blok tidak dikenali. File TIDAK diubah.')
    s = s[:a] + NEW_BLOCK + s[b:]
    # 2. SSD juga dikenali dari keterangan ("SSD" / "short stop") bila kategori FM/kosong
    rep('// FM yang dilanjutkan sterilisasi ulang dihitung Planned DT (hanya untuk kategori FM)',
        "if(String(code).toUpperCase() === 'FM' && /\\bSSD\\b|short\\s*stop/i.test(desc)) code = 'SSD';\n  // FM yang dilanjutkan sterilisasi ulang dihitung Planned DT (hanya untuk kategori FM)", 'dtParse')
    # 3. Entry: sinkron durasi SSD tidak menimpa kolom Durasi yang sedang diketik
    rep('ssdSyncProblem(localId, idx);', 'ssdSyncProblem(localId, idx, field);', 'updateProblem')
    # 4. sinkron sheet: baris SSD dengan jam kosong tetap dibaca, baris SSD kembar tidak digabung
    rep('const c = fixedCols || sheetDetectCols(rows), out = [];', 'const c = fixedCols || sheetDetectCols(rows), out = [], ssdSeen = {};', 'sheetParseRows seen')
    rep('if(!date || !sm || !mc || !stop || !start) return;',
        "const ssdRow = /(^|[,;+\\s])SSD($|[,;+\\s])/i.test(String(r[c.kode] || '')) || /\\bSSD\\b|short\\s*stop/i.test(String(r[c.problem] || ''));\n    if(!date || !sm || !mc || (!ssdRow && (!stop || !start))) return;", 'sheetParseRows jam kosong')
    rep("key: [date, sm[1] + sm[2].toUpperCase(), mc, stop, start, kode, prob].join('|')",
        "key: ssdKey([date, sm[1] + sm[2].toUpperCase(), mc, stop, start, kode, prob], ssdRow, ssdSeen)", 'sheetParseRows key')
    rep('if(de.problems.some(p => !p.src && p.start === r.start && p.end === r.end)) return;',
        'if(r.start && r.end && de.problems.some(p => !p.src && p.start === r.start && p.end === r.end)) return;', 'applySheetRows manual')
    # 5. rekap: baris SSD kembar tidak dianggap duplikat
    rep('const list = problems || [], plan = dtCipPlan(list, carry), out = [];',
        'const list = problems || [], plan = dtCipPlan(list, carry), out = [], ssdSeen = {};', 'dtExpandProblems seen')
    rep('if(!q || q.un <= 0){ out.push(p); return; }', 'if(!q || q.un <= 0){ out.push(ssdSeqP(p, ssdSeen)); return; }', 'dtExpandProblems seq')
    rep("c.code, c.text, parseDurationMinutes(p.duration)].join('|').toLowerCase();",
        "c.code, c.text, parseDurationMinutes(p.duration), p.seq || ''].join('|').toLowerCase();", 'deduper')

    if crlf:
        s = s.replace('\n', '\r\n')
    shutil.copyfile(path, path + '.bak-1.6.7')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(s)
    print('OK: patch 1.6.7 terpasang di', path, '(cadangan:', path + '.bak-1.6.7)')


if __name__ == '__main__':
    main()
