// Koyu tema renk tonlarını üretir: src/dark-palette.css
// Kaynak: tailwind.config.js'deki kırık/toprak tonlu palet (açık temayla aynı renk ailesi).
// Kullanım: node scripts/gen-dark-palette.mjs  (renk sınıfı eklenince yeniden çalıştır)
import { readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import config from '../tailwind.config.js';

const palette = config.theme.extend.colors;
const SKIP = new Set(['surface', 'brand', 'sig', 'sig-ink', 'card']);
const colorNames = Object.keys(palette).filter((name) => !SKIP.has(name) && typeof palette[name] === 'object');

const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)).join(' ');
const alpha = (n) => Number(n.toFixed(3));

function files(dir) {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return files(path);
    return /\.(tsx?|jsx?)$/.test(name) ? [path] : [];
  });
}

const source = files('src').map((path) => readFileSync(path, 'utf8')).join('\n');
const pattern = new RegExp(
  `(?<![\\w-])((?:hover|focus):)?(bg|text|border|ring)-(${colorNames.join('|')})-(\\d{2,3})(?:\\/(\\d{1,3}))?(?![\\w-])`,
  'g',
);

const rules = new Map();
for (const match of source.matchAll(pattern)) {
  const [token, variant = '', kind, color, shadeText, opText] = match;
  const shade = Number(shadeText);
  const op = opText ? Number(opText) / 100 : 1;
  const scale = palette[color];
  let decl = null;

  if (kind === 'bg' && shade <= 200) {
    const base = { 50: 0.16, 100: 0.2, 200: 0.26 }[shade];
    decl = `background-color:rgb(${rgb(scale[500])} / ${alpha(base * op)})`;
  } else if (kind === 'text' && shade >= 500) {
    const tone = shade >= 800 ? scale[200] : scale[300];
    decl = `color:rgb(${rgb(tone)}${op < 1 ? ` / ${alpha(op)}` : ''})`;
  } else if (kind === 'border' && shade <= 300) {
    decl = `border-color:rgb(${rgb(scale[500])} / ${alpha(0.4 * op)})`;
  } else if (kind === 'ring' && shade <= 300) {
    decl = `--tw-ring-color:rgb(${rgb(scale[500])} / ${alpha(0.4 * op)})`;
  }
  if (!decl) continue;

  const cls = token.replace(/[:/]/g, (c) => `\\${c}`);
  const pseudo = variant ? `:${variant.slice(0, -1)}` : '';
  rules.set(`.dark .${cls}${pseudo}`, decl);
}

const body = [...rules.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([sel, decl]) => `${sel}{${decl}}`);
writeFileSync(
  'src/dark-palette.css',
  `/* scripts/gen-dark-palette.mjs ile üretildi, elle düzenleme. Koyu temada açık renk zeminleri ve koyu yazıları\n   aynı toprak tonlu paletin koyu zemine uygun karşılıklarına çevirir. */\n${body.join('\n')}\n`,
);
console.log(`${body.length} kural yazıldı`);
