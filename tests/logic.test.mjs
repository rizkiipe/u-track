/**
 * Tes logika murni dari www/index.html (tanpa browser, tanpa dependensi): node --test tests/logic.test.mjs
 * Fungsi diambil langsung dari kode aplikasi (bukan salinan), jadi tes ini ikut gagal bila logikanya berubah.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const FILE = process.env.APP_HTML || 'www/index.html';
const html = fs.readFileSync(FILE, 'utf8');
const moduleSrc = [...html.matchAll(/<script type="module">([\s\S]*?)<\/script>/g)].map(m => m[1]).join('\n');

// ---------- pengambil potongan kode (function / const) ----------
function skipString(s, i, q) { for (i++; i < s.length; i++) { if (s[i] === '\\') i++; else if (s[i] === q) return i; } return i; }
function skipRegex(s, i) { let cls = false; for (i++; i < s.length; i++) { const c = s[i]; if (c === '\\') i++; else if (c === '[') cls = true; else if (c === ']') cls = false; else if (c === '/' && !cls) return i; } return i; }
// cari indeks penutup: mode 'brace' = '}' penutup dari '{' pertama; mode 'stmt' = ';' pada kedalaman 0
function scanEnd(s, from, mode) {
  let depth = 0, prev = '', started = mode === 'stmt';
  for (let i = from; i < s.length; i++) {
    const c = s[i];
    if (c === '"' || c === "'" || c === '`') { i = skipString(s, i, c); prev = c; continue; }
    if (c === '/' && s[i + 1] === '/') { while (i < s.length && s[i] !== '\n') i++; continue; }
    if (c === '/' && s[i + 1] === '*') { i = s.indexOf('*/', i + 2) + 1; continue; }
    if (c === '/' && (prev === '' || '(,=:[!&|?{};'.includes(prev))) { i = skipRegex(s, i); prev = '/'; continue; }
    if (c === '(' || c === '[' || c === '{') { depth++; started = true; }
    else if (c === ')' || c === ']' || c === '}') { depth--; if (mode === 'brace' && started && depth === 0 && c === '}') return i + 1; }
    else if (c === ';' && mode === 'stmt' && depth === 0) return i + 1;
    if (!/\s/.test(c)) prev = c;
  }
  throw new Error('akhir potongan tidak ditemukan');
}
function extract(name) {
  const fn = new RegExp('(?:^|\\n)((?:async\\s+)?function\\s+' + name + '\\s*\\()').exec(moduleSrc);
  if (fn) { const st = fn.index + fn[0].indexOf(fn[1]); return moduleSrc.slice(st, scanEnd(moduleSrc, st, 'brace')); }
  const cn = new RegExp('(?:^|\\n)((?:const|let|var)\\s+' + name + '\\s*=)').exec(moduleSrc);
  if (cn) { const st = cn.index + cn[0].indexOf(cn[1]); return moduleSrc.slice(st, scanEnd(moduleSrc, st, 'stmt')); }
  throw new Error('tidak ketemu di index.html: ' + name);
}

const ctx = vm.createContext({ console, Date, Math, JSON, Number, String, Object, Array, parseInt, parseFloat, isNaN, Set });
const load = names => names.forEach(n => vm.runInContext(extract(n), ctx, { filename: n }));
const run = code => vm.runInContext(code, ctx);

// stub lingkungan browser yang dibaca fungsi-fungsi yang diuji
run(`var navigator = { onLine: true }; var __ls = {};
     var localStorage = { getItem: k => (k in __ls ? __ls[k] : null), setItem: (k, v) => { __ls[k] = String(v); }, removeItem: k => { delete __ls[k]; } };
     var __calls = [], __files = {};
     var driveFetch = async url => { const id = url.split('/files/')[1].split('?')[0]; __calls.push(id);
       if(id === 'net') throw new TypeError('Failed to fetch');
       return { json: async () => { if(id === 'broken') throw new SyntaxError('bad json'); return __files[id]; } }; };`);
load(['pmWeek', 'pmWeekYear', 'pmWeekDates', 'isoDateStr', 'planWeekNo', 'planParseSheetId', 'pmBatchTotal', 'pmNorm', 'pmBase', 'pmCode', 'pmN', 'pmBFmt',
  'pmCookMapOf', 'histNorm', 'BOX_MON', 'boxExpireKey', 'boxToStored', 'reportBoxCode', 'boxParse', 'pmKeyOf', 'pmCookedBatches', 'pmPlanCalc',
  'pmPlanIssues', 'isNetErr', 'pmErrWhy', 'DJ', 'djStore', 'djPersist', 'djFresh', 'djRead']);
// peta sheet Planning: ID bawaan lalu timpaan pengguna (urutan sama seperti di index.html)
vm.runInContext(extract('PLAN_FILES') + '\n' + extract('PLAN_BUILTIN') + '\n' + extract('PLAN_EXTRA_KEY'), ctx);
load(['planExtraSet', 'planExtraDel']);
// stub data aplikasi yang dibaca fungsi-fungsi di atas
run(`var PM = { d: { tgl: '2026-11-25', shift: 'Shift 1', grp: 'A', wk: '' }, procs: [], plan: [] };
     var PMLOG = {}; var pmWC = { wk: 0, at: 0, files: {} };
     var pmProcView = p => ({ items: p.items || [] }); var pmWk = () => pmWeek(PM.d.tgl);`);

// ================= Week (Minggu - Sabtu) =================
test('pmWeek: Week 48 2026 = Minggu 22 Nov s/d Sabtu 28 Nov', () => {
  for (const d of ['2026-11-22', '2026-11-23', '2026-11-25', '2026-11-28']) assert.equal(run(`pmWeek('${d}')`), 48, d);
  assert.equal(run(`pmWeek('2026-11-29')`), 49);   // Minggu = awal week berikutnya
  assert.equal(run(`pmWeek('2026-11-21')`), 47);   // Sabtu sebelumnya
});
test('pmWeek: W44 = 25-31 Okt 2026', () => {
  assert.equal(run(`pmWeek('2026-10-25')`), 44);
  assert.equal(run(`pmWeek('2026-10-31')`), 44);
  assert.equal(run(`pmWeek('2026-11-01')`), 45);
});
test('pmWeek: pergantian tahun (2026 punya 53 week)', () => {
  assert.equal(run(`pmWeek('2026-12-27')`), 53);
  assert.equal(run(`pmWeek('2027-01-02')`), 53);
  assert.equal(run(`pmWeek('2027-01-03')`), 1);
  assert.equal(run(`pmWeek('2026-01-03')`), 1);
  assert.equal(run(`pmWeek('2026-01-04')`), 2);
});
test('pmWeek: tiap Minggu s/d Sabtu satu week yang sama, dan week naik 1 tiap Minggu (2026-2028)', () => {
  const iso = d => d.toISOString().slice(0, 10);
  let prevWeek = null;
  for (let t = Date.UTC(2026, 0, 4); t < Date.UTC(2029, 0, 1); t += 7 * 864e5) {   // 4 Jan 2026 = Minggu
    const sun = new Date(t), weeks = new Set();
    for (let k = 0; k < 7; k++) weeks.add(run(`pmWeek('${iso(new Date(t + k * 864e5))}')`));
    assert.equal(weeks.size, 1, `week tidak seragam mulai Minggu ${iso(sun)}`);
    const w = [...weeks][0];
    if (prevWeek !== null) assert.ok(w === prevWeek + 1 || w === 1, `lompatan week di ${iso(sun)}: ${prevWeek} -> ${w}`);
    prevWeek = w;
  }
});
test('planWeekNo: nama tab sheet Planning', () => {
  assert.equal(run(`planWeekNo('W48')`), 48);
  assert.equal(run(`planWeekNo('Week 5')`), 5);
  assert.equal(run(`planWeekNo('W04')`), 4);
  assert.equal(run(`planWeekNo('Rekap')`), 0);
});

// ================= Planning & batch =================
test('pmBatchTotal: angka setelah garis miring', () => {
  assert.equal(run(`pmBatchTotal('0 / 9')`), '9');
  assert.equal(run(`pmBatchTotal('3/12,5')`), '12,5');
  assert.equal(run(`pmBatchTotal('')`), '');
  assert.equal(run(`pmBatchTotal('0 / 0')`), '');
});
test('kode produk: angka ukuran diabaikan', () => {
  assert.equal(run(`pmCode('CHM 250')`), 'CHM');
  assert.equal(run(`pmCode('PLM 1000 (H)')`), 'PLM');
  assert.equal(run(`pmCode('BLCS')`), 'BLCS');
});
test('pmCookMapOf: hanya aktivitas Masak, batch kosong dihitung 1', () => {
  const m = run(`pmCookMapOf([{t:'m',prod:'CHM 200',b:'2'},{t:'m',prod:'chm',b:''},{t:'c'},{t:'a',txt:'Cip Homo'},{t:'m',prod:'PLM',b:'1'}])`);
  assert.deepEqual({ ...m }, { CHM: 3, PLM: 1 });
});
test('pmPlanCalc: batch dimasak mengurangi baris planning berkode sama, berurutan; di luar week diabaikan', () => {
  run(`var PLAN = [{p:'CHM 200',b:'5',c:'CHM'},{p:'CHM 1000',b:'3',c:'CHM'},{p:'PLM 200',b:'2',c:'PLM'},{p:'TRS',b:'4',c:'TRS'}];
       var FILES = {
         a: { key: '2026-11-24|Shift 1|A', map: { CHM: 6, PLM: 1 } },      // week 48 -> dihitung
         b: { key: '2026-10-27|Shift 1|A', map: { CHM: 99, TRS: 99 } }     // week 44 -> TIDAK dihitung
       };
       var R = pmPlanCalc(PLAN, 48, FILES, false);`);
  assert.equal(run('R[0].cooked'), 5); assert.equal(run('R[0].sisa'), 0);   // CHM 200 habis
  assert.equal(run('R[1].cooked'), 1); assert.equal(run('R[1].sisa'), 2);   // sisa CHM masuk CHM 1000
  assert.equal(run('R[2].cooked'), 1); assert.equal(run('R[2].sisa'), 1);
  assert.equal(run('R[3].cooked'), 0); assert.equal(run('R[3].sisa'), 4);   // TRS: file W44 tidak ikut
});
test('pmPlanCalc: form Entry dihitung hanya bila formIn = true', () => {
  run(`PM.procs = [{ items: [{t:'m',prod:'CHM',b:'2'}] }];
       var P2 = [{p:'CHM 200',b:'5',c:'CHM'}];
       var WITH = pmPlanCalc(P2, 48, {}, true)[0].cooked, WITHOUT = pmPlanCalc(P2, 48, {}, false)[0].cooked;
       PM.procs = [];`);
  assert.equal(run('WITH'), 2); assert.equal(run('WITHOUT'), 0);
});

// ================= Kode box =================
test('boxParse: lot, Mc, PB (nol di depan dibuang), expire', () => {
  const p = run(`boxParse('23 Juni 2027 L-270826-52B NPH- PB-01664')`);
  assert.equal(p.lot, '270826-52B'); assert.equal(p.mc, '52'); assert.equal(p.pb, '1664'); assert.equal(p.exp, '23-jun-2027');
});
test('boxParse: penulisan dengan titik dan tanpa titik dianggap sama', () => {
  const a = run(`boxParse('20 May 2027 L-24.07.26-Mc 52-A NPH- PB 01417')`), b = run(`boxParse('20 May 2027 L-240726-52A NPH- PB 01417')`);
  const pick = ({ lot, lotDate, mc, pb, exp }) => ({ lot, lotDate, mc, pb, exp });   // 'raw' (teks asli) memang berbeda
  assert.deepEqual(pick(a), pick(b));
});
test('boxExpireKey: nama bulan Indonesia/Inggris disamakan', () => {
  for (const [a, b] of [['20 Mei 2027', '20 May 2027'], ['5 Agu 2027', '5 Aug 2027'], ['1 Okt 2027', '1 Oct 2027'], ['9 Des 2027', '9 December 2027']])
    assert.equal(run(`boxExpireKey('${a}')`), run(`boxExpireKey('${b}')`), `${a} vs ${b}`);
});
test('boxParse: format tidak standar -> lot kosong; kode kosong -> null', () => {
  assert.equal(run(`boxParse('ABC 123').lot`), '');
  assert.equal(run(`boxParse('   ')`), null);
});

// ================= Tahun-week & sheet Planning per tahun =================
test('pmWeekYear: tahun week di pergantian tahun (aturan Minggu-Sabtu)', () => {
  assert.equal(run(`pmWeekYear('2026-12-27')`), 2026);   // Week 53 2026
  assert.equal(run(`pmWeekYear('2027-01-02')`), 2026);   // Sabtu, masih Week 53 2026
  assert.equal(run(`pmWeekYear('2027-01-03')`), 2027);   // Minggu = Week 1 2027
  assert.equal(run(`pmWeek('2027-01-03')`), 1);
  assert.equal(run(`pmWeekYear('2025-12-28')`), 2026);   // Minggu 28 Des 2025 = Week 1 2026
  assert.equal(run(`pmWeek('2025-12-28')`), 1);
  assert.equal(run(`pmWeekYear('2026-11-25')`), 2026);
});
test('pmWeekDates: 7 tanggal Minggu-Sabtu; filter tahun membedakan Week 1 dua tahun berbeda', () => {
  assert.deepEqual([...run(`pmWeekDates(48, '2026-11-25', 2026)`)], ['2026-11-22', '2026-11-23', '2026-11-24', '2026-11-25', '2026-11-26', '2026-11-27', '2026-11-28']);
  assert.deepEqual([...run(`pmWeekDates(53, '2027-01-01', 2026)`)], ['2026-12-27', '2026-12-28', '2026-12-29', '2026-12-30', '2026-12-31', '2027-01-01', '2027-01-02']);
  assert.deepEqual([...run(`pmWeekDates(1, '2027-01-04', 2027)`)].slice(0, 2), ['2027-01-03', '2027-01-04']);
  assert.equal(run(`pmWeekDates(1, '2026-07-01').length`), 14);   // tanpa filter tahun: Week 1 muncul dua kali dalam +-200 hari
  assert.equal(run(`pmWeekDates(1, '2026-07-01', 2026).length`), 7);
});
test('planParseSheetId: link, ID polos, dan input salah', () => {
  const id = '18ifxSjAC27iXZbYRWAZ0eMQulsSwqtQaGCQ_ZOeZkpo';
  assert.equal(run(`planParseSheetId('https://docs.google.com/spreadsheets/d/${id}/edit#gid=0')`), id);
  assert.equal(run(`planParseSheetId('  ${id}  ')`), id);
  assert.equal(run(`planParseSheetId('abc')`), '');
  assert.equal(run(`planParseSheetId('')`), '');
});

// ================= Penyebab gagal muat (dibaca orang) =================
test('pmErrWhy: klasifikasi penyebab gagal', () => {
  assert.match(run(`pmErrWhy(Object.assign(new Error('x'), { status: 401 }))`), /login ulang/);
  assert.match(run(`pmErrWhy(Object.assign(new Error('The caller does not have permission'), { status: 403 }))`), /akses/);
  assert.match(run(`pmErrWhy(Object.assign(new Error('Requested entity was not found.'), { status: 404 }))`), /tidak ditemukan/);
  assert.match(run(`pmErrWhy(new TypeError('Failed to fetch'))`), /Koneksi/);
  assert.match(run(`pmErrWhy(Object.assign(new Error('quota'), { status: 429 }))`), /Kuota/);
  assert.equal(run(`pmErrWhy(new Error('Tab Week 48 tidak ada di Sheet Planning 2026'))`), 'Tab Week 48 tidak ada di Sheet Planning 2026');
  run(`navigator.onLine = false`); assert.match(run(`pmErrWhy(new Error('apa saja'))`), /Tidak ada koneksi/); run(`navigator.onLine = true`);
});

// ================= Validasi planning saat simpan =================
test('pmPlanIssues: kode di luar planning, melebihi plan, dan tanpa nama produk', () => {
  const out = run(`pmPlanIssues({ left: { CHM: 2, XYZ: 1, '': 1, PLM: 0 } }, [{ p: 'CHM 200', b: '5', c: 'CHM' }, { p: 'PLM 200', b: '2', c: 'PLM' }], 48)`);
  assert.equal(out.length, 3);
  assert.ok(out.some(t => /CHM.*melebihi planning 2 batch/.test(t)));
  assert.ok(out.some(t => /“XYZ” tidak ada di planning week 48/.test(t)));
  assert.ok(out.some(t => /tanpa nama produk/.test(t)));
  assert.equal(run(`pmPlanIssues({ left: {} }, [], 48).length`), 0);
});
test('validasi end-to-end: pmPlanCalc + pmPlanIssues menandai kelebihan dan kode asing', () => {
  const out = run(`pmPlanIssues(pmPlanCalc([{p:'CHM 200',b:'3',c:'CHM'}], 48, { a: { key: '2026-11-24|Shift 1|A', map: { CHM: 5, ZZZ: 1 } } }, false), [{p:'CHM 200',b:'3',c:'CHM'}], 48)`);
  assert.equal(out.length, 2);
  assert.ok(out.some(t => /CHM.*melebihi planning 2 batch/.test(t)) && out.some(t => /ZZZ/.test(t)));
});

// ================= Pembaca data Drive bersama (cache per file) =================
test('djRead: file yang sama tidak diunduh ulang; hanya yang berubah atau baru', async () => {
  run(`__calls.length = 0; __files = { f1: { v: 1 }, f2: { v: 2 }, f3: { v: 3 } }; DJ.mem = {}; __ls = {};`);
  const files = id => run(`[{ id: 'f1', modifiedTime: 'T1' }, { id: 'f2', modifiedTime: 'T1' }, { id: 'f3', modifiedTime: '${id}' }]`);
  const r1 = await run(`djRead([{ id: 'f1', modifiedTime: 'T1' }, { id: 'f2', modifiedTime: 'T1' }, { id: 'f3', modifiedTime: 'T1' }], 'ns', d => d.v)`);
  assert.deepEqual({ ...r1 }, { f1: 1, f2: 2, f3: 3 }); assert.equal(run('__calls.length'), 3);
  run(`__calls.length = 0`);
  await run(`djRead([{ id: 'f1', modifiedTime: 'T1' }, { id: 'f2', modifiedTime: 'T1' }, { id: 'f3', modifiedTime: 'T1' }], 'ns', d => d.v)`);
  assert.equal(run('__calls.length'), 0);                       // semua dari cache
  run(`__files.f3 = { v: 33 }; __calls.length = 0`);
  const r3 = await run(`djRead([{ id: 'f1', modifiedTime: 'T1' }, { id: 'f2', modifiedTime: 'T1' }, { id: 'f3', modifiedTime: 'T2' }], 'ns', d => d.v)`);
  assert.deepEqual([...run('__calls')], ['f3']); assert.equal(r3.f3, 33);   // hanya f3 yang berubah
  void files;
});
test('djRead: nilai null (bukan laporan) dan JSON rusak di-cache tanpa unduh ulang; tidak muncul di hasil', async () => {
  run(`__calls.length = 0; __files = { rep: { pm: 1 }, other: { x: 1 } }; DJ.mem = {}; __ls = {};`);
  const f = `[{ id: 'rep', modifiedTime: 'A' }, { id: 'other', modifiedTime: 'A' }, { id: 'broken', modifiedTime: 'A' }]`;
  const r = await run(`djRead(${f}, 'ns2', d => d.pm ? { ok: true } : null)`);
  assert.deepEqual(Object.keys(r), ['rep']);
  run(`__calls.length = 0`); await run(`djRead(${f}, 'ns2', d => d.pm ? { ok: true } : null)`);
  assert.equal(run('__calls.length'), 0);
});
test('djRead: gangguan koneksi dilempar ulang dan file itu tidak ditandai sebagai terbaca', async () => {
  run(`__calls.length = 0; DJ.mem = {}; __ls = {}; __files = { good: { v: 1 } };`);
  await assert.rejects(run(`djRead([{ id: 'net', modifiedTime: 'A' }, { id: 'good', modifiedTime: 'A' }], 'ns3', d => d.v)`), /Failed to fetch/);
  assert.equal(run(`djFresh('ns3', { id: 'net', modifiedTime: 'A' })`), false);
});
test('djPersist: cache dipangkas ke batas terbaru dan tersimpan ke localStorage', async () => {
  run(`DJ.mem = {}; __ls = {}; __files = {}; for(let i = 0; i < 5; i++) __files['k' + i] = { v: i };`);
  await run(`djRead([0,1,2,3,4].map(i => ({ id: 'k' + i, modifiedTime: '2026-11-0' + (i + 1) })), 'ns4', d => d.v, { max: 3 })`);
  assert.deepEqual(Object.keys(JSON.parse(run(`__ls['dj_ns4']`))).sort(), ['k2', 'k3', 'k4']);   // 3 terbaru menurut modifiedTime
});

// ================= Sheet Planning per tahun: tambah, ganti, kembalikan =================
test('sheet Planning: tambah tahun baru, ganti tahun bawaan, lalu kembalikan/hapus', () => {
  run(`__ls = {};`);
  const B = run(`PLAN_FILES[2026]`);
  assert.equal(run(`PLAN_BUILTIN[2026]`), B);
  run(`planExtraSet(2027, 'ID_2027_aaaaaaaaaaaaaaaaaaaa')`);
  assert.equal(run(`PLAN_FILES[2027]`), 'ID_2027_aaaaaaaaaaaaaaaaaaaa');
  assert.equal(JSON.parse(run(`__ls['plan_files_extra']`))[2027], 'ID_2027_aaaaaaaaaaaaaaaaaaaa');
  run(`planExtraSet(2026, 'ID_2026_baru_bbbbbbbbbbbbbb')`);                       // menimpa bawaan
  assert.equal(run(`PLAN_FILES[2026]`), 'ID_2026_baru_bbbbbbbbbbbbbb');
  run(`planExtraDel(2026)`);                                                        // kembali ke bawaan
  assert.equal(run(`PLAN_FILES[2026]`), B);
  assert.equal(JSON.parse(run(`__ls['plan_files_extra']`))[2026], undefined);
  run(`planExtraDel(2027)`);                                                        // tahun tambahan dihapus
  assert.equal(run(`PLAN_FILES[2027]`), undefined);
  assert.deepEqual(Object.keys(JSON.parse(run(`__ls['plan_files_extra']`))), []);
  assert.equal(run(`PLAN_FILES[2026]`), B);                                         // bawaan tidak ikut hilang
});

// ================= Palet aksen mode terang =================
const lum = hex => { const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255).map(c => c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
const cssBlocks = {};
for (const m of html.matchAll(/html\[data-theme="light"\](?:\[data-accent="([a-z]+)"\])?\s*\{([^}]*)\}/g)) {
  if (!/--cyan:/.test(m[2])) continue;                       // hanya blok yang mendefinisikan palet
  const vars = {}; for (const v of m[2].matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)) vars[v[1]] = v[2].trim();
  cssBlocks[m[1] || 'biru'] = vars;
}
const accentKeys = [...moduleSrc.match(/const ACCENTS = \{([\s\S]*?)\n\};/)[1].matchAll(/^\s*([a-z]+):\s*\{/gm)].map(m => m[1]);
const REQUIRED = ['--bg', '--panel-2', '--line', '--text', '--muted', '--cyan', '--acc2', '--acc-rgb', '--acc-h', '--hdr-bg', '--stage', '--sel-bg', '--on-cyan', '--soft', '--tag-bg', '--fx-b', '--fx-b2'];
test('aksen: daftar di JS (ACCENTS) sama dengan blok CSS, dan semua variabel wajib terisi', () => {
  assert.deepEqual([...accentKeys].sort(), Object.keys(cssBlocks).sort());
  assert.ok(accentKeys.length >= 9);
  for (const [k, vars] of Object.entries(cssBlocks)) for (const v of REQUIRED) {
    const val = vars[v] ?? cssBlocks.biru[v];                 // aksen boleh mewarisi dari dasar (biru)
    assert.ok(val, `aksen "${k}" tidak punya ${v}`);
  }
});
test('aksen: kontras terbaca (teks utama, teks redup, teks pada tombol berwarna, warna aksen sebagai teks)', () => {
  for (const [k, vars] of Object.entries(cssBlocks)) {
    const g = n => vars[n] ?? cssBlocks.biru[n];
    assert.ok(contrast(g('--text'), g('--bg')) >= 7, `${k}: teks/latar ${contrast(g('--text'), g('--bg')).toFixed(1)}`);
    assert.ok(contrast(g('--muted'), '#FFFFFF') >= 4.4, `${k}: teks redup/putih ${contrast(g('--muted'), '#FFFFFF').toFixed(1)}`);
    assert.ok(contrast(g('--muted'), g('--panel-2')) >= 4.4, `${k}: teks redup/panel ${contrast(g('--muted'), g('--panel-2')).toFixed(1)}`);
    assert.ok(contrast(g('--on-cyan'), g('--cyan')) >= 3, `${k}: teks tombol ${contrast(g('--on-cyan'), g('--cyan')).toFixed(1)}`);
    assert.ok(contrast(g('--cyan'), '#FFFFFF') >= 3, `${k}: aksen/putih ${contrast(g('--cyan'), '#FFFFFF').toFixed(1)}`);
  }
});
