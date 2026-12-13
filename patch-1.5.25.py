#!/usr/bin/env python3
"""Patch U-Track 1.5.25: roster operator dari Google Sheet (satu sumber untuk semua HP).
Sheet dengan tab A, B, C; kolom: Mulai | Sampai | No. DE | Operator 1 (Box) | Operator 2 (Cap). Satu baris = satu mesin pada satu periode.
Roster dari sheet menggantikan roster bawaan app (ROSTER_PERIODS*) per group; group yang tidak ada di sheet tetap memakai roster bawaan.
Pengaturan -> Database: tempel link sheet, Muat roster, atau "Buat sheet dari data bawaan" (mengisi sheet baru dari roster yang sudah tertanam).
Peringatan otomatis bila tanggal laporan di luar semua periode roster.
Pakai:  python3 patch-1.5.25.py www/index.html
Tiap penggantian harus cocok TEPAT 1x; bila ada yang gagal, file TIDAK diubah."""
import sys, shutil

JS_ROSTER = r"""// ===================== ROSTER OPERATOR DARI GOOGLE SHEET =====================
// Tab A / B / C; kolom: Mulai | Sampai | No. DE | Operator 1 (Box) | Operator 2 (Cap). Satu baris = satu mesin pada satu periode.
// Group yang ada di sheet memakai sheet; group lain tetap memakai roster bawaan (ROSTER_PERIODS*). Tanggal di luar semua periode = operator tidak diisi otomatis.
const ROSTER_KEY = 'utrack_roster_v1', ROSTER_ID_KEY = 'utrack_roster_sheet';
const ROSTER_SHEET_BUILTIN = '';   // isi ID Google Sheet roster di sini bila ingin tertanam di app (semua HP langsung memakainya)
let ROSTER_LIVE = null;            // { at, id, groups: { A: [{from, to, map}], B: [...], C: [...] } }
try{ ROSTER_LIVE = JSON.parse(localStorage.getItem(ROSTER_KEY) || 'null'); }catch(e){ ROSTER_LIVE = null; }
function rosterSheetId(){ let v = ''; try{ v = localStorage.getItem(ROSTER_ID_KEY) || ''; }catch(e){} return planParseSheetId(v) || ROSTER_SHEET_BUILTIN; }
// undefined = tidak ada data sheet untuk group ini (pakai bawaan) | null = tanggal di luar semua periode | objek periode
function rosterLive(group, dateStr){
  const g = String(group || '').trim().slice(-1).toUpperCase();
  const periods = ROSTER_LIVE && ROSTER_LIVE.groups && ROSTER_LIVE.groups[g];
  if(!periods || !periods.length) return undefined;
  let pick = null;
  periods.forEach(p => { if(dateStr && p.from <= dateStr && (!p.to || dateStr <= p.to) && (!pick || p.from >= pick.from)) pick = p; });
  return pick;
}
function rosterDate(v){
  if(typeof v === 'number' && v > 20000) return new Date(Math.round((v - 25569) * 86400000)).toISOString().slice(0, 10);
  const s = String(v == null ? '' : v).trim(); if(!s) return '';
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s); if(m) return m[1] + '-' + m[2] + '-' + m[3];
  return sheetParseDate(s) || '';
}
// rows = isi tab (baris judul boleh tidak di baris pertama). Hasil: [{ from, to, map: { noDE: [op1, op2?] } }] urut tanggal, atau null bila judul tidak ketemu
function rosterParseRows(rows){
  const norm = v => String(v == null ? '' : v).trim().toLowerCase();
  const h = (rows || []).findIndex(r => (r || []).some(c => /^(mulai|dari)\b/.test(norm(c))));
  if(h < 0) return null;
  const hdr = rows[h].map(norm), col = re => hdr.findIndex(x => re.test(x));
  const cFrom = col(/^(mulai|dari)\b/), cTo = col(/^(sampai|s\/d|hingga)\b/), cDe = col(/^(no\.?\s*)?(de|mesin|fm|mc)\b/);
  const c1 = col(/^(operator|opr)\s*1|^box\b/), c2 = col(/^(operator|opr)\s*2|^cap\b/);
  if(cFrom < 0 || cDe < 0 || c1 < 0) return null;
  const by = new Map();
  rows.slice(h + 1).forEach(r => {
    r = r || [];
    const from = rosterDate(r[cFrom]), to = cTo >= 0 ? rosterDate(r[cTo]) : '', no = parseInt(String(r[cDe] == null ? '' : r[cDe]).replace(/\D/g, ''), 10);
    if(!from || !no) return;
    const k = from + '|' + to;
    if(!by.has(k)) by.set(k, { from, to, map: {} });
    const o1 = String(r[c1] == null ? '' : r[c1]).trim(), o2 = c2 >= 0 ? String(r[c2] == null ? '' : r[c2]).trim() : '';
    by.get(k).map[no] = o2 ? [o1, o2] : (o1 ? [o1] : []);
  });
  return [...by.values()].sort((a, b) => a.from.localeCompare(b.from));
}
async function rosterLoad(silent){
  const id = rosterSheetId();
  if(!id){ if(!silent) showStatus('ℹ Isi link Sheet Roster di Pengaturan → Database', 'info'); return false; }
  try{
    await getAccessToken();
    const meta = await (await driveFetch(`https://sheets.googleapis.com/v4/spreadsheets/${id}?fields=sheets.properties(title)`)).json();
    const groups = {};
    for(const t of (meta.sheets || []).map(x => x.properties.title)){
      const m = /^(?:group\s*)?([abc])$/i.exec(t.trim()); if(!m) continue;
      const rg = encodeURIComponent(`'${t.replace(/'/g, "''")}'!A1:F800`);
      const rows = (await (await driveFetch(`https://sheets.googleapis.com/v4/spreadsheets/${id}/values/${rg}?valueRenderOption=UNFORMATTED_VALUE`)).json()).values || [];
      const periods = rosterParseRows(rows);
      if(periods && periods.length) groups[m[1].toUpperCase()] = periods;
    }
    if(!Object.keys(groups).length) throw new Error('Tab A / B / C berisi roster tidak ditemukan. Kolom yang dibaca: Mulai, Sampai, No. DE, Operator 1, Operator 2');
    ROSTER_LIVE = { at: Date.now(), id, groups };
    try{ localStorage.setItem(ROSTER_KEY, JSON.stringify(ROSTER_LIVE)); }catch(e){}
    if(!silent) showStatus('✓ Roster dimuat dari Sheet: ' + rosterSummary(), 'success');
    return true;
  }catch(e){
    if(!silent) showStatus('✕ Gagal memuat roster: ' + (typeof pmErrWhy === 'function' ? pmErrWhy(e) : ((e && e.message) || 'unknown')), 'error');
    return false;
  }
}
function rosterSummary(){
  const g = (ROSTER_LIVE && ROSTER_LIVE.groups) || {};
  return ['A', 'B', 'C'].map(k => 'Group ' + k + ' ' + (g[k] ? g[k].length + ' periode' : 'bawaan')).join(' · ');
}
function rosterInfoText(){
  if(!ROSTER_LIVE || !ROSTER_LIVE.groups) return rosterSheetId() ? 'Sheet terisi, belum dimuat. Tekan Muat roster.' : 'Memakai roster bawaan app (tertanam di kode). Isi link sheet agar roster bisa diubah tanpa update app.';
  const g = ROSTER_LIVE.groups, rng = k => { const p = g[k] && g[k][g[k].length - 1]; return p ? ` (terakhir ${p.from.slice(8)}/${p.from.slice(5, 7)}${p.to ? '–' + p.to.slice(8) + '/' + p.to.slice(5, 7) : ' dst'})` : ''; };
  return 'Dari Sheet · dimuat ' + new Date(ROSTER_LIVE.at).toLocaleString('id-ID') + '. ' + ['A', 'B', 'C'].map(k => 'Group ' + k + ': ' + (g[k] ? g[k].length + ' periode' + rng(k) : 'bawaan app')).join(' · ');
}
// peringatan bila tanggal laporan tidak tercakup roster group yang dipilih
function rosterWarn(){
  const gEl = document.getElementById('meta-group'), group = gEl ? gEl.value : '', date = currentRosterDate();
  if(!hasAutoRoster(group) || !date) return;
  const live = rosterLive(group, date);
  const ok = live !== undefined ? !!live : !!(group === 'DE - Group A' ? rosterForDateA(date) : group === 'DE - Group C' ? rosterForDateC(date) : rosterForDate(date));
  if(!ok) showStatus(`⚠ Roster ${group} tidak mencakup tanggal ${date} — operator tidak terisi otomatis. Perbarui roster di Sheet.`, 'error');
}
// Buat Google Sheet baru berisi roster bawaan app (A, B, C) supaya bisa diedit langsung di sheet
async function rosterCreateSheet(){
  showStatus('Membuat Sheet Roster…', 'info');
  await getAccessToken();
  const folderId = await ensureFolder(), H = { 'Content-Type': 'application/json' };
  const sp = await (await driveFetch('https://sheets.googleapis.com/v4/spreadsheets', { method: 'POST', headers: H,
    body: JSON.stringify({ properties: { title: 'Roster U-Track' }, sheets: ['A', 'B', 'C'].map(t => ({ properties: { title: t, gridProperties: { frozenRowCount: 1 } } })) }) })).json();
  const id = sp.spreadsheetId, src = { A: ROSTER_PERIODS_A, B: ROSTER_PERIODS, C: ROSTER_PERIODS_C };
  const pos = n => { const i = DE_NUMBERS.indexOf(n); return i < 0 ? 999 : i; };
  const data = ['A', 'B', 'C'].map(g => {
    const rows = [['Mulai', 'Sampai', 'No. DE', 'Operator 1 (Box)', 'Operator 2 (Cap)']];
    src[g].forEach(per => Object.keys(per.map).map(Number).sort((a, b) => pos(a) - pos(b) || a - b).forEach(no => { const o = per.map[no] || []; rows.push([per.from, per.to || '', no, o[0] || '', o[1] || '']); }));
    return { range: `'${g}'!A1`, majorDimension: 'ROWS', values: rows };
  });
  await driveFetch(`https://sheets.googleapis.com/v4/spreadsheets/${id}/values:batchUpdate`, { method: 'POST', headers: H, body: JSON.stringify({ valueInputOption: 'USER_ENTERED', data }) });
  try{ await driveFetch(`https://sheets.googleapis.com/v4/spreadsheets/${id}:batchUpdate`, { method: 'POST', headers: H,
    body: JSON.stringify({ requests: (sp.sheets || []).map(s => ({ repeatCell: { range: { sheetId: s.properties.sheetId, startRowIndex: 0, endRowIndex: 1 }, cell: { userEnteredFormat: { textFormat: { bold: true } } }, fields: 'userEnteredFormat.textFormat.bold' } })) }) }); }catch(e){}
  try{ await driveFetch(`https://www.googleapis.com/drive/v3/files/${id}?addParents=${folderId}&removeParents=root&fields=id,parents`, { method: 'PATCH' }); }catch(e){}
  try{ localStorage.setItem(ROSTER_ID_KEY, id); }catch(e){}
  await rosterLoad(true);
  window.open(`https://docs.google.com/spreadsheets/d/${id}/edit`, '_blank');
  showStatus('✓ Sheet Roster dibuat dari data bawaan — edit di sheet, lalu Muat roster. Bagikan ke tim agar HP lain bisa membacanya', 'success');
  return id;
}

"""

CARD = """    + pmCard(setIco('link', 20) + ' Roster operator (Google Sheet)',
      '<div id="setRosterInfo" style="color:var(--muted);font-size:13px;line-height:1.5"></div>'
      + '<div style="' + ROW + '"><span>Link / ID sheet<br><small style="color:var(--muted)">tab A, B, C · Mulai · Sampai · No. DE · Operator 1 (Box) · Operator 2 (Cap)</small></span><input id="setRosterLink" type="text" autocomplete="off" placeholder="' + (rosterSheetId() ? '…' + rosterSheetId().slice(-6) : 'link / ID') + '" style="width:46%;' + inp + '"></div>'
      + '<div style="display:flex;flex-wrap:wrap;gap:10px;margin-top:10px">' + btn('setRosterLoad', 'Muat roster') + btn('setRosterMake', 'Buat sheet dari data bawaan') + btn('setRosterClr', 'Pakai roster bawaan') + '</div>')
"""

HANDLERS = """  {
    const info = () => { const el = q('#setRosterInfo'); if(el) el.textContent = rosterInfoText(); };
    info();
    q('#setRosterLink').onchange = () => {
      const id = planParseSheetId(q('#setRosterLink').value);
      if(!id){ showStatus('✕ Link/ID Google Sheet tidak valid', 'error'); return; }
      try{ localStorage.setItem(ROSTER_ID_KEY, id); }catch(e){}
      q('#setRosterLink').value = ''; q('#setRosterLink').placeholder = '…' + id.slice(-6);
      showStatus('✓ Sheet roster disimpan di HP ini — tekan Muat roster', 'success'); info();
    };
    q('#setRosterLoad').onclick = async () => { await rosterLoad(false); info(); };
    q('#setRosterMake').onclick = async () => {
      if(!confirm('Buat Google Sheet baru "Roster U-Track" berisi roster bawaan app (Group A, B, C)?')) return;
      try{ await rosterCreateSheet(); }catch(e){ showStatus('✕ Gagal membuat sheet: ' + (typeof pmErrWhy === 'function' ? pmErrWhy(e) : ((e && e.message) || 'unknown')), 'error'); }
      info(); q('#setRosterLink').placeholder = rosterSheetId() ? '…' + rosterSheetId().slice(-6) : 'link / ID';
    };
    q('#setRosterClr').onclick = () => {
      if(!confirm('Kembali memakai roster bawaan app? Link sheet roster dihapus dari HP ini.')) return;
      try{ localStorage.removeItem(ROSTER_KEY); localStorage.removeItem(ROSTER_ID_KEY); }catch(e){}
      ROSTER_LIVE = null; info(); q('#setRosterLink').placeholder = 'link / ID'; showStatus('✓ Memakai roster bawaan app', 'success');
    };
  }
"""

def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'www/index.html'
    s = open(path, encoding='utf-8').read()
    errors = []
    def rep(old, new, label, count=1):
        nonlocal s
        n = s.count(old)
        if n != count: errors.append(f'{label}: ditemukan {n}x (harus {count}x)'); return
        s = s.replace(old, new)

    # blok roster harus berada SEBELUM kode yang berjalan saat app dimuat (render awal memanggil operatorsForMachine)
    rep("function hasDualOperators(deNumber){", JS_ROSTER + "function hasDualOperators(deNumber){", 'js')
    rep("  if(group === undefined){ const g = document.getElementById('meta-group'); group = g ? g.value : ''; }\n  if(group === 'DE - Group A'){",
        "  if(group === undefined){ const g = document.getElementById('meta-group'); group = g ? g.value : ''; }\n"
        "  const live = rosterLive(group, dateStr);   // roster dari Google Sheet (bila ada untuk group ini)\n"
        "  if(live !== undefined) return live ? (live.map[machine] || []).slice() : [];\n  if(group === 'DE - Group A'){", 'operators')
    rep("function handleTanggalChange(){\n", "function handleTanggalChange(){\n  setTimeout(rosterWarn, 60);\n", 'warn-tanggal')
    rep("function handleGroupChange(){\n", "function handleGroupChange(){\n  setTimeout(rosterWarn, 60);\n", 'warn-group')
    rep("    + pmCard(setIco('link', 20) + ' Integrasi',", CARD + "    + pmCard(setIco('link', 20) + ' Integrasi',", 'settings-card')
    rep("  q('#setDsp').onchange = () => {", HANDLERS + "  q('#setDsp').onchange = () => {", 'settings-handlers')
    rep("window.addEventListener('load', () => { if(accessToken) skuMasterLoad(); });",
        "window.addEventListener('load', () => { if(accessToken) skuMasterLoad(); });\n"
        "window.addEventListener('load', () => { setTimeout(() => { if(accessToken && rosterSheetId() && (!ROSTER_LIVE || Date.now() - ROSTER_LIVE.at > 6 * 3600e3)) rosterLoad(true); }, 5000); });", 'auto-load')

    if errors:
        print('GAGAL, file tidak diubah:')
        for e in errors: print(' -', e)
        sys.exit(1)
    shutil.copyfile(path, path + '.bak')
    open(path, 'w', encoding='utf-8').write(s)
    print(f'OK: {path} diperbarui (cadangan {path}.bak)')

if __name__ == '__main__':
    main()
