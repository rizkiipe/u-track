#!/usr/bin/env python3
"""
Patch U-Track 1.6.4 (hanya mengubah www/index.html)  ·  tidak bergantung pada patch 1.6.x lain

Planning -> Rework Robot: tombol baru "Periksa data yang sudah selesai (Drive)"
  1. PERIKSA: membaca Rework-Tracker.json (yang belum beres) dari Drive, lalu membandingkannya
     dengan Laporan-Rework-Selesai (tahun ini dan tahun lalu) hanya berdasarkan
     SKU + Lot + No. Pallet (huruf besar/kecil, spasi, titik, dan tanda hubung diabaikan).
  2. Tampil daftar yang cocok dengan kotak centang (semua tercentang). Belum ada yang dihapus.
  3. SETUJUI & HAPUS: pallet yang cocok dihapus dari tracker di Drive. Entri yang semua palletnya
     cocok dihapus seluruhnya; entri yang masih punya pallet lain tetap ada (hanya palletnya
     yang cocok dibuang). Sebelum menimpa, salinan tracker disimpan di Drive sebagai
     Rework-Tracker_sebelum-pembersihan.json (ditimpa tiap pembersihan). Daftar di HP ikut dibersihkan.
  Pallet tanpa SKU/Lot/No. Pallet tidak dibandingkan dan tidak pernah dihapus.

Cara pakai (dari folder repo):
    python3 patch-1.6.4.py www/index.html
"""
import shutil
import sys

BTN_NEW = r'''onclick="addReworkToWorksheet()">📗 Add to Worksheet (Google Sheets)</button>
    <button class="add-de" style="margin-top:8px;border-color:var(--amber);color:var(--amber);" onclick="rwCleanCheck()">🧹 Periksa data yang sudah selesai (Drive)</button>
    <div style="font-size:11.5px;color:var(--muted);margin-top:6px;line-height:1.5">Membandingkan Rework Tracker di Drive dengan Laporan Rework Selesai (SKU + Lot + No. Pallet). Yang sudah ada di laporan selesai bisa dihapus dari tracker setelah Anda setujui.</div>'''

JS_BLOCK = r'''function rwSetQuery(v){ rwQuery = v || ''; rwRenderList(); }

// ===================== PERIKSA & BERSIHKAN: tracker di Drive vs Laporan Rework Selesai (SKU + Lot + No. Pallet) =====================
const RW_BACKUP_NAME = 'Rework-Tracker_sebelum-pembersihan.json';
let _rwCleanBusy = false;
function rwKey3(sku, lot, pallet){
  const a = histNorm(sku), b = histNorm(lot), c = histNorm(pallet);
  return a && b && c ? a + '|' + b + '|' + c : '';
}
// kunci semua pallet yang sudah ada di Laporan-Rework-Selesai (tahun ini dan tahun lalu)
async function rwFinishedKeyMap(){
  const map = new Map(), used = [], miss = [], y0 = new Date().getFullYear();
  for(const y of [y0, y0 - 1]){
    try{
      const { wb } = await rwFetchWorkbook(y);
      wb.worksheets.forEach(ws => rwParseSheet(ws).forEach(r => {
        const k = rwKey3(r.sku, r.lot, r.pallet);
        if(k && !map.has(k)) map.set(k, { year: y, month: ws.name, tgl: r.tglInput });
      }));
      used.push(y);
    }catch(e){
      if(/belum ada di Drive/i.test(String((e && e.message) || ''))) miss.push(y); else throw e;
    }
  }
  if(!used.length) throw new Error('Laporan-Rework-Selesai belum ada di Drive, jadi tidak ada pembanding.');
  return { map, used, miss };
}
async function rwCleanLoadTracker(){
  await getAccessToken();
  const folderId = await ensureFolder();
  const id = await findFileInFolder(REWORK_FILE_NAME, folderId);
  if(!id) return { folderId, items: [] };
  const data = await (await driveFetch('https://www.googleapis.com/drive/v3/files/' + id + '?alt=media')).json();
  return { folderId, items: data.items || [] };
}
// pisahkan: pallet yang disetujui dibuang; entri yang semua palletnya dibuang ikut hilang
function rwCleanSplit(items, approved){
  let removedP = 0, removedE = 0; const after = [];
  items.forEach(r => {
    const pls = r.pallets || [];
    const keep = pls.filter(pl => { const k = rwKey3(r.productType, r.lot, pl.noPallet); return !(k && approved.has(r.id + '|' + k)); });
    removedP += pls.length - keep.length;
    if(pls.length && !keep.length){ removedE++; return; }
    after.push(keep.length === pls.length ? r : Object.assign({}, r, { pallets: keep }));
  });
  return { after, removedP, removedE };
}
async function rwCleanCheck(){
  if(_rwCleanBusy) return;
  if(typeof ExcelJS === 'undefined'){ showStatus('✕ Pustaka Excel belum termuat, coba lagi sebentar', 'error'); return; }
  _rwCleanBusy = true;
  try{
    showStatus('Memuat Rework Tracker dari Drive…', 'info');
    const tr = await rwCleanLoadTracker();
    if(!tr.items.length){ showStatus('ℹ Rework Tracker di Drive masih kosong / belum ada', 'info'); return; }
    showStatus('Memuat Laporan Rework Selesai…', 'info');
    const fin = await rwFinishedKeyMap();
    const matches = [];
    tr.items.forEach(r => (r.pallets || []).forEach(pl => {
      const k = rwKey3(r.productType, r.lot, pl.noPallet), f = k && fin.map.get(k);
      if(f) matches.push({ eid: r.id, key: k, de: r.deNumber, sku: r.productType, lot: r.lot, pallet: pl.noPallet, status: r.status, done: f });
    }));
    rwCleanShow(tr, fin, matches);
  }catch(err){
    console.error(err);
    if(isNetErr(err)) showStatus('📴 Tidak ada koneksi — tidak bisa memeriksa data di Drive', 'info');
    else showStatus('✕ Gagal memeriksa: ' + ((err && err.message) || 'unknown error'), 'error');
  }finally{ _rwCleanBusy = false; }
}
function rwCleanShow(tr, fin, matches){
  const nPal = tr.items.reduce((a, r) => a + (r.pallets || []).length, 0);
  const head = '<div style="' + SHEET_TITLE + '">Periksa data rework</div>'
    + '<div style="color:var(--muted);font-size:12.5px;margin:6px 0 10px;line-height:1.5">Tracker di Drive: ' + tr.items.length + ' entri · ' + nPal + ' pallet.<br>Pembanding: Laporan Rework Selesai ' + fin.used.join(' + ') + ' (' + fin.map.size + ' pallet selesai)'
    + (fin.miss.length ? ' · file ' + fin.miss.join(', ') + ' belum ada' : '') + '. Dicocokkan hanya dari SKU + Lot + No. Pallet.</div>';
  if(!matches.length){
    const el = mkSheet('rwCleanBg', head + '<div style="color:var(--green);font-size:13px;margin:10px 0">✓ Tidak ada data yang sama. Semua pallet di tracker belum ada di laporan selesai, jadi tidak ada yang perlu dihapus.</div>'
      + '<button id="rwClNo" class="pbtn btn-primary" style="width:100%;margin-top:10px">Tutup</button>');
    el.querySelector('#rwClNo').onclick = () => el.remove();
    return;
  }
  const rows = matches.map((m, i) => '<label style="display:flex;gap:10px;align-items:flex-start;padding:9px 0;border-bottom:1px solid var(--line)">'
    + '<input type="checkbox" checked data-i="' + i + '" style="width:20px;height:20px;accent-color:var(--cyan);margin-top:2px;flex:none">'
    + '<span style="font-size:12.5px;line-height:1.5"><b>DE ' + escapeXml(m.de || '-') + ' · ' + escapeXml(m.sku || '-') + '</b><br>Lot ' + escapeXml(m.lot || '-') + ' · Pallet ' + escapeXml(m.pallet || '-')
    + '<br><span style="color:var(--muted);font-size:11.5px">Status di tracker: ' + escapeXml(m.status || '-') + ' · sudah ada di laporan selesai: ' + escapeXml(m.done.month + ' ' + m.done.year) + (m.done.tgl ? ' (input ' + rwShowDate(m.done.tgl) + ')' : '') + '</span></span></label>').join('');
  const el = mkSheet('rwCleanBg', head
    + '<div id="rwClSum" style="font-size:13px;font-weight:600;margin-bottom:6px"></div>'
    + '<div style="max-height:36vh;overflow:auto;border-top:1px solid var(--line)">' + rows + '</div>'
    + '<div style="color:var(--muted);font-size:11.5px;margin-top:8px;line-height:1.5">Belum ada yang dihapus. Hilangkan centang pada data yang ingin dipertahankan, lalu tekan Setujui. Sebelum dihapus, salinan tracker disimpan di Drive: ' + escapeXml(RW_BACKUP_NAME) + '.</div>'
    + '<div style="display:flex;gap:10px;margin-top:14px"><button id="rwClNo" class="pbtn btn-secondary" style="flex:1;border:1px solid var(--line)">Batal</button><button id="rwClOk" class="pbtn" style="flex:1.4;background:var(--red);color:#fff">Setujui &amp; hapus</button></div>');
  const approvedSet = () => new Set([...el.querySelectorAll('input[type=checkbox]:checked')].map(i => { const m = matches[+i.dataset.i]; return m.eid + '|' + m.key; }));
  const refresh = () => {
    const ap = approvedSet(), r = rwCleanSplit(tr.items, ap), ok = el.querySelector('#rwClOk');
    el.querySelector('#rwClSum').textContent = r.removedP ? r.removedP + ' pallet akan dihapus (' + r.removedE + ' entri hilang seluruhnya, sisanya hanya palletnya)' : 'Tidak ada yang dipilih';
    ok.disabled = !r.removedP; ok.style.opacity = r.removedP ? '' : '.5';
  };
  el.querySelectorAll('input[type=checkbox]').forEach(c => { c.onchange = refresh; });
  refresh();
  el.querySelector('#rwClNo').onclick = () => el.remove();
  el.querySelector('#rwClOk').onclick = async () => {
    const ap = approvedSet(), ok = el.querySelector('#rwClOk');
    ok.disabled = true; ok.textContent = 'Menghapus…';
    try{
      const res = await rwCleanApply(ap);
      el.remove();
      if(res.removedP) showStatus('✓ ' + res.removedP + ' pallet (' + res.removedE + ' entri) dihapus dari Rework Tracker di Drive · salinan sebelumnya tersimpan', 'success');
      else showStatus('ℹ Tidak ada yang berubah (data di Drive sudah berbeda dari saat diperiksa)', 'info');
    }catch(err){
      console.error(err);
      ok.disabled = false; ok.textContent = 'Setujui & hapus';
      showStatus(isNetErr(err) ? '📴 Tidak ada koneksi — belum ada yang dihapus' : '✕ Gagal menghapus: ' + ((err && err.message) || 'unknown error'), 'error');
    }
  };
}
// data Drive dimuat ulang tepat sebelum menimpa; hanya pallet yang disetujui (id entri + kunci) yang dibuang
async function rwCleanApply(approved){
  const tr = await rwCleanLoadTracker();
  const r = rwCleanSplit(tr.items, approved);
  if(!r.removedP) return { removedP: 0, removedE: 0 };
  const now = new Date().toISOString();
  await uploadFileToDrive(RW_BACKUP_NAME, 'application/json; charset=UTF-8', JSON.stringify({ items: tr.items, backedUpAt: now }, null, 2), tr.folderId);
  await uploadFileToDrive(REWORK_FILE_NAME, 'application/json; charset=UTF-8', JSON.stringify({ items: r.after, updatedAt: now }, null, 2), tr.folderId);
  _folderFilesCache = null;
  // daftar di HP: buang entri/pallet yang sama supaya tidak tersimpan balik saat "Simpan ke Drive"
  reworkEntries = rwCleanSplit(reworkEntries, approved).after;
  renderRework(); rwDraftSave();
  return { removedP: r.removedP, removedE: r.removedE };
}'''


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'www/index.html'
    with open(path, encoding='utf-8', newline='') as f:
        s = f.read()
    if 'rwCleanCheck' in s:
        sys.exit('Patch 1.6.4 sudah terpasang di file ini (rwCleanCheck sudah ada). Tidak ada yang diubah.')
    crlf = '\r\n' in s
    if crlf:
        s = s.replace('\r\n', '\n')

    def rep(anchor, new, label):
        nonlocal s
        n = s.count(anchor)
        if n != 1:
            sys.exit(f'GAGAL [{label}]: teks acuan ditemukan {n}x (seharusnya 1x). File TIDAK diubah.\nAcuan: {anchor[:100]}')
        s = s.replace(anchor, new, 1)

    # 1. tombol di kartu Rework Tracker (setelah Add to Worksheet)
    rep('onclick="addReworkToWorksheet()">📗 Add to Worksheet (Google Sheets)</button>', BTN_NEW, 'tombol')
    # 2. fungsi (disisipkan setelah rwSetQuery)
    rep("function rwSetQuery(v){ rwQuery = v || ''; rwRenderList(); }", JS_BLOCK, 'fungsi')
    # 3. daftarkan handler ke window
    rep('rwLoad, rwChangeYear, rwSetMonth, rwSetQuery, rwSetSort,', 'rwLoad, rwChangeYear, rwSetMonth, rwSetQuery, rwSetSort, rwCleanCheck,', 'window handler')

    if crlf:
        s = s.replace('\n', '\r\n')
    shutil.copyfile(path, path + '.bak-1.6.4')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(s)
    print('OK: patch 1.6.4 terpasang di', path, '(cadangan:', path + '.bak-1.6.4)')


if __name__ == '__main__':
    main()
