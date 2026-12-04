#!/usr/bin/env python3
"""Patch U-Track 1.5.17:
  4) pustaka dari CDN -> file lokal di www/vendor (ExcelJS, Tesseract OCR + data bahasa, font) dengan cadangan CDN otomatis;
     skrip pengunduh scripts/vendor-libs.mjs dibuat oleh patch ini (dijalankan lewat workflow vendor-libs.yml).
     Bonus kecil: skrip Google Sign-In web tidak dimuat di APK dan polling initDrive berhenti di APK.
  7) pengamat DOM boros (fxFitInit): hanya mengamati wadah dashboard, ukur hanya angka yang berubah, baca/tulis layout dipisah.
Pakai:  python3 patch-1.5.17.py www/index.html
Tiap penggantian harus cocok TEPAT 1x; bila ada yang gagal, file TIDAK diubah."""
import re, sys, os, shutil

GOOGLE_FONTS = "https://fonts.googleapis.com/css2?family=Big+Shoulders+Display:wght@600;700;800&family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&family=Nunito:wght@400;600;700;800;900&family=Caveat:wght@700&display=swap"

OLD_HEAD = (
'<link rel="preconnect" href="https://fonts.googleapis.com">\n'
'<link href="' + GOOGLE_FONTS + '" rel="stylesheet">\n'
'<script src="https://accounts.google.com/gsi/client" async defer></script>\n'
'<script src="https://cdnjs.cloudflare.com/ajax/libs/exceljs/4.4.0/exceljs.min.js"></script>\n')

NEW_HEAD = r"""<link rel="stylesheet" href="vendor/fonts.css" id="fontsLocal">
<script>
/* Font lokal (vendor/fonts.css, dibuat oleh scripts/vendor-libs.mjs); bila tidak ada atau kosong, pakai Google Fonts. */
(function(){
  var l = document.getElementById('fontsLocal'), used = false;
  function fb(){ if(used) return; used = true; l.href = '__GFONTS__'; }
  l.addEventListener('error', fb);
  l.addEventListener('load', function(){ try{ if(!l.sheet || !l.sheet.cssRules.length) fb(); }catch(e){} });
})();
/* Google Sign-In web hanya dibutuhkan di browser; di APK login memakai plugin native. */
(function(){ if(window.IS_NATIVE) return; var g = document.createElement('script'); g.src = 'https://accounts.google.com/gsi/client'; g.async = true; document.head.appendChild(g); })();
</script>
<script src="vendor/exceljs.min.js" defer></script>
<script>
/* Cadangan: bila exceljs lokal tidak ada, ambil dari CDN setelah halaman siap (ExcelJS hanya dipakai saat tombol ditekan). */
window.addEventListener('DOMContentLoaded', function(){
  if(typeof ExcelJS !== 'undefined') return;
  var s = document.createElement('script'); s.src = 'https://cdnjs.cloudflare.com/ajax/libs/exceljs/4.4.0/exceljs.min.js'; document.head.appendChild(s);
});
</script>
""".replace('__GFONTS__', GOOGLE_FONTS)

JS_OCR = r"""// OCR: pakai file lokal (vendor/tesseract, dibuat oleh scripts/vendor-libs.mjs) sehingga jalan offline;
// bila file lokal tidak ada atau gagal, otomatis memakai CDN seperti sebelumnya.
const PB_OCR_CDN = 'https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/dist/tesseract.min.js';
const pbAbs = p => new URL(p, location.href).href;   // worker butuh alamat penuh (alamat relatif akan salah di dalam worker)
function pbTimeout(p, ms, msg){
  let t;
  return Promise.race([p, new Promise((_, rej) => { t = setTimeout(() => rej(new Error(msg)), ms); })]).finally(() => clearTimeout(t));
}
async function pbMakeWorker(logger){
  let fromCdn = false;
  if(!window.Tesseract){
    try{ await pbLoadScript(pbAbs('vendor/tesseract/tesseract.min.js')); }catch(e){}
    if(!window.Tesseract){ await pbLoadScript(PB_OCR_CDN); fromCdn = true; }
  }
  if(!fromCdn){
    try{
      return await pbTimeout(Tesseract.createWorker('eng', 1, {
        workerPath: pbAbs('vendor/tesseract/worker.min.js'), corePath: pbAbs('vendor/tesseract'), langPath: pbAbs('vendor/tesseract/lang'), logger
      }), 40000, 'OCR lokal tidak merespons');
    }catch(e){ console.warn('OCR lokal gagal, memakai CDN', e); }
  }
  return await Tesseract.createWorker('eng', 1, { logger });
}
"""

JS_FIT = r"""// Pas-kan angka di kotak neon: kalau meluap, kecilkan font sampai muat (aman untuk layar HP sempit).
// Hemat: hanya mengamati wadah dashboard (bukan seluruh halaman), hanya mengukur ulang angka yang teks/lebarnya berubah,
// dan memisahkan fase baca & tulis layout supaya browser tidak bolak-balik menghitung ulang tata letak.
(function fxFitInit(){
  const HOSTS = ['#sub-dash', '#sub-ster-dash', '#pmDash', '#planSummary', '#effSummary', '#rwSummary', '#recapDayOut'];
  let sig = new WeakMap(), raf = 0;
  function fit(){
    raf = 0;
    const todo = [];
    document.querySelectorAll('.fx-stat b').forEach(b => {
      if(!b.offsetParent) return;
      const s = b.textContent + '|' + b.clientWidth;
      if(sig.get(b) !== s) todo.push({ b, s });
    });
    if(!todo.length) return;
    todo.forEach(t => { t.b.style.fontSize = ''; });                       // tulis
    todo.forEach(t => {                                                     // baca
      t.fs = parseFloat(getComputedStyle(t.b).fontSize); t.cw = t.b.clientWidth; t.sw = t.b.scrollWidth;
    });
    todo.forEach(t => {                                                     // tulis (perkiraan proporsional, satu langkah)
      t.fs2 = t.fs;
      if(t.sw > t.cw + 1){ t.fs2 = Math.max(10, Math.floor(t.fs * t.cw / t.sw)); t.b.style.fontSize = t.fs2 + 'px'; }
    });
    todo.forEach(t => {                                                     // koreksi bila masih meluap (jarang)
      let fs = t.fs2;
      while(t.b.scrollWidth > t.b.clientWidth + 1 && fs > 10){ fs -= 1; t.b.style.fontSize = fs + 'px'; }
      sig.set(t.b, t.s);
    });
  }
  const queue = () => { if(!raf) raf = requestAnimationFrame(fit); };
  const refit = () => { sig = new WeakMap(); queue(); };                    // font baru selesai dimuat -> lebar teks berubah
  const mo = new MutationObserver(queue);
  HOSTS.forEach(sel => { const el = document.querySelector(sel); if(el) mo.observe(el, { childList: true, subtree: true, characterData: true }); });
  const mc = new MutationObserver(queue);                                   // pindah halaman / sub-tab = class .on berubah
  document.querySelectorAll('.page, .sub').forEach(el => mc.observe(el, { attributes: true, attributeFilter: ['class'] }));
  window.addEventListener('resize', queue);
  if(document.fonts){ document.fonts.addEventListener('loadingdone', refit); document.fonts.ready.then(refit); }
  queue();
})();
"""

VENDOR_MJS = r"""// Unduh pustaka pihak ketiga ke www/vendor/ supaya app tidak bergantung CDN (jalan offline, lebih cepat).
// Dijalankan oleh workflow .github/workflows/vendor-libs.yml (butuh internet), hasilnya di-commit ke repo.
// Pakai manual: node scripts/vendor-libs.mjs
import { mkdirSync, writeFileSync, copyFileSync, existsSync, readdirSync, rmSync, statSync } from 'node:fs';
import { execSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { join, dirname } from 'node:path';

const OUT = 'www/vendor', TMP = '.vendor-tmp';
const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36';
const EXCELJS = 'https://cdnjs.cloudflare.com/ajax/libs/exceljs/4.4.0/exceljs.min.js';
const FONTS = '__GFONTS__';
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
  execSync('npm init -y', { cwd: TMP, stdio: 'ignore' });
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
""".replace('__GFONTS__', GOOGLE_FONTS)

def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'www/index.html'
    s = open(path, encoding='utf-8').read()
    errors = []

    def rep(old, new, label):
        nonlocal s
        n = s.count(old)
        if n != 1: errors.append(f'{label}: ditemukan {n}x (harus 1x)'); return
        s = s.replace(old, new)

    def rx(pattern, new, label):
        nonlocal s
        n = len(re.findall(pattern, s, re.S))
        if n != 1: errors.append(f'{label}: ditemukan {n}x (harus 1x)'); return
        s = re.sub(pattern, lambda _m: new, s, count=1, flags=re.S)

    # ---- 4. pustaka lokal + cadangan CDN ----
    rep(OLD_HEAD, NEW_HEAD, '4-head')
    rep("  if(!driveConfigured) return;\n  if(typeof google === 'undefined' || !google.accounts){\n    setTimeout(initDrive, 300);\n    return;\n  }\n",
        "  if(!driveConfigured || IS_NATIVE) return;   // di APK login Google lewat plugin native, skrip web tidak dipakai\n"
        "  if(typeof google === 'undefined' || !google.accounts){\n"
        "    setTimeout(initDrive, (initDrive._n = (initDrive._n || 0) + 1) < 40 ? 300 : 3000);\n    return;\n  }\n", '4-initDrive')
    rep("s.onerror = () => rej(new Error('Gagal memuat library OCR (cek koneksi internet)'));",
        "s.onerror = () => { s.remove(); rej(new Error('Gagal memuat library OCR (cek koneksi internet)')); };", '4-pbLoadScript')
    rep("async function runPbOcr(input){", JS_OCR + "\nasync function runPbOcr(input){", '4-ocr-func')
    rep("""    st.textContent = 'Memuat mesin OCR (pertama kali agak lama)…';
    await pbLoadScript('https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/dist/tesseract.min.js');
    const worker = await Tesseract.createWorker('eng', 1, {
      logger: m => { if(m.status === 'recognizing text') st.textContent = `Membaca foto… ${Math.round((m.progress || 0) * 100)}%`; }
    });
""", """    st.textContent = 'Memuat mesin OCR…';
    const worker = await pbMakeWorker(m => { if(m.status === 'recognizing text') st.textContent = `Membaca foto… ${Math.round((m.progress || 0) * 100)}%`; });
""", '4-ocr-call')

    # ---- 7. pengamat DOM hemat ----
    rx(r"// Pas-kan angka di kotak neon.*?\n\}\)\(\);\n(?=</script>)", JS_FIT, '7-fxFitInit')

    for bad in ('new MutationObserver(queue).observe(document.body', "pbLoadScript('https://cdn.jsdelivr.net"):
        if bad in s: errors.append('Sisa referensi lama: ' + bad)

    if errors:
        print('GAGAL, file tidak diubah:')
        for e in errors: print(' -', e)
        sys.exit(1)

    shutil.copyfile(path, path + '.bak')
    open(path, 'w', encoding='utf-8').write(s)
    sd = os.path.join(os.path.dirname(os.path.abspath(path)), '..', 'scripts')
    os.makedirs(sd, exist_ok=True)
    open(os.path.join(sd, 'vendor-libs.mjs'), 'w', encoding='utf-8').write(VENDOR_MJS)
    print(f'OK: {path} diperbarui (cadangan {path}.bak). Dibuat: scripts/vendor-libs.mjs')

if __name__ == '__main__':
    main()
