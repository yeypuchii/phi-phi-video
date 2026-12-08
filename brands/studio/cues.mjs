#!/usr/bin/env node
// cues.mjs: make subtitle markup from a word-timed transcript, in the rules of the brand.
//
//   node brands/studio/cues.mjs channels/<channel>/<piece>/transcripts/<clip>.json [options] > cues.html
//
//   --style subtitle|voice   subtitle (default): anyone talking to camera.
//                            voice: a quoted voice (an interview, a voice note), with --who and a translation line to fill in.
//   --canvas reel|feed|film  sets the line length (default reel)
//   --who "Name"             speaker label for --style voice
//   --offset 13.7            add this many seconds (the clip starts later on the piece's timeline)
//   --from 2 --to 9.5        only words inside this stretch of the transcript
//   --motion expressive|calm expressive (default): data-cue and one <span class="w" data-w> per word, for
//                            motion.js (the cue rises in, each word lights as it is said).
//                            calm: the .pp-cue class, a 0.15 s fade with no movement.
//
// Paste the output inside #stage. Each cue is on screen from its first word to its last
// (plus a short tail).
// Reads the transcript shape `transcribe` writes: { text, chunks: [{ text, timestamp, words: [{ text, timestamp }] }] }.

import { readFileSync } from 'node:fs';

const args = process.argv.slice(2);
if (!args.length || args.includes('--help')) {
  const head = readFileSync(new URL(import.meta.url)).toString().split('\n').slice(1);
  console.log(head.slice(0, head.findIndex(l => !l.startsWith('//'))).map(l => l.replace(/^\/\/ ?/, '')).join('\n'));
  process.exit(args.length ? 0 : 1);
}
const opt = (name, dflt) => { const i = args.indexOf('--' + name); return i >= 0 ? args[i + 1] : dflt; };
const file = args.find((a, i) => !a.startsWith('--') && !(i > 0 && args[i - 1].startsWith('--')));
const style = opt('style', 'subtitle');
const canvas = opt('canvas', 'reel');
const who = opt('who', '');
const motion = opt('motion', 'expressive');
if (!['expressive', 'calm'].includes(motion)) { console.error('--motion expressive|calm'); process.exit(1); }
const offset = parseFloat(opt('offset', '0'));
const from = parseFloat(opt('from', '-1e9'));
const to = parseFloat(opt('to', '1e9'));

// Characters per line, two lines at most. Measured on each canvas's box at its subtitle size.
const PER_LINE = { reel: { subtitle: 32, voice: 30 }, feed: { subtitle: 32, voice: 30 }, film: { subtitle: 44, voice: 40 } };
const MAX = (PER_LINE[canvas] || PER_LINE.reel)[style] * 2;
const MIN_DUR = 0.8, MAX_DUR = 4.5, TAIL = 0.25, CLOSE_GAP = 0.5;
const PAUSE = 0.35, SILENCE = 0.9;   // a pause ends a cue that is nearly half full; a silence always does

const seg = new Intl.Segmenter(undefined, { granularity: 'grapheme' });
const len = s => [...seg.segment(s)].length;          // Devanagari, Tamil… count as readers see them
const ENDS = /[.?!।॥…]["”’)]?$/;                       // sentence end
const SOFT = /[,;:—–-]["”’)]?$/;                        // a comma or dash: a good place to break

const data = JSON.parse(readFileSync(file, 'utf8'));
const words = (data.chunks || []).flatMap(c => (c.words && c.words.length ? c.words : [{ text: c.text, timestamp: c.timestamp }]))
  .map(w => ({ text: String(w.text).trim(), a: w.timestamp[0], b: w.timestamp[1] }))
  .filter(w => w.text && w.a >= from && w.b <= to);
if (!words.length) { console.error('No timed words in that stretch.'); process.exit(1); }

const cues = [];
let cur = [];
const textOf = ws => ws.map(w => w.text).join(' ');
for (let i = 0; i < words.length; i++) {
  const w = words[i];
  if (cur.length) {
    const next = textOf([...cur, w]);
    const tooLong = len(next) > MAX || w.b - cur[0].a > MAX_DUR;
    const last = cur[cur.length - 1];
    const sentence = ENDS.test(last.text) && len(textOf(cur)) >= 10;
    const gap = w.a - last.b;
    const paused = gap >= SILENCE || (gap >= PAUSE && len(textOf(cur)) >= MAX * 0.45);
    const softFull = SOFT.test(last.text) && len(textOf(cur)) >= MAX * 0.5;
    if (tooLong || sentence || paused || softFull) {
      // if it overflowed, try to give the tail after the last comma to the next cue
      if (tooLong && !sentence && !paused) {
        const j = cur.findLastIndex((x, k) => k < cur.length - 1 && SOFT.test(x.text) && len(textOf(cur.slice(0, k + 1))) >= MAX * 0.4);
        if (j >= 0) { cues.push(cur.slice(0, j + 1)); cur = cur.slice(j + 1); }
      }
      if (cur.length) cues.push(cur);
      cur = [];
    }
  }
  cur.push(w);
}
if (cur.length) cues.push(cur);

// Speakers pause in the middle of a phrase: fold a fragment into the next cue when they read as one thought.
for (let i = 0; i < cues.length - 1; i++) {
  const a = cues[i], b = cues[i + 1];
  const small = len(textOf(a)) < 14 || len(textOf(b)) < 8;
  const near = b[0].a - a[a.length - 1].b < 1.2;
  const fits = len(textOf([...a, ...b])) <= MAX && b[b.length - 1].b - a[0].a <= MAX_DUR;
  if (small && near && fits && !ENDS.test(a[a.length - 1].text)) { cues.splice(i, 2, [...a, ...b]); i--; }
}

const tidy = s => s
  .replace(/\s+([,.?!।…])/g, '$1')
  .replace(/\.\.\./g, '…')
  .replace(/(\w)'(\w)/g, '$1’$2')
  .replace(/[.।]$/, '')                                   // no full stop at the end of a subtitle
  .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const sec = x => (Math.round((x + offset) * 100) / 100).toFixed(2);
const t = x => sec(x) + 's';

// expressive: each word in its own span with the time it is said; punctuation stays on its word
const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
function wordSpans(c) {
  const parts = [];
  c.forEach((w, k) => {
    let text = w.text.replace(/\.\.\./g, '…').replace(/(\w)'(\w)/g, '$1’$2');
    if (k === c.length - 1) text = text.replace(/[.।]$/, '');
    if (parts.length && /^[,.?!।…]+$/.test(text)) { parts[parts.length - 1].text += text; return; }
    if (text) parts.push({ text, a: w.a });
  });
  return parts.map(p => `<span class="w" data-w="${sec(p.a)}">${esc(p.text)}</span>`).join(' ');
}

const timed = cues.map(c => ({ text: tidy(textOf(c)), words: c, a: c[0].a, b: c[c.length - 1].b + TAIL }));
timed.forEach((c, i) => {
  const n = timed[i + 1];
  if (c.b - c.a < MIN_DUR) c.b = c.a + MIN_DUR;
  if (n && (n.a - c.b < CLOSE_GAP || c.b > n.a)) c.b = n.a;  // no flicker between close cues, never overlap
});

const lang = /[ऀ-෿]/.test(words.map(w => w.text).join('')) ? ' lang="hi"' : '';
console.log(`<!-- ${timed.length} cues · ${file} · ${style} · ${canvas}${offset ? ' · offset ' + offset + 's' : ''} -->`);
for (const c of timed) {
  const calm = motion === 'calm';
  const time = calm ? ` pp-cue" style="--in:${t(c.a)}; --out:${t(c.b)}"` : `" data-cue="${sec(c.a)},${sec(c.b)}"`;
  const said = calm ? c.text : wordSpans(c.words);
  if (style === 'voice') {
    console.log(`<div class="pp-voice${time}>
  <p class="pp-voice__who"><span class="pp-note"></span>${who}</p>
  <p class="pp-voice__said">${said}</p>
  <p class="pp-voice__english"><!-- English, checked by someone who speaks it --></p>
</div>`);
  } else {
    console.log(`<p class="pp-subtitle${time}>${said}</p>`);
  }
}
