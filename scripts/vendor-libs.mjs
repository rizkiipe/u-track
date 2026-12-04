// Unduh pustaka pihak ketiga ke www/vendor/ supaya app tidak bergantung CDN (jalan offline, lebih cepat).
// Dijalankan oleh workflow .github/workflows/vendor-libs.yml (butuh internet), hasilnya di-commit ke repo.
// Pakai manual: node scripts/vendor-libs.mjs
import { mkdirSync, writeFileSync, copyFileSync, existsSync, readdirSync, rmSync, statSync } from 'node:fs';
import { execSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { join, dirname } from 'node:path';

const OUT = 'www/vendor', TMP = '.vendor-tmp';
const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36';
const EXCELJS = 'https://cdnjs.cloudflare.com/ajax/libs/exceljs/4.4.0/exceljs.min.js';
const FONTS = 'https://fonts.googleapis.com/css2?family=Big+Shoulders+Display:wght@600;700;800&family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&family=Nunito:wght@400;600;700;800;900&family=Caveat:wght@700&display=swap';
const TESS = '5.1.1';

const get = async (url, headers = {}) => { const r = await fetch(url, { headers }); if(!r.ok) throw new Error(r.status + ' ' + url); return Buffer.from(await r.arrayBuffer()); };
const sizes = [];
const save = (rel, buf) => { const p = join(OUT, rel); mkdirSync(dirname(p), { recursive: true }); writeFileSync(p, buf); sizes.push([rel, buf.length]); };
const copy = (from, rel) => { if(!existsSync(from)) throw new Error('File tidak ditemukan: ' + from); const p = join(OUT, rel); mkdirSync(dirname(p), { recursive: true }); copyFileSync(from, p); sizes.push([rel, statSync(p).size]); };

// Ambil @font-face subset latin & latin-ext dari CSS Google Fonts, unduh woff2-nya, tulis ulang url ke file lokal
export function parseFontCss(css, keep = ['latin', 'latin-ext']){
  const out = [];
  for(const m of css.matchAll(/\/\*\s*([a-z0-9-]+)\s*\*\/\s*(@font-face\s*\{[^}]*\})/g)){
    if(!keep.includes(m[1])) continue;
    const u = /url\((https:\/\/[^)]+\.woff2)\)/.exec(m[2]);
    if(u) out.push({ subset: m[1], block: m[2], url: u[1] });
  }
  return out;
}

async function main(){
  rmSync(OUT, { recursive: true, force: true });
  mkdirSync(OUT, { recursive: true });

  console.log('1/3 ExcelJS…');
  save('exceljs.min.js', await get(EXCELJS));

  console.log('2/3 Font…');
  const faces = parseFontCss((await get(FONTS, { 'User-Agent': UA })).toString('utf8'));
  if(!faces.length) throw new Error('Tidak ada @font-face yang terbaca dari Google Fonts');
  const names = new Map(); let css = '';
  for(const f of faces){
    if(!names.has(f.url)){ const n = createHash('sha1').update(f.url).digest('hex').slice(0, 12) + '.woff2'; names.set(f.url, n); save('fonts/' + n, await get(f.url)); }
    css += '/* ' + f.subset + ' */\n' + f.block.split(f.url).join('fonts/' + names.get(f.url)) + '\n';
  }
  save('fonts.css', Buffer.from(css));

  console.log('3/3 Tesseract OCR + data bahasa Inggris…');
  rmSync(TMP, { recursive: true, force: true }); mkdirSync(TMP);
  writeFileSync(join(TMP, 'package.json'), '{"name":"vendor-tmp","private":true}');   // bukan `npm init`: nama folder berawalan titik ditolak npm
  execSync('npm install --no-audit --no-fund tesseract.js@' + TESS + ' @tesseract.js-data/eng', { cwd: TMP, stdio: 'inherit' });
  const nm = join(TMP, 'node_modules');
  copy(join(nm, 'tesseract.js/dist/tesseract.min.js'), 'tesseract/tesseract.min.js');
  copy(join(nm, 'tesseract.js/dist/worker.min.js'), 'tesseract/worker.min.js');
  const coreDir = join(nm, 'tesseract.js-core');
  const cores = readdirSync(coreDir).filter(f => /^tesseract-core.*lstm.*\.(js|wasm)$/.test(f));   // hanya varian LSTM yang dipakai createWorker('eng', 1)
  if(!cores.length) throw new Error('File tesseract-core*lstm* tidak ditemukan. Isi folder: ' + readdirSync(coreDir).join(', '));
  cores.forEach(f => copy(join(coreDir, f), 'tesseract/' + f));
  copy(join(nm, '@tesseract.js-data/eng/4.0.0/eng.traineddata.gz'), 'tesseract/lang/eng.traineddata.gz');
  rmSync(TMP, { recursive: true, force: true });

  writeFileSync(join(OUT, 'VERSIONS.txt'), 'exceljs 4.4.0 (cdnjs)\ntesseract.js ' + TESS + ' + tesseract.js-core (versi dari npm) + eng 4.0.0\nfont: Google Fonts (latin, latin-ext), dibuat ' + new Date().toISOString() + '\n');
  const total = sizes.reduce((a, s) => a + s[1], 0);
  sizes.forEach(([n, b]) => console.log('  ' + n.padEnd(52) + (b / 1024).toFixed(0).padStart(8) + ' KB'));
  console.log('Total: ' + (total / 1048576).toFixed(1) + ' MB');
}
if(process.argv[1] && process.argv[1].endsWith('vendor-libs.mjs')) main().catch(e => { console.error('GAGAL:', e.message); process.exit(1); });
