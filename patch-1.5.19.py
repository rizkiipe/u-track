#!/usr/bin/env python3
"""Patch U-Track 1.5.19: kartu "Material Akhir Shift" di Filling-DE -> Laporan (stok Straw/Cap + Karton per mesin, siap salin / WhatsApp).
Pakai:  python3 patch-1.5.19.py www/index.html
Tiap penggantian harus cocok TEPAT 1x; bila ada yang gagal, file TIDAK diubah."""
import sys, shutil

HTML_CARD = """<div class="de-card" id="matCard"><div class="card-h">📦 Material Akhir Shift</div><div id="matBody"></div></div>
    """

JS_MAT = r"""// ===================== MATERIAL AKHIR SHIFT (Laporan): stok Straw/Cap + Karton per mesin, siap salin =====================
const MAT = { fmt: 'rinci', list: [] };
try{ MAT.fmt = localStorage.getItem('utrack_mat_fmt') === 'ringkas' ? 'ringkas' : 'rinci'; }catch(e){}
const matHas = v => v !== undefined && v !== null && String(v).trim() !== '';
const matLabel = d => ['54', '56', '58'].includes(String(d.deNumber)) ? 'Cap' : 'Straw';
// mesin yang sama diinput 2x (ganti produk) digabung seperti di laporan; stok diambil dari input terakhir
function matData(){
  const entries = mergeDuplicateDe(groupEntriesByDeNumber(deEntries)).filter(d => d.deNumber && (reportLineFilter === 'both' || d.line === reportLineFilter));
  const filled = [], empty = [];
  entries.forEach(d => {
    if(matHas(d.stokStraw) || matHas(d.stokKarton) || matHas(d.lotTerakhirStraw) || matHas(d.lotTerakhirKarton)) filled.push(d);
    else if(!deIsIdle(d)) empty.push(d);
  });
  return { filled, empty };
}
function matParts(d){
  const t = v => String(v).trim();
  const s = `${matLabel(d)} : ${matHas(d.stokStraw) ? t(d.stokStraw) : '-'} Box${matHas(d.lotTerakhirStraw) ? ` (Lot ${t(d.lotTerakhirStraw)})` : ''}`;
  const k = `Karton : ${matHas(d.stokKarton) ? t(d.stokKarton) : '-'} Pallet${matHas(d.lotTerakhirKarton) ? ` (Lot ${t(d.lotTerakhirKarton)})` : ''}`;
  return { s, k, sku: matHas(d.productType) ? t(d.productType) : '' };
}
function matBlock(d, mode){
  const p = matParts(d), sk = p.sku ? ` (${p.sku})` : '';
  return mode === 'ringkas' ? `*DE ${d.deNumber}*${sk} — ${p.s} · ${p.k}` : `*DE ${d.deNumber}*${sk}\n   • ${p.s}\n   • ${p.k}`;
}
function matText(list){
  const meta = collectData().meta;
  let tgl = meta.tanggal || '';
  if(tgl){ const d = new Date(tgl + 'T00:00:00'); tgl = `${['Minggu','Senin','Selasa','Rabu','Kamis',"Jum'at",'Sabtu'][d.getDay()]}, ${d.getDate()} ${BULAN_ID[d.getMonth()]} ${d.getFullYear()}`; }
  let out = `📦 *STOK MATERIAL AKHIR SHIFT*\n📅 ${tgl}\n🔰 ${meta.shift} · ${meta.group}\n━━━━━━━━━━━━━━━━━━━━━━\n`;
  const sec = (title, arr) => arr.length ? `\n *${title}*\n──────────────────\n` + arr.map(d => matBlock(d, MAT.fmt)).join('\n') + '\n' : '';
  out += sec('Line Tetrapak', list.filter(d => d.line === 'utama')) + sec('Line Combibloc', list.filter(d => d.line === 'combibloc'));
  return out.replace(/\n+$/, '');
}
function matFlash(btn, txt){ if(!btn) return; const old = btn.innerHTML; btn.textContent = txt; setTimeout(() => { btn.innerHTML = old; }, 1500); }
async function matCopyAll(btn){
  if(!MAT.list.length){ showStatus('ℹ Belum ada stok material akhir shift yang diisi', 'info'); return; }
  const ok = await copyPlainText(matText(MAT.list));
  matFlash(btn, ok ? '✓ Tersalin' : '✕ Gagal');
  showStatus(ok ? `✓ Material akhir shift (${MAT.list.length} mesin) tersalin` : '✕ Browser tidak mengizinkan salin teks', ok ? 'success' : 'error');
}
async function matCopyOne(i, btn){
  const d = MAT.list[i]; if(!d) return;
  const ok = await copyPlainText(matBlock(d, MAT.fmt));
  matFlash(btn, ok ? '✓' : '✕');
  showStatus(ok ? `✓ DE ${d.deNumber} tersalin` : '✕ Browser tidak mengizinkan salin teks', ok ? 'success' : 'error');
}
function matShareWA(){
  if(!MAT.list.length){ showStatus('ℹ Belum ada stok material akhir shift yang diisi', 'info'); return; }
  shareWA(matText(MAT.list), []);
}
function matSetFmt(k){
  MAT.fmt = k === 'ringkas' ? 'ringkas' : 'rinci';
  try{ localStorage.setItem('utrack_mat_fmt', MAT.fmt); }catch(e){}
  renderMaterialAkhir();
}
function renderMaterialAkhir(){
  const host = document.getElementById('matBody'); if(!host) return;
  const { filled, empty } = matData(); MAT.list = filled;
  const warn = empty.length ? `<div style="font-size:12px;color:var(--amber);margin-top:10px;line-height:1.5">⚠ Stok belum diisi: ${empty.map(d => 'DE ' + escapeXml(String(d.deNumber))).join(', ')}</div>` : '';
  if(!filled.length){
    host.innerHTML = '<div class="hist-empty">Belum ada stok material akhir shift yang diisi. Isi di Entry, bagian "Stok Material Akhir Shift" tiap mesin.</div>' + warn;
    return;
  }
  const chip = (k, t) => `<button type="button" class="pl-chip ${MAT.fmt === k ? 'on' : ''}" onclick="matSetFmt('${k}')">${t}</button>`;
  const rows = filled.map((d, i) => {
    const p = matParts(d);
    return `<div style="display:flex;gap:8px;align-items:flex-start;padding:8px 0;border-top:1px solid var(--line)"><div style="flex:1;min-width:0;font-size:12.5px;line-height:1.55"><b>DE ${escapeXml(String(d.deNumber))}</b>${p.sku ? ` <span style="color:var(--muted)">${escapeXml(p.sku)}</span>` : ''}<br>${escapeXml(p.s)}<br>${escapeXml(p.k)}</div><button type="button" class="btn-secondary" style="padding:6px 10px;border-radius:8px;font-size:12px;cursor:pointer;flex:none" onclick="matCopyOne(${i},this)">📋 Salin</button></div>`;
  }).join('');
  host.innerHTML = `<div style="font-size:11.5px;color:var(--muted);margin-bottom:8px">Dari isian "Stok Material Akhir Shift" di Entry, mengikuti pilihan line di atas (${filled.length} mesin).</div>`
    + `<div class="pl-chips" style="margin-bottom:8px">${chip('rinci', 'Rinci (2 baris per mesin)')}${chip('ringkas', 'Ringkas (1 baris per mesin)')}</div>`
    + `<div style="white-space:pre-wrap;font-family:'IBM Plex Mono',monospace;font-size:12px;line-height:1.6;background:var(--tag-bg);border:1px solid var(--line);border-radius:5px;padding:14px;color:var(--soft)">${escapeXml(matText(filled))}</div>`
    + `<div class="modal-actions"><button class="btn-primary" onclick="matCopyAll(this)">📋 Salin Semua</button><button class="btn-secondary" onclick="matShareWA()">🟢 WhatsApp</button></div>`
    + `<div style="margin-top:6px;font:600 11px 'IBM Plex Mono',monospace;letter-spacing:.1em;color:var(--muted)">SALIN PER MESIN</div>${rows}${warn}`;
}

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

    rep('<div class="de-card"><div class="card-h">🖼 Preview Gambar</div>', HTML_CARD + '<div class="de-card"><div class="card-h">🖼 Preview Gambar</div>', 'html-card')
    rep("let reportLineFilter = 'both';\n\nfunction renderReportText(){", "let reportLineFilter = 'both';\n\n" + JS_MAT + "function renderReportText(){", 'js')
    rep("  updateReportGroupCounts();\n}\n\nfunction setReportLine(line){",
        "  updateReportGroupCounts();\n  try{ renderMaterialAkhir(); }catch(e){ console.error('materialAkhir', e); }\n}\n\nfunction setReportLine(line){", 'hook')
    rep("Object.assign(window, {\n  cmpLoad, cmpToggle,\n", "Object.assign(window, {\n  matCopyAll, matCopyOne, matShareWA, matSetFmt,\n  cmpLoad, cmpToggle,\n", 'window')

    if errors:
        print('GAGAL, file tidak diubah:')
        for e in errors: print(' -', e)
        sys.exit(1)
    shutil.copyfile(path, path + '.bak')
    open(path, 'w', encoding='utf-8').write(s)
    print(f'OK: {path} diperbarui (cadangan {path}.bak)')

if __name__ == '__main__':
    main()
