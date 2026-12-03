// Cek id HTML ganda (di luar <script>). Pakai: node scripts/check-ids.mjs www/index.html
import { readFileSync } from 'node:fs';
const file = process.argv[2] || 'www/index.html';
const html = readFileSync(file, 'utf8').replace(/<script[\s\S]*?<\/script>/gi, '').replace(/<!--[\s\S]*?-->/g, '');
const seen = new Map();
for (const m of html.matchAll(/\sid="([^"]+)"/g)) seen.set(m[1], (seen.get(m[1]) || 0) + 1);
const dup = [...seen].filter(([, n]) => n > 1);
if (dup.length) { console.error('ID ganda: ' + dup.map(([k, n]) => `${k} (${n}x)`).join(', ')); process.exit(1); }
console.log('OK: tidak ada id ganda (' + seen.size + ' id diperiksa)');
