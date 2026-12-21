// Tes aturan bisnis U-Track. Fungsi diambil langsung dari www/index.html (tanpa browser), jadi tes selalu menguji kode yang sebenarnya.
// Jalankan: node --test tests/*.test.mjs        (file lain: APP_HTML=path/index.html node --test tests/rules.test.mjs)
// Bagian yang belum ada di index.html (fitur belum terpasang) otomatis DILEWATI, bukan gagal.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HTML = process.env.APP_HTML || path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'www', 'index.html');
const SRC = fs.readFileSync(HTML, 'utf8');

// ---------- pemindai kode: melewati string, template, komentar, regex ----------
function skipString(s, i){ const q = s[i]; i++; while(i < s.length){ const c = s[i]; if(c === '\\'){ i += 2; continue; } if(c === q) return i + 1; i++; } return i; }
function skipTemplate(s, i){
  i++;
  while(i < s.length){
    const c = s[i];
    if(c === '\\'){ i += 2; continue; }
    if(c === '`') return i + 1;
    if(c === '$' && s[i + 1] === '{'){ i = scan(s, i + 1, 'block'); continue; }
    i++;
  }
  return i;
}
function skipRegex(s, i){
  i++; let cls = false;
  while(i < s.length){
    const c = s[i];
    if(c === '\n') return i;
    if(c === '\\'){ i += 2; continue; }
    if(c === '[') cls = true; else if(c === ']') cls = false;
    else if(c === '/' && !cls){ i++; while(/[a-z]/i.test(s[i] || '')) i++; return i; }
    i++;
  }
  return i;
}
// mode 'block': s[i] adalah pembuka ( [ {, kembalikan indeks setelah penutup pasangannya
// mode 'stmt' : kembalikan indeks ';' pertama pada kedalaman 0
function scan(s, i, mode, onComma){
  let depth = 0, prev = '', prevWord = '';
  while(i < s.length){
    const c = s[i];
    if(c === '/' && s[i + 1] === '/'){ while(i < s.length && s[i] !== '\n') i++; continue; }
    if(c === '/' && s[i + 1] === '*'){ const e = s.indexOf('*/', i + 2); i = e < 0 ? s.length : e + 2; continue; }
    if(c === '"' || c === "'"){ i = skipString(s, i); prev = '"'; prevWord = ''; continue; }
    if(c === '`'){ i = skipTemplate(s, i); prev = '"'; prevWord = ''; continue; }
    if(c === '/'){
      const rx = prev === '' || '(,=:[!&|?{};+-*%<>~^'.includes(prev) || /^(return|typeof|case|in|of|void|delete|throw|else|do)$/.test(prevWord);
      if(rx){ i = skipRegex(s, i); prev = '"'; prevWord = ''; continue; }
      prev = '/'; prevWord = ''; i++; continue;
    }
    if(/\s/.test(c)){ i++; continue; }
    if('([{'.includes(c)){ depth++; prev = c; prevWord = ''; i++; continue; }
    if(')]}'.includes(c)){ depth--; prev = c; prevWord = ''; i++; if(mode === 'block' && depth === 0) return i; continue; }
    if(c === ';' && mode === 'stmt' && depth === 0) return i;
    if(c === ',' && depth === 0 && onComma) onComma(i);
    if(/[A-Za-z_$]/.test(c)){ let j = i; while(j < s.length && /[\w$]/.test(s[j])) j++; prevWord = s.slice(i, j); prev = 'a'; i = j; continue; }
    if(/[0-9]/.test(c)){ prev = '0'; prevWord = ''; i++; continue; }
    prev = c; prevWord = ''; i++;
  }
  return i;
}

// ---------- indeks definisi tingkat atas (fungsi / const / let / var di kolom 0) ----------
const DEFS = new Map();   // nama -> { name, start, src }
{
  const re = /^(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(|^(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*(?==|;|,)/gm;
  let m;
  while((m = re.exec(SRC))){
    let end, commas = [];
    if(m[1]){
      let i = scan(SRC, m.index + m[0].length - 1, 'block');   // setelah daftar parameter
      while(i < SRC.length && /\s/.test(SRC[i])) i++;
      end = SRC[i] === '{' ? scan(SRC, i, 'block') : i;
    }else{
      commas = [];
      end = scan(SRC, m.index + m[0].length, 'stmt', i => commas.push(i)) + 1;
    }
    const name = m[1] || m[2], def = { name, start: m.index, src: SRC.slice(m.index, end) };
    if(!DEFS.has(name)) DEFS.set(name, def);
    for(const ci of commas){                                  // deklarator berikutnya: const a = 1, b = 2;
      const mm = /^\s*([A-Za-z_$][\w$]*)\s*(?:=|,|;)/.exec(SRC.slice(ci + 1, ci + 120));
      if(mm && !DEFS.has(mm[1])) DEFS.set(mm[1], def);
    }
    re.lastIndex = Math.max(end, m.index + 1);
  }
}
export const hasDef = name => DEFS.has(name);

// ---------- konteks uji: definisi yang dibutuhkan dikumpulkan otomatis (urut seperti di file) ----------
function stubObj(){ const f = function(){}; return new Proxy(f, { get: (_, k) => k === Symbol.toPrimitive ? () => '' : (k === 'length' ? 0 : stubObj()), apply: () => stubObj(), construct: () => stubObj(), set: () => true }); }
class MissingDef extends Error {}
function loadApp(roots, globals = {}){
  const need = new Map(), queue = [...roots];
  for(const r of roots) if(!DEFS.has(r)) throw new MissingDef('belum ada di index.html: ' + r);
  while(queue.length){
    const n = queue.pop();
    if(need.has(n)) continue;
    const d = DEFS.get(n); if(!d) continue;
    need.set(n, d);
    for(const id of d.src.match(/[A-Za-z_$][\w$]*/g) || []) if(DEFS.has(id) && !need.has(id)) queue.push(id);
  }
  const store = {};
  const ctx = vm.createContext(Object.assign({
    console, document: stubObj(), window: {}, navigator: { onLine: true }, location: { href: 'https://localhost/index.html' },
    localStorage: { getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }, removeItem: k => { delete store[k]; } },
    setTimeout: () => 0, clearTimeout: () => {}, setInterval: () => 0, requestAnimationFrame: () => 0, CustomEvent: class {}, IS_NATIVE: false,
    Date, Math, JSON, Set, Map, Array, Object, String, Number, RegExp, parseInt, parseFloat, isNaN, isFinite, Promise, Symbol, Error, WeakMap
  }, globals));
  const errors = [];
  [...new Set(need.values())].sort((a, b) => a.start - b.start).forEach(d => {
    try{ vm.runInContext(d.src, ctx); }catch(e){ errors.push(d.name + ': ' + e.message); }
  });
  const run = code => vm.runInContext(code, ctx);
  const api = { run, ctx, errors };
  for(const r of roots){ try{ api[r] = run(r); }catch(e){ api[r] = undefined; } }
  return api;
}
// tes yang dilewati (bukan gagal) bila fungsi yang dibutuhkan belum ada di index.html
function T(name, roots, fn, globals){
  test(name, async t => {
    let api;
    try{ api = loadApp(roots, globals); }catch(e){ if(e instanceof MissingDef) return t.skip(e.message); throw e; }
    await fn(api, t);
  });
}
// ---- END LOADER ----

const P = (start, end, duration, kategori, desc) => ({ start, end, duration, kategori, desc });

test('tidak ada fungsi tingkat atas yang didefinisikan dua kali', () => {
  const seen = new Map();
  for(const m of SRC.matchAll(/^(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(/gm)) seen.set(m[1], (seen.get(m[1]) || 0) + 1);
  const dup = [...seen].filter(([, n]) => n > 1).map(([k, n]) => `${k} (${n}x)`);
  assert.deepEqual(dup, [], 'Fungsi ganda (yang terakhir menimpa yang awal): ' + dup.join(', '));
});

// ---------- kategori & durasi downtime ----------
T('dtParse: kategori, planned, tebal', ['dtParse'], ({ dtParse }) => {
  assert.deepEqual(plain(dtParse(P('', '', '', 'BM', 'Motor rusak'))), { code: 'BM', text: 'Motor rusak', planned: false, bold: true });
  const np = dtParse({ desc: 'NP Aktivasi' });
  assert.equal(np.code, 'NP'); assert.equal(np.text, 'Aktivasi'); assert.equal(np.planned, true);
  assert.equal(dtParse({ desc: 'Jam macet' }).code, 'FM');                   // tanpa kode = problem mesin (FM)
  assert.equal(dtParse({ desc: 'Resterilisasi ulang' }).planned, true);      // FM yang dilanjutkan sterilisasi ulang = planned
  assert.equal(dtParse({ kategori: 'CIP', desc: 'CIP FC' }).planned, true);
  assert.equal(dtParse({ kategori: 'RM', desc: 'x' }).planned, false);
});
function plain(o){ return JSON.parse(JSON.stringify(o)); }

T('computeDuration / dtMinutes / parseDurationMinutes', ['computeDuration', 'dtMinutes', 'parseDurationMinutes'], api => {
  assert.equal(api.computeDuration('08:00', '08:30'), "30'");
  assert.equal(api.computeDuration('23:00', '01:00'), "120'");               // lewat tengah malam
  assert.equal(api.computeDuration('', '01:00'), '');
  assert.equal(api.dtMinutes({ duration: "45'" }), 45);
  assert.equal(api.dtMinutes({ start: '10:00', end: '10:20' }), 20);         // durasi kosong -> dihitung dari jam
  assert.equal(api.parseDurationMinutes(''), 0);
});

T('dtSplitMin: CIP lebih dari 300 menit, pengecualian idle', ['dtSplitMin'], ({ dtSplitMin }) => {
  assert.deepEqual(plain(dtSplitMin(P('', '', '', 'CIP', 'CIP FC'), 330)), { planned: 300, unplanned: 30, over: true });
  assert.deepEqual(plain(dtSplitMin(P('', '', '', 'CIP', 'CIP idle'), 400)), { planned: 400, unplanned: 0, over: false });
  assert.deepEqual(plain(dtSplitMin(P('', '', '', 'BM', 'x'), 40)), { planned: 0, unplanned: 40, over: false });
  assert.deepEqual(plain(dtSplitMin(P('', '', '', 'NP', 'x'), 60)), { planned: 60, unplanned: 0, over: false });
});

T('dtSplitMin: CIP weekly maks. 780 menit', ['dtSplitMin'], ({ dtSplitMin }) => {
  assert.deepEqual(plain(dtSplitMin(P('', '', '', 'CIP', 'CIP weekly'), 780)), { planned: 780, unplanned: 0, over: false });
  assert.deepEqual(plain(dtSplitMin(P('', '', '', 'CIP', 'CIP weekly'), 900)), { planned: 780, unplanned: 120, over: true });
});

T('dtStats: efisiensi = (Eff Hr - Unplanned) / Eff Hr', ['dtStats'], ({ dtStats }) => {
  const st = dtStats([P('06:00', '08:00', "120'", 'CIP', 'CIP FC'), P('09:00', '09:30', "30'", 'FM', 'Macet'), P('10:00', '10:40', "40'", 'BM', 'Motor')]);
  assert.equal(st.planned, 120); assert.equal(st.unplanned, 70); assert.equal(st.eff, 360);
  assert.ok(Math.abs(st.pct - (360 - 70) / 360 * 100) < 1e-9);
  assert.equal(dtStats([]).pct, 100);
});

// ---------- aturan CIP maks. 300 menit per rangkaian (boleh lintas shift) ----------
T('CIP: jatah 300 menit kumulatif per rangkaian', ['dtCipChains', 'dtExpandProblems', 'dtStats', 'dtCipCarryOut'], api => {
  const sum = (probs, carry) => api.dtCipChains(probs, carry).plan.map(x => x && `${x.pl}/${x.un}${x.cut ? '@' + x.cut : ''}`).join(',');
  assert.equal(sum([P('05:30', '12:00', "390'", 'CIP', 'x')]), '300/90@10:30');                                  // satu baris, tanpa carry
  assert.equal(sum([P('05:30', '12:00', "390'", 'CIP', 'x')], { min: 30, at: '05:30' }), '270/120@10:00');       // lanjutan dari shift sebelumnya (contoh pemakai)
  assert.equal(sum([P('05:30', '08:00', "150'", 'CIP', 'a'), P('08:00', '11:30', "210'", 'CIP', 'b')]), '150/0,150/60@10:30');   // baris bersambung
  assert.equal(sum([P('06:00', '10:00', "240'", 'CIP', 'a'), P('11:00', '14:00', "180'", 'CIP', 'b')]), '240/0,180/0');          // tidak bersambung = terpisah
  assert.equal(sum([P('06:00', '12:40', "400'", 'CIP', 'CIP idle')]), '400/0');                                   // idle tetap planned penuh
  assert.equal(sum([P('05:30', '07:00', "90'", 'CIP', 'x')], { min: 300, at: '05:30' }), '0/90@05:30');           // jatah sudah habis
  assert.equal(sum([P('06:00', '08:00', "120'", 'CIP', 'x')], { min: 250, at: '05:30' }), '120/0');               // carry hanya untuk baris yang mulai di jam awal shift
  assert.equal(sum([P('22:00', '04:00', "360'", 'CIP', 'x')]), '300/60@03:00');                                  // lewat tengah malam
  assert.equal(sum([P('08:00', '08:30', "30'", 'FM', 'x')]), '');                                                // bukan CIP: tidak ada rencana CIP
  // tampilan: baris dipecah jadi CIP + problem FM
  const ex = api.dtExpandProblems([P('05:30', '12:00', "390'", 'CIP', 'CIP lanjut')], { min: 30, at: '05:30' });
  assert.equal(ex.length, 2);
  assert.deepEqual(plain([ex[0].start, ex[0].end, ex[0].duration, ex[0].kategori]), ['05:30', '10:00', "270'", 'CIP']);
  assert.deepEqual(plain([ex[1].start, ex[1].end, ex[1].duration, ex[1].kategori]), ['10:00', '12:00', "120'", 'FM']);
  assert.match(ex[1].desc, /CIP\/preheating/);
  const same = [P('08:00', '08:30', "30'", 'FM', 'x')];
  assert.equal(api.dtExpandProblems(same)[0], same[0]);                                                          // tidak diubah bila tidak melewati jatah
  // efisiensi memakai carry
  const st = api.dtStats([P('05:30', '12:00', "390'", 'CIP', 'x')], { min: 30, at: '05:30' });
  assert.equal(st.planned, 270); assert.equal(st.unplanned, 120);
  // menit yang dibawa ke shift berikutnya
  assert.equal(api.dtCipCarryOut([P('05:00', '05:30', "30'", 'CIP', 'x')], null, '05:30'), 30);
  assert.equal(api.dtCipCarryOut([P('05:00', '05:20', "20'", 'CIP', 'x')], null, '05:30'), 0);                   // tidak berakhir tepat di batas shift
  assert.equal(api.dtCipCarryOut([P('21:30', '05:30', "480'", 'CIP', 'x')], { min: 30, at: '21:30' }, '05:30'), 510);
});

T('CIP: carry otomatis dari laporan shift sebelumnya (rekap)', ['cipCarryReports'], ({ cipCarryReports, run }) => {
  const de = (no, problems, extra) => Object.assign({ deNumber: no, problems }, extra);
  const reps = [
    { date: '2026-12-03', shift: 'Shift 1', des: [de(52, [P('05:30', '12:00', "390'", 'CIP', 'x')]), de(53, [P('05:30', '06:00', "30'", 'CIP', 'y')])] },
    { date: '2026-12-02', shift: 'Shift 3', des: [de(52, [P('05:00', '05:30', "30'", 'CIP', 'x')])] }
  ];
  cipCarryReports(reps);
  const s1 = reps[0].des;
  assert.deepEqual(plain(s1[0].cipCarry), { min: 30, at: '05:30' });
  assert.equal(s1[1].cipCarry, undefined);                       // DE 53 tidak punya CIP di shift sebelumnya
  assert.equal(reps[1].des[0].cipCarry, undefined);
  // rantai 3 shift: Shift 2 -> Shift 3 -> Shift 1
  const chain = [
    { date: '2026-12-02', shift: 'Shift 2', des: [de(52, [P('21:00', '21:30', "30'", 'CIP', 'a')])] },
    { date: '2026-12-02', shift: 'Shift 3', des: [de(52, [P('21:30', '05:30', "480'", 'CIP', 'b')])] },
    { date: '2026-12-03', shift: 'Shift 1', des: [de(52, [P('05:30', '06:00', "30'", 'CIP', 'c')])] }
  ];
  cipCarryReports(chain);
  assert.deepEqual(plain(chain[1].des[0].cipCarry), { min: 30, at: '21:30' });
  assert.deepEqual(plain(chain[2].des[0].cipCarry), { min: 510, at: '05:30' });
});

// ---------- mesin idle & penyalinan menit dari spreadsheet ----------
T('deIsIdle: IDM >= 480 menit = idle, kata "idle" di Info Start/Finish', ['deIsIdle'], ({ deIsIdle }) => {
  assert.equal(deIsIdle({ sheetIdle: true, sheetIdleMin: 480 }), true);
  assert.equal(deIsIdle({ sheetIdle: true, sheetIdleMin: 120 }), false);       // IDM pendek = problem planned biasa
  assert.equal(deIsIdle({ finishInfo: 'Finish STS 14.23 Empty Idle' }), true);
  assert.equal(deIsIdle({ finishInfo: 'Start STS' }), false);
  assert.equal(deIsIdle({ merged: true, finishInfo: 'idle' }), false);         // entri gabungan tidak dianggap idle
  assert.equal(deIsIdle({ sheetIdle: true, problems: [{ src: 'sheet', kategori: 'BM' }] }), false);   // data lama: ada bukti produksi
});

T('sheetMinutes: format menit dari sel spreadsheet', ['sheetMinutes'], ({ sheetMinutes }) => {
  assert.equal(sheetMinutes('180'), 180); assert.equal(sheetMinutes('1.200'), 1200); assert.equal(sheetMinutes('3:00'), 180);
  assert.equal(sheetMinutes('5:30'), 330); assert.equal(sheetMinutes('240.0'), 240); assert.ok(Number.isNaN(sheetMinutes('')));
});

// ---------- laporan teks: mode DE dan mode Filling (FM) ----------
// catatan: di app, deNumber berupa TEKS (nilai dropdown), bukan angka
const REPORT_META = { tanggal: '2026-12-03', shift: 'Shift 1', group: 'DE - Group B', pengawas: 'Budi', info: '' };
const REPORT_ENTRIES = () => [
  { deNumber: '52', line: 'utama', machineType: 'GEA U', operator: 'Rina', productType: 'STS 200', boxCode: '1 Jan 2027 L-26.12.26-Mc 52-A', status: 'lancar', runType: 'lanjut',
    problems: [P('08:00', '08:30', "30'", 'FM', 'Jam macet'), P('09:00', '09:40', "40'", 'BM', 'Motor rusak'), P('10:00', '10:10', "10'", 'RM', 'Seal'), P('11:00', '11:20', "20'", 'SM', 'Sensor'), P('12:00', '12:30', "30'", 'AM', 'Konveyor')] },
  { deNumber: '56', line: 'combibloc', machineType: 'GEA T', operatorBox: 'Eko', operatorCap: 'Fani', productType: 'PLM 1000', boxCode: 'x', status: 'lancar', problems: [] }
];
T('buildReportText: mode DE (bawaan) dan tebal AM/BM/SM/CP', ['buildReportText'], ({ buildReportText, run }) => {
  const txt = buildReportText(REPORT_META, REPORT_ENTRIES(), 'both');
  assert.match(txt, /REPORT PRODUKSI & DOWNTIME DE 1 & DE 2/);
  assert.match(txt, /🔵 \*DE 52\* · GEA U · Opr Rina · Lancar/);
  assert.match(txt, /Box Eko \/ Cap Fani/);
  assert.match(txt, /\*\[BM\]\*— \*Motor rusak\*/); assert.match(txt, /\*\[AM\]\*— \*Konveyor\*/);
  assert.doesNotMatch(txt, /\*\[FM\]\*/); assert.doesNotMatch(txt, /\*\[RM\]\*/);
}, { document: { getElementById: () => ({ value: 'Shift 1' }) } });

T('buildReportText: mode Filling (FM) - kata DE jadi FM, operator kosong, tebal selain BM/RM/SM', ['buildReportText', 'FM_NOBOLD_CODES'], ({ buildReportText }) => {
  assert.ok(buildReportText.length >= 5, 'buildReportText belum punya parameter jenis laporan');
  const txt = buildReportText(REPORT_META, REPORT_ENTRIES(), 'both', undefined, 'fm');
  assert.doesNotMatch(txt.replace('Pengawas Shift Budi', ''), /\bDE\b/, 'masih ada kata DE di laporan FM');
  assert.match(txt, /DOWNTIME FM 1 & FM 2/); assert.match(txt, /FM - Group B/); assert.match(txt, /🔵 \*FM 52\*/);
  assert.doesNotMatch(txt, /Rina|Eko|Fani/);                                      // operator DE tidak ikut
  assert.match(txt, /GEA U · Opr : · Lancar/); assert.match(txt, /Opr Box : \/ Cap :/);
  assert.match(txt, /\*\[FM\]\*— \*Jam macet\*/); assert.match(txt, /\*\[AM\]\*— \*Konveyor\*/);
  for(const c of ['BM', 'RM', 'SM']) assert.doesNotMatch(txt, new RegExp('\\*\\[' + c + '\\]\\*'));
  // laporan yang disimpan ke Drive (tanpa parameter jenis) tetap format DE
  assert.match(buildReportText(REPORT_META, REPORT_ENTRIES(), 'both'), /🔵 \*DE 52\*/);
}, { document: { getElementById: () => ({ value: 'Shift 1' }) } });

T('buildReportText: baris CIP yang melewati jatah dipecah jadi problem FM', ['buildReportText', 'dtExpandProblems'], ({ buildReportText }) => {
  const e = [{ deNumber: '52', line: 'utama', operator: 'x', productType: 'STS 200', boxCode: 'x', status: 'lancar', cipCarry: { min: 30, at: '05:30' }, problems: [P('05:30', '12:00', "390'", 'CIP', 'CIP lanjut')] }];
  const txt = buildReportText(REPORT_META, e, 'both');
  assert.match(txt, /05:30–10:00 \(270'\)\s+\[CIP\]/);
  assert.match(txt, /10:00–12:00 \(120'\)\s+\[FM\]— Problem persiapan CIP\/preheating/);
  assert.match(txt, /Planned DT : 270 mnt/); assert.match(txt, /Unplanned DT : 120 mnt/);
}, { document: { getElementById: () => ({ value: 'Shift 1' }) } });

// ---------- cek sebelum simpan ----------
const titles = (list, re) => list.filter(x => re.test(x.title));
const okDe = (no, extra) => Object.assign({ deNumber: no, line: 'utama', operator: 'Rina', productType: 'STS 200', boxCode: 'x', status: 'lancar', stokStraw: '5', stokKarton: '1', problems: [] }, extra);
T('preSaveIssues: downtime tumpang tindih, di luar shift, durasi, keterangan', ['preSaveIssues'], ({ preSaveIssues }) => {
  const meta = { tanggal: '2026-12-03', shift: 'Shift 1', group: 'DE - Group B', pengawas: 'Budi' };
  const run = probs => preSaveIssues({ meta, deEntries: [okDe(52, { problems: probs })] });
  assert.equal(run([P('08:00', '08:30', "30'", 'FM', 'a'), P('09:00', '09:30', "30'", 'BM', 'b')]).length, 0);              // bersih
  assert.equal(titles(run([P('08:00', '08:30', "30'", 'FM', 'a'), P('08:15', '08:45', "30'", 'BM', 'b')]), /tumpang tindih/).length, 1);
  assert.equal(titles(run([P('08:00', '08:30', "30'", 'FM', 'a'), P('08:30', '09:00', "30'", 'BM', 'b')]), /tumpang tindih/).length, 0);   // bersambung = bukan tumpang tindih
  assert.equal(titles(run([P('14:00', '14:20', "20'", 'FM', 'a')]), /di luar jam Shift 1/).length, 1);
  assert.equal(titles(run([P('08:00', '08:30', "45'", 'FM', 'a')]), /durasi .* tidak sama/).length, 1);
  assert.equal(titles(run([P('08:00', '08:30', "30'", '', '')]), /belum ada keterangan/).length, 1);
  assert.equal(titles(run([P('', '', '', 'BM', 'tanpa jam')]), /belum ada jam/).length, 1);
  assert.equal(titles(run([P('05:30', '13:30', "480'", 'FM', 'a'), P('06:00', '07:00', "60'", 'BM', 'b')]), /total downtime/).length, 0);   // gabungan tidak dobel hitung
});
T('preSaveIssues: lewat tengah malam (Shift 3) dan kelengkapan isian', ['preSaveIssues'], ({ preSaveIssues }) => {
  const meta = { tanggal: '2026-12-03', shift: 'Shift 3', group: 'DE - Group A', pengawas: '' };
  const r = preSaveIssues({ meta, deEntries: [okDe(52, { problems: [P('23:50', '00:20', "30'", 'FM', 'a'), P('00:10', '00:30', "20'", 'BM', 'b')] })] });
  assert.equal(titles(r, /tumpang tindih/).length, 1);            // 23.50-00.20 dan 00.10-00.30 bertabrakan
  assert.equal(titles(r, /pengawas/).length, 1);
  const k = preSaveIssues({ meta: { ...meta, pengawas: 'x' }, deEntries: [okDe(52, { productType: '', boxCode: '', operator: '', stokStraw: '', stokKarton: '' }), okDe(54, { operator: '', operatorBox: 'A', operatorCap: '' }), okDe(35, { finishInfo: 'Idle', productType: '', operator: '' })] });
  assert.equal(titles(k, /DE 52: produk/).length, 1); assert.equal(titles(k, /DE 52: Kode Box/).length, 1);
  assert.equal(titles(k, /DE 52: operator/).length, 1); assert.equal(titles(k, /DE 52: stok material/).length, 1);
  assert.equal(titles(k, /DE 54: operator Box \/ Cap/).length, 1);
  assert.equal(k.filter(x => x.de === '35').length, 0);           // mesin idle tidak diperiksa
  assert.equal(k.find(x => x.title.includes('DE 52: produk')).sev, 'warn');
});
T('preSaveIssues: catatan CIP melewati jatah', ['preSaveIssues', 'dtCipChains'], ({ preSaveIssues }) => {
  const meta = { tanggal: '2026-12-03', shift: 'Shift 1', group: 'DE - Group B', pengawas: 'Budi' };
  const r = preSaveIssues({ meta, deEntries: [okDe(52, { cipCarry: { min: 30, at: '05:30' }, problems: [P('05:30', '12:00', "390'", 'CIP', 'x')] })] });
  const c = titles(r, /CIP melewati jatah/); assert.equal(c.length, 1); assert.equal(c[0].sev, 'info'); assert.match(c[0].detail, /120 menit/);
});

T('confirmPreSave: alur Simpan / Perbaiki dulu / temuan yang sudah diterima tidak ditanyakan lagi', ['confirmPreSave'], async ({ confirmPreSave, run }) => {
  const sheets = [];
  const mk = () => ({ buttons: { pcSave: {}, pcFix: {}, pcClose: {} }, removed: false, handlers: {}, addEventListener(t, f){ this.handlers[t] = f; }, remove(){ this.removed = true; },
    querySelector(sel){ return this.buttons[sel.replace('#', '')] || null; }, querySelectorAll(){ return []; } });
  globalThis.__mkSheet = (id, html) => { const el = mk(); el.html = html; sheets.push(el); return el; };
  run('mkSheet = (id, html) => __sheet(id, html); showStatus = () => {};');
  run('var __sheet;');
  const ctxGlobal = run('globalThis');
  ctxGlobal.__sheet = globalThis.__mkSheet;
  const meta = { tanggal: '2026-12-03', shift: 'Shift 1', group: 'DE - Group B', pengawas: '' };   // pengawas kosong = 1 temuan
  const data = { meta, deEntries: [okDe(52)] };
  let pr = confirmPreSave(data);
  assert.equal(sheets.length, 1); assert.match(sheets[0].html, /Nama pengawas shift belum diisi/);
  sheets[0].buttons.pcSave.onclick(); assert.equal(await pr, true); assert.equal(sheets[0].removed, true);
  assert.equal(await confirmPreSave(data), true); assert.equal(sheets.length, 1);                  // sudah diterima: tidak muncul lagi
  pr = confirmPreSave({ meta: { ...meta, tanggal: '2026-12-04' }, deEntries: [okDe(52)] });         // laporan lain: muncul lagi
  assert.equal(sheets.length, 2); sheets[1].buttons.pcFix.onclick(); assert.equal(await pr, false);
  pr = confirmPreSave({ meta: { ...meta, tanggal: '2026-12-04' }, deEntries: [okDe(52)] });         // "Perbaiki dulu" tidak dianggap diterima
  assert.equal(sheets.length, 3); sheets[2].handlers.pcclose(); assert.equal(await pr, false);       // tombol Back Android
  pr = confirmPreSave(data, true);                                                                  // manual: selalu tampil, walau sudah pernah diterima
  assert.equal(sheets.length, 4); assert.doesNotMatch(sheets[3].html, /Tetap simpan/); sheets[3].buttons.pcClose.onclick(); assert.equal(await pr, false);
  assert.equal(await confirmPreSave({ meta: { ...meta, pengawas: 'Budi' }, deEntries: [okDe(52)] }), true);   // tanpa temuan: langsung lanjut
  assert.equal(sheets.length, 4);
}, { _flushing: false, escapeXml: s => String(s).replace(/[<>&'"]/g, c => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', "'": '&apos;', '"': '&quot;' }[c])), SHEET_TITLE: '' });

// ---------- roster operator dari Google Sheet ----------
T('roster: rosterDate & rosterParseRows', ['rosterDate', 'rosterParseRows'], ({ rosterDate, rosterParseRows }) => {
  const serial = (y, m, d) => (Date.UTC(y, m - 1, d) - Date.UTC(1899, 11, 30)) / 86400000;
  assert.equal(rosterDate(serial(2026, 11, 2)), '2026-11-02');
  assert.equal(rosterDate('2026-11-02'), '2026-11-02');
  assert.equal(rosterDate('02/11/2026'), '2026-11-02');
  assert.equal(rosterDate(''), '');
  const rows = [['Roster Group B'], ['Mulai', 'Sampai', 'No. DE', 'Operator 1 (Box)', 'Operator 2 (Cap)'],
    [serial(2026, 11, 2), serial(2026, 12, 27), 52, 'Asep', ''], [serial(2026, 11, 2), serial(2026, 12, 27), 54, 'Kiki', 'Agus'],
    [serial(2026, 11, 2), serial(2026, 12, 27), 53, '', ''], [serial(2026, 11, 2), serial(2026, 12, 27), 58, '', 'Kusnadi'],
    [serial(2027, 1, 4), '', 52, 'Budi', ''], ['', '', 99, 'tanpa tanggal', ''], [serial(2027, 1, 4), '', '', 'tanpa DE', '']];
  const p = rosterParseRows(rows);
  assert.equal(p.length, 2);
  assert.deepEqual(plain(p[0]), { from: '2026-11-02', to: '2026-12-27', map: { 52: ['Asep'], 54: ['Kiki', 'Agus'], 53: [], 58: ['', 'Kusnadi'] } });
  assert.deepEqual(plain(p[1]), { from: '2027-01-04', to: '', map: { 52: ['Budi'] } });
  assert.equal(rosterParseRows([['x', 'y']]), null);                              // tanpa baris judul
});
T('roster: periode yang berlaku & operatorsForMachine memakai sheet', ['rosterLive', 'operatorsForMachine', 'rosterForDateA'], ({ rosterLive, operatorsForMachine, rosterForDateA, run }) => {
  assert.equal(rosterLive('DE - Group B', '2026-11-10'), undefined);              // belum ada data sheet -> pakai roster bawaan
  run(`ROSTER_LIVE = { at: 1, groups: { B: [ { from: '2026-11-02', to: '2026-12-27', map: { 52: ['Asep'], 54: ['Kiki', 'Agus'] } }, { from: '2027-01-04', to: '', map: { 52: ['Budi'] } } ] } }`);
  assert.equal(rosterLive('DE - Group B', '2026-11-10').map[52][0], 'Asep');
  assert.equal(rosterLive('DE - Group B', '2027-02-01').map[52][0], 'Budi');      // periode terbuka (tanpa Sampai)
  assert.equal(rosterLive('DE - Group B', '2026-12-30'), null);                   // celah antar periode = di luar roster
  assert.deepEqual(plain(operatorsForMachine(54, '2026-11-10', 'DE - Group B')), ['Kiki', 'Agus']);
  assert.deepEqual(plain(operatorsForMachine(52, '2026-12-30', 'DE - Group B')), []);
  assert.deepEqual(plain(operatorsForMachine(99, '2026-11-10', 'DE - Group B')), []);
  // group tanpa data sheet tetap memakai roster bawaan
  const st = rosterForDateA('2026-11-10');
  if(st) assert.deepEqual(plain(operatorsForMachine(52, '2026-11-10', 'DE - Group A')), plain((st.map[52] || []).slice()));
});
