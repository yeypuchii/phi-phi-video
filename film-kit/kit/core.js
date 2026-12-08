/* Film kit: math, DOM, easing and the page contract. The main.js of a film
   imports what it needs and ends with boot({ dur, build, render }).
   README.md is the manual. */
import { BRAND, setBrand } from './brand.js';
export const $ = id => document.getElementById(id);
export const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x;
export const lerp = (a, b, t) => a + (b - a) * t;
export const E = {
  lin: t => t,
  out2: t => 1 - (1 - t) * (1 - t),
  out3: t => 1 - Math.pow(1 - t, 3),
  out4: t => 1 - Math.pow(1 - t, 4),
  out5: t => 1 - Math.pow(1 - t, 5),
  in2: t => t * t, in3: t => t * t * t,
  io2: t => t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2,
  io3: t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2,
  io4: t => t < .5 ? 8 * t * t * t * t : 1 - Math.pow(-2 * t + 2, 4) / 2,
};
/** Progress of a d-second ease that starts at a. */
export const P = (t, a, d, e = E.out3) => e(clamp((t - a) / d));
export function spring(t, a, k = 180, c = 18) {
  const x = t - a; if (x <= 0) return 0;
  const w0 = Math.sqrt(k), z = c / (2 * Math.sqrt(k));
  if (z < 1) { const wd = w0 * Math.sqrt(1 - z * z); return 1 - Math.exp(-z * w0 * x) * (Math.cos(wd * x) + (z * w0 / wd) * Math.sin(wd * x)); }
  return 1 - Math.exp(-w0 * x) * (1 + w0 * x);
}
/** Transform + opacity + blur in one write: { x, y, s, sx, sy, r, o, blur }. */
export function tf(el, o = {}) {
  const { x = 0, y = 0, s = 1, r = 0 } = o;
  let str = `translate3d(${x.toFixed(2)}px,${y.toFixed(2)}px,0)`;
  if (r) str += ` rotate(${r.toFixed(3)}deg)`;
  if (o.sx !== undefined || o.sy !== undefined) str += ` scale(${(o.sx ?? s).toFixed(4)},${(o.sy ?? s).toFixed(4)})`;
  else if (s !== 1) str += ` scale(${s.toFixed(4)})`;
  el.style.transform = str;
  if (o.o !== undefined) el.style.opacity = clamp(o.o).toFixed(3);
  if (o.blur !== undefined) el.style.filter = o.blur > 0.05 ? `blur(${o.blur.toFixed(2)}px)` : 'none';
}
export const op = (el, v) => { el.style.opacity = clamp(v).toFixed(3); };
export function rng(seed) { return function () { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
export function hash(n) { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); }
export function vnoise(x) { const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f); return lerp(hash(i), hash(i + 1), u); }
export const mk = (tag, cls, html, parent) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html !== undefined) e.innerHTML = html; if (parent) parent.appendChild(e); return e; };
export const rectOf = el => { const r = el.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height, cx: r.left + r.width / 2, cy: r.top + r.height / 2 }; };
/** Position an absolutely placed element. */
export const place = (el, x, y, w, h) => { el.style.left = x + 'px'; el.style.top = y + 'px'; if (w !== undefined) el.style.width = w + 'px'; if (h !== undefined) el.style.height = h + 'px'; return el; };
export const fmtClock = m => `${Math.floor(m / 60)}:${String(Math.floor(m % 60)).padStart(2, '0')}`;
export const fmtDur = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
/** A seeded voice-note waveform: n bars, taller in the middle. */
export function waveHTML(n, seed, { base = 4, amp = 26, width } = {}) {
  const r = rng(seed); let h = '';
  for (let i = 0; i < n; i++) { const env = 0.35 + 0.65 * Math.sin(Math.PI * (i + .5) / n) ** 0.6; const v = base + (amp * (0.25 + 0.75 * r())) * env; h += `<i style="height:${v.toFixed(1)}px${width ? `;width:${width}px` : ''}"></i>`; }
  return h;
}
/** Reveal: a block rises 8 px out of a 5 px blur (the chapter-card beat). */
export const reveal = (el, t, a, d = .55) => { const p = P(t, a, d, E.out3); tf(el, { y: (1 - p) * 8, o: p, blur: (1 - p) * 5 }); };
/** Pop: a chat bubble springs from 60% (a message that arrives). */
export const pop = (el, t, a) => { const s = spring(t, a, 240, 19); tf(el, { s: lerp(.6, 1, s), o: P(t, a, .12, E.lin) }); };

/* ---------------- stage ---------------- */

export const REEL = location.search.includes('reel');
export const LOOP = location.search.includes('loop');

/**
 * The stage: #stage at the film's canvas (1920x1080, or 1080x1920 with ?reel or
 * for a film made vertical), and #vis, the layer that holds
 * everything laid out in landscape coordinates. In a reel, reelFramer() moves
 * #vis so each scene lands in the vertical frame; captions, chrome, the hook and
 * the end card sit outside #vis and lay themselves out for the orientation.
 */
export function stage({ w = REEL ? 1080 : 1920, h = REEL ? 1920 : 1080 } = {}) {
  const css = document.createElement('style');
  css.textContent = `html,body{width:${w}px;height:${h}px}#stage{width:${w}px;height:${h}px}`;
  document.head.appendChild(css);
  let st = $('stage');
  if (!st) { st = mk('div', '', '', document.body); st.id = 'stage'; }
  st.classList.toggle('reel', REEL);
  const vis = mk('div', 'vis', '', st); vis.id = 'vis';
  return { el: st, vis, W: w, H: h, reel: REEL, loop: LOOP };
}

/* ---------------- chapters ---------------- */

/**
 * chapters.json for a chapter list on a web page (and its VideoObject), from the
 * caption list: { title, line, time, seek, activeFrom, activeTo }. Captions with
 * chapter:false (a follow-up beat inside a step) fold into the one before.
 */
export function chaptersFrom(caps, dur, { title = c => c.eb, line = c => c.s.replace(/<[^>]+>/g, '') } = {}) {
  const list = caps.filter(c => c.chapter !== false);
  return list.map((c, i) => {
    const from = Math.round(c.a * 10) / 10, to = i + 1 < list.length ? Math.round(list[i + 1].a * 10) / 10 : dur;
    return { title: title(c), line: line(c), time: `0:${String(Math.floor(c.a)).padStart(2, '0')}`, seek: from, activeFrom: from, activeTo: to };
  });
}

/* ---------------- the contract ---------------- */

/** The scripts the kit can set (Noto Sans), loaded with the brand's faces. */
export const SCRIPT_FONTS = ['Noto Sans Devanagari', 'Noto Sans Gurmukhi', 'Noto Sans Gujarati', 'Noto Sans Tamil', 'Noto Sans Bengali', 'Noto Sans Telugu'];
/** Every face the kit uses, loaded before build() measures anything. */
export function fontsFor(b = BRAND) {
  const s = b.fonts.sans, d = b.fonts.display;
  return [`500 76px '${d}'`, `italic 500 76px '${d}'`, `400 20px '${d}'`, `italic 400 20px '${d}'`, `600 20px '${d}'`,
    `400 20px '${s}'`, `500 20px '${s}'`, `600 20px '${s}'`, `700 20px '${s}'`, `italic 400 20px '${s}'`,
    ...SCRIPT_FONTS.map(f => `500 20px '${f}'`), `400 20px '${SCRIPT_FONTS[0]}'`];
}
export const SAMPLE = 'AaBb नमस्ते ਪੰਜਾਬੀ ગુજરાતી தமிழ் বাংলা తెలుగు';

/**
 * The page contract that render.ts drives: window.DUR, window.render(t) and
 * window.__ready (fonts loaded, build() done, frame 0 painted). Optional:
 * window.POSTER_T (the poster frame) and window.CHAPTERS (chapters.json).
 * brand: overrides for BRAND (brand.js), applied before the fonts load.
 */
export function boot({ dur, build, render, posterT, chapters, brand, fonts }) {
  setBrand(brand);
  fonts ??= fontsFor(BRAND);
  window.DUR = dur;
  window.render = render;
  if (posterT !== undefined) window.POSTER_T = posterT;
  window.__ready = (async () => {
    await Promise.all(fonts.map(f => document.fonts.load(f, SAMPLE)));
    await document.fonts.ready;
    await build(); render(0);   // build may be async (a page that fetches its cues)
    if (chapters) window.CHAPTERS = typeof chapters === 'function' ? chapters() : chapters;
    return true;
  })();
}
