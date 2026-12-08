/* The film kit test page: stills only (film-stills-only), never bundled or
   published. It renders what the demo does not: subtitles() with Devanagari and
   English lines, the phone's voiceIn, textIn and textOut bubbles, cardHead(),
   confirmNote(), a chapterCard driven by explicit wordTimes, and deepCard().
   The captions and the wordTimes are align.ts cues, cut from hand-made
   alignments in voice/ that have the shape of `elevenlabs forced-alignment
   create --format json`. All copy is fiction.
   Cue again:  npx tsx align.ts --film kit-test --from hi-welcome.alignment.json --offset 0.6
               npx tsx align.ts --film kit-test --from en-bicycle.alignment.json --offset 8.2
   Stills:     npx tsx render.ts --film kit-test --stills 1.5,3.0,4.6,5.5,8.9,9.9,11.25,11.8 */
import { E, P, boot, mk, op, stage } from '../../kit/core.js';
import { deepCard, paperGround } from '../../kit/ground.js';
import { subtitles } from '../../kit/captions.js';
import { browserCard, cardHead, confirmNote } from '../../kit/browser.js';
import { phone } from '../../kit/phone.js';
import { chapterCard } from '../../kit/story.js';

const DUR = 12.0;
const T = { card: 0.2, note: 1.6, voice: 0.4, play: [1.0, 2.4], textIn: 2.9, textOut: 3.8, read: 4.3, out: 6.9, page: 7.0, play2: 8.2, playDur: 2.0, deep: 11.0 };

const cues = f => fetch(f).then(r => { if (!r.ok) throw new Error(`${f}: HTTP ${r.status}`); return r.json(); });
const span = c => `${c.a.toFixed(2)} to ${c.b.toFixed(2)} s`;

let S;
async function build() {
  const [HI, EN] = await Promise.all([cues('voice/hi-welcome.cues.json'), cues('voice/en-bicycle.cues.json')]);
  const st = stage();
  paperGround(st);
  const label = mk('div', 'kt', '', st.el);

  const card = browserCard(st.vis, { x: 170, y: 300, w: 880, h: 300 });
  cardHead(card.body, { eyebrow: 'Your workspace', title: 'Who is speaking today?' });
  const note = confirmNote(card.body, { html: 'First question on its way' });

  const ph = phone(st.vis, { x: 1330, y: 70, clock: '18:48' });
  ph.voiceIn({ dur: '0:09', time: '11:03', native: 'नमस्ते! आपकी पहली साइकिल कैसी थी?', en: 'Hello! What was your first bicycle like?', seed: 23, at: T.voice, play: T.play, heardAt: T.play[0] + T.play[1] });
  ph.textIn({ text: 'अच्छा! और फिर?', native: true, time: '18:47', at: T.textIn });
  ph.textOut({ text: 'My first bicycle was blue.', time: '18:48', at: T.textOut, readAt: T.read });
  ph.done();

  const page = chapterCard(st.vis, {
    x: 610, y: 150, meta: 'From a 7:37 recording', title: 'The Blue Bicycle', who: 'Sam · 7:37',
    quote: '“My first bicycle was blue.”',
    tags: [{ icon: 'person', text: 'Sam' }, { icon: 'pin', text: 'The old market' }, { icon: 'cal', text: '1998' }],
    next: 'Who taught you to ride?',
  });
  const wordTimes = EN.flatMap(c => c.words.map(w => w.a));
  if (wordTimes.length !== page.words.length) throw new Error(`kit-test: ${wordTimes.length} aligned words for ${page.words.length} quote words`);

  const subs = [subtitles(st.el, HI, { bottom: 64, width: 1500 }), subtitles(st.el, EN, { bottom: 64, width: 1500 })];
  const deep = deepCard(st.el);
  S = { HI, EN, label, card, note, ph, page, wordTimes, subs, deep };
}

function render(t) {
  const { HI, EN, label, card, note, ph, page, wordTimes, subs, deep } = S;
  card.render(t, { inAt: T.card, fadeAt: T.out });
  note.render(t, { at: T.note });
  op(ph.el, 1 - P(t, T.out, .4, E.io2));
  ph.render(t);
  page.render(t, { a: T.page, playAt: T.play2, playDur: T.playDur, wordTimes });
  subs.forEach(s => s.render(t));
  deep.render(t, T.deep, Infinity);

  // what is on screen, and the numbers that put it there
  const cue = [...HI, ...EN].find(c => t >= c.a && t < c.b);
  const lit = wordTimes.filter(w => t >= w).length;
  const at = `t = ${t.toFixed(2)} s`;
  if (t >= T.deep) {
    label.className = 'kt on-deep';
    label.innerHTML = `<b>deepCard()</b> in at ${T.deep.toFixed(1)} s over 0.5 s · ${at}`;
  } else if (t >= T.page - .2) {
    label.className = 'kt';
    label.innerHTML = `<b>chapterCard</b> with explicit <b>wordTimes</b> and <b>subtitles()</b>, both from align.ts cuesFrom(en-bicycle.alignment.json, offset ${T.play2})<br>`
      + `${at} · words lit ${lit} of ${wordTimes.length}${lit < wordTimes.length ? `, next at ${wordTimes[lit].toFixed(2)} s` : ''}${cue ? ` · caption ${EN.indexOf(cue) + 1} of ${EN.length}, ${span(cue)}` : ''}`;
  } else {
    label.className = 'kt';
    label.innerHTML = `<b>cardHead()</b>, <b>confirmNote()</b> at ${T.note} s · phone <b>voiceIn</b> (plays ${T.play[0]} to ${T.play[0] + T.play[1]} s), <b>textIn</b>, <b>textOut</b> (read at ${T.read} s)<br>`
      + `<b>subtitles()</b> from align.ts cuesFrom(hi-welcome.alignment.json, offset 0.6) · ${at}${cue ? ` · caption ${HI.indexOf(cue) + 1} of ${HI.length}, ${span(cue)}` : ''}`;
  }
}

boot({ dur: DUR, build, render });
