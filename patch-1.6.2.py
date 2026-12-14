#!/usr/bin/env python3
"""
Patch U-Track 1.6.2 (hanya mengubah www/index.html)  ·  tidak bergantung pada patch 1.6.0 / 1.6.1

Downtime kategori SSD (Short Stop Downtime), terutama di mesin Combibloc:
  - Kolom jam (mulai/selesai) TIDAK dianggap jam sebenarnya, hanya durasi.
    Tidak ikut aturan jam: pindah ke tanggal berikutnya (Shift 3), pemecahan lewat 00.00,
    pola jam di analisis downtime.
  - 1x kejadian = 3 menit. Jumlah kejadian dibaca dari keterangan ("5x", "5 x", "5 kali", "x5"),
    mis. 5x = 15 menit. Bila tidak ada jumlah di keterangan, dipakai durasi yang tertulis.
  - Laporan teks & gambar menampilkan "5x (15')" (bukan jam palsu).
  - Pengecekan saat Simpan ke Drive: SSD yang durasinya bukan kelipatan 3 menit, tanpa
    durasi/jumlah, atau jumlahnya tidak cocok dengan kolom durasi -> muncul daftar temuan.

Cara pakai (dari folder repo):
    python3 patch-1.6.2.py www/index.html
"""
import shutil
import sys

JS_BLOCK = r'''// ---- SSD (Short Stop Downtime): kolom jam bukan jam sebenarnya, hanya durasi. 1x kejadian = 3 menit ----
function ssdPer(){ return 3; }   // menit per 1x kejadian SSD
function ssdIs(p){ return !!p && dtParse(p).code.toUpperCase() === 'SSD'; }
// jumlah kejadian dari keterangan: "5x", "5 x", "5 kali", "x5" (beberapa angka dijumlah, mis. "3x labeling, 2x sensor")
function ssdCount(p){
  const d = String(p.desc || ''); let n = 0, m, any = false;
  const re = /(?:^|[^\d.:])(\d{1,3})\s*(?:x|kali|kl)\b/gi;
  while((m = re.exec(d))){ n += parseInt(m[1], 10); any = true; }
  if(!any){ m = /\bx\s*(\d{1,3})\b/i.exec(d); if(m){ n = parseInt(m[1], 10); any = true; } }
  return any ? n : 0;
}
// menit SSD: jumlah kejadian x 3; bila tidak ada jumlah, pakai durasi yang tertulis
function ssdMin(p){
  const n = ssdCount(p);
  if(n) return n * ssdPer();
  const m = /(\d+)/.exec(String(p.duration || '')) || /(\d+)/.exec(computeDuration(p.start, p.end) || '');
  return m ? parseInt(m[1], 10) : 0;
}
function ssdN(p){ const n = ssdCount(p); if(n) return n; const m = ssdMin(p); return m && m % ssdPer() === 0 ? m / ssdPer() : 0; }
function ssdShort(p){ const n = ssdN(p), m = ssdMin(p); return n ? n + "x (" + m + "')" : m + "'"; }
function ssdLine(p){ return ssdShort(p) + '  '; }
function ssdClock(p){ return ssdIs(p) ? Object.assign({}, p, { start: '', end: '' }) : p; }   // buang jam palsu untuk logika berbasis jam
function dtMinR(p){ return ssdIs(p) ? ssdMin(p) : parseDurationMinutes(p.duration); }
function ssdDurRow(kat, desc, dur){
  if(String(kat || '').toUpperCase() === 'SSD'){ const n = ssdCount({ desc }); if(n) return n * ssdPer() + "'"; }
  return dur;
}
// Entry: durasi SSD ikut jumlah kejadian di keterangan (mengalahkan hitungan dari jam)
function ssdSyncProblem(localId, idx){
  const de = deEntries.find(d => d.localId === localId), p = de && de.problems[idx];
  if(!p || !ssdIs(p)) return;
  const n = ssdCount(p); if(!n) return;
  const v = n * ssdPer() + "'";
  if(p.duration !== v){ p.duration = v; const el = document.getElementById('dur-' + localId + '-' + idx); if(el) el.value = v; }
}
function ssdCheck(entries){
  const out = [], per = ssdPer();
  (entries || []).forEach(de => (de.problems || []).forEach(p => {
    if(!(String(p.desc || '').trim() || String(p.kategori || '').trim() || String(p.start || '').trim()) || !ssdIs(p)) return;
    const n = ssdCount(p), m = ssdMin(p), typed = parseDurationMinutes(p.duration), who = 'DE ' + (de.deNumber || '?');
    if(n && typed && typed !== m) out.push(who + ": SSD ditulis " + n + "x = " + m + "' tetapi kolom durasi " + typed + "' (yang dipakai " + m + "')");
    else if(!n && !m) out.push(who + ': SSD tanpa durasi / jumlah kejadian (isi mis. "5x" di keterangan)');
    else if(!n && m % per) out.push(who + ": SSD " + m + "' bukan kelipatan " + per + " menit (1x = " + per + "')");
  }));
  return out;
}
function ssdConfirm(data){
  const issues = ssdCheck(data.deEntries); if(!issues.length) return true;
  const lines = issues.slice(0, 8).map(t => '• ' + t).join('\n'), more = issues.length > 8 ? '\n… dan ' + (issues.length - 8) + ' temuan lain' : '';
  return confirm('⚠ Cek downtime SSD: ' + issues.length + ' temuan\n\n' + lines + more + '\n\nTetap simpan ke Drive?');
}

function dtMinutes(p){
  if(ssdIs(p)) return ssdMin(p);'''


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'www/index.html'
    with open(path, encoding='utf-8', newline='') as f:
        s = f.read()
    if 'ssdCount' in s:
        sys.exit('Patch 1.6.2 sudah terpasang di file ini (ssdCount sudah ada). Tidak ada yang diubah.')
    crlf = '\r\n' in s
    if crlf:
        s = s.replace('\r\n', '\n')

    def rep(anchor, new, label, times=1):
        nonlocal s
        n = s.count(anchor)
        if n != times:
            sys.exit(f'GAGAL [{label}]: teks acuan ditemukan {n}x (seharusnya {times}x). File TIDAK diubah.\nAcuan: {anchor[:100]}')
        s = s.replace(anchor, new)

    # 1. fungsi SSD baru + dtMinutes (dipakai Eff Hr / Unplanned laporan, ringkasan, rekap)
    rep('function dtMinutes(p){', JS_BLOCK, 'dtMinutes')
    # 2. baris downtime di laporan teks: SSD tampil "5x (15')" bukan jam
    rep("const line = `${fmt(p.start,'')}–${fmt(p.end,'')} (",
        "const line = ssdIs(p) ? ssdLine(p) : `${fmt(p.start,'')}–${fmt(p.end,'')} (", 'laporan teks')
    # 3. gambar laporan
    rep('if(p.start || p.end) groups.get(key).times.push(',
        'if(ssdIs(p)) groups.get(key).times.push(ssdShort(p)); else if(p.start || p.end) groups.get(key).times.push(', 'gambar laporan')
    # 4. rekap downtime (mingguan/bulanan/periode): menit SSD
    rep("const c = dtParse(p), mn = parseDurationMinutes(p.duration), sp = dtSplitMin(p, mn);",
        "const c = dtParse(p), mn = dtMinR(p), sp = dtSplitMin(p, mn);", 'rekap menit', times=2)
    # 5. jam SSD tidak dipakai untuk pindah tanggal / pecah 00.00
    rep('dtSegments(shift, dStr, p, mn).forEach(sg => {', 'dtSegments(shift, dStr, ssdClock(p), mn).forEach(sg => {', 'rekap tanggal')
    rep('dtSegments(r.shift, r.dStr, p, mnP).forEach(sg => {', 'dtSegments(r.shift, r.dStr, ssdClock(p), mnP).forEach(sg => {', 'efisiensi tanggal')
    # 6. rincian kejadian: kolom Jam menampilkan jumlah (5x (15')) untuk SSD
    rep('kat: c.code, desc: c.text, start: sg.start, end: sg.end, planned: !!c.planned, min: sg.min };',
        "kat: c.code, desc: c.text, start: sg.start, end: sg.end, planned: !!c.planned, min: sg.min, ssd: ssdIs(p) ? ssdShort(p) : '' };", 'event ssd')
    rep("escapeXml(e.start && e.end ? e.start + '\\u2013' + e.end : (e.start || '-'))",
        "e.ssd ? escapeXml(e.ssd) : escapeXml(e.start && e.end ? e.start + '\\u2013' + e.end : (e.start || '-'))", 'kolom jam rekap')
    rep("const detailRow = e => [e.date, e.shift, e.group, 'DE ' + e.de, e.start, e.end, e.kat, e.desc, e.min, e.rdate];",
        "const detailRow = e => [e.date, e.shift, e.group, 'DE ' + e.de, e.start, e.end, e.kat, e.ssd ? e.desc + ' [' + e.ssd + ']' : e.desc, e.min, e.rdate];", 'excel detail')
    # 7. Dashboard Filling-DE & Perbandingan Shift: menit downtime
    rep('const pMin = p => parseInt(p.duration, 10) || parseInt(computeDuration(p.start, p.end), 10) || 0;',
        'const pMin = p => ssdIs(p) ? ssdMin(p) : (parseInt(p.duration, 10) || parseInt(computeDuration(p.start, p.end), 10) || 0);', 'pMin', times=2)
    # 8. sinkron sheet: durasi SSD ikut jumlah kejadian
    rep("duration: Number.isFinite(menit) ? `${menit}'` : computeDuration(stop, start),",
        "duration: ssdDurRow(katApp, desc, Number.isFinite(menit) ? `${menit}'` : computeDuration(stop, start)),", 'sinkron sheet')
    # 9. Entry: durasi SSD ikut jumlah kejadian di keterangan
    rep('function updateProblem(localId, idx, field, value){',
        'function updateProblem(localId, idx, field, value){\n  updateProblemBase(localId, idx, field, value);\n  ssdSyncProblem(localId, idx);\n}\nfunction updateProblemBase(localId, idx, field, value){', 'updateProblem')
    # 10. pengecekan saat Simpan ke Drive
    rep('if(!(await confirmBoxConflicts(data, jsonName, folderId))){',
        "if(!ssdConfirm(data)){ showStatus('Upload dibatalkan — periksa downtime SSD dulu.', 'info'); return; }\n    if(!(await confirmBoxConflicts(data, jsonName, folderId))){", 'cek simpan')

    if crlf:
        s = s.replace('\n', '\r\n')
    shutil.copyfile(path, path + '.bak-1.6.2')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(s)
    print('OK: patch 1.6.2 terpasang di', path, '(cadangan:', path + '.bak-1.6.2)')


if __name__ == '__main__':
    main()
