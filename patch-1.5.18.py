#!/usr/bin/env python3
"""Patch U-Track 1.5.18: rekap downtime (harian/mingguan/bulanan) memakai cache per file.
Isi laporan Drive hanya diunduh bila file baru atau berubah (id + modifiedTime), lewat pembaca bersama djRead.
Pakai:  python3 patch-1.5.18.py www/index.html
Tiap penggantian harus cocok TEPAT 1x; bila ada yang gagal, file TIDAK diubah."""
import re, sys, shutil

JS_RC = r"""// ---- Cache rekap downtime: isi tiap laporan Drive dipadatkan (hanya field yang dipakai rekap) & disimpan per file ----
// Diunduh ulang hanya bila file baru atau berubah (id + modifiedTime); daftar file Drive selalu diambil segar.
const rcDateOf = name => { const m = /(\d{4}-\d{2}-\d{2})/.exec(String(name || '')); return m ? m[1] : ''; };
let rcLastStat = { fresh: 0, total: 0 };
function rcCompact(data){
  if(!data || !data.meta || !Array.isArray(data.deEntries)) return null;
  const m = data.meta;
  return { m: { tanggal: m.tanggal || '', shift: m.shift || '', group: m.group || '' },
    e: data.deEntries.map(d => ({
      deNumber: d.deNumber, productType: d.productType || '', finishInfo: d.finishInfo || '', sheetIdle: !!d.sheetIdle, sheetIdleMin: d.sheetIdleMin,
      problems: (d.problems || []).map(p => { const o = { start: p.start || '', end: p.end || '', duration: p.duration || '', kategori: p.kategori || '', desc: p.desc || '' }; if(p.src) o.src = p.src; return o; })
    })) };
}
// laporan (.json) dengan tanggal di rentang fromStr..toStr -> [{ date, rec }] (urutan = terbaru diubah dulu)
async function rcFetchRange(fromStr, toStr){
  await getAccessToken();
  const folderId = await ensureFolder();
  const all = await listAllFilesInFolder(folderId, true);
  const files = all.filter(f => histIsJson(f)).map(f => Object.assign({}, f, { __d: rcDateOf(f.name) })).filter(f => f.__d && f.__d >= fromStr && f.__d <= toStr);
  const fresh = files.filter(f => !djFresh('rc', f)).length;
  const recs = await djRead(files, 'rc', rcCompact, { max: 200, conc: 8, onProgress: (d, t) => { if(t > 3) showStatus('Mengunduh laporan baru… ' + d + '/' + t, 'info'); } });
  rcLastStat = { fresh, total: files.length };
  const out = [];
  files.forEach(f => { if(recs[f.id]) out.push({ date: f.__d, rec: recs[f.id] }); });
  return out;
}

// Ambil semua laporan (Senin-Minggu, Shift 1-3) dari Drive, kumpulkan & jumlahkan durasi problem per keterangan
async function collectWeeklyProblems(){
  const { monday, sunday } = getWeekRange();
  const recs = await rcFetchRange(ymdStr(monday), ymdStr(sunday));
  const problemsMap = {}, isNew = makeDtDeduper();
  recs.forEach(({ date, rec }) => (rec.e || []).forEach(de => (de.problems || []).forEach(p => { if(isNew(date, rec.m.shift || '', de, p)) addRecapItem(problemsMap, p); })));
  const list = Object.values(problemsMap).sort((a,b) => b.totalMinutes - a.totalMinutes);
  return { monday, sunday, list, filesFound: recs.length };
}
"""

JS_MONTHLY = r"""// Ambil semua laporan sepanjang bulan (semua tanggal, Shift 1-3) dari Drive (isi dibaca dari cache per file)
async function collectMonthlyProblems(year, month){ // month: 1-12
  const mm = String(month).padStart(2, '0'), last = new Date(year, month, 0).getDate();
  const recs = await rcFetchRange(`${year}-${mm}-01`, `${year}-${mm}-${String(last).padStart(2, '0')}`);
  const problemsMap = {}, isNew = makeDtDeduper();
  recs.forEach(({ rec }) => (rec.e || []).forEach(de => (de.problems || []).forEach(p => { if(isNew(rec.m.tanggal || '', rec.m.shift || '', de, p)) addRecapItem(problemsMap, p); })));
  const list = Object.values(problemsMap).sort((a,b) => b.totalMinutes - a.totalMinutes);
  return { list, filesFound: recs.length };
}
"""

JS_FETCH = """  const dayBefore = addDays(fromStr, -1);
  const recs = await rcFetchRange(dayBefore, toStr);   // dari cache per file; hanya file baru/berubah yang diunduh
  const byDay = {};
  recs.forEach(r => (byDay[r.date] = byDay[r.date] || []).push({ meta: r.rec.m, deEntries: r.rec.e }));
  const fetched = [dayBefore].concat(days).map(dStr => ({ dStr, datas: byDay[dStr] || [] }));
"""

def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'www/index.html'
    s = open(path, encoding='utf-8').read()
    errors = []

    def rep(old, new, label):
        nonlocal s
        n = s.count(old)
        if n != 1: errors.append(f'{label}: ditemukan {n}x (harus 1x)'); return
        s = s.replace(old, new)

    def rx(pattern, new, label):
        nonlocal s
        n = len(re.findall(pattern, s, re.S))
        if n != 1: errors.append(f'{label}: ditemukan {n}x (harus 1x)'); return
        s = re.sub(pattern, lambda _m: new, s, count=1, flags=re.S)

    # pembaca bersama: konkurensi bisa diatur, dan galat sementara (429/5xx) TIDAK disimpan sebagai "bukan laporan"
    rep("Math.min(DJ.conc, todo.length)", "Math.min(o.conc || DJ.conc, todo.length)", 'djRead-conc')
    rep("        if(isNetErr(err)) throw err;\n        st[f.id] = { mt: f.modifiedTime, v: null };",
        "        if(isNetErr(err) || (err && (err.status === 429 || err.status >= 500))) throw err;   // galat sementara: coba lagi nanti, jangan di-cache\n        st[f.id] = { mt: f.modifiedTime, v: null };", 'djRead-err')

    rx(r"// Ambil semua laporan \(Senin-Minggu[^\n]*\nasync function collectWeeklyProblems\(\)\{.*?\n\}\n(?=\nfunction buildProblemChartSvg\()", JS_RC, 'weekly')
    rx(r"// Ambil semua laporan sepanjang bulan[^\n]*\nasync function collectMonthlyProblems\(year, month\)\{.*?\n\}\n(?=\nasync function generateAndUploadMonthlyRecap\(\))", JS_MONTHLY, 'monthly')

    rep("async function collectPeriodEvents(fromStr, toStr){\n  await getAccessToken();\n  const folderId = await ensureFolder();\n  await listAllFilesInFolder(folderId, true);\n",
        "async function collectPeriodEvents(fromStr, toStr){\n", 'period-head')
    rep("""  const fetched = await Promise.all([addDays(fromStr, -1)].concat(days).map(async dStr => {
    const datas = [];
    const list = await listFilesByNameContains(folderId, dStr);
    for(const f of list){
      try{ datas.push(await (await driveFetch(`https://www.googleapis.com/drive/v3/files/${f.id}?alt=media`)).json()); }
      catch(e){ console.error('Gagal ambil', f.name, e); }
    }
    return { dStr, datas };
  }));
""", JS_FETCH, 'period-fetch')

    rep("showStatus('✓ Rekap siap', 'success');",
        "showStatus('✓ Rekap siap' + (rcLastStat.total ? ' · ' + (rcLastStat.total - rcLastStat.fresh) + ' laporan dari cache, ' + rcLastStat.fresh + ' baru diunduh' : ''), 'success');", 'status')
    rep("['dj_hist', 'dj_pm', ", "['dj_hist', 'dj_pm', 'dj_rc', ", 'clear-cache')
    rep("n('pm') + ' file';", "n('pm') + ' file · Rekap downtime: ' + n('rc') + ' file';", 'cache-info')

    for bad in ('listFilesByNameContains(folderId, dStr)',):
        if bad in s: errors.append('Sisa referensi lama: ' + bad)

    if errors:
        print('GAGAL, file tidak diubah:')
        for e in errors: print(' -', e)
        sys.exit(1)
    shutil.copyfile(path, path + '.bak')
    open(path, 'w', encoding='utf-8').write(s)
    print(f'OK: {path} diperbarui (cadangan {path}.bak)')

if __name__ == '__main__':
    main()
