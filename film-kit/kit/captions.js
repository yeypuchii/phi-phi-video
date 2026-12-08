/* Chrome and captions: the eyebrow / headline / body caption block (one italic
   accent word in the headline, as <em>), the wordmark at the top left, the step
   progress row, the place-and-local-time stamp, and burned-in narration captions. */
import { E, P, mk, op, rectOf, tf } from './core.js';
import { ICON, wordmark } from './brand.js';

/**
 * Caption blocks, one per beat: { n, eb, h, s, a, b } shows from a to b.
 * n + eb make the eyebrow ("STEP 01 · CREATE A PROJECT"); pass ebText for
 * any other eyebrow. Landscape: left third, centred on y. Reel: at the top.
 */
export function captions(st, caps, { centerY = 528, top = 250 } = {}) {
  const root = mk('div', 'caps', '', st.el);
  const items = caps.map(c => {
    const eb = c.ebText ?? `Step ${c.n} · ${c.eb}`;
    const d = mk('div', 'cap', `<div class="eb"><i></i>${eb}</div><div class="h">${c.h}</div>${c.s ? `<div class="s">${c.s}</div>` : ''}`, root);
    return { el: d, parts: [...d.children], c };
  });
  items.forEach(k => { const h = k.el.offsetHeight; k.el.style.top = (st.reel ? top : centerY - h / 2) + 'px'; k.el.style.opacity = 1; k.parts.forEach(p => op(p, 0)); });
  return {
    items,
    render(t) {
      items.forEach(k => {
        const { a, b } = k.c, out = P(t, b, .32, E.in2);
        k.parts.forEach((el, j) => { const p = P(t, a + j * .09, .75, E.out4); tf(el, { y: (1 - p) * (16 + j * 6) - out * 14, o: p * (1 - out), blur: (1 - p) * 5 }); });
      });
    },
  };
}

/**
 * The wordmark (brand.js), top left (centred at the top in a reel). Its letters fade
 * in at `inAt` and its bars appear at `barsAt`, the moment the hook's bars land
 * on them; everything leaves at `outAt`. bars() gives the rects the hook flies to.
 */
export function brandMark(st, { x = 150, y = 74, height = st.reel ? 38 : 32 } = {}) {
  const box = mk('div', 'wm', '', st.el);
  const wm = wordmark({ height });
  box.appendChild(wm.svg);
  if (st.reel) { box.style.left = ((st.W - wm.w) / 2).toFixed(1) + 'px'; box.style.top = '150px'; } else { box.style.left = x + 'px'; box.style.top = y + 'px'; }
  return {
    el: box, wm,
    bars: () => wm.bars.map(b => rectOf(b)),
    render(t, { inAt, barsAt, outAt = Infinity }) {
      const off = 1 - P(t, outAt, .4, E.in2);
      op(box, 1);
      wm.gL.style.opacity = (P(t, inAt, .5) * off).toFixed(3);
      wm.gB.style.opacity = ((t >= barsAt ? 1 : 0) * off).toFixed(3);
    },
  };
}

/** The step progress row (01 to 0N with accent ticks), from the captions with rail !== false. */
export function stepRail(st, caps, { x = 150, y = 968 } = {}) {
  const rail = mk('div', 'rail', '', st.el); rail.style.left = x + 'px'; rail.style.top = y + 'px';
  const R = caps.filter(c => c.rail !== false);
  const nums = [], segs = [];
  R.forEach((c, i) => { nums.push(mk('span', 'n', c.n, rail)); if (i < R.length - 1) segs.push(mk('span', 'seg', '<b></b>', rail).firstChild); });
  return {
    el: rail,
    render(t, { inAt, outAt = Infinity }) {
      op(rail, P(t, inAt, .5) * (1 - P(t, outAt, .4, E.in2)));
      let act = -1; R.forEach((c, i) => { if (t >= c.a - .1) act = i; });
      nums.forEach((n, i) => { n.style.color = i === act ? 'var(--accent)' : i < act ? 'var(--deep)' : 'var(--mute)'; });
      segs.forEach((b, i) => { b.style.width = (100 * P(t, R[i + 1].a - .5, .6, E.io3)) + '%'; });
    },
  };
}

/** Place and local time under a device ("Lisbon · 07:32"). setTime() moves the clock. */
export function placeStamp(parent, { x, y, place, time, width, center = false }) {
  const el = mk('div', 'place', `${ICON.pinS}<b>${place}</b> · <span>${time}</span>`, parent);
  el.style.left = x + 'px'; el.style.top = y + 'px';
  if (width) el.style.width = width + 'px';
  if (center) el.style.justifyContent = 'center';
  const clock = el.querySelector('span');
  return { el, setTime: s => { clock.textContent = s; }, render: o => op(el, o) };
}

/**
 * Burned-in captions that follow the narration: cues [{ a, b, words: [{ w, a }] }]
 * (from align.ts), or [{ a, b, text }] for a line with no word timings. Words
 * already said are full ink; the rest wait at 38%. Large type, script fonts first.
 */
export function subtitles(parent, cues, { bottom = 380, size, dark = false, width } = {}) {
  const el = mk('div', 'sub' + (dark ? ' dark' : ''), '', parent);
  el.style.bottom = bottom + 'px';
  if (width) { el.style.left = '50%'; el.style.right = 'auto'; el.style.width = width + 'px'; el.style.marginLeft = (-width / 2) + 'px'; }
  const lines = cues.map(c => {
    const ln = mk('div', 'ln', '', el); if (size) ln.style.fontSize = size + 'px';
    const words = (c.words ?? [{ w: c.text, a: c.a }]).map(({ w, a }) => ({ el: mk('span', 'w', w + ' ', ln), a }));
    ln.style.display = 'none';
    return { ln, words, c };
  });
  return {
    el,
    render(t) {
      let shown = 0;
      lines.forEach(({ ln, words, c }) => {
        const on = t >= c.a && t < c.b;
        ln.style.display = on ? '' : 'none';
        if (on) { shown = Math.min(P(t, c.a, .25, E.lin), 1 - P(t, c.b - .2, .2, E.lin)); words.forEach(w => w.el.classList.toggle('on', t >= w.a)); }
      });
      tf(el, { y: (1 - shown) * 6, o: shown });
    },
  };
}

