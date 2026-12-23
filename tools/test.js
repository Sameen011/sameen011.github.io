#!/usr/bin/env node
// Headless checks for FCSONG1: header, layered sprites, expression changes, audio.
const fs = require('fs');
const path = require('path');
let jsnes;
for (const p of [path.join(__dirname, '../node_modules/jsnes/src/index.js'),
                 '/mnt/disk3/work/21434/temp/w/_fcwork/jsn/node_modules/jsnes/src/index.js']) {
  if (fs.existsSync(p)) { jsnes = require(p); break; }
}
if (!jsnes) { console.error('jsnes not found; run: npm i jsnes@3.1.0'); process.exit(1); }

const root = path.join(__dirname, '..');
const rom = fs.readFileSync(path.join(root, 'fcsong1.nes'));
const labels = {};
for (const l of fs.readFileSync(path.join(root, 'build/labels.txt'), 'utf8').split('\n')) {
  const m = l.match(/^al ([0-9A-F]+) \.(\w+)/);
  if (m) labels[m[2]] = parseInt(m[1], 16);
}
let fails = 0;
const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fails++; };

ok(rom.length === 16 + 32768 + 8192 && rom[4] === 2 && rom[5] === 1 && (rom[6] >> 4) === 0 && (rom[7] >> 4) === 0,
   'iNES: mapper 0, 32K PRG, 8K CHR');

let fb = null;
const samples = [];
const nes = new jsnes.NES({ onFrame: f => { fb = f; }, onAudioSample: (l, r) => samples.push((l + r) / 2) });
nes.loadROM(rom.toString('binary'));
const mem = nes.cpu.mem;
const run = n => { for (let i = 0; i < n; i++) nes.frame(); };

// eye lids use sprite palette 0, mouth uses palette 1 (see spr entries).
// eye sprites only appear for the closed-eye expressions, so scan over time.
let sawEyes = false, sawMouth = false;
for (let f = 0; f < 400; f++) {
  nes.frame();
  for (let i = 0; i < 64; i++) {
    const y = mem[0x200 + i * 4], a = mem[0x202 + i * 4] & 3;
    if (y === 0 || y >= 0xEF) continue;
    if (a === 0) sawEyes = true; else if (a === 1) sawMouth = true;
  }
}
ok(sawEyes && sawMouth, 'face is layered: eye-lid sprites + mouth sprites');
ok(mem[labels.oam_i] >= 40, 'body sprite model built (' + mem[labels.oam_i] / 4 + ' sprites)');

// expression actually changes over ~15 s, and the mouth animates
const seenEx = new Set(), seenMo = new Set();
for (let f = 0; f < 900; f++) { nes.frame(); seenEx.add(mem[labels.ex]); seenMo.add(mem[labels.mo]); }
ok(seenEx.size >= 3, 'multiple eye expressions used (' + seenEx.size + ')');
ok(seenMo.size >= 3, 'mouth lip-sync shapes used (' + seenMo.size + ')');

const loud = samples.filter(s => Math.abs(s) > 1e-3).length / Math.max(1, samples.length);
ok(loud > 0.2, 'audio is playing (' + (loud * 100).toFixed(0) + '% non-silent)');

ok(fb && fb.some(v => (v & 0xFFFFFF) !== 0), 'a frame was rendered');

console.log(fails ? ('\n' + fails + ' check(s) failed') : '\nall checks passed');
process.exit(fails ? 1 : 0);
