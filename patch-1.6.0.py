#!/usr/bin/env python3
"""
Patch U-Track 1.6.0 (hanya mengubah www/index.html)

  - Dashboard Rework/Repair: filter per No. DE, SKU, dan rentang tanggal
    (berdasarkan Tgl Input / Tgl Tarik / Tgl Sortir / Tgl Beres)
  - Kartu "Aging Pallet" (distribusi hari ditahan) di dashboard
  - Tombol "Export Excel + grafik aging": file .xlsx berisi sheet Ringkasan
    (KPI, tabel rentang aging, per DE, per SKU, 2 grafik) dan sheet Aging Pallet

Cara pakai (dari folder repo):
    python3 patch-1.6.0.py www/index.html

Skrip membuat cadangan www/index.html.bak-1.6.0, lalu berhenti dengan pesan
jelas bila ada bagian yang tidak ditemukan (file tidak diubah sama sekali).
"""
import re
import shutil
import sys

# ---------------------------------------------------------------- HTML
HTML_BLOCK = r'''<div class="pl-chips" id="rwChips"></div>
      <div class="row2" style="margin-bottom:8px">
        <div class="field"><label>No. DE</label><select id="rwDeSel" onchange="rwSetDe(this.value)"><option value="">Semua DE</option></select></div>
        <div class="field"><label>SKU</label><select id="rwSkuSel" onchange="rwSetSku(this.value)"><option value="">Semua SKU</option></select></div>
      </div>
      <div class="row2" style="margin-bottom:8px">
        <div class="field"><label>Dari tanggal</label><input type="date" id="rwFrom" onchange="rwSetFrom(this.value)"></div>
        <div class="field"><label>Sampai tanggal</label><input type="date" id="rwTo" onchange="rwSetTo(this.value)"></div>
      </div>
      <div class="field" style="margin-bottom:8px"><label>Rentang tanggal berdasarkan</label>
        <select id="rwBasisSel" onchange="rwSetBasis(this.value)">
          <option value="tglInput">Tgl Input laporan</option>
          <option value="tarik">Tgl Tarik</option>
          <option value="sortir">Tgl Sortir</option>
          <option value="beres">Tgl Beres</option>
        </select>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:6px">
        <button type="button" class="btn-secondary" style="border-radius:10px;padding:9px 12px;cursor:pointer" onclick="rwResetFilter()">✕ Reset filter</button>
        <button type="button" class="btn-primary" style="border-radius:10px;padding:9px 12px;cursor:pointer" onclick="rwExportXlsx()">⬇ Export Excel + grafik aging</button>
      </div>
      <div id="rwFilInfo" style="font-size:11.5px;color:var(--muted);margin-bottom:10px"></div>'''

# ---------------------------------------------------------------- JS: state
JS_STATE = r'''let rwData = null, rwYear = new Date().getFullYear(), rwMonth = 'ALL', rwQuery = '', rwSortBy = 'new', rwBusy = false;
let rwDe = '', rwSkuF = '', rwFrom = '', rwTo = '', rwBasis = 'tglInput';'''

# ---------------------------------------------------------------- JS: fungsi baru (menggantikan rwFiltered)
JS_BLOCK = r'''const RW_BASIS = { tglInput: 'Tgl Input', tarik: 'Tgl Tarik', sortir: 'Tgl Sortir', beres: 'Tgl Beres' };
// [label, batas bawah, batas atas, hari contoh untuk warna]
const RW_BUCKETS = [['0–1 hari', 0, 1, 1], ['2–3 hari', 2, 3, 3], ['4–7 hari', 4, 7, 6], ['8–14 hari', 8, 14, 11], ['> 14 hari', 15, 1e9, 16]];
const rwHex = c => '#' + [c.r, c.g, c.b].map(v => Math.round(v * 255).toString(16).padStart(2, '0')).join('');

// Filter dasar (bulan, DE, SKU, rentang tanggal): dipakai ringkasan, grafik, daftar, dan export
function rwBase(){
  if(!rwData) return [];
  return rwData.rows.filter(r => (rwMonth === 'ALL' || r.month === rwMonth)
    && (!rwDe || r.de === rwDe) && (!rwSkuF || r.sku === rwSkuF)
    && (!rwFrom || (r[rwBasis] && r[rwBasis] >= rwFrom)) && (!rwTo || (r[rwBasis] && r[rwBasis] <= rwTo)));
}
function rwFiltered(){
  const q = rwQuery.trim().toLowerCase();
  return rwBase().filter(r => !q || [r.de, r.sku, r.lot, r.pallet, r.alasan, r.ket].join(' ').toLowerCase().includes(q));
}
function rwFillFilters(){
  const m = rwData.rows.filter(r => rwMonth === 'ALL' || r.month === rwMonth);
  const srt = (a, b) => a.localeCompare(b, undefined, { numeric: true });
  const des = [...new Set(m.map(r => r.de).filter(Boolean))].sort(srt);
  const skus = [...new Set(m.map(r => r.sku).filter(Boolean))].sort(srt);
  if(rwDe && !des.includes(rwDe)) rwDe = '';
  if(rwSkuF && !skus.includes(rwSkuF)) rwSkuF = '';
  const fill = (id, list, all, v) => {
    const el = document.getElementById(id); if(!el) return;
    el.innerHTML = `<option value="">${all}</option>` + list.map(x => `<option value="${planEsc(x)}"${x === v ? ' selected' : ''}>${planEsc(x)}</option>`).join('');
    el.value = v;
  };
  fill('rwDeSel', des, 'Semua DE', rwDe); fill('rwSkuSel', skus, 'Semua SKU', rwSkuF);
  const set = (id, v) => { const el = document.getElementById(id); if(el && el.value !== v) el.value = v; };
  set('rwFrom', rwFrom); set('rwTo', rwTo); set('rwBasisSel', rwBasis);
  const act = !!(rwDe || rwSkuF || rwFrom || rwTo), info = document.getElementById('rwFilInfo');
  if(info) info.textContent = (act ? 'Filter aktif · ' : '') + rwBase().length + ' baris pallet' + (act ? ' cocok' : '');
}
function rwSetDe(v){ rwDe = v || ''; rwRender(); }
function rwSetSku(v){ rwSkuF = v || ''; rwRender(); }
function rwSetFrom(v){ rwFrom = v || ''; if(rwTo && rwFrom > rwTo) rwTo = rwFrom; rwRender(); }
function rwSetTo(v){ rwTo = v || ''; if(rwFrom && rwTo < rwFrom) rwFrom = rwTo; rwRender(); }
function rwSetBasis(v){ rwBasis = RW_BASIS[v] ? v : 'tglInput'; rwRender(); }
function rwResetFilter(){
  rwDe = rwSkuF = rwFrom = rwTo = ''; rwBasis = 'tglInput'; rwQuery = '';
  const s = document.getElementById('rwSearch'); if(s) s.value = '';
  rwRender();
}
function rwFilterText(){
  const p = ['Tahun ' + (rwData ? rwData.year : rwYear), 'Bulan: ' + (rwMonth === 'ALL' ? 'Semua' : rwMonth)];
  if(rwDe) p.push('DE ' + rwDe);
  if(rwSkuF) p.push('SKU ' + rwSkuF);
  if(rwFrom || rwTo) p.push(RW_BASIS[rwBasis] + ': ' + (rwFrom ? rwShowDate(rwFrom) : '…') + ' s/d ' + (rwTo ? rwShowDate(rwTo) : '…'));
  if(rwQuery.trim()) p.push('Cari: "' + rwQuery.trim() + '"');
  return p.join(' · ');
}

// ---- Aging pallet: hari ditahan = Tgl Tarik -> Tgl Beres (belum beres: sampai hari ini) ----
function rwAging(r){ return r.tarik ? rwDays(r.tarik, r.beres || isoDateStr(new Date())) : null; }
function rwAgingStats(rows){
  const list = []; let none = 0;
  rows.forEach(r => { const d = rwAging(r); if(d == null) none++; else list.push({ r, d, open: !r.beres }); });
  const b = RW_BUCKETS.map(x => ({ l: x[0], lo: x[1], hi: x[2], rep: x[3], n: 0 }));
  list.forEach(x => { const k = b.find(y => x.d >= y.lo && x.d <= y.hi); if(k) k.n++; });
  const ds = list.map(x => x.d);
  return { list, none, b, open: list.filter(x => x.open).length,
    avg: ds.length ? ds.reduce((p, c) => p + c, 0) / ds.length : null, max: ds.length ? Math.max(...ds) : null };
}
function rwAgingCard(rows){
  const a = rwAgingStats(rows), mx = Math.max(1, ...a.b.map(x => x.n));
  const bars = a.b.map(x => `<div class="rw-brk"><span>${x.l}</span><b>${x.n}</b><div class="pl-bar"><i style="width:${(x.n / mx * 100).toFixed(1)}%;background:${rwHex(agingColor(x.rep))}"></i></div></div>`).join('');
  return `<div class="de-card" style="border-left-color:var(--amber)"><div class="card-h" style="font-size:14px"><span class="fx-dot"></span> ⏳ Aging Pallet (hari ditahan)</div>${bars}`
    + `<div style="font-size:11px;color:var(--muted);margin-top:4px;font-family:'IBM Plex Mono',monospace">${a.avg == null ? 'Belum ada pallet dengan Tgl Tarik' : `Rata² ${a.avg.toFixed(1)} hari · terlama ${a.max} hari`}${a.open ? ` · ${a.open} belum beres` : ''}${a.none ? ` · ${a.none} tanpa Tgl Tarik` : ''}<br>Aging = Tgl Tarik → Tgl Beres (belum beres: sampai hari ini)</div></div>`;
}

// ---- Grafik untuk Excel (SVG -> PNG, ditanam di sheet) ----
function rwSvgAgingBuckets(a, label){
  const W = 640, H = 380, L = 56, R = 24, T = 84, B = 74, cw = W - L - R, ch = H - T - B;
  const mx = Math.max(1, ...a.b.map(x => x.n)), step = mx <= 5 ? 1 : Math.ceil(mx / 5), top = Math.ceil(mx / step) * step;
  let g = '';
  for(let v = 0; v <= top; v += step){
    const y = T + ch - ch * v / top;
    g += `<line x1="${L}" y1="${y.toFixed(1)}" x2="${W - R}" y2="${y.toFixed(1)}" stroke="#E3E8F0"/><text x="${L - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end" font-size="11" fill="#667788">${v}</text>`;
  }
  const bw = cw / a.b.length;
  a.b.forEach((x, i) => {
    const h = ch * x.n / top, cx = L + i * bw + bw / 2, y = T + ch - h;
    g += `<rect x="${(cx - bw * 0.32).toFixed(1)}" y="${y.toFixed(1)}" width="${(bw * 0.64).toFixed(1)}" height="${h.toFixed(1)}" rx="4" fill="${rwHex(agingColor(x.rep))}"/>`
      + `<text x="${cx.toFixed(1)}" y="${(y - 6).toFixed(1)}" text-anchor="middle" font-size="13" font-weight="700" fill="#1B2740">${x.n}</text>`
      + `<text x="${cx.toFixed(1)}" y="${H - B + 20}" text-anchor="middle" font-size="12" fill="#334155">${escapeXml(x.l)}</text>`;
  });
  const foot = a.avg == null ? 'Belum ada pallet dengan Tgl Tarik' : `Rata-rata ${a.avg.toFixed(1)} hari · terlama ${a.max} hari · ${a.list.length} pallet`;
  return { width: W, height: H, svg: `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" font-family="Arial,Helvetica,sans-serif"><rect width="${W}" height="${H}" fill="#FFFFFF"/>`
    + `<text x="24" y="30" font-size="16" font-weight="700" fill="#1B2740">GRAFIK AGING PALLET (jumlah pallet per rentang hari)</text>`
    + `<text x="24" y="52" font-size="11" fill="#667788">${escapeXml(truncateText(label, 100))}</text>${g}`
    + `<text x="${L}" y="${H - 22}" font-size="11" fill="#334155">${escapeXml(foot)}</text>`
    + `<text x="${L}" y="${H - 8}" font-size="10" fill="#8895A7">Aging = Tgl Tarik sampai Tgl Beres (belum beres: sampai hari ini)</text></svg>` };
}
function rwSvgAgingPallets(a, label){
  const list = a.list.slice().sort((p, q) => q.d - p.d).slice(0, 20);
  const W = 640, L = 250, R = 110, T = 72, rh = 20, gap = 8, n = Math.max(1, list.length), H = T + n * (rh + gap) + 18, cw = W - L - R;
  const mx = Math.max(1, ...list.map(x => x.d));
  let g = list.length ? '' : `<text x="24" y="${T + 20}" font-size="13" fill="#667788">Tidak ada pallet dengan Tgl Tarik pada filter ini.</text>`;
  list.forEach((x, i) => {
    const y = T + i * (rh + gap), w = Math.max(3, cw * x.d / mx), nm = `DE ${x.r.de} · ${x.r.sku} · ${x.r.pallet || '-'}`;
    g += `<text x="${L - 8}" y="${y + 14}" text-anchor="end" font-size="11" fill="#334155">${escapeXml(truncateText(nm, 38))}</text>`
      + `<rect x="${L}" y="${y}" width="${w.toFixed(1)}" height="${rh}" rx="4" fill="${rwHex(agingColor(x.d))}"/>`
      + `<text x="${(L + w + 6).toFixed(1)}" y="${y + 14}" font-size="11" font-weight="700" fill="#1B2740">${x.d} hari${x.open ? ' (berjalan)' : ''}</text>`;
  });
  return { width: W, height: H, svg: `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" font-family="Arial,Helvetica,sans-serif"><rect width="${W}" height="${H}" fill="#FFFFFF"/>`
    + `<text x="24" y="30" font-size="16" font-weight="700" fill="#1B2740">PALLET DENGAN AGING TERLAMA (maks. 20)</text>`
    + `<text x="24" y="52" font-size="11" fill="#667788">${escapeXml(truncateText(label, 100))}</text>${g}</svg>` };
}

// ---- Export Excel: sheet Ringkasan (KPI + tabel + 2 grafik) dan sheet Aging Pallet (detail) ----
async function rwExportXlsx(){
  if(!rwData){ showStatus('⚠ Muat laporan dulu (tombol Muat Laporan)', 'error'); return; }
  if(typeof ExcelJS === 'undefined'){ showStatus('✕ Pustaka Excel belum termuat, coba lagi sebentar', 'error'); return; }
  const rows = rwFiltered();
  if(!rows.length){ showStatus('ℹ Tidak ada data untuk diekspor dengan filter ini', 'info'); return; }
  try{
    showStatus('Membuat file Excel…', 'info');
    const a = rwAgingStats(rows), label = rwFilterText(), wb = new ExcelJS.Workbook();
    const fill = c => ({ type: 'pattern', pattern: 'solid', fgColor: { argb: 'FF' + rwHex(c).slice(1).toUpperCase() } });
    const hdr = row => row.eachCell(c => { c.font = { bold: true, color: { argb: 'FFFFFFFF' } }; c.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'FF1B2740' } }; c.alignment = { vertical: 'middle', horizontal: 'center', wrapText: true }; });
    const dt = iso => iso ? new Date(iso + 'T00:00:00Z') : null;

    // --- Sheet 1: Ringkasan ---
    const ws = wb.addWorksheet('Ringkasan');
    ws.columns = [{ width: 44 }, { width: 14 }, { width: 14 }, { width: 14 }, { width: 3 }];
    ws.getCell('A1').value = 'Laporan Rework / Repair — Aging Pallet'; ws.getCell('A1').font = { bold: true, size: 14, color: { argb: 'FF1B2740' } };
    ws.getCell('A2').value = label; ws.getCell('A2').font = { italic: true, color: { argb: 'FF666666' } };
    ws.getCell('A3').value = 'Dibuat ' + new Date().toLocaleString('id-ID'); ws.getCell('A3').font = { color: { argb: 'FF999999' } };
    let r = 5;
    const kv = [
      ['Kasus (lot)', new Set(rows.map(x => x.key)).size], ['Baris pallet', rows.length],
      ['Pallet dengan aging terhitung', a.list.length], ['Pallet tanpa Tgl Tarik (aging tidak terhitung)', a.none],
      ['Masih berjalan (belum Tgl Beres)', a.open],
      ['Rata-rata aging (hari)', a.avg == null ? '-' : +a.avg.toFixed(1)], ['Aging terlama (hari)', a.max == null ? '-' : a.max]
    ];
    [['Ditarik', 'ditarik', 'satDitarik'], ['Reject / Loss', 'reject', 'satReject'], ['Setelah repair', 'setelah', 'satSetelah']].forEach(([nm, vk, uk]) => {
      const t = rwSumUnit(rows, vk, uk); Object.keys(t).forEach(u => kv.push([nm + ' (' + u + ')', t[u]]));
    });
    ws.getRow(r).values = ['Ringkasan', 'Nilai']; hdr(ws.getRow(r)); r++;
    kv.forEach(k => { ws.getRow(r).values = k; r++; });
    r++;
    ws.getRow(r).values = ['Rentang aging', 'Jumlah pallet', '% dari total']; hdr(ws.getRow(r)); r++;
    a.b.forEach(x => {
      const row = ws.getRow(r); row.values = [x.l, x.n, a.list.length ? x.n / a.list.length : 0];
      row.getCell(3).numFmt = '0.0%'; row.getCell(1).fill = fill(agingColor(x.rep)); r++;
    });
    const grp = (title, keyFn) => {
      r++; ws.getRow(r).values = [title, 'Pallet', 'Rata² aging', 'Maks aging']; hdr(ws.getRow(r)); r++;
      const m = {}; a.list.forEach(x => { const k = keyFn(x.r) || '(kosong)'; (m[k] = m[k] || []).push(x.d); });
      Object.keys(m).sort((p, q) => Math.max(...m[q]) - Math.max(...m[p])).forEach(k => {
        ws.getRow(r).values = [k, m[k].length, +(m[k].reduce((p, c) => p + c, 0) / m[k].length).toFixed(1), Math.max(...m[k])]; r++;
      });
    };
    grp('Per No. DE', x => x.de); grp('Per SKU', x => x.sku);
    // grafik (PNG) di sebelah kanan tabel
    const addChart = async (c, row) => {
      const buf = await (await svgToPngBlob(c.svg, c.width, c.height)).arrayBuffer();
      const id = wb.addImage({ buffer: buf, extension: 'png' });
      ws.addImage(id, { tl: { col: 5, row }, ext: { width: c.width * 0.9, height: c.height * 0.9 } });
      return Math.ceil(c.height * 0.9 / 20) + 1;
    };
    const used = await addChart(rwSvgAgingBuckets(a, label), 3);
    await addChart(rwSvgAgingPallets(a, label), 3 + used);

    // --- Sheet 2: Aging Pallet (detail, terlama di atas) ---
    const w2 = wb.addWorksheet('Aging Pallet');
    const heads = ['Bulan', 'Tgl Input', 'DE', 'SKU', 'Lot', 'Expire', 'No. Pallet', 'Jumlah', 'Alasan Ditahan', 'Keterangan', 'Tgl Tarik', 'Tgl Sortir', 'Tgl Beres', 'Aging (hari)', 'Status', 'Jumlah Ditarik', 'Satuan', 'Reject / Loss', 'Satuan', 'Setelah Repair', 'Satuan', 'Progress'];
    const wid = [10, 12, 6, 14, 16, 13, 14, 9, 26, 26, 12, 12, 12, 11, 11, 12, 9, 12, 9, 12, 9, 30];
    w2.columns = heads.map((h, i) => ({ header: h, width: wid[i] }));
    hdr(w2.getRow(1)); w2.views = [{ state: 'frozen', ySplit: 1 }];
    rows.map(x => ({ r: x, d: rwAging(x) })).sort((p, q) => (q.d == null ? -1 : q.d) - (p.d == null ? -1 : p.d)).forEach(x => {
      const p = x.r, row = w2.addRow([p.month, dt(p.tglInput), p.de, p.sku, p.lot, p.expire, p.pallet, p.jumlah || null, p.alasan, p.ket,
        dt(p.tarik), dt(p.sortir), dt(p.beres), x.d, p.beres ? 'Selesai' : 'Berjalan', p.ditarik || null, p.satDitarik, p.reject || null, p.satReject, p.setelah || null, p.satSetelah, p.progress]);
      [2, 11, 12, 13].forEach(c => { row.getCell(c).numFmt = 'dd/mm/yyyy'; });
      if(x.d != null) row.getCell(14).fill = fill(agingColor(x.d));
    });
    w2.autoFilter = { from: 'A1', to: 'V1' };

    const buf = await wb.xlsx.writeBuffer();
    const lnk = document.createElement('a');
    lnk.href = URL.createObjectURL(new Blob([buf], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }));
    lnk.download = 'Rework-Aging-Pallet_' + rwData.year + '_' + (rwMonth === 'ALL' ? 'SemuaBulan' : rwMonth)
      + (rwDe ? '_DE' + rwDe : '') + (rwSkuF ? '_' + rwSkuF.replace(/[^\w-]+/g, '-') : '')
      + (rwFrom || rwTo ? '_' + (rwFrom || 'awal') + '_sd_' + (rwTo || 'akhir') : '') + '.xlsx';
    document.body.appendChild(lnk); lnk.click(); lnk.remove();
    setTimeout(() => URL.revokeObjectURL(lnk.href), 4000);
    showStatus('✓ Excel dibuat: ' + rows.length + ' baris pallet + grafik aging', 'success');
  }catch(err){
    console.error(err);
    showStatus('✕ Gagal membuat Excel: ' + ((err && err.message) || 'unknown error'), 'error');
  }
}
'''


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'www/index.html'
    with open(path, encoding='utf-8', newline='') as f:
        s = f.read()
    if 'rwExportXlsx' in s:
        sys.exit('Patch 1.6.0 sudah terpasang di file ini (rwExportXlsx sudah ada). Tidak ada yang diubah.')
    crlf = '\r\n' in s
    if crlf:
        s = s.replace('\r\n', '\n')

    def rep(anchor, new, label):
        nonlocal s
        n = s.count(anchor)
        if n != 1:
            sys.exit(f'GAGAL [{label}]: teks acuan ditemukan {n}x (harus tepat 1x). File TIDAK diubah.\nAcuan: {anchor[:90]}')
        s = s.replace(anchor, new, 1)

    # 1. HTML filter + tombol export (setelah chip bulan)
    rep('<div class="pl-chips" id="rwChips"></div>', HTML_BLOCK, 'HTML filter')
    # 2. variabel filter
    rep("let rwData = null, rwYear = new Date().getFullYear(), rwMonth = 'ALL', rwQuery = '', rwSortBy = 'new', rwBusy = false;", JS_STATE, 'state')
    # 3. rwFiltered lama diganti blok baru
    pat = re.compile(r'function rwFiltered\(\)\{.*?\n\}\n', re.S)
    ms = pat.findall(s)
    if len(ms) != 1 or "rwMonth === 'ALL'" not in ms[0]:
        sys.exit('GAGAL [rwFiltered]: fungsi rwFiltered tidak ditemukan tepat 1x. File TIDAK diubah.')
    s = pat.sub(lambda m: JS_BLOCK, s, count=1)
    # 4. rwRender: isi dropdown filter, ringkasan memakai filter, kartu aging
    rep("fil.style.display = 'block';", "fil.style.display = 'block'; rwFillFilters();", 'rwRender filter')
    rep("const rows = rwData.rows.filter(r => rwMonth === 'ALL' || r.month === rwMonth);", 'const rows = rwBase();', 'rwRender rows')
    rep("getElementById('rwBreak').innerHTML = brk(", "getElementById('rwBreak').innerHTML = rwAgingCard(rows) + brk(", 'rwRender aging')
    # 5. daftarkan handler baru ke window
    rep('rwLoad, rwChangeYear, rwSetMonth, rwSetQuery, rwSetSort,',
        'rwLoad, rwChangeYear, rwSetMonth, rwSetQuery, rwSetSort, rwSetDe, rwSetSku, rwSetFrom, rwSetTo, rwSetBasis, rwResetFilter, rwExportXlsx,', 'window handlers')

    if crlf:
        s = s.replace('\n', '\r\n')
    shutil.copyfile(path, path + '.bak-1.6.0')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(s)
    print('OK: patch 1.6.0 terpasang di', path, '(cadangan:', path + '.bak-1.6.0)')


if __name__ == '__main__':
    main()
