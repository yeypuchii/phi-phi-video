/* The film kit demo: ten seconds of a made-up voice-notes app, built only from
   kit primitives, landscape and ?reel. It runs at about twice a normal pace (a
   kit test, not a film to publish). All names, places and copy are fiction.
   claims.md shows the claims format: each row points at the kit code that draws it. */
import { E, P, boot, chaptersFrom, fmtClock, lerp, op, stage } from '../../kit/core.js';
import { hookCard, paperGround } from '../../kit/ground.js';
import { brandMark, captions, placeStamp, stepRail } from '../../kit/captions.js';
import { browserCard, chips, cursor, field, pillButton } from '../../kit/browser.js';
import { phone } from '../../kit/phone.js';
import { camera, duskAt, floatWords, sunGlow, voiceNote } from '../../kit/motion.js';
import { book, chapterCard, library } from '../../kit/story.js';
import { END_HOLD, endCard, reelFramer } from '../../kit/end.js';

const DUR = 10.0;
const PACE = 0.5;   // the chapter card and the library at twice their normal pace
const END_PACE = 0.45;   // the book and the end card a little faster, so the loop fade ends inside DUR
const CAM = 1100;   // the pan from the browser card to the phone
const T = {
  hookOut: 0.85,
  card: 1.2, nameClick: 1.7, name: 1.8, chip: 2.4, btn: 2.75,
  note: 2.8, pan: 3.0,
  tpl: 3.9, tap: 4.2, rec: [4.35, 4.9], reply: 4.93, typing: [5.0, 5.3],
  page: 5.0, play: 5.55, shrink: 5.85, pageOut: 6.15,
  lib: 6.05, gather: 6.5,
};
T.close = T.gather + .95 * PACE;   // every card is inside before the book shuts (library())
T.end = T.close + 1.5 * END_PACE;   // the deep ground spreads from the book; the loop fade ends at T.end + END_HOLD * END_PACE

const CAPS = [
  { n: '01', eb: 'Start a project', h: 'Set it up <em>once.</em>', s: 'A name, and the language of the recordings.', a: T.card, b: 2.95 },
  { n: '02', eb: 'Reply when ready', h: 'Answer when you are <em>ready.</em>', s: 'Tonight, tomorrow, or next week. Nothing to install.', a: 2.95, b: 4.95 },
  { n: '03', eb: 'Story gets organized', h: 'A voice note becomes a <em>chapter.</em>', s: 'Transcript, summary, people and places, with the voice on every line.', a: 4.95, b: 6.9 },
];
const SHOTS = {
  card: { cx: 1365, cy: 540, X: 540, Y: 1000, s: .97 }, phone: { cx: 1330, cy: 540, X: 540, Y: 1025, s: 1.18 },
  page: { cx: 1330, cy: 540, X: 540, Y: 1025, s: 1.2 }, lib: { cx: 1408, cy: 520, X: 540, Y: 1010, s: 1.0 }, book: { cx: 1340, cy: 525, X: 540, Y: 1010, s: 1.3 },
};
// in the reel: to the whole row as the page shrinks into it, and to the book as
// the cards gather (the lib-to-book cut starts on the gather and lasts as long)
const CUTS = [[T.pan, 1.0, 'card', 'phone'], [T.page - .05, .5, 'phone', 'page'], [T.shrink, .4, 'page', 'lib'], [T.gather, .9 * PACE, 'lib', 'book']];

let S;
function build() {
  const st = stage();
  const ground = paperGround(st);
  const framer = reelFramer(st, SHOTS, CUTS);
  const mark = brandMark(st);
  const rail = stepRail(st, CAPS);
  const caps = captions(st, CAPS);

  // the sun sits behind the world; the world holds both devices and pans between them
  const sun = sunGlow(st.vis, { x: 1330, y0: 210, y1: 700, size: 520 });
  const cam = camera(st.vis);
  const W = cam.el;

  const card = browserCard(W, { x: 925, y: 250, w: 880, h: 580 });
  const name = field(card.body, { label: 'Who is speaking?' });
  const langWrap = document.createElement('div'); langWrap.style.marginTop = '30px'; card.body.appendChild(langWrap);
  const lang = chips(langWrap, [{ label: 'English' }, { label: 'हिन्दी', font: 'Noto Sans Devanagari' }, { label: 'ગુજરાતી', font: 'Noto Sans Gujarati' }, { label: 'தமிழ்', font: 'Noto Sans Tamil' }, { label: 'বাংলা', font: 'Noto Sans Bengali' }], { label: 'Language' });
  const btn = pillButton(card.body, { label: 'Send the first question' });
  const here = placeStamp(W, { x: 927, y: 862, place: 'Lisbon', time: '07:32' });

  const ph = phone(W, { x: 1128 + CAM, y: 115, clock: '11:02' });
  const tpl = ph.template({ body: 'Hi Sam! A new question is ready for you. Tap "Play" when you have a minute.', footer: 'Reply STOP to pause the questions', buttons: [{ label: 'Play', icon: 'reply' }, { label: 'Not today', icon: 'reply' }], time: '11:02', at: T.tpl, tapAt: T.tap });
  ph.voiceOut({ dur: '3:48', time: '18:40', initial: 'S', at: T.reply, readAt: T.reply + .12 });
  ph.done();
  const there = placeStamp(W, { x: 1128 + CAM, y: 990, width: 404, center: true, place: 'Pune', time: '11:02' });
  const words = floatWords(W, [
    { text: 'harbour', x: 868 + CAM, y: 236, at: 4.45 }, { text: 'a blue bicycle', x: 1566 + CAM, y: 250, at: 4.55, accent: true },
    { text: 'the old market', x: 1560 + CAM, y: 455, at: 4.65 }, { text: '1998', x: 930 + CAM, y: 845, at: 4.75, accent: true },
  ]);
  const note = voiceNote(W);
  const cur = cursor(W, { clicks: [T.nameClick, T.chip, T.btn] });

  const page = chapterCard(st.vis, {
    meta: 'From a 7:37 recording', title: 'The Blue Bicycle', who: 'Sam · 7:37',
    quote: '“My first bicycle was blue.”',
    tags: [{ icon: 'person', text: 'Sam' }, { icon: 'pin', text: 'The old market' }, { icon: 'cal', text: '1998' }],
    next: 'Who taught you to ride?',
  });
  const lib = library(st.vis, { y: 400, countY: 660, who: 'Sam', items: [['The Blue Bicycle', '7:37'], ['A Summer by the Sea', '5:12'], ['The First Job', '7:05']].map(([title, dur]) => ({ title, dur })), count: () => '<b>20 minutes</b> of recordings, kept' });
  const bk = book(st.vis, { title: 'Sam', subtitle: 'Field notes' });
  const end = endCard(st);
  const hook = hookCard(st, {
    lines: [{ html: st.reel ? 'Sam has a hundred<br>stories to tell.' : 'Sam has a hundred stories to tell.', top: st.reel ? 790 : 478 }, { html: '<em>And a phone.</em>', top: st.reel ? 1000 : 578 }],
    at: [0.1, 0.35], out: T.hookOut, flyTo: mark.bars,
  });

  // the cursor path, measured once at identity (page coordinates are world coordinates here)
  const off = { x: 1500, y: 900 };
  const pName = cur.at(name.box, -120, 4), pChip = cur.at(lang.els[1], 10, 6), pBtn = cur.at(btn.el, 40, 6);
  const btnAt = cur.at(btn.el), tplAt = { x: 1128 + CAM + 170, y: 300 };
  const path = [[T.card + .15, T.nameClick - .05, off, pName], [T.name + .3, T.chip - .05, pName, pChip], [T.chip + .05, T.btn - .05, pChip, pBtn]];
  S = { st, ground, framer, mark, rail, caps, sun, cam, card, name, lang, btn, here, ph, tpl, there, words, note, cur, page, lib, bk, end, hook, path, btnAt, tplAt };
}

function render(t) {
  const { ground, framer, mark, rail, caps, sun, cam, card, name, lang, btn, here, ph, there, words, note, cur, page, lib, bk, end, hook, path, btnAt, tplAt } = S;
  framer.apply(t);
  const frame = framer.at(t);
  hook.render(t);
  mark.render(t, { inAt: hook.T.zero, barsAt: hook.T.land, outAt: T.end - .1 });
  rail.render(t, { inAt: T.card + .2, outAt: T.end - .3 });
  caps.render(t);

  // the browser card: type the name, pick a language, press the button
  const cardO = card.render(t, { inAt: T.card, fadeAt: T.note });
  name.render(t, { value: 'Sam', start: T.name, perChar: .08, focusAt: T.nameClick, blurAt: T.chip - .1 });
  lang.render(t, { pick: 1, at: T.chip });
  btn.render(t, { at: T.btn });
  here.render(cardO);
  cur.render(t, { path, inAt: T.card + .15, outAt: T.btn + .2 });

  // the voice note travels to the phone while the camera pans
  cam.render(t, { a: T.pan, d: 1.0, dx: CAM });
  note.render(t, { from: btnAt, to: tplAt, emergeAt: T.note, flyAt: T.note + .17, flyDur: 1.0 });

  // the phone: the message arrives, Sam taps Play, the day passes, Sam answers
  const phO = 1 - P(t, T.page - .05, .3, E.io2);
  op(ph.el, phO);
  const sp = sun.render(t, { a: T.tpl + .05, d: 1.1, outAt: T.page - .1 });
  ground.setDusk(duskAt(t, T.tpl, T.page - .5));
  const clock = fmtClock(lerp(11 * 60 + 2, 18 * 60 + 40, sp));
  ph.setClock(clock); there.setTime(clock);
  ph.render(t, { recs: [[T.rec[0], T.rec[1], 228, true]], typing: [T.typing] });
  there.render(P(t, T.pan + .6, .4) * phO);
  words.render(t, { from: ph.micPoint(), outAt: T.page - .1 });

  // the chapter, the library, the book, the end card
  page.render(t, { a: T.page, playAt: T.play, playDur: .5, outAt: T.pageOut, shrink: { at: T.shrink, x: lib.slots[0].x, y: lib.slots[0].y, w: 268 }, pace: PACE });
  lib.render(t, { a: T.lib, gatherAt: T.gather, pace: PACE });
  bk.render(t, { closeAt: T.close, end: end.mark, frame, pace: END_PACE });
  end.render(t, { a: T.end, from: bk.centre(t, { closeAt: T.close, end: end.mark, frame, pace: END_PACE }), frame, pace: END_PACE });
}

// brand: the defaults of kit/brand.js. Pass overrides here to try another brand, for example
// brand: { name: 'acme', tagline: 'Short films, made right.', url: 'acme.example', colors: { accent: '#2F6FEB', accent2: '#7FA8F5' } }
boot({ dur: DUR, build, render, posterT: 4.95, chapters: () => chaptersFrom(CAPS, DUR), brand: {} });
if (T.end + END_HOLD * END_PACE > DUR) console.warn('demo: the end card needs', T.end + END_HOLD * END_PACE, 's');
