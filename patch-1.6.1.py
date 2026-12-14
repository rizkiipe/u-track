#!/usr/bin/env python3
"""
Patch U-Track 1.6.1 (hanya mengubah www/index.html)  ·  tidak bergantung pada patch 1.6.0

Planning -> Daily Planning:
  - Tab "Plan vs Aktual": kartu "Total per jenis" untuk hari terpilih
    (Milk / Tea / Juice / Healthy / Lainnya: rencana, aktual, selisih, % dan TOTAL)
    + tabel "Total per hari (week)" semua hari dengan rincian per jenis
  - Tab "Rencana": kartu total per jenis (rencana) hari terpilih + tabel week
  - Teks WhatsApp rencana harian memuat total per jenis

Cara pakai (dari folder repo):
    python3 patch-1.6.1.py www/index.html
"""
import re
import shutil
import sys

JS_BLOCK = r'''// ---- Total per jenis (Milk / Tea / Juice / Healthy) per hari ----
const DP_CATS = [['MILK', 'Milk', 200], ['TEA', 'Tea', 150], ['JUS', 'Juice', 38], ['HEALTH', 'Healthy', 290], ['LAIN', 'Lainnya', 260]];
const DP_CAT_CODES = {
  MILK: ['STS', 'CHM', 'PLM', 'LFC', 'LFP', 'MCS', 'UMC', 'UMP', 'UMS', 'UMM', 'UMV', 'TARO', 'BLM', 'MAC', 'CRMS', 'MBSG'],
  TEA: ['TKT', 'JTKT', 'JTKLS', 'TKLS', 'TKAP', 'TKMG', 'TKLC', 'TKBC', 'TKLM'],
  JUS: ['BJB', 'BJBS', 'BMGS', 'BORS', 'BST', 'RGG', 'BLCS', 'BAPS', 'BGPS', 'BKGP', 'BKWP'],
  HEALTH: ['SAS', 'SKI']
};
function dpCatOf(sku){
  const c = dpCode(sku);
  for(const k of Object.keys(DP_CAT_CODES)) if(DP_CAT_CODES[k].includes(c)) return k;
  const si = skuInfo(sku, ''), m = si && /^FG-(\w\w)/i.exec(si.code);   // cadangan: kode item di master SKU
  return (m && PLAN_CATS[m[1].toUpperCase()]) || 'LAIN';
}
// plan = liter rencana per jenis. act = liter aktual DSP per jenis (null bila tab tanggal itu belum ada di DSP).
// Aktual per FM per shift dimasukkan ke jenis produk yang direncanakan jalan di shift itu (sterilizer yang sama).
function dpCatTotals(p, date, planOnly){
  const out = { plan: {}, act: null, planTot: 0, actTot: 0 };
  const day = p.days.find(d => d.date === date); if(!day) return out;
  const add = (o, k, v) => { if(v) o[k] = (o[k] || 0) + v; };
  day.rows.forEach(r => { add(out.plan, dpCatOf(r.sku), r.vol); out.planTot += r.vol; });
  const a = DP.act[date.slice(0, 7)], fmAct = a && a.days[date.slice(8, 10)];
  if(planOnly || !fmAct) return out;
  out.act = {};
  const seen = new Set();
  dpGroups(p, date).forEach(g => {
    const tl = dpTimeline(g);
    g.fms.forEach(f => {
      if(seen.has(f.no)) return; seen.add(f.no);
      const o = fmAct[f.no]; if(!o) return;
      [o.C, o.A, o.B].forEach((v, s) => {
        if(!(v > 0)) return;
        const rows = tl[s] || []; let row = null;
        if(rows.length === 1) row = rows[0];
        else if(rows.length) row = rows.find(r => { const sk = dpSkuApp(r.sku, r.ml); return sk && (DE_SKU_MAP[f.no] || []).includes(sk); }) || rows.slice().sort((x, y) => y.vol - x.vol)[0];
        add(out.act, row ? dpCatOf(row.sku) : 'LAIN', v); out.actTot += v;
      });
    });
  });
  Object.keys(fmAct).forEach(k => {   // FM yang tidak ada di rencana hari itu tetapi ada hasilnya
    if(seen.has(Number(k))) return;
    const o = fmAct[k], v = (o.C || 0) + (o.A || 0) + (o.B || 0);
    if(v > 0){ add(out.act, 'LAIN', v); out.actTot += v; }
  });
  return out;
}
function dpCatLines(p, date){
  const t = dpCatTotals(p, date, true);
  return DP_CATS.filter(c => (t.plan[c[0]] || 0) > 0).map(c => ' • ' + c[1] + ': ' + dpN(t.plan[c[0]]) + ' L');
}
// kartu total per jenis untuk satu hari. withAct = tampilkan aktual (bila ada) di samping rencana
function dpCatCard(p, date, withAct){
  const t = dpCatTotals(p, date, !withAct), act = !!(withAct && t.act);
  const list = DP_CATS.filter(c => (t.plan[c[0]] || 0) > 0 || (act && (t.act[c[0]] || 0) > 0));
  if(!list.length) return '';
  const sg = n => (n > 0 ? '+' : '') + dpN(n);
  const line = (chip, pl, ac, bold) => {
    const pct = act && pl > 0 ? ac / pl * 100 : null;
    const bar = act ? (pct == null ? 0 : pct) : (t.planTot > 0 ? pl / t.planTot * 100 : 0);
    const col = act ? (pct == null ? 'var(--muted)' : effColor(pct)) : 'var(--cyan)';
    return `<div style="padding:7px 0;border-top:1px solid var(--line)${bold ? ';font-weight:700' : ''}"><div style="display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:13px"><span>${chip}</span>`
      + (act ? `<span style="color:${col};font-weight:700">${pct == null ? '-' : Math.round(pct) + '%'}</span>` : `<span style="font-family:'IBM Plex Mono',monospace">${dpN(pl)} L</span>`) + `</div>`
      + (act ? `<div style="font-size:12px;color:var(--muted);font-weight:400">Rencana ${dpN(pl)} L · Aktual ${dpN(ac)} L · selisih ${sg(ac - pl)} L</div>`
             : `<div style="font-size:11px;color:var(--muted);font-weight:400">${bold ? '' : Math.round(bar) + '% dari total rencana'}</div>`)
      + dpBar(bar, col) + `</div>`;
  };
  let body = list.map(c => line(fxChip(c[1], c[2]), t.plan[c[0]] || 0, act ? (t.act[c[0]] || 0) : 0, false)).join('');
  body += line('<b>TOTAL</b>', t.planTot, act ? t.actTot : 0, true);
  body += dpMuted(act
    ? 'Aktual per jenis = liter DSP per FM per shift, dikelompokkan menurut produk yang direncanakan jalan di shift itu (perkiraan bila satu sterilizer ganti produk di hari yang sama). "Lainnya" = aktual tanpa produk terencana atau SKU yang belum dikenal jenisnya.'
    : (withAct ? 'Aktual hari ini belum ada di DSP (tab tanggal belum ada / belum terisi), jadi hanya rencana yang tampil.' : 'Jenis ditentukan dari kode SKU (mis. STS/CHM/PLM = Milk, TKT = Tea, BJB/BAPS = Juice, SKI/SAS = Healthy).'));
  return dpCard('Total per jenis · ' + dpFmtD(date) + ` <span class="badge">${dpN(act ? t.actTot : t.planTot)} L</span>`, body);
}
// tabel semua hari dalam week: tiap jenis + total (rencana, dengan aktual kecil di bawahnya bila ada)
function dpCatWeek(p, withAct){
  const per = p.days.map(d => ({ d, t: dpCatTotals(p, d.date, !withAct) }));
  const cols = DP_CATS.filter(c => per.some(x => (x.t.plan[c[0]] || 0) > 0 || (withAct && x.t.act && (x.t.act[c[0]] || 0) > 0)));
  if(!cols.length) return '';
  const cell = (pl, ac, ha) => `<b style="font-family:'IBM Plex Mono',monospace">${pl ? dpN(pl) : '-'}</b>` + (ha ? `<div style="font-size:10px;color:var(--muted)">akt ${ac ? dpN(ac) : '-'}</div>` : '');
  const sumP = {}, sumA = {}; let totP = 0, totA = 0, anyAct = false;
  const rows = per.filter(x => x.t.planTot > 0 || x.t.act).map(x => {
    const ha = !!(withAct && x.t.act);
    if(ha) anyAct = true;
    cols.forEach(c => { sumP[c[0]] = (sumP[c[0]] || 0) + (x.t.plan[c[0]] || 0); if(ha) sumA[c[0]] = (sumA[c[0]] || 0) + (x.t.act[c[0]] || 0); });
    totP += x.t.planTot; if(ha) totA += x.t.actTot;
    const nm = dpFmtD(x.d.date);
    return [x.d.date === DP.day ? '<b>' + nm + '</b>' : nm, ...cols.map(c => cell(x.t.plan[c[0]] || 0, ha ? (x.t.act[c[0]] || 0) : 0, ha)), cell(x.t.planTot, x.t.actTot, ha)];
  });
  rows.push(['<b>Total week</b>', ...cols.map(c => cell(sumP[c[0]] || 0, sumA[c[0]] || 0, anyAct)), cell(totP, totA, anyAct)]);
  const heads = [['Hari'], ...cols.map(c => [c[1], 'right']), ['Total', 'right']];
  return dpCard('Total per hari · Week ' + p.week + ` <span class="badge">${dpN(totP)} L</span>`,
    rcTable(heads, rows, 150 + cols.length * 78)
    + dpMuted('Angka besar = rencana (L); "akt" = aktual DSP (hanya hari yang tab tanggalnya sudah ada). Baris Total week: rencana seluruh hari, aktual hanya hari yang sudah punya data.'));
}

function dpViewPlan(p){'''


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'www/index.html'
    with open(path, encoding='utf-8', newline='') as f:
        s = f.read()
    if 'dpCatTotals' in s:
        sys.exit('Patch 1.6.1 sudah terpasang di file ini (dpCatTotals sudah ada). Tidak ada yang diubah.')
    crlf = '\r\n' in s
    if crlf:
        s = s.replace('\r\n', '\n')

    def rep(anchor, new, label):
        nonlocal s
        n = s.count(anchor)
        if n != 1:
            sys.exit(f'GAGAL [{label}]: teks acuan ditemukan {n}x (harus tepat 1x). File TIDAK diubah.\nAcuan: {anchor[:90]}')
        s = s.replace(anchor, new, 1)

    # 1. fungsi baru (disisipkan tepat sebelum dpViewPlan)
    rep('function dpViewPlan(p){', JS_BLOCK, 'fungsi baru')
    # 2. tab Plan vs Aktual: sebelum data DSP dimuat -> tampil rencana saja
    rep('  if(!loaded) return h;', '  if(!loaded) return h + dpCatCard(p, DP.day, false) + dpCatWeek(p, false);', 'Plan vs Aktual (belum dimuat)')
    # 3. tab Plan vs Aktual: kartu total per jenis + tabel week sebelum ringkasan week
    rep("  if(pl) h += dpCard('Week s.d. hari ini',",
        "  h += dpCatCard(p, DP.day, true) + dpCatWeek(p, true);\n  if(pl) h += dpCard('Week s.d. hari ini',", 'Plan vs Aktual (kartu)')
    # 4. tab Rencana: kartu total per jenis (rencana) sebelum daftar sterilizer
    pat = re.compile(r'\n(\s*)(gs\.forEach\(g => \{\s*const pct = g\.capRule)')
    if len(pat.findall(s)) != 1:
        sys.exit('GAGAL [tab Rencana]: bagian gs.forEach(...capRule) tidak ditemukan tepat 1x. File TIDAK diubah.')
    s = pat.sub(lambda m: '\n' + m.group(1) + 'h += dpCatCard(p, DP.day, false) + dpCatWeek(p, false);\n' + m.group(1) + m.group(2), s, count=1)
    # 5. teks WhatsApp rencana harian: tambah total per jenis
    rep("`Total ${dpN(tot)} L`, ''];", "`Total ${dpN(tot)} L`, ...dpCatLines(p, date), ''];", 'teks WhatsApp')

    if crlf:
        s = s.replace('\n', '\r\n')
    shutil.copyfile(path, path + '.bak-1.6.1')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(s)
    print('OK: patch 1.6.1 terpasang di', path, '(cadangan:', path + '.bak-1.6.1)')


if __name__ == '__main__':
    main()
