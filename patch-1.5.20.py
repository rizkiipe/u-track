#!/usr/bin/env python3
"""Patch U-Track 1.5.20: Material Akhir Shift dikelompokkan & diurutkan per SKU di tiap line, hanya DE yang jalan (bisa diganti 'Semua mesin').
HARUS dijalankan SETELAH patch-1.5.19.py (mengganti blok kode Material Akhir Shift dari 1.5.19).
Pakai:  python3 patch-1.5.20.py www/index.html
Tiap penggantian harus cocok TEPAT 1x; bila ada yang gagal, file TIDAK diubah."""
import re, sys, shutil

JS_MAT = r"""// ===================== MATERIAL AKHIR SHIFT (Laporan): stok Straw/Cap + Karton per mesin, dikelompokkan per SKU, siap salin =====================
const MAT = { fmt: 'rinci', scope: 'jalan', list: [], secs: [] };
try{
  MAT.fmt = localStorage.getItem('utrack_mat_fmt') === 'ringkas' ? 'ringkas' : 'rinci';
  MAT.scope = localStorage.getItem('utrack_mat_scope') === 'semua' ? 'semua' : 'jalan';
}catch(e){}
const matHas = v => v !== undefined && v !== null && String(v).trim() !== '';
const matLabel = d => ['54', '56', '58'].includes(String(d.deNumber)) ? 'Cap' : 'Straw';
// DE yang jalan = bukan idle dan statusnya bukan "Belum jalan"
const matRunning = d => !deIsIdle(d) && d.status !== 'belum';
// SKU untuk pengelompokan: kalau mesin ganti produk (A → B), pakai produk TERAKHIR karena stok dihitung di akhir shift
const matSkuOf = d => ((d.skuList && d.skuList.length) ? String(d.skuList[d.skuList.length - 1]) : String(d.productType || '')).trim();
const matCmp = (a, b) => String(a).localeCompare(String(b), 'id', { numeric: true, sensitivity: 'base' });
function matData(){
  // mesin yang sama diinput 2x (ganti produk) digabung seperti di laporan; stok diambil dari input terakhir
  const entries = mergeDuplicateDe(groupEntriesByDeNumber(deEntries)).filter(d => d.deNumber && (reportLineFilter === 'both' || d.line === reportLineFilter));
  const hasData = d => matHas(d.stokStraw) || matHas(d.stokKarton) || matHas(d.lotTerakhirStraw) || matHas(d.lotTerakhirKarton);
  const onlyRun = MAT.scope === 'jalan';
  const shown = entries.filter(d => hasData(d) && (!onlyRun || matRunning(d)));
  const hidden = onlyRun ? entries.filter(d => hasData(d) && !matRunning(d)).length : 0;
  const empty = entries.filter(d => !hasData(d) && matRunning(d));
  // per line -> per SKU (A-Z, angka urut alami; tanpa SKU di akhir) -> per nomor DE
  const secs = [['Line Tetrapak', 'utama'], ['Line Combibloc', 'combibloc']].map(([title, line]) => {
    const by = new Map();
    shown.filter(d => d.line === line).forEach(d => { const k = matSkuOf(d); if(!by.has(k)) by.set(k, []); by.get(k).push(d); });
    const groups = [...by.entries()].map(([sku, items]) => ({ sku, items: items.sort((a, b) => Number(a.deNumber) - Number(b.deNumber)) }))
      .sort((a, b) => (a.sku === '') - (b.sku === '') || matCmp(a.sku, b.sku));
    return { title, groups };
  }).filter(sec => sec.groups.length);
  return { secs, list: secs.flatMap(sec => sec.groups.flatMap(g => g.items)), hidden, empty };
}
function matParts(d){
  const t = v => String(v).trim();
  const s = `${matLabel(d)} : ${matHas(d.stokStraw) ? t(d.stokStraw) : '-'} Box${matHas(d.lotTerakhirStraw) ? ` (Lot ${t(d.lotTerakhirStraw)})` : ''}`;
  const k = `Karton : ${matHas(d.stokKarton) ? t(d.stokKarton) : '-'} Pallet${matHas(d.lotTerakhirKarton) ? ` (Lot ${t(d.lotTerakhirKarton)})` : ''}`;
  return { s, k, sku: matHas(d.productType) ? t(d.productType) : '' };
}
// grouped = tampil di bawah judul SKU (SKU tidak diulang, kecuali mesin yang ganti produk)
function matBlock(d, mode, grouped){
  const p = matParts(d);
  const sk = grouped ? ((d.skuList && d.skuList.length > 1) ? ` (${p.sku})` : '') : (p.sku ? ` (${p.sku})` : '');
  return mode === 'ringkas' ? `*DE ${d.deNumber}*${sk} — ${p.s} · ${p.k}` : `*DE ${d.deNumber}*${sk}\n   • ${p.s}\n   • ${p.k}`;
}
function matText(secs){
  const meta = collectData().meta;
  let tgl = meta.tanggal || '';
  if(tgl){ const d = new Date(tgl + 'T00:00:00'); tgl = `${['Minggu','Senin','Selasa','Rabu','Kamis',"Jum'at",'Sabtu'][d.getDay()]}, ${d.getDate()} ${BULAN_ID[d.getMonth()]} ${d.getFullYear()}`; }
  let out = `📦 *STOK MATERIAL AKHIR SHIFT*\n📅 ${tgl}\n🔰 ${meta.shift} · ${meta.group}\n━━━━━━━━━━━━━━━━━━━━━━\n`;
  secs.forEach(sec => {
    out += `\n *${sec.title}*\n──────────────────\n`
      + sec.groups.map(g => `▸ *${g.sku || 'Tanpa SKU'}*\n` + g.items.map(d => matBlock(d, MAT.fmt, true)).join('\n')).join('\n\n') + '\n';
  });
  return out.replace(/\n+$/, '');
}
function matFlash(btn, txt){ if(!btn) return; const old = btn.innerHTML; btn.textContent = txt; setTimeout(() => { btn.innerHTML = old; }, 1500); }
async function matCopyAll(btn){
  if(!MAT.list.length){ showStatus('ℹ Belum ada stok material akhir shift yang diisi', 'info'); return; }
  const ok = await copyPlainText(matText(MAT.secs));
  matFlash(btn, ok ? '✓ Tersalin' : '✕ Gagal');
  showStatus(ok ? `✓ Material akhir shift (${MAT.list.length} mesin) tersalin` : '✕ Browser tidak mengizinkan salin teks', ok ? 'success' : 'error');
}
async function matCopyOne(i, btn){
  const d = MAT.list[i]; if(!d) return;
  const ok = await copyPlainText(matBlock(d, MAT.fmt, false));
  matFlash(btn, ok ? '✓' : '✕');
  showStatus(ok ? `✓ DE ${d.deNumber} tersalin` : '✕ Browser tidak mengizinkan salin teks', ok ? 'success' : 'error');
}
function matShareWA(){
  if(!MAT.list.length){ showStatus('ℹ Belum ada stok material akhir shift yang diisi', 'info'); return; }
  shareWA(matText(MAT.secs), []);
}
function matSetFmt(k){
  MAT.fmt = k === 'ringkas' ? 'ringkas' : 'rinci';
  try{ localStorage.setItem('utrack_mat_fmt', MAT.fmt); }catch(e){}
  renderMaterialAkhir();
}
function matSetScope(k){
  MAT.scope = k === 'semua' ? 'semua' : 'jalan';
  try{ localStorage.setItem('utrack_mat_scope', MAT.scope); }catch(e){}
  renderMaterialAkhir();
}
function renderMaterialAkhir(){
  const host = document.getElementById('matBody'); if(!host) return;
  const { secs, list, hidden, empty } = matData(); MAT.secs = secs; MAT.list = list;
  const chip = (fn, k, cur, t) => `<button type="button" class="pl-chip ${cur === k ? 'on' : ''}" onclick="${fn}('${k}')">${t}</button>`;
  const chips = `<div class="pl-chips" style="margin-bottom:6px">${chip('matSetScope', 'jalan', MAT.scope, 'Hanya DE yang jalan')}${chip('matSetScope', 'semua', MAT.scope, 'Semua mesin')}</div>`
    + `<div class="pl-chips" style="margin-bottom:8px">${chip('matSetFmt', 'rinci', MAT.fmt, 'Rinci (2 baris per mesin)')}${chip('matSetFmt', 'ringkas', MAT.fmt, 'Ringkas (1 baris per mesin)')}</div>`;
  const notes = (hidden ? `<div style="font-size:12px;color:var(--muted);margin-top:8px;line-height:1.5">${hidden} mesin berstok tidak ditampilkan karena idle / belum jalan. Pilih "Semua mesin" untuk menampilkannya.</div>` : '')
    + (empty.length ? `<div style="font-size:12px;color:var(--amber);margin-top:8px;line-height:1.5">⚠ Stok belum diisi: ${empty.map(d => 'DE ' + escapeXml(String(d.deNumber))).join(', ')}</div>` : '');
  if(!list.length){
    host.innerHTML = chips + '<div class="hist-empty">Belum ada stok material akhir shift yang diisi' + (MAT.scope === 'jalan' ? ' untuk DE yang jalan' : '') + '. Isi di Entry, bagian "Stok Material Akhir Shift" tiap mesin.</div>' + notes;
    return;
  }
  const nSku = secs.reduce((a, sec) => a + sec.groups.length, 0);
  let i = 0;
  const rows = secs.map(sec => `<div style="margin-top:10px;font:700 12px 'IBM Plex Mono',monospace;color:var(--cyan)">${escapeXml(sec.title.toUpperCase())}</div>`
    + sec.groups.map(g => `<div style="margin-top:6px;font:700 12.5px 'IBM Plex Sans',sans-serif">▸ ${escapeXml(g.sku || 'Tanpa SKU')}</div>`
      + g.items.map(d => {
        const p = matParts(d), idx = i++;
        return `<div style="display:flex;gap:8px;align-items:flex-start;padding:7px 0;border-top:1px solid var(--line)"><div style="flex:1;min-width:0;font-size:12.5px;line-height:1.55"><b>DE ${escapeXml(String(d.deNumber))}</b>${d.skuList && d.skuList.length > 1 ? ` <span style="color:var(--muted)">${escapeXml(p.sku)}</span>` : ''}<br>${escapeXml(p.s)}<br>${escapeXml(p.k)}</div><button type="button" class="btn-secondary" style="padding:6px 10px;border-radius:8px;font-size:12px;cursor:pointer;flex:none" onclick="matCopyOne(${idx},this)">📋 Salin</button></div>`;
      }).join('')).join('')).join('');
  host.innerHTML = `<div style="font-size:11.5px;color:var(--muted);margin-bottom:8px">Dari isian "Stok Material Akhir Shift" di Entry, mengikuti pilihan line di atas. ${list.length} mesin · ${nSku} SKU, diurutkan per SKU lalu nomor DE.</div>`
    + chips
    + `<div style="white-space:pre-wrap;font-family:'IBM Plex Mono',monospace;font-size:12px;line-height:1.6;background:var(--tag-bg);border:1px solid var(--line);border-radius:5px;padding:14px;color:var(--soft)">${escapeXml(matText(secs))}</div>`
    + `<div class="modal-actions"><button class="btn-primary" onclick="matCopyAll(this)">📋 Salin Semua</button><button class="btn-secondary" onclick="matShareWA()">🟢 WhatsApp</button></div>`
    + `<div style="margin-top:6px;font:600 11px 'IBM Plex Mono',monospace;letter-spacing:.1em;color:var(--muted)">SALIN PER MESIN</div>${rows}${notes}`;
}

"""

def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'www/index.html'
    s = open(path, encoding='utf-8').read()
    errors = []
    pat = r"// ===================== MATERIAL AKHIR SHIFT \(Laporan\).*?(?=function renderReportText\(\)\{)"
    n = len(re.findall(pat, s, re.S))
    if n != 1: errors.append(f'blok Material Akhir Shift: ditemukan {n}x (harus 1x) - apakah patch-1.5.19.py sudah diterapkan?')
    else: s = re.sub(pat, lambda _m: JS_MAT, s, count=1, flags=re.S)
    old = "Object.assign(window, {\n  matCopyAll, matCopyOne, matShareWA, matSetFmt,\n"
    if s.count(old) != 1: errors.append(f'window: ditemukan {s.count(old)}x (harus 1x)')
    else: s = s.replace(old, "Object.assign(window, {\n  matCopyAll, matCopyOne, matShareWA, matSetFmt, matSetScope,\n")
    if errors:
        print('GAGAL, file tidak diubah:')
        for e in errors: print(' -', e)
        sys.exit(1)
    shutil.copyfile(path, path + '.bak')
    open(path, 'w', encoding='utf-8').write(s)
    print(f'OK: {path} diperbarui (cadangan {path}.bak)')

if __name__ == '__main__':
    main()
