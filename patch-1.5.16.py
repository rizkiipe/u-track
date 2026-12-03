#!/usr/bin/env python3
"""Patch U-Track 1.5.16:
  1) id HTML ganda (#pg-plan bersarang)
  5) draf otomatis ringan (simpan saat ada perubahan + foto ke IndexedDB)
 10) analisis downtime lanjutan (Pareto, MTBF/MTTR, pola waktu, masalah berulang) + sheet Excel
Pakai:  python3 patch-1.5.16.py www/index.html
Tiap penggantian harus cocok TEPAT 1x; bila ada yang gagal, file TIDAK diubah."""
import re, sys, os, shutil

# ======================= KODE JS YANG DISISIPKAN =======================
JS_DRAFT = r"""// --- Draf ringan: foto disimpan terpisah di IndexedDB, draf teks kecil & hanya disimpan saat ada perubahan ---
let _idb = null;
function idbOpen(){
  return new Promise((res, rej) => {
    if(_idb) return res(_idb);
    if(!window.indexedDB) return rej(new Error('IndexedDB tidak tersedia'));
    const r = indexedDB.open('utrack_draft', 1);
    r.onupgradeneeded = () => r.result.createObjectStore('photos');
    r.onsuccess = () => { _idb = r.result; res(_idb); };
    r.onerror = () => rej(r.error);
  });
}
const idbTx = (mode, fn) => idbOpen().then(db => new Promise((res, rej) => {
  const t = db.transaction('photos', mode), rq = fn(t.objectStore('photos'));
  t.oncomplete = () => res(rq && rq.result); t.onerror = () => rej(t.error); t.onabort = () => rej(t.error);
}));
const idbSet = (k, v) => idbTx('readwrite', s => s.put(v, k));
const idbGet = k => idbTx('readonly', s => s.get(k));
const idbDel = k => idbTx('readwrite', s => s.delete(k));
const idbClear = () => idbTx('readwrite', s => s.clear());
let _photoSig = {}, _photoBusy = false, _photoAgain = false;
async function draftPhotosSync(){
  if(!Object.keys(_photoSig).length && !deEntries.some(e => e.photo)) return;
  if(_photoBusy){ _photoAgain = true; return; }
  _photoBusy = true;
  try{
    do{
      _photoAgain = false;
      const now = {};
      deEntries.forEach(e => { if(e.photo) now[e.localId] = e.photo.length + ':' + e.photo.slice(-40); });
      for(const id of Object.keys(now)){
        if(_photoSig[id] === now[id]) continue;
        const ent = deEntries.find(x => String(x.localId) === id);
        if(ent && ent.photo){ await idbSet('p' + id, ent.photo); _photoSig[id] = now[id]; }
      }
      for(const id of Object.keys(_photoSig)){ if(!(id in now)){ await idbDel('p' + id); delete _photoSig[id]; } }
    }while(_photoAgain);
  }catch(e){ console.warn('draf foto', e); }
  finally{ _photoBusy = false; }
}
function draftPhotosClear(){ _photoSig = {}; if(window.indexedDB) idbClear().catch(() => {}); }
async function draftHydrate(data){
  try{
    for(const e of ((data && data.deEntries) || [])){
      if(e.hasPhoto && !e.photo){ const p = await idbGet('p' + e.localId); if(p) e.photo = p; }
      delete e.hasPhoto;
    }
  }catch(e){ console.warn('draf foto', e); }
  return data;
}
function draftSnapshot(){
  const d = collectData(); delete d.updatedAt;
  d.deEntries = (d.deEntries || []).map(e => { const c = Object.assign({}, e); if(c.photo) c.hasPhoto = true; delete c.photo; return c; });
  return d;
}
function draftSave(){
  try{
    const snap = draftSnapshot();
    const has = snap.deEntries.some(e => String(e.deNumber || '').trim()) || String(snap.meta.pengawas || '').trim() || String(snap.meta.info || '').trim();
    if(!has) return;
    draftPhotosSync();
    const j = JSON.stringify(snap);
    if(j === _draftLast) return;
    localStorage.setItem(DRAFT_KEY, JSON.stringify({ at: Date.now(), data: snap }));
    _draftLast = j;
  }catch(e){}
}
function draftClear(){ try{ localStorage.removeItem(DRAFT_KEY); }catch(e){} _draftLast = ''; draftPhotosClear(); }
"""

JS_DIRTY = r"""let _draftDirty = false, _draftTimer = 0;
function draftFlush(){ clearTimeout(_draftTimer); if(!_draftDirty) return; _draftDirty = false; draftSave(); }
function draftDirty(){ _draftDirty = true; clearTimeout(_draftTimer); _draftTimer = setTimeout(draftFlush, 2000); }
['input', 'change'].forEach(ev => document.addEventListener(ev, e => { const t = e.target; if(t && t.closest && t.closest('#pg-de')) draftDirty(); }, true));
setInterval(() => { if(_draftDirty) draftFlush(); }, 20000);"""

JS_ANALYSIS = r"""// ===================== ANALISIS DOWNTIME LANJUTAN (Pareto, MTBF/MTTR, pola waktu, masalah berulang) =====================
// Hanya downtime UNPLANNED dari laporan Drive (days = hasil periodViews().unp). Tidak memakai data rework/reject.
const dtNormDesc = t => String(t || '').toLowerCase().replace(/\s+/g, ' ').trim();
const dtDur = m => m == null ? '-' : (m >= 120 ? (m / 60).toFixed(1).replace('.', ',') + ' j' : Math.round(m) + "'");
function dtAnalyze(days){
  const ev = days.flatMap(d => d.events);
  const keyOf = e => [e.rdate, e.shift, e.de, e.kat, dtNormDesc(e.desc)].join('|');
  // downtime yang melewati 00.00 dipecah 2 bagian; bagian kedua tidak dihitung sebagai kejadian baru
  const endKeys = new Set(ev.filter(e => e.end === '00:00').map(keyOf));
  const isCont = e => e.moved && e.start === '00:00' && endKeys.has(keyOf(e));
  const uniq = ev.filter(e => !isCont(e));
  const total = ev.reduce((s, e) => s + e.min, 0);
  const pareto = (keyFn, labelFn) => {
    const m = {};
    ev.forEach(e => { const k = keyFn(e), r = m[k] || (m[k] = { key: k, label: labelFn(e), min: 0, n: 0 }); r.min += e.min; if(!isCont(e)) r.n++; });
    const arr = Object.values(m).sort((a, b) => b.min - a.min || b.n - a.n);
    let c = 0;
    arr.forEach(x => { x.cumBefore = total ? c / total * 100 : 0; c += x.min; x.pct = total ? x.min / total * 100 : 0; x.cum = total ? c / total * 100 : 0; });
    return arr;
  };
  const byCat = pareto(e => e.kat, e => e.kat);
  const byDesc = pareto(e => e.kat + '|' + dtNormDesc(e.desc), e => '[' + e.kat + '] ' + e.desc);
  // MTTR = rata-rata lama perbaikan; MTBF = jam produktif (Eff Hr - unplanned) per kejadian
  const perf = {}, cnt = {};
  days.forEach(d => (d.perf || []).forEach(p => { const r = perf[p.de] || (perf[p.de] = { eff: 0, unp: 0 }); r.eff += p.eff; r.unp += p.unplanned; }));
  uniq.forEach(e => { (cnt[e.de] = cnt[e.de] || { n: 0, min: 0 }).n++; });
  ev.forEach(e => { (cnt[e.de] = cnt[e.de] || { n: 0, min: 0 }).min += e.min; });
  const mach = [...new Set(Object.keys(perf).concat(Object.keys(cnt)))].map(de => {
    const p = perf[de] || { eff: 0, unp: 0 }, c = cnt[de] || { n: 0, min: 0 }, up = Math.max(0, p.eff - p.unp);
    return { de, n: c.n, min: c.min, eff: p.eff, up, mttr: c.n ? c.min / c.n : null, mtbf: c.n ? up / c.n : null, avail: p.eff > 0 ? Math.max(0, Math.min(100, up / p.eff * 100)) : null };
  });
  mach.sort((a, b) => ((a.mtbf == null) - (b.mtbf == null)) || ((a.mtbf || 0) - (b.mtbf || 0)) || String(a.de).localeCompare(String(b.de), undefined, { numeric: true }));
  const T = mach.reduce((a, m) => ({ n: a.n + m.n, min: a.min + m.min, eff: a.eff + m.eff, up: a.up + m.up }), { n: 0, min: 0, eff: 0, up: 0 });
  const all = { n: T.n, min: T.min, mttr: T.n ? T.min / T.n : null, mtbf: T.n ? T.up / T.n : null, avail: T.eff > 0 ? Math.max(0, Math.min(100, T.up / T.eff * 100)) : null };
  // pola waktu
  const hour = Array(24).fill(0), shift = {};
  ev.forEach(e => {
    const m = timeToMin(e.start); if(m !== null) hour[Math.floor(m / 60) % 24] += e.min;
    const r = shift[e.shift || '-'] || (shift[e.shift || '-'] = { min: 0, n: 0 }); r.min += e.min; if(!isCont(e)) r.n++;
  });
  // masalah berulang (mesin + kategori + keterangan sama, minimal 2x)
  const rp = {};
  uniq.forEach(e => {
    const k = [e.de, e.kat, dtNormDesc(e.desc)].join('|'), r = rp[k] || (rp[k] = { de: e.de, kat: e.kat, desc: e.desc, n: 0, min: 0, days: new Set() });
    r.n++; r.min += e.min; r.days.add(e.date);
  });
  const repeat = Object.values(rp).filter(r => r.n >= 2).map(r => Object.assign({}, r, { days: r.days.size, avg: r.min / r.n })).sort((a, b) => b.min - a.min).slice(0, 8);
  const longest = uniq.slice().sort((a, b) => b.min - a.min).slice(0, 5);
  return { total, count: uniq.length, byCat, byDesc, mach, all, hour, shift, repeat, longest };
}
function dtParetoRows(arr){
  const top = arr.slice(0, 10), mx = Math.max(1, ...top.map(x => x.min));
  return top.map(x => {
    const vital = x.cumBefore < 80;
    return `<div style="display:flex;align-items:center;gap:8px;padding:4px 0;font-size:12.5px"><div style="flex:0 0 36%;min-width:0;overflow-wrap:anywhere;${vital ? '' : 'color:var(--muted)'}">${escapeXml(x.label)}</div><div style="flex:1;height:10px;background:var(--line);border-radius:6px;overflow:hidden"><div style="width:${(x.min / mx * 100).toFixed(1)}%;height:100%;background:${vital ? 'var(--red)' : 'var(--muted)'}"></div></div><div style="flex:0 0 auto;text-align:right;font-family:'IBM Plex Mono',monospace;font-size:11.5px;white-space:nowrap">${x.min}' · ${x.pct.toFixed(0)}% · Σ${x.cum.toFixed(0)}%</div></div>`;
  }).join('');
}
function dtAnalysisHtml(days){
  const a = dtAnalyze(days);
  if(!a.total) return '';
  const stat = (l, v, hue) => `<div class="fx-stat" style="--h:${hue}"><small>${l}</small><b>${v}</b></div>`;
  const dash = '<span style="color:var(--muted)">-</span>';
  let h = rcSub('Analisis lanjutan downtime');
  h += `<div style="font-size:11.5px;color:var(--muted);margin-bottom:8px;line-height:1.5">Hanya downtime unplanned pada periode &amp; filter mesin yang dipilih. MTTR = rata-rata lama tiap kejadian. MTBF = jam produktif (Eff Hr &minus; Unplanned) per kejadian; makin besar makin jarang berhenti. Availability = (Eff Hr &minus; Unplanned) &divide; Eff Hr.</div>`;
  h += `<div class="fx-stats">${stat('Kejadian', a.count, 190)}${stat('MTTR', dtDur(a.all.mttr), 38)}${stat('MTBF', dtDur(a.all.mtbf), 150)}${stat('Availability', a.all.avail == null ? '-' : a.all.avail.toFixed(1) + '%', 260)}</div>`;
  // ringkasan otomatis
  const k3 = Math.min(3, a.byDesc.length), t3 = a.byDesc[k3 - 1], worst = a.mach.find(m => m.mtbf != null);
  h += `<div style="margin:10px 0;padding:10px 12px;border:1px solid var(--line);border-radius:10px;font-size:12.5px;line-height:1.6">`
    + `• ${k3} masalah teratas = <b>${t3.cum.toFixed(0)}%</b> dari total ${a.total} menit downtime.`
    + (worst ? `<br>• MTBF terendah: <b>DE ${escapeXml(worst.de)}</b> (${dtDur(worst.mtbf)} antar kejadian, ${worst.n}x, MTTR ${dtDur(worst.mttr)}).` : '')
    + (a.repeat.length ? `<br>• Masalah berulang terbesar: <b>DE ${escapeXml(a.repeat[0].de)}</b> [${escapeXml(a.repeat[0].kat)}] ${escapeXml(a.repeat[0].desc)} (${a.repeat[0].n}x, ${a.repeat[0].min}').` : '') + `</div>`;
  // Pareto
  h += rcSub('Pareto per kategori (menit)') + `<div style="font-size:11px;color:var(--muted);margin-bottom:4px">Merah = penyumbang sampai 80% total (prioritas perbaikan). Σ = persen kumulatif.</div>` + dtParetoRows(a.byCat);
  h += rcSub('Pareto per keterangan (10 teratas)') + dtParetoRows(a.byDesc);
  // MTBF / MTTR
  h += rcSub('MTBF · MTTR · Availability per mesin');
  const rows = a.mach.map(m => ['<b>DE ' + escapeXml(m.de) + '</b>', m.n + 'x', rcMin(m.min), m.mttr == null ? dash : dtDur(m.mttr), m.mtbf == null ? '<span style="color:var(--green)">tanpa kejadian</span>' : dtDur(m.mtbf), m.avail == null ? dash : m.avail.toFixed(1) + '%']);
  rows.push(['<b>Semua</b>', a.all.n + 'x', rcMin(a.all.min), a.all.mttr == null ? dash : dtDur(a.all.mttr), a.all.mtbf == null ? dash : dtDur(a.all.mtbf), a.all.avail == null ? dash : a.all.avail.toFixed(1) + '%']);
  h += rcTable([['Mesin'], ['Kejadian', 'right'], ['Total', 'right'], ['MTTR', 'right'], ['MTBF', 'right'], ['Availability', 'right']], rows, 460);
  // pola waktu
  h += rcSub('Pola waktu');
  const sh = Object.keys(a.shift).sort();
  h += rcTable([['Shift'], ['Kejadian', 'right'], ['Total', 'right'], ['Rata-rata', 'right']], sh.map(k => [escapeXml(k), a.shift[k].n + 'x', rcMin(a.shift[k].min), a.shift[k].n ? dtDur(a.shift[k].min / a.shift[k].n) : dash]), 300);
  const hmx = Math.max(1, ...a.hour);
  h += `<div style="margin-top:10px;font-size:11px;color:var(--muted)">Menit downtime menurut jam mulai</div><div style="display:flex;align-items:flex-end;gap:2px;height:64px;margin-top:4px">`
    + a.hour.map((v, i) => `<div title="${String(i).padStart(2, '0')}.00: ${v}'" style="flex:1;height:${(v / hmx * 100).toFixed(1)}%;min-height:${v ? 2 : 0}px;background:var(--red);border-radius:2px 2px 0 0"></div>`).join('')
    + `</div><div style="display:flex;justify-content:space-between;font-size:10px;color:var(--muted);margin-top:2px"><span>00</span><span>06</span><span>12</span><span>18</span><span>23</span></div>`;
  // berulang & terpanjang
  if(a.repeat.length){
    h += rcSub('Masalah berulang (mesin + keterangan sama, min. 2x)');
    h += rcTable([['Mesin'], ['Masalah'], ['Kejadian', 'right'], ['Hari', 'right'], ['Total', 'right'], ['Rata-rata', 'right']],
      a.repeat.map(r => ['DE ' + escapeXml(r.de), rcKat(r.kat) + ' ' + escapeXml(r.desc), r.n + 'x', r.days, rcMin(r.min), dtDur(r.avg)]), 460);
  }
  h += rcSub('Kejadian terpanjang');
  h += rcTable([['Tanggal'], ['Mesin'], ['Masalah'], ['Menit', 'right']],
    a.longest.map(e => [e.date.slice(8) + '/' + e.date.slice(5, 7) + (e.shift && e.shift !== '-' ? ' · ' + escapeXml(e.shift.replace('Shift ', 'S')) : ''), 'DE ' + escapeXml(e.de), rcKat(e.kat) + ' ' + escapeXml(e.desc), rcMin(e.min)]), 400);
  return h;
}
"""

JS_XLSX = r"""  // 4b. Analisis lanjutan: Pareto + MTBF/MTTR (unplanned)
  if(all.length){
    const an = dtAnalyze(unp);
    ws = wb.addWorksheet('Pareto Kategori');
    head(ws, ['Kategori', 'Menit', 'Kejadian', '%', '% Kumulatif'], [16, 12, 12, 10, 14]);
    an.byCat.forEach(x => ws.addRow([x.label, x.min, x.n, +x.pct.toFixed(1), +x.cum.toFixed(1)]));
    ws = wb.addWorksheet('Pareto Keterangan');
    head(ws, ['Masalah', 'Menit', 'Kejadian', '%', '% Kumulatif'], [60, 12, 12, 10, 14]);
    an.byDesc.forEach(x => ws.addRow([x.label, x.min, x.n, +x.pct.toFixed(1), +x.cum.toFixed(1)]));
    ws = wb.addWorksheet('MTBF-MTTR');
    head(ws, ['Mesin', 'Kejadian', 'Total Menit', 'MTTR (mnt)', 'Jam Produktif (mnt)', 'MTBF (mnt)', 'Availability %'], [12, 11, 13, 12, 18, 12, 15]);
    an.mach.forEach(m => ws.addRow(['DE ' + m.de, m.n, m.min, m.mttr == null ? '' : +m.mttr.toFixed(1), m.up, m.mtbf == null ? '' : +m.mtbf.toFixed(1), m.avail == null ? '' : +m.avail.toFixed(1)]));
    bold(ws.addRow(['SEMUA', an.all.n, an.all.min, an.all.mttr == null ? '' : +an.all.mttr.toFixed(1), '', an.all.mtbf == null ? '' : +an.all.mtbf.toFixed(1), an.all.avail == null ? '' : +an.all.avail.toFixed(1)]));
  }

"""

CHECK_IDS = r"""// Cek id HTML ganda (di luar <script>). Pakai: node scripts/check-ids.mjs www/index.html
import { readFileSync } from 'node:fs';
const file = process.argv[2] || 'www/index.html';
const html = readFileSync(file, 'utf8').replace(/<script[\s\S]*?<\/script>/gi, '').replace(/<!--[\s\S]*?-->/g, '');
const seen = new Map();
for (const m of html.matchAll(/\sid="([^"]+)"/g)) seen.set(m[1], (seen.get(m[1]) || 0) + 1);
const dup = [...seen].filter(([, n]) => n > 1);
if (dup.length) { console.error('ID ganda: ' + dup.map(([k, n]) => `${k} (${n}x)`).join(', ')); process.exit(1); }
console.log('OK: tidak ada id ganda (' + seen.size + ' id diperiksa)');
"""

# ======================= PENERAPAN =======================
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

    # ---- 1. id ganda ----
    rep('<div class="page" id="pg-plan">\n  <div class="page" id="pg-plan">\n', '<div class="page" id="pg-plan">\n', '1-pg-plan')

    # ---- 5. draf ringan ----
    rx(r"function draftSnapshot\(withPhoto\)\{.*?function draftClear\(\)\{[^\n]*\n", JS_DRAFT, '5-draft-block')
    rep("  try{ jbBuild(); }catch(_){}\n}\n\nfunction showStatus(msg, type){",
        "  try{ jbBuild(); }catch(_){}\n  try{ draftDirty(); }catch(_){}\n}\n\nfunction showStatus(msg, type){", '5-render-hook')
    rep("setInterval(draftSave, 4000);\n", JS_DIRTY + "\n", '5-interval')
    rep("""  document.getElementById('draftAskLoad').onclick = () => {
    bg.remove();
    try{ populateFromData(o.data); showStatus""",
        """  document.getElementById('draftAskLoad').onclick = async () => {
    bg.remove();
    try{ await draftHydrate(o.data); populateFromData(o.data); showStatus""", '5-ask-load')
    rep("""    if(pendExists('de') && age <= DRAFT_PENDING_MAX_MS){
      populateFromData(o.data);
      showStatus('↺ Draf dipulihkan (' + draftAgeText(age) + ')', 'info');
      return;
    }""",
        """    if(pendExists('de') && age <= DRAFT_PENDING_MAX_MS){
      draftHydrate(o.data).then(() => { populateFromData(o.data); showStatus('↺ Draf dipulihkan (' + draftAgeText(age) + ')', 'info'); });
      return;
    }""", '5-restore-pending')

    # ---- 10. analisis downtime ----
    rep("function renderPeriodRecap(){", JS_ANALYSIS + "\nfunction renderPeriodRecap(){", '10-func')
    rep("  h += U.length ? recapSection(unp) : '<div class=\"hist-empty\" style=\"margin-top:10px;\">Tidak ada downtime unplanned.</div>' + perfHtml(unp);\n",
        "  h += U.length ? recapSection(unp) : '<div class=\"hist-empty\" style=\"margin-top:10px;\">Tidak ada downtime unplanned.</div>' + perfHtml(unp);\n  if(U.length) h += dtAnalysisHtml(unp);\n", '10-render')
    rep("  // 5. Planned DT (terpisah)\n  if(plAll.length){", JS_XLSX + "  // 5. Planned DT (terpisah)\n  if(plAll.length){", '10-xlsx')

    for bad in ('withPhoto', 'setInterval(draftSave'):
        if bad in s: errors.append('Sisa referensi lama: ' + bad)
    if s.count('id="pg-plan"') != 1: errors.append('id pg-plan tidak tunggal')

    if errors:
        print('GAGAL, file tidak diubah:')
        for e in errors: print(' -', e)
        sys.exit(1)

    shutil.copyfile(path, path + '.bak')
    open(path, 'w', encoding='utf-8').write(s)
    sd = os.path.join(os.path.dirname(os.path.abspath(path)), '..', 'scripts')
    os.makedirs(sd, exist_ok=True)
    cp = os.path.join(sd, 'check-ids.mjs')
    if not os.path.exists(cp): open(cp, 'w', encoding='utf-8').write(CHECK_IDS)
    print(f'OK: {path} diperbarui (cadangan {path}.bak). Dibuat/ada: scripts/check-ids.mjs')

if __name__ == '__main__':
    main()
