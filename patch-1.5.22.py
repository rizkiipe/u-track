#!/usr/bin/env python3
"""Patch U-Track 1.5.22: pilihan "Laporan Filling (FM)" di Filling-DE -> Laporan.
Mode FM: kata "DE" di teks & gambar laporan diganti "FM", kolom operator dikosongkan (operator yang diinput adalah operator DE),
dan huruf tebal di baris downtime berlaku untuk semua kategori KECUALI BM, RM, SM. Laporan DE (bawaan) tidak berubah;
file .txt/.json yang disimpan ke Drive selalu format DE.
Bila patch 1.5.19/1.5.20 (Material Akhir Shift) sudah terpasang, kartu itu ikut memakai kata FM di mode FM.
Pakai:  python3 patch-1.5.22.py www/index.html
Tiap penggantian harus cocok TEPAT 1x; bila ada yang gagal, file TIDAK diubah."""
import sys, shutil

HTML_PICK = """<div class="line-pick" id="kindPick" style="padding:0 0 10px;border:0">
        <button type="button" data-kind="de" class="active" onclick="setLaporanKind('de')">Laporan DE</button>
        <button type="button" data-kind="fm" onclick="setLaporanKind('fm')">Laporan Filling (FM)</button>
      </div>
      """

JS_KIND = r"""// ---- Jenis laporan: 'de' (bawaan) atau 'fm' (Laporan Filling: kata DE -> FM, operator dikosongkan, tebal selain BM/RM/SM) ----
let reportKind = 'de';
const FM_NOBOLD_CODES = ['BM', 'RM', 'SM'];   // di Laporan Filling, kategori downtime selain ini dicetak tebal
const rkW = () => reportKind === 'fm' ? 'FM' : 'DE';
function rkUi(){
  const W = rkW();
  document.querySelectorAll('#kindPick button').forEach(b => b.classList.toggle('active', b.dataset.kind === reportKind));
  document.querySelectorAll('#rgBtns button, #rgImgBtns button').forEach(b => { const n = b.childNodes[0]; if(n && n.nodeType === 3) n.textContent = n.textContent.replace(/\b(DE|FM)\b/, W); });
  document.querySelectorAll('#imgGroupOpts b').forEach(b => { b.textContent = b.textContent.replace(/^(DE|FM)\b/, W); });
  document.querySelectorAll('#imgGroupOpts small').forEach(b => { b.textContent = b.textContent.replace(/\b(DE|FM)\b/g, W); });
  document.querySelectorAll('#sub-laporan div').forEach(el => { if(!el.children.length && /KELOMPOK (DE|FM)$/.test(el.textContent.trim())) el.textContent = el.textContent.replace(/(DE|FM)$/, W); });
}
function setLaporanKind(k){
  reportKind = k === 'fm' ? 'fm' : 'de';
  rkUi();
  renderReportText();
  if(deEntries.some(d => d.deNumber)) generateDeImage();
  showStatus(reportKind === 'fm' ? '✓ Laporan Filling (FM): kata DE jadi FM, operator dikosongkan' : '✓ Laporan DE', 'info');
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

    # --- UI + variabel ---
    rep('<div class="line-pick" id="linePick" style="padding:0 0 12px;border:0">', HTML_PICK + '<div class="line-pick" id="linePick" style="padding:0 0 12px;border:0">', 'html-pick')
    rep("let reportLineFilter = 'both';\n", "let reportLineFilter = 'both';\n" + JS_KIND, 'js-kind')
    rep("document.getElementById('outputText').textContent = buildReportText(undefined, undefined, reportLineFilter);",
        "document.getElementById('outputText').textContent = buildReportText(undefined, undefined, reportLineFilter, undefined, reportKind);", 'render-text')
    rep("copyPlainText(buildReportText(undefined, list, reportLineFilter, `DE ${n}`));",
        "copyPlainText(buildReportText(undefined, list, reportLineFilter, `${rkW()} ${n}`, reportKind));", 'copy-group')

    # --- teks laporan ---
    rep("function buildReportText(overrideMeta, overrideEntries, lineFilter, labelOverride){\n  lineFilter = lineFilter || 'both'; // 'utama' | 'combibloc' | 'both'\n",
        "function buildReportText(overrideMeta, overrideEntries, lineFilter, labelOverride, kind){\n  lineFilter = lineFilter || 'both'; // 'utama' | 'combibloc' | 'both'\n"
        "  kind = kind === 'fm' ? 'fm' : 'de';   // 'fm' = Laporan Filling: DE -> FM, operator kosong, tebal selain BM/RM/SM (Drive selalu 'de')\n"
        "  const WD = kind === 'fm' ? 'FM' : 'DE';\n", 'text-sig')
    rep("  const group = meta.group;\n", "  const group = kind === 'fm' ? String(meta.group || '').replace(/\\bDE\\b/g, WD) : meta.group;   // 'DE - Group B' -> 'FM - Group B'\n", 'text-group')
    rep("  const deLabel = labelOverride || reportDeLabel(entries);\n",
        "  const deLabel = (labelOverride || reportDeLabel(entries)).replace(/\\bDE\\b/g, WD);\n", 'text-label')
    rep("⚪ *DE ${fmt(de.deNumber,'-')}* · Idle", "⚪ *${WD} ${fmt(de.deNumber,'-')}* · Idle", 'text-idle')
    rep("    let s = `\\n🔵 *DE ${fmt(de.deNumber,'-')}* · ${[fmt(de.machineType,''), 'Opr ' + operatorText, statusText].filter(Boolean).join(' · ')}\\n`;\n",
        "    const oprPart = kind === 'fm' ? (hasDualOperators(de.deNumber) ? 'Opr Box : / Cap :' : 'Opr :') : 'Opr ' + operatorText;   // FM: operator dikosongkan\n"
        "    let s = `\\n🔵 *${WD} ${fmt(de.deNumber,'-')}* · ${[fmt(de.machineType,''), oprPart, statusText].filter(Boolean).join(' · ')}\\n`;\n", 'text-head')
    rep("      s += c.bold ? ", "      s += (kind === 'fm' ? !FM_NOBOLD_CODES.includes(String(c.code).toUpperCase()) : c.bold) ? ", 'text-bold')
    rep("a.download = `laporan-produksi-de${sfx}.txt`;", "a.download = `laporan-produksi-${rkW().toLowerCase()}${sfx}.txt`;", 'txt-name')

    # --- gambar laporan ---
    rep("async function buildReportImageBlob(part){\n  part = part || 'all';\n",
        "async function buildReportImageBlob(part){\n  part = part || 'all';\n  const WD = reportKind === 'fm' ? 'FM' : 'DE';\n", 'img-top')
    rep("const deLbl = reportImageGroup === 'all' ? reportDeLabel(entries) : `DE ${reportImageGroup}`;",
        "const deLbl = (reportImageGroup === 'all' ? reportDeLabel(entries) : `DE ${reportImageGroup}`).replace(/\\bDE\\b/g, WD);", 'img-title')
    rep("const t1 = `DE ${c.de.deNumber}`;", "const t1 = `${WD} ${c.de.deNumber}`;", 'img-card')
    rep("`DE ${g.de.deNumber}${sku ? ' (' + sku + ')' : ''}`", "`${WD} ${g.de.deNumber}${sku ? ' (' + sku + ')' : ''}`", 'img-gallery')
    rep("  if(hasDualOperators(de.deNumber)){\n    b.push(`Opr Box : ${de.operatorBox || de.operator || '-'}`);\n    b.push(`Opr Cap : ${de.operatorCap || '-'}`);\n  }else b.push(`Opr : ${de.operator || '-'}`);\n",
        "  const fmK = reportKind === 'fm';   // Laporan Filling: operator dikosongkan (isian operator di Entry adalah operator DE)\n"
        "  if(hasDualOperators(de.deNumber)){\n    b.push(fmK ? 'Opr Box :' : `Opr Box : ${de.operatorBox || de.operator || '-'}`);\n    b.push(fmK ? 'Opr Cap :' : `Opr Cap : ${de.operatorCap || '-'}`);\n  }else b.push(fmK ? 'Opr :' : `Opr : ${de.operator || '-'}`);\n", 'img-opr')
    rep("${key === 'attach' ? 'Lampiran-DE' : 'Report-DE'}", "${key === 'attach' ? 'Lampiran-' + rkW() : 'Report-' + rkW()}", 'name-dl1')
    rep("${reportImageGroup !== 'all' ? '-DE' + reportImageGroup : ''}_${meta.tanggal", "${reportImageGroup !== 'all' ? '-' + rkW() + reportImageGroup : ''}_${meta.tanggal", 'name-dl2')
    rep("(reportImageGroup !== 'all' ? '-DE' + reportImageGroup : '');", "(reportImageGroup !== 'all' ? '-' + rkW() + reportImageGroup : '');", 'name-wa1')
    rep("(k === 'attach' ? 'Lampiran-DE' : 'Report-DE')", "(k === 'attach' ? 'Lampiran-' + rkW() : 'Report-' + rkW())", 'name-wa2')

    rep("generateLaporan, setLaporanLine, loadDash,", "generateLaporan, setLaporanLine, setLaporanKind, loadDash,", 'window')

    # --- kartu Material Akhir Shift (opsional: hanya bila patch 1.5.19/1.5.20 sudah terpasang) ---
    mat_note = 'Kartu Material Akhir Shift tidak ditemukan (patch 1.5.19/1.5.20 belum terpasang) - bagian itu dilewati.'
    if 'const MAT = ' in s:
        rep("`*DE ${d.deNumber}*${sk}", "`*${rkW()} ${d.deNumber}*${sk}", 'mat-block', 2)
        rep("'DE ' + escapeXml(String(d.deNumber))", "rkW() + ' ' + escapeXml(String(d.deNumber))", 'mat-warn')
        rep("🔰 ${meta.shift} · ${meta.group}", "🔰 ${meta.shift} · ${String(meta.group || '').replace(/\\bDE\\b/g, rkW())}", 'mat-group')
        rep("<b>DE ${escapeXml(String(d.deNumber))}</b>", "<b>${rkW()} ${escapeXml(String(d.deNumber))}</b>", 'mat-row')
        rep("`✓ DE ${d.deNumber} tersalin`", "`✓ ${rkW()} ${d.deNumber} tersalin`", 'mat-copy')
        mat_note = 'Kartu Material Akhir Shift ikut memakai kata FM di mode FM.'

    if errors:
        print('GAGAL, file tidak diubah:')
        for e in errors: print(' -', e)
        sys.exit(1)
    shutil.copyfile(path, path + '.bak')
    open(path, 'w', encoding='utf-8').write(s)
    print(f'OK: {path} diperbarui (cadangan {path}.bak). {mat_note}')

if __name__ == '__main__':
    main()
