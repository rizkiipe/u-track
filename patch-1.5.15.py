#!/usr/bin/env python3
"""Terapkan perubahan U-Track 1.5.15 ke www/index.html.
Pakai:  python3 patch-1.5.15.py www/index.html
Tiap penggantian dicek harus cocok TEPAT 1x. Bila ada yang gagal, file TIDAK diubah."""
import re, sys, shutil

path = sys.argv[1] if len(sys.argv) > 1 else 'www/index.html'
src = open(path, encoding='utf-8').read()
s = src
errors = []

def rep(old, new, label):
    global s
    n = s.count(old)
    if n != 1:
        errors.append(f'{label}: ditemukan {n}x (harus 1x)')
        return
    s = s.replace(old, new)

def rx(pattern, new, label, flags=re.S):
    global s
    m = re.findall(pattern, s, flags)
    if len(m) != 1:
        errors.append(f'{label}: ditemukan {len(m)}x (harus 1x)')
        return
    s = re.sub(pattern, lambda _m: new, s, count=1, flags=flags)

# ---------- A. Cache Plan vs Aktual ----------
rep("let DP = { plans:{}, sel:'', day:'', view:'plan', shift:0, act:{}, actBusy:false, actMsg:'' };",
    "const DP_ACT_KEY = 'utrack_dp_act', DP_ACT_STALE_MS = 10 * 60 * 1000;\n"
    "let DP = { plans:{}, sel:'', day:'', view:'plan', shift:0, act:{}, actBusy:false, actMsg:'' };", 'A1')

rep("  try{ DP.plans = JSON.parse(localStorage.getItem(DP_KEY) || '{}') || {}; }catch(e){ DP.plans = {}; }\n",
    "  try{ DP.plans = JSON.parse(localStorage.getItem(DP_KEY) || '{}') || {}; }catch(e){ DP.plans = {}; }\n"
    "  try{ DP.act = JSON.parse(localStorage.getItem(DP_ACT_KEY) || '{}') || {}; }catch(e){ DP.act = {}; }\n", 'A2')

NEW_ACT = r"""function dpActSave(){
  try{
    const ks = Object.keys(DP.act).sort();
    while(ks.length > 3) delete DP.act[ks.shift()];   // simpan maks. 3 bulan
    localStorage.setItem(DP_ACT_KEY, JSON.stringify(DP.act));
  }catch(e){}
}
// bulan lampau yang sudah diambil setelah bulannya lewat = final, tidak perlu dimuat lagi
function dpActStale(mk){
  const a = DP.act[mk]; if(!a) return true;
  if(mk < dpToday().slice(0, 7) && isoDateStr(new Date(a.at)).slice(0, 7) > mk) return false;
  return Date.now() - (a.chk || a.at || 0) > DP_ACT_STALE_MS;
}
function dpActAuto(){
  const p = dpCur(); if(!p || DP.actBusy || window.__swiping) return;
  if(!(accessToken || IS_NATIVE)) return;
  if(Date.now() - (DP.actTry || 0) < 60000) return;
  const months = [...new Set(p.days.filter(d => d.rows.length).map(d => d.date.slice(0, 7)))];
  if(!months.some(m => dpActStale(m))) return;
  DP.actTry = Date.now(); dpLoadActual(false, true);
}
async function dpLoadActual(force, quiet){
  const p = dpCur(); if(!p || DP.actBusy) return;
  DP.actBusy = true; if(!quiet) DP.actMsg = 'Menghubungkan ke Google…'; dpRender();
  try{
    const months = [...new Set(p.days.filter(d => d.rows.length).map(d => d.date.slice(0, 7)))];
    let fetched = 0;
    for(const mk of months){
      if(!EFF_FILES[mk]) throw new Error(`File DSP ${effMonthLabel(mk)} belum terdaftar di app. Buka menu Efisiensi Mesin sekali agar file bulan itu ditemukan, lalu coba lagi.`);
      await getAccessToken();
      // cek murah: waktu terakhir file DSP diubah; kalau sama dengan cache, tidak perlu unduh ulang
      let mt = '';
      try{ mt = ((await (await driveFetch(`https://www.googleapis.com/drive/v3/files/${EFF_FILES[mk]}?fields=modifiedTime&supportsAllDrives=true`)).json()).modifiedTime) || ''; }
      catch(e){ if(isNetErr(e)) throw e; }
      const old = DP.act[mk];
      if(!force && old && mt && old.mt === mt){ old.chk = Date.now(); continue; }
      if(!quiet){ DP.actMsg = 'Mengambil DSP ' + effMonthLabel(mk) + '…'; dpRender(); }
      const src = await dpOpenSource(EFF_FILES[mk]);
      const tabs = src.tabs.filter(t => /^\d{1,2}$/.test(String(t).trim()));
      const got = await src.rowsOf(tabs), days = {};
      got.forEach(g => { days[String(g.name).trim().padStart(2, '0')] = effParseTab(g.rows).fm; });
      DP.act[mk] = { days, at: Date.now(), chk: Date.now(), mt };
      fetched++;
    }
    dpActSave();
    const t = new Date().toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit' });
    DP.actMsg = fetched ? '🟢 Aktual diperbarui ' + t : '🟢 Aktual sudah terbaru (DSP tidak berubah) · dicek ' + t;
  }catch(e){
    DP.actMsg = '🔴 ' + ((e && e.message) || 'Gagal memuat aktual') + (Object.keys(DP.act).length ? ' — memakai data tersimpan' : '');
  }
  finally{ DP.actBusy = false; dpRender(); }
}
"""
rx(r"async function dpLoadActual\(\)\{.*?\n\}\n(?=function dpActFor\()", NEW_ACT, 'A3/A4')

rep("🔄 Muat aktual DSP", "🔄 Periksa pembaruan DSP", 'A5a')
rep("'Aktual sudah dimuat.'",
    "'📦 Aktual tersimpan di HP' + (DP.act[DP.day.slice(0, 7)] ? ' (dicek ' + new Date(DP.act[DP.day.slice(0, 7)].chk || DP.act[DP.day.slice(0, 7)].at).toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit' }) + ')' : '')", 'A5b')

rep("  host.innerHTML = h;\n}\n\n// ---- aksi ----",
    "  host.innerHTML = h;\n  if(DP.view === 'act') dpActAuto();\n}\n\n// ---- aksi ----", 'A6')
rep("DP.day = ''; DP.act = {}; DP.actMsg = ''; dpSave();", "DP.day = ''; DP.actMsg = ''; dpSave();", 'A7')

# ---------- B. Cache Perbandingan Shift ----------
rep("const CMP = { key: '', prev: [], busy: false, msg: '', at: 0, open: false, html: '' };",
    "const CMP = { key: '', prev: [], busy: false, msg: '', at: 0, open: false, html: '' };\n"
    "function cmpPersist(){\n"
    "  try{ localStorage.setItem('utrack_cmp', JSON.stringify({ key: CMP.key, at: CMP.at,\n"
    "    prev: CMP.prev.map(x => Object.assign({}, x, { entries: (x.entries || []).map(e => { const c = Object.assign({}, e); delete c.photo; return c; }) })) })); }catch(e){}\n"
    "}\n"
    "(function cmpRestore(){\n"
    "  try{\n"
    "    const c = JSON.parse(localStorage.getItem('utrack_cmp') || 'null');\n"
    "    if(c && c.key && Array.isArray(c.prev) && c.prev.length === 2){\n"
    "      CMP.key = c.key; CMP.prev = c.prev; CMP.at = c.at || 0;\n"
    "      CMP.msg = '📦 Tersimpan ' + new Date(CMP.at).toLocaleString('id-ID', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: 'short' });\n"
    "    }\n"
    "  }catch(e){}\n"
    "})();", 'B1')
rep("CMP.msg = '🟢 Dimuat ' + new Date().toLocaleTimeString('id-ID');",
    "CMP.msg = '🟢 Dimuat ' + new Date().toLocaleTimeString('id-ID');\n    cmpPersist();", 'B2')
rep("Date.now() - CMP.at > 5 * 60000", "Date.now() - CMP.at > 30 * 60000", 'B3')

# ---------- C. Kode mati ----------
rep('<div id="modalBg"></div><div id="imageModalBg"></div>\n', '', 'C-html1')
rep('<div id="historyModal"></div>\n', '', 'C-html2')
rep('#modalBg,#imageModalBg,#historyModal{display:none!important}\n', '', 'C-css1')
n_css = len(re.findall(r'(?m)^[ \t]*#imageModalBg[^\n]*\n', s))
if n_css < 1: errors.append('C-css2: baris #imageModalBg tidak ditemukan')
s = re.sub(r'(?m)^[ \t]*#imageModalBg[^\n]*\n', '', s)

rep("function generateLaporan(){ reportImageGroup = 'all'; generateReport(); generateDeImage(); }",
    "function generateLaporan(){ reportImageGroup = 'all'; renderReportText(); generateDeImage(); }", 'C-js1')
rep("function generateReport(){\n  renderReportText();\n  document.getElementById('modalBg').classList.add('open');\n}\n\n"
    "function closeModal(){ document.getElementById('modalBg').classList.remove('open'); }\n\n", '', 'C-js2')
rep("function closeImageModal(){ document.getElementById('imageModalBg').classList.remove('open'); }\n\n", '', 'C-js3')
rep("    document.getElementById('imageModalBg').classList.add('open');\n", '', 'C-js4')
rep("  const modal = document.getElementById('historyModal');\n  const list = document.getElementById('historyList');",
    "  const list = document.getElementById('historyList');", 'C-js5a')
rep("  list.innerHTML = '<div class=\"hist-empty\">Memuat…</div>';\n  modal.classList.add('open');\n  try{",
    "  list.innerHTML = '<div class=\"hist-empty\">Memuat…</div>';\n  try{", 'C-js5b')
rep("function closeHistory(){ document.getElementById('historyModal').classList.remove('open'); showSub('de','entry'); }",
    "function closeHistory(){ showSub('de','entry'); }", 'C-js6')
rep("  generateReport, setReportLine, closeModal, copyReport,", "  setReportLine, copyReport,", 'C-js7a')
rep("generateDeImage, closeImageModal, copyImage,", "generateDeImage, copyImage,", 'C-js7b')

# ---------- D. Bersihkan cache ----------
rep("['dj_hist', 'dj_pm', 'pm_wc_v2', 'pm_dash_v1', 'planCache'].forEach",
    "['dj_hist', 'dj_pm', 'pm_wc_v2', 'pm_dash_v1', 'planCache', 'utrack_dp_act', 'utrack_cmp', 'eff_cache_v1'].forEach", 'D1')
rep("DJ.mem = {}; pmWC = { wk: 0,", "DP.act = {}; CMP.key = ''; CMP.prev = []; DJ.mem = {}; pmWC = { wk: 0,", 'D2')

# sisa referensi yang akan merusak app
for bad in ("getElementById('modalBg')", "getElementById('imageModalBg')", "getElementById('historyModal')", 'generateReport(', 'closeModal(', 'closeImageModal('):
    if bad in s: errors.append(f'Sisa referensi: {bad}')

if errors:
    print('GAGAL, file tidak diubah:')
    for e in errors: print(' -', e)
    sys.exit(1)

shutil.copyfile(path, path + '.bak')
open(path, 'w', encoding='utf-8').write(s)
print(f'OK: {path} diperbarui (cadangan: {path}.bak). Baris CSS #imageModalBg dihapus: {n_css}')
