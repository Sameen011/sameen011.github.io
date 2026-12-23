#!/usr/bin/env node
// Headless jsnes runner: run N frames, dump the framebuffer + audio, print a coarse ASCII.
const fs = require('fs');
const path = require('path');
const JSNES = process.env.JSNES_PATH || '/mnt/disk3/work/21434/temp/w/_fcwork/jsn/node_modules/jsnes';
const jsnes = require(path.join(JSNES, 'src/index.js'));

const rom = fs.readFileSync(process.argv[2] || 'fcsong1.nes');
let romStr = '';
for (let i = 0; i < rom.length; i++) romStr += String.fromCharCode(rom[i]);
const frames = parseInt(process.argv[3] || '300', 10);
const outRaw = process.argv[4] || '/tmp/opencode/frame.raw';
const outWav = process.argv[5] || '/tmp/opencode/audio.wav';

let last = null;
const samples = [];
const nes = new jsnes.NES({
  onFrame: f => { last = f; },
  onAudioSample: (l, r) => { samples.push((l + r) / 2); },
  sampleRate: 44100,
});
nes.loadROM(romStr);
for (let i = 0; i < frames; i++) nes.frame();

// last is 256*240 ints 0xBBGGRR
const buf = Buffer.alloc(256 * 240 * 4);
for (let i = 0; i < 256 * 240; i++) {
  const v = last[i];
  buf[i * 4 + 0] = v & 255;
  buf[i * 4 + 1] = (v >> 8) & 255;
  buf[i * 4 + 2] = (v >> 16) & 255;
  buf[i * 4 + 3] = 255;
}
fs.writeFileSync(outRaw, buf);

// 16-bit mono wav
const n = samples.length;
const wav = Buffer.alloc(44 + n * 2);
wav.write('RIFF', 0); wav.writeUInt32LE(36 + n * 2, 4); wav.write('WAVE', 8);
wav.write('fmt ', 12); wav.writeUInt32LE(16, 16); wav.writeUInt16LE(1, 20); wav.writeUInt16LE(1, 22);
wav.writeUInt32LE(44100, 24); wav.writeUInt32LE(88200, 28); wav.writeUInt16LE(2, 32); wav.writeUInt16LE(16, 34);
wav.write('data', 36); wav.writeUInt32LE(n * 2, 40);
for (let i = 0; i < n; i++) wav.writeInt16LE(Math.max(-32768, Math.min(32767, Math.round(samples[i] * 32767))), 44 + i * 2);
fs.writeFileSync(outWav, wav);
console.log('frames', frames, 'audio samples', n, 'nonblack', last.filter(v => (v & 0xFFFFFF) !== 0).length);
