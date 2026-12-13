#!/usr/bin/env python3
"""Patch U-Track 1.5.24: "Cek sebelum simpan" untuk Entry Filling-DE.
Sebelum laporan diunggah ke Drive, isian diperiksa otomatis (peringatan, TIDAK memblokir): downtime tumpang tindih / di luar jam shift /
total > 480 menit / durasi tidak cocok dengan jam / tanpa keterangan, SKU & Kode Box & operator & stok material kosong, pengawas kosong,
serta catatan bila CIP melewati jatah 300 menit. Ada tombol "Cek laporan" di Entry untuk memeriksa kapan saja.
Pakai:  python3 patch-1.5.24.py www/index.html
Tiap penggantian harus cocok TEPAT 1x; bila ada yang gagal, file TIDAK diubah."""
import sys, shutil

JS_PC = r"""// ===================== CEK SEBELUM SIMPAN: temuan otomatis pada isian Entry (peringatan, tidak memblokir) =====================
const PC_SHIFT_START = { 'Shift 1': 330, 'Shift 2': 810, 'Shift 3': 1290 };   // menit sejak 00.00: 05.30, 13.30, 21.30
const PC_ACK = new Set();   // temuan yang sudah diterima ("Tetap simpan") pada sesi ini: tidak ditanyakan lagi
const pcHm = m => { m = ((Math.round(m) % 1440) + 1440) % 1440; return String(Math.floor(m / 60)).padStart(2, '0') + ':' + String(m % 60).padStart(2, '0'); };
function pcRel(t, shift){   // menit sejak awal shift (0..1439), null bila jam/shift tidak terbaca
  const m = timeToMin(t), b = PC_SHIFT_START[shift];
  return (m === null || b === undefined) ? null : (((m - b) % 1440) + 1440) % 1440;
}
function preSaveIssues(data){
  const meta = data.meta || {}, shift = meta.shift, out = [];
  const add = (sev, de, title, detail) => out.push({ sev, de: String(de || ''), title, detail: detail || '', key: [meta.tanggal, shift, meta.group, de, title].join('|') });
  if(!String(meta.pengawas || '').trim()) add('warn', '', 'Nama pengawas shift belum diisi');
  const by = new Map();   // per nomor DE (produk lanjutan ikut digabung)
  (data.deEntries || []).forEach(d => { const k = String(d.deNumber || '').trim(); if(k){ if(!by.has(k)) by.set(k, []); by.get(k).push(d); } });
  by.forEach((list, no) => {
    if(list.every(d => deIsIdle(d))) return;   // mesin idle: tidak ada yang perlu dicek
    const run = list.filter(d => d.status !== 'belum');
    const seen = new Set(), probs = [];
    list.forEach(d => (d.problems || []).forEach(p => {
      if(!(String(p.desc || '').trim() || String(p.kategori || '').trim() || String(p.start || '').trim() || String(p.duration || '').trim())) return;
      const k = [p.start, p.end, p.kategori, p.desc, p.duration].map(v => String(v == null ? '' : v).trim().toLowerCase()).join('|');
      if(seen.has(k)) return; seen.add(k); probs.push(p);
    }));
    const lbl = p => `${String(p.start || '').trim() || '?'}–${String(p.end || '').trim() || '?'} [${dtParse(p).code}]`;
    // 1. kelengkapan tiap baris downtime
    probs.forEach(p => {
      const hs = String(p.start || '').trim(), he = String(p.end || '').trim(), hd = String(p.duration || '').trim();
      if(!String(p.desc || '').trim() && !String(p.kategori || '').trim()) add('warn', no, `DE ${no}: downtime ${lbl(p)} belum ada keterangan`);
      else if(!hs && !he && !hd) add('warn', no, `DE ${no}: downtime "${String(p.desc || p.kategori).trim().slice(0, 30)}" belum ada jam/durasi`);
      else if(hs && he && hd){
        const typed = parseDurationMinutes(hd), calc = parseDurationMinutes(computeDuration(hs, he));
        if(Math.abs(typed - calc) > 1) add('warn', no, `DE ${no}: durasi ${lbl(p)} tidak sama dengan jamnya`, `Tertulis ${typed} mnt, dari jam ${calc} mnt`);
      }
    });
    // 2. jam: di luar shift, tumpang tindih, total melebihi 1 shift
    const ivs = probs.map(p => { const s = pcRel(p.start, shift), d = dtMinutes(p); return (s === null || !(d > 0)) ? null : { s, e: s + d, p }; })
      .filter(Boolean).sort((a, b) => a.s - b.s || a.e - b.e);
    ivs.forEach(v => {
      if(v.s >= 480) add('warn', no, `DE ${no}: downtime ${lbl(v.p)} di luar jam ${shift}`, `Mulai ${pcHm(PC_SHIFT_START[shift] + v.s)}, sedangkan ${shift} berjalan 8 jam dari ${pcHm(PC_SHIFT_START[shift])}`);
      else if(v.e > 485) add('info', no, `DE ${no}: downtime ${lbl(v.p)} melewati akhir ${shift}`, `${v.e - 480} menit masuk shift berikutnya; pastikan dicatat juga di laporan shift itu`);
    });
    let top = ivs[0];
    for(let i = 1; i < ivs.length; i++){
      const b = ivs[i];
      if(b.s < top.e) add('warn', no, `DE ${no}: downtime ${lbl(top.p)} tumpang tindih dengan ${lbl(b.p)}`, `${Math.min(top.e, b.e) - b.s} menit bersamaan`);
      if(b.e > top.e) top = b;
    }
    let union = 0, cs = null, ce = null;
    ivs.forEach(v => { if(ce === null || v.s > ce){ if(ce !== null) union += ce - cs; cs = v.s; ce = v.e; } else ce = Math.max(ce, v.e); });
    if(ce !== null) union += ce - cs;
    if(union > 480) add('warn', no, `DE ${no}: total downtime ${union} menit melebihi 1 shift (480 menit)`);
    // 3. catatan CIP (aturan 300 menit)
    if(typeof dtCipChains === 'function'){
      const plan = dtCipPlan(probs, (list.find(d => d.cipCarry) || {}).cipCarry);
      const over = plan.filter(x => x && x.un > 0);
      if(over.length) add('info', no, `DE ${no}: CIP melewati jatah ${CIP_PLANNED_MAX_MIN} menit`, `Kelebihan ${over.reduce((a, x) => a + x.un, 0)} menit otomatis dicatat sebagai problem FM "${CIP_EXCESS_DESC}"`);
    }
    // 4. kelengkapan isian mesin yang berjalan
    if(!run.length) return;
    if(run.some(d => !String(d.productType || '').trim())) add('warn', no, `DE ${no}: produk / SKU belum dipilih`);
    if(run.some(d => !String(d.boxCode || '').trim())) add('warn', no, `DE ${no}: Kode Box masih kosong`);
    const opOk = hasDualOperators(no) ? (String(run[0].operatorBox || run[0].operator || '').trim() && String(run[0].operatorCap || '').trim()) : String(run[0].operator || '').trim();
    if(!opOk) add('warn', no, hasDualOperators(no) ? `DE ${no}: operator Box / Cap belum lengkap` : `DE ${no}: operator belum diisi`);
    const stokSrc = [...run].reverse().find(d => !d.isSeg) || run[run.length - 1];
    if(!['stokStraw', 'stokKarton', 'lotTerakhirStraw', 'lotTerakhirKarton'].some(k => String(stokSrc[k] == null ? '' : stokSrc[k]).trim() !== '')) add('warn', no, `DE ${no}: stok material akhir shift belum diisi`);
  });
  const ord = { err: 0, warn: 1, info: 2 };
  return out.sort((a, b) => ord[a.sev] - ord[b.sev] || (parseInt(a.de, 10) || 0) - (parseInt(b.de, 10) || 0));
}
function pcScrollTo(no){
  const c = document.querySelector('#de-list > .de-card[data-de="' + String(no).replace(/"/g, '') + '"]'); if(!c) return;
  const y = c.getBoundingClientRect().top + window.scrollY - jbOffset(jbSub());
  window.scrollTo({ top: Math.max(0, y), behavior: 'smooth' });
}
// manual = tombol "Cek laporan": tampilkan semua temuan. Otomatis (saat Simpan): hanya yang belum pernah diterima; true = lanjut simpan.
function confirmPreSave(data, manual){
  if(!manual && _flushing) return Promise.resolve(true);   // pengiriman otomatis dari antrean offline: jangan memunculkan dialog
  let all = [];
  try{ all = preSaveIssues(data); }catch(e){ console.error('cek sebelum simpan', e); return Promise.resolve(true); }
  const fresh = x => manual || !PC_ACK.has(x.key);
  const act = all.filter(x => x.sev !== 'info' && fresh(x)), infos = all.filter(x => x.sev === 'info' && fresh(x));
  if(!act.length){
    if(manual) showStatus('✓ Tidak ada temuan — isian siap disimpan' + (infos.length ? ` (${infos.length} catatan)` : ''), 'success');
    return Promise.resolve(true);
  }
  const ic = { err: '⛔', warn: '⚠', info: 'ℹ' };
  const rows = act.concat(infos).map(x => `<div style="padding:9px 0;border-top:1px solid var(--line)"><div style="font-size:13px;line-height:1.45"><b>${ic[x.sev]} ${escapeXml(x.title)}</b></div>`
    + (x.detail ? `<div style="font-size:12px;color:var(--muted);margin-top:2px;line-height:1.45">${escapeXml(x.detail)}</div>` : '')
    + (x.de ? `<button type="button" data-pcgo="${escapeXml(x.de)}" class="btn-secondary" style="margin-top:6px;padding:5px 10px;border-radius:8px;font-size:12px;cursor:pointer">Ke DE ${escapeXml(x.de)}</button>` : '') + '</div>').join('');
  return new Promise(res => {
    const el = mkSheet('pcBg', '<div style="' + SHEET_TITLE + '">Cek sebelum simpan</div>'
      + `<div style="color:var(--muted);font-size:13px;margin:4px 0 8px">${act.length} temuan perlu dicek${infos.length ? ` · ${infos.length} catatan` : ''}</div>`
      + `<div style="max-height:52vh;overflow:auto">${rows}</div>`
      + '<div style="display:flex;gap:10px;margin-top:14px">' + (manual
        ? '<button type="button" id="pcClose" class="pbtn btn-primary" style="flex:1">Tutup</button>'
        : '<button type="button" id="pcFix" class="pbtn btn-secondary" style="flex:1;border:1px solid var(--line)">Perbaiki dulu</button><button type="button" id="pcSave" class="pbtn btn-primary" style="flex:1">Tetap simpan</button>') + '</div>');
    let done = false;
    const finish = v => { if(done) return; done = true; if(v === true && !manual) act.concat(infos).forEach(x => PC_ACK.add(x.key)); el.remove(); res(v); };
    el.addEventListener('click', e => { if(e.target === el) finish(false); });
    el.addEventListener('pcclose', () => finish(false));   // tombol Back Android
    const f = id => el.querySelector('#' + id);
    if(f('pcSave')) f('pcSave').onclick = () => finish(true);
    if(f('pcFix')) f('pcFix').onclick = () => finish(false);
    if(f('pcClose')) f('pcClose').onclick = () => finish(false);
    el.querySelectorAll('[data-pcgo]').forEach(b => { b.onclick = () => { finish(false); setTimeout(() => pcScrollTo(b.dataset.pcgo), 60); }; });
  });
}
async function runPreSaveCheck(){
  const data = collectData();
  if(!data.deEntries.some(d => d.deNumber)){ showStatus('ℹ Belum ada mesin DE di daftar', 'info'); return; }
  try{ if(typeof cipCarryAll === 'function') await cipCarryAll(true); }catch(e){ console.warn('carry CIP', e); }
  await confirmPreSave(collectData(), true);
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

    rep("let uploadedDeKeysThisSession = new Set();", JS_PC + "let uploadedDeKeysThisSession = new Set();", 'js')
    rep("    const jsonName = fileNameFor(data, 'json');\n    showStatus('Memeriksa laporan yang sudah ada di Drive…', 'info');",
        "    if(!(await confirmPreSave(data))){ showStatus('Upload dibatalkan — periksa isian dulu.', 'info'); return; }\n    const jsonName = fileNameFor(data, 'json');\n    showStatus('Memeriksa laporan yang sudah ada di Drive…', 'info');", 'on-save')
    rep('<button class="add-de" onclick="openWaImport()">💬 Muat dari Teks WA</button>',
        '<button class="add-de" onclick="openWaImport()">💬 Muat dari Teks WA</button>\n  <button class="add-de" onclick="runPreSaveCheck()">✔ Cek laporan sebelum simpan</button>', 'html-btn')
    rep("document.getElementById('accBg'); if(upd){ upd.remove(); return; }",
        "document.getElementById('accBg'); if(upd){ upd.remove(); return; }\n      const pcb = document.getElementById('pcBg'); if(pcb){ pcb.dispatchEvent(new CustomEvent('pcclose')); return; }", 'back')
    rep("  uploadToDrive, fabSaveDrive, histFilterChanged,", "  uploadToDrive, fabSaveDrive, runPreSaveCheck, histFilterChanged,", 'window')

    if errors:
        print('GAGAL, file tidak diubah:')
        for e in errors: print(' -', e)
        sys.exit(1)
    shutil.copyfile(path, path + '.bak')
    open(path, 'w', encoding='utf-8').write(s)
    print(f'OK: {path} diperbarui (cadangan {path}.bak)')

if __name__ == '__main__':
    main()
