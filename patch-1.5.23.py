#!/usr/bin/env python3
"""Patch U-Track 1.5.23: aturan CIP maks. 300 menit per RANGKAIAN CIP (bersambung, boleh lintas shift).
Kelebihan > 300 menit = Unplanned DT, otomatis tampil sebagai problem FM "Problem persiapan CIP/preheating"
di laporan (teks & gambar), efisiensi, dan semua rekap downtime. CIP berketerangan "idle" tetap planned penuh.
Contoh: CIP 05.00-05.30 (Shift 3) + 05.30-10.00 (Shift 1) = 300 menit; mulai 10.00 = FM unplanned.
Syarat: patch-1.5.18.py (cache rekap) sudah terpasang.
Pakai:  python3 patch-1.5.23.py www/index.html
Tiap penggantian harus cocok TEPAT 1x; bila ada yang gagal, file TIDAK diubah."""
import re, sys, shutil

JS_CIP = r"""// ===================== CIP: jatah planned maks. 300 menit per RANGKAIAN CIP yang bersambung (boleh lintas shift) =====================
// Kelebihan di atas 300 menit = Unplanned DT, otomatis tampil sebagai problem FM "Problem persiapan CIP/preheating".
// Rangkaian CIP = baris CIP yang jam akhirnya sama dengan jam mulai baris CIP berikutnya. Bila rangkaian berlanjut dari shift sebelumnya,
// menit yang sudah terpakai (de.cipCarry = { min, at: jam awal shift ini }) ikut dihitung. CIP berketerangan "idle" tetap planned penuh.
const CIP_EXCESS_DESC = 'Problem persiapan CIP/preheating';
const CIP_SHIFT_START = { 'Shift 1': '05:30', 'Shift 2': '13:30', 'Shift 3': '21:30' };
const CIP_SHIFT_ORD = ['Shift 1', 'Shift 2', 'Shift 3'];
const cipTm = t => { const m = /^(\d{1,2})[:.](\d{2})/.exec(String(t || '').trim()); return m ? ((+m[1]) * 60 + (+m[2])) % 1440 : null; };
const cipHm = m => { m = ((Math.round(m) % 1440) + 1440) % 1440; return String(Math.floor(m / 60)).padStart(2, '0') + ':' + String(m % 60).padStart(2, '0'); };
function dtCipChains(problems, carry){
  const list = problems || [], plan = new Array(list.length).fill(null), cip = [], chains = [];
  list.forEach((p, i) => {
    if(!(String(p.desc || '').trim() || String(p.kategori || '').trim() || String(p.start || '').trim())) return;
    if(dtParse(p).code.toUpperCase() !== 'CIP') return;
    cip.push({ i, mn: dtMinutes(p), s: cipTm(p.start), e: cipTm(p.end), idle: /\bidle\b/i.test(String(p.desc || '')) });
  });
  const done = new Set(), cAt = carry && carry.min > 0 ? cipTm(carry.at) : null;
  const hasPrev = r => r.s !== null && cip.some(x => x !== r && x.e === r.s);
  const nextOf = r => r.e === null ? null : (cip.find(x => x !== r && !done.has(x) && x.s === r.e) || null);
  const run = head => {
    let spent = (cAt !== null && head.s === cAt) ? carry.min : 0, cur = head, last = head;
    while(cur){
      done.add(cur); last = cur;
      const pl = cur.idle ? cur.mn : Math.min(cur.mn, Math.max(0, CIP_PLANNED_MAX_MIN - spent)), un = cur.mn - pl;
      plan[cur.i] = { pl, un, cut: un > 0 && cur.s !== null ? cipHm(cur.s + pl) : '' };
      if(!cur.idle) spent += cur.mn;
      cur = nextOf(cur);
    }
    chains.push({ end: last.e, total: spent });
  };
  cip.forEach(r => { if(!done.has(r) && !hasPrev(r)) run(r); });
  cip.forEach(r => { if(!done.has(r)) run(r); });   // sisa (mis. siklus jam)
  return { plan, chains };
}
const dtCipPlan = (problems, carry) => dtCipChains(problems, carry).plan;
// menit CIP yang sudah terpakai oleh rangkaian yang berakhir tepat di jam boundary (awal shift berikutnya)
function dtCipCarryOut(problems, carry, boundary){
  const b = cipTm(boundary); if(b === null) return 0;
  return dtCipChains(problems, carry).chains.filter(c => c.end === b).reduce((m, c) => Math.max(m, c.total), 0);
}
// daftar problem untuk ditampilkan/dihitung: baris CIP yang melewati jatah dipecah jadi CIP (planned) + problem FM (unplanned)
function dtExpandProblems(problems, carry){
  const list = problems || [], plan = dtCipPlan(list, carry), out = [];
  list.forEach((p, i) => {
    const q = plan[i];
    if(!q || q.un <= 0){ out.push(p); return; }
    if(q.pl > 0) out.push(Object.assign({}, p, { end: q.cut || p.end, duration: q.pl + "'" }));
    out.push({ start: q.cut, end: p.end, duration: q.un + "'", kategori: 'FM', desc: CIP_EXCESS_DESC + ' (kelebihan CIP >' + CIP_PLANNED_MAX_MIN + ' mnt)', auto: true });
  });
  return out;
}
// mengisi de.cipCarry (pada salinan) dari laporan shift sebelumnya yang ikut terbaca. reps: [{ date, shift, des }] ; hasil ditulis ke rep.des
function cipCarryReports(reps){
  const sorted = reps.slice().sort((a, b) => String(a.date).localeCompare(String(b.date)) || CIP_SHIFT_ORD.indexOf(a.shift) - CIP_SHIFT_ORD.indexOf(b.shift));
  const by = new Map();
  sorted.forEach(r => { const k = r.date + '|' + r.shift; if(!by.has(k)) by.set(k, []); by.get(k).push(r); });
  sorted.forEach(rep => {
    const boundary = CIP_SHIFT_START[rep.shift]; if(!boundary) return;
    const pv = shiftBack(rep.date, rep.shift), prevReps = by.get(pv.date + '|' + pv.shift) || [];
    if(!prevReps.length) return;
    rep.des = rep.des.map(de => {
      if(!de || de.cipCarry !== undefined || !de.deNumber) return de;
      const mine = []; let carry = null;
      prevReps.forEach(pr => pr.des.forEach(e => { if(String(e.deNumber) === String(de.deNumber)){ mine.push(...(e.problems || [])); if(!carry && e.cipCarry) carry = e.cipCarry; } }));
      const min = dtCipCarryOut(mine, carry, boundary);
      return min > 0 ? Object.assign({}, de, { cipCarry: { min, at: boundary } }) : de;
    });
  });
  return reps;
}
function cipCarryRecs(recs){   // recs: [{ date, rec: { m, e } }] (cache rekap) -> salinan dengan cipCarry terisi
  const reps = recs.map(r => ({ date: r.date, shift: (r.rec.m || {}).shift || '', des: r.rec.e || [], r }));
  cipCarryReports(reps);
  return reps.map(x => ({ date: x.r.date, rec: { m: x.r.rec.m, e: x.des } }));
}
// Form Entry: isi de.cipCarry dari laporan shift sebelumnya di Drive (otomatis saat tanggal/shift/mesin berubah dan sebelum Simpan)
let _cipSeq = 0, _cipTimer = 0;
function cipCarrySchedule(){
  clearTimeout(_cipTimer);
  _cipTimer = setTimeout(() => { if(accessToken) cipCarryAll(false).catch(e => console.warn('carry CIP', e)); }, 900);
}
async function cipCarryAll(force){
  const seq = ++_cipSeq;
  const dateStr = document.getElementById('meta-tanggal').value, shift = document.getElementById('meta-shift').value, boundary = CIP_SHIFT_START[shift];
  if(!driveConfigured || !dateStr || !boundary) return;
  const key = dateStr + '|' + shift, todo = deEntries.filter(d => d.deNumber && (force || d.cipCarryKey !== key));
  if(!todo.length) return;
  const pv = shiftBack(dateStr, shift);
  const reports = (await loadReportsForDate(pv.date)).filter(r => r.meta.shift === pv.shift && (!r.meta.tanggal || r.meta.tanggal === pv.date));
  if(seq !== _cipSeq) return;
  const notes = [];
  todo.forEach(de => {
    const mine = []; let carry = null;
    reports.forEach(rep => rep.deEntries.forEach(e => { if(String(e.deNumber) === String(de.deNumber)){ mine.push(...(e.problems || [])); if(!carry && e.cipCarry) carry = e.cipCarry; } }));
    const min = dtCipCarryOut(mine, carry, boundary), had = de.cipCarry ? de.cipCarry.min : 0;
    if(min > 0){ de.cipCarry = { min, at: boundary }; if(min !== had) notes.push(`DE ${de.deNumber} (${min} mnt)`); } else delete de.cipCarry;
    de.cipCarryKey = key;
  });
  if(notes.length && !force){
    showStatus(`ℹ CIP lanjutan dari ${pv.shift}: ${[...new Set(notes)].join(', ')} — jatah CIP 300 mnt dihitung kumulatif`, 'info');
    const sl = document.getElementById('sub-laporan'); if(sl && sl.classList.contains('on')) renderReportText();
  }
}
function dtStats(problems, carry){
  let planned = 0, unplanned = 0;
  const plan = dtCipPlan(problems, carry);
  (problems || []).forEach((p, i) => {
    if(!(String(p.desc || '').trim() || String(p.kategori || '').trim() || String(p.start || '').trim())) return;
    const sp = plan[i] ? { planned: plan[i].pl, unplanned: plan[i].un } : dtSplitMin(p, dtMinutes(p));
    planned += sp.planned; unplanned += sp.unplanned;
  });
  const eff = Math.max(0, RUN_PLAN_MIN - planned);
  const pct = eff > 0 ? Math.max(0, Math.min(100, (eff - unplanned) / eff * 100)) : 0;
  return { planned, unplanned, eff, pct };
}
"""

FETCH_TAIL_OLD = "  const fetched = [dayBefore].concat(days).map(dStr => ({ dStr, datas: byDay[dStr] || [] }));\n"
FETCH_TAIL_NEW = FETCH_TAIL_OLD + """  { // CIP lanjutan lintas shift: jatah 300 mnt dihitung kumulatif per rangkaian CIP yang bersambung
    const reps = [];
    fetched.forEach(f => f.datas.forEach(dt => reps.push({ date: f.dStr, shift: (dt.meta || {}).shift || '', des: dt.deEntries || [], dt })));
    cipCarryReports(reps); reps.forEach(x => { x.dt.deEntries = x.des; });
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

    pat = r"function dtStats\(problems\)\{.*?\n\}\n"
    n = len(re.findall(pat, s, re.S))
    if n != 1: errors.append(f'dtStats: ditemukan {n}x (harus 1x)')
    else: s = re.sub(pat, lambda _m: JS_CIP, s, count=1, flags=re.S)

    # laporan teks & gambar
    rep("const st = dtStats(de.problems);", "const st = dtStats(de.problems, de.cipCarry);", 'text-stats')
    rep("    de.problems.forEach(p => {\n      if(!(String(p.desc || '').trim()", "    dtExpandProblems(de.problems, de.cipCarry).forEach(p => {\n      if(!(String(p.desc || '').trim()", 'text-loop')
    rep("  (de.problems || []).forEach(p => {\n    const kat = p.kategori || '', desc = (p.desc || '').trim();", "  dtExpandProblems(de.problems, de.cipCarry).forEach(p => {\n    const kat = p.kategori || '', desc = (p.desc || '').trim();", 'img-loop')

    # rekap performance / harian
    rep(FETCH_TAIL_OLD, FETCH_TAIL_NEW, 'period-carry')
    rep("        (de.problems || []).forEach(p => { if(isNewP(dStr, shift, de, p)){ r.problems.push(p); r.psku.push(sku); } });",
        "        dtExpandProblems(de.problems, de.cipCarry).forEach(p => { if(isNewP(dStr, shift, de, p)){ r.problems.push(p); r.psku.push(sku); } });", 'period-perf')
    rep("(data.deEntries || []).forEach(de => (de.problems || []).forEach(p => {\n        if(!String(p.desc || '').trim()) return;",
        "(data.deEntries || []).forEach(de => dtExpandProblems(de.problems, de.cipCarry).forEach(p => {\n        if(!String(p.desc || '').trim()) return;", 'period-events')

    # rekap mingguan / bulanan (cache 1.5.18)
    rep("  const recs = await rcFetchRange(ymdStr(monday), ymdStr(sunday));\n  const problemsMap = {}, isNew = makeDtDeduper();\n  recs.forEach(({ date, rec }) => (rec.e || []).forEach(de => (de.problems || []).forEach(p => {",
        "  const recs = cipCarryRecs(await rcFetchRange(ymdStr(monday), ymdStr(sunday)));\n  const problemsMap = {}, isNew = makeDtDeduper();\n  recs.forEach(({ date, rec }) => (rec.e || []).forEach(de => dtExpandProblems(de.problems, de.cipCarry).forEach(p => {", 'weekly')
    rep("  const recs = await rcFetchRange(`${year}-${mm}-01`, `${year}-${mm}-${String(last).padStart(2, '0')}`);\n  const problemsMap = {}, isNew = makeDtDeduper();\n  recs.forEach(({ rec }) => (rec.e || []).forEach(de => (de.problems || []).forEach(p => {",
        "  const recs = cipCarryRecs(await rcFetchRange(`${year}-${mm}-01`, `${year}-${mm}-${String(last).padStart(2, '0')}`));\n  const problemsMap = {}, isNew = makeDtDeduper();\n  recs.forEach(({ rec }) => (rec.e || []).forEach(de => dtExpandProblems(de.problems, de.cipCarry).forEach(p => {", 'monthly')
    rep("sheetIdle: !!d.sheetIdle, sheetIdleMin: d.sheetIdleMin,", "sheetIdle: !!d.sheetIdle, sheetIdleMin: d.sheetIdleMin, cipCarry: d.cipCarry,", 'rc-compact')

    # form Entry: isi carry otomatis
    rep("  render();\n  followPrevShiftForAll();\n}\n\nfunction handleGroupChange(){", "  render();\n  followPrevShiftForAll();\n  cipCarrySchedule();\n}\n\nfunction handleGroupChange(){", 'on-tanggal')
    rep("  render();\n  followPrevShiftForAll();\n}\nconst DE_SKU_MAP = {", "  render();\n  followPrevShiftForAll();\n  cipCarrySchedule();\n}\nconst DE_SKU_MAP = {", 'on-shift')
    rep("  syncSegsOfParent(de);\n  if(!skipRender) render();\n}", "  syncSegsOfParent(de);\n  cipCarrySchedule();\n  if(!skipRender) render();\n}", 'on-de')
    rep("    const data = collectData();\n\n    if(!data.deEntries.length){", "    try{ await cipCarryAll(true); }catch(e){ console.warn('carry CIP', e); }\n    const data = collectData();\n\n    if(!data.deEntries.length){", 'on-save')

    if errors:
        print('GAGAL, file tidak diubah:')
        for e in errors: print(' -', e)
        sys.exit(1)
    shutil.copyfile(path, path + '.bak')
    open(path, 'w', encoding='utf-8').write(s)
    print(f'OK: {path} diperbarui (cadangan {path}.bak)')

if __name__ == '__main__':
    main()
