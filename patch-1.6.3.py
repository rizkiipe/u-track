#!/usr/bin/env python3
"""
Patch U-Track 1.6.3 (hanya mengubah www/index.html)  ·  tidak bergantung pada patch 1.6.x lain

Filling-DE -> Entry:
  - Tombol "Tambahkan Semua No. DE" dikecilkan jadi 75% lebar, di sebelahnya (25%) tombol baru
    "+ SKU shift lalu": menambah mesin DE beserta SKU dari laporan shift sebelumnya (Drive),
    lengkap dengan Kode Box dan PB.
  - Aturan Kode Box/PB sama dengan "Kode Box ikut shift sebelumnya": SKU sama & belum finish
    -> Kode Box, PB, Lot, Expire, huruf batch ikut (Shift 1 memakai Kode Box Jam 00:00 Shift 3).
    Bila produk terakhir sudah finish / akhir Shift 3 CIP FC -> status "Jalan Baru" (huruf A).
  - Mesin idle di shift sebelumnya dilewati; mesin yang sudah ada di daftar dan sudah ber-SKU tidak disentuh.

Cara pakai (dari folder repo):
    python3 patch-1.6.3.py www/index.html
"""
import shutil
import sys

JS_BLOCK = r'''function addDE3(){ addDEGroup(DE3_NUMBERS, 'DE 3'); }

// Tambah mesin DE + SKU dari laporan shift sebelumnya (Drive), lengkap dengan Kode Box & PB.
// Aturan lanjut/finish sama dengan "Kode Box ikut shift sebelumnya" (findPrevShiftBox / applyPrevShiftBox).
let _addPrevBusy = false;
async function addDEFromPrevShift(){
  if(_addPrevBusy) return;
  const dateStr = document.getElementById('meta-tanggal').value, shift = document.getElementById('meta-shift').value;
  if(!dateStr || SHIFT_ORDER.indexOf(shift) < 0){ showStatus('⚠ Isi Tanggal dan Shift dulu', 'error'); return; }
  const btn = document.getElementById('btnAddPrev');
  _addPrevBusy = true; if(btn) btn.disabled = true;
  try{
    const pv = shiftBack(dateStr, shift);
    showStatus('Mengambil laporan ' + pv.shift + ' (' + pv.date + ') dari Drive…', 'info');
    await getAccessToken();
    delete _prevShiftCache[pv.date];   // selalu ambil yang terbaru
    const reps = (await loadReportsForDate(pv.date)).filter(r => r.meta.shift === pv.shift && (!r.meta.tanggal || r.meta.tanggal === pv.date));
    if(!reps.length){ showStatus('ℹ Laporan ' + pv.shift + ' (' + pv.date + ') tidak ditemukan di Drive', 'info'); return; }
    // per nomor DE: produk TERAKHIR yang diinput (urut fillOrder lalu urutan input), dari laporan terbaru yang memuat DE itu
    const by = new Map();
    cmpMerge(reps).entries.forEach((e, i) => { const k = String(e.deNumber || '').trim(); if(!k) return; if(!by.has(k)) by.set(k, []); by.get(k).push({ e, i }); });
    const jobs = []; let idle = 0;
    by.forEach((arr, k) => {
      arr.sort((a, b) => ((a.e.fillOrder || 0) - (b.e.fillOrder || 0)) || (a.i - b.i));
      const last = arr[arr.length - 1].e, n = Number(k);
      if(!DE_NUMBERS.includes(n)) return;
      if(deIsIdle(last)){ idle++; return; }
      const sku = String(last.productType || '').trim();
      if(sku) jobs.push({ n, sku });
    });
    if(!jobs.length){ showStatus('ℹ Tidak ada mesin ber-SKU di ' + pv.shift + ' (' + pv.date + ')' + (idle ? ' · ' + idle + ' mesin idle' : ''), 'info'); return; }
    jobs.sort((a, b) => DE_NUMBERS.indexOf(a.n) - DE_NUMBERS.indexOf(b.n));
    const have = new Map();
    deEntries.forEach(d => { const k = String(d.deNumber || ''); if(k && !have.has(k)) have.set(k, d); });
    const touched = [], badSku = []; let existed = 0;
    jobs.forEach(j => {
      let de = have.get(String(j.n));
      if(de){ if(String(de.productType || '').trim()){ existed++; return; } }   // sudah ada & sudah ber-SKU: jangan disentuh
      else{
        de = deEntries.find(d => !d.deNumber) || (deEntries.push(newDE()), deEntries[deEntries.length - 1]);
        updateDeNumber(de.localId, String(j.n), true);
        have.set(String(j.n), de);
      }
      if(!(DE_SKU_MAP[j.n] || []).includes(j.sku)){ badSku.push('DE ' + j.n + ': ' + j.sku); return; }
      de.productType = j.sku;
      touched.push(de);
    });
    let follow = 0, fresh = 0;
    for(const de of touched){
      de.runType = 'lanjut';
      pullPBForEntry(de);
      const prefix = buildBoxCodePrefix(de); if(prefix){ de.boxCode = prefix; de.boxCodeAuto = true; }
      refreshBoxCode2(de);
      const info = await findPrevShiftBox(de);
      if(info && info.follow){ if(await applyPrevShiftBox(de)) follow++; }
      else if(info){ await updateRunType(de.localId, 'baru'); fresh++; }   // sudah finish / CIP FC / SKU beda -> batch baru
    }
    render(); updateSummary();
    showStatus('✓ ' + touched.length + ' mesin dari ' + pv.shift + ' (' + pv.date + '): ' + follow + ' Kode Box + PB ikut' + (fresh ? ', ' + fresh + ' Jalan Baru' : '')
      + (idle ? ' · ' + idle + ' idle dilewati' : '') + (existed ? ' · ' + existed + ' sudah ada' : '') + (badSku.length ? ' · SKU tidak cocok master: ' + badSku.slice(0, 3).join(', ') + (badSku.length > 3 ? ' …' : '') : ''),
      badSku.length ? 'info' : 'success');
  }catch(err){
    console.error(err);
    if(isNetErr(err)) showStatus('📴 Tidak ada koneksi — laporan shift sebelumnya tidak bisa diambil', 'info');
    else showStatus('✕ Gagal mengambil shift sebelumnya: ' + ((err && err.message) || 'unknown error'), 'error');
  }finally{
    _addPrevBusy = false; if(btn) btn.disabled = false;
  }
}'''

BTN_NEW = r'''<span>Tambahkan Semua No. DE</span></button>
    <button id="btnAddPrev" class="add-de" style="margin-top:0;flex:1;min-width:0;width:auto;padding:8px 4px;font-size:11px;line-height:1.25;display:inline-flex;flex-direction:column;align-items:center;justify-content:center;gap:3px" onclick="addDEFromPrevShift()" title="Tambah mesin + SKU dari shift sebelumnya, lengkap dengan Kode Box dan PB" aria-label="Tambah mesin dan SKU dari shift sebelumnya"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" width="20" height="20" aria-hidden="true"><path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.1"/><path d="M3.5 4.5v4h4"/><path d="M12 7.5V12l3 2"/></svg><span>+ SKU shift lalu</span></button>'''


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'www/index.html'
    with open(path, encoding='utf-8', newline='') as f:
        s = f.read()
    if 'addDEFromPrevShift' in s:
        sys.exit('Patch 1.6.3 sudah terpasang di file ini (addDEFromPrevShift sudah ada). Tidak ada yang diubah.')
    crlf = '\r\n' in s
    if crlf:
        s = s.replace('\r\n', '\n')

    def rep(anchor, new, label):
        nonlocal s
        n = s.count(anchor)
        if n != 1:
            sys.exit(f'GAGAL [{label}]: teks acuan ditemukan {n}x (seharusnya 1x). File TIDAK diubah.\nAcuan: {anchor[:100]}')
        s = s.replace(anchor, new, 1)

    # 1. tombol "Tambahkan Semua No. DE" jadi 75% (flex 3), tombol baru 25% (flex 1) di sebelahnya
    rep('style="margin-top:0;flex:1;width:auto;display:inline-flex;align-items:center;justify-content:center;gap:8px" onclick="addAllDE()">',
        'style="margin-top:0;flex:3;min-width:0;width:auto;padding:12px 6px;font-size:13px;display:inline-flex;align-items:center;justify-content:center;gap:6px" onclick="addAllDE()">', 'tombol Tambahkan Semua')
    rep('<span>Tambahkan Semua No. DE</span></button>', BTN_NEW, 'tombol baru')
    # 2. fungsi
    rep("function addDE3(){ addDEGroup(DE3_NUMBERS, 'DE 3'); }", JS_BLOCK, 'fungsi')
    # 3. daftarkan handler ke window
    rep('addDE, addProductSeg, addAllDE, clearDEList,', 'addDE, addProductSeg, addAllDE, addDEFromPrevShift, clearDEList,', 'window handler')

    if crlf:
        s = s.replace('\n', '\r\n')
    shutil.copyfile(path, path + '.bak-1.6.3')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(s)
    print('OK: patch 1.6.3 terpasang di', path, '(cadangan:', path + '.bak-1.6.3)')


if __name__ == '__main__':
    main()
