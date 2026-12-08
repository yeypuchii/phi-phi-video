/* Grounds and cards: the paper ground (with its grain and the dusk wash), the
   deep hook card whose five accent bars fly into the wordmark, and a plain deep
   card for a stat or a chapter break. */
import { E, P, clamp, lerp, mk, rng, tf, vnoise } from './core.js';
import { BARS } from './brand.js';

/** Paper ground: a radial paper gradient, a dusk wash (setDusk 0..1) and seeded grain on top. */
export function paperGround(st) {
  const bg = mk('div', 'bg', '', st.el);
  const dusk = mk('div', 'dusk', '', st.el);
  st.el.insertBefore(dusk, st.vis); st.el.insertBefore(bg, dusk);
  const g = mk('canvas', 'grain', '', st.el); g.width = st.W; g.height = st.H;
  const gx = g.getContext('2d'), id = gx.createImageData(st.W, st.H), R = rng(7);
  for (let i = 0; i < id.data.length; i += 4) { const v = 150 + R() * 105; id.data[i] = id.data[i + 1] = id.data[i + 2] = v; id.data[i + 3] = 255; }
  gx.putImageData(id, 0, 0);
  return { bg, dusk, grain: g, setDusk: v => { dusk.style.opacity = (0.42 * clamp(v)).toFixed(3); } };
}

/**
 * The hook: lines rise in one by one, the five accent bars breathe above them,
 * then the card closes to a disc around the bars and the bars fly to `flyTo()`
 * (the rects of the wordmark's bars) and land. Times are absolute seconds.
 *   lines: [{ html, top, cls }]  html can hold one <em>accent</em> word; cls 'g' sets a line in the accent
 *   at:    the entrance of each line; out: when the lines leave (the collapse follows)
 */
export function hookCard(st, { lines, at, out, cx = st.W / 2, cy = st.reel ? 690 : 370, flyTo }) {
  const hook = mk('div', 'hook', '', st.el);
  const bars = mk('div', 'hbars', '', st.el);
  const spans = lines.map(({ html, top, cls = '' }) => { const d = mk('div', 'line ' + cls, `<span>${html}</span>`, hook); d.style.top = top + 'px'; return d.firstChild; });
  const tallest = Math.max(...BARS.map(b => b.h));
  const base = BARS.map(b => 136 * b.h / tallest);
  const hb = base.map(() => mk('div', 'hbar', '', bars));
  const T = { collapse: out + .1, zero: out + .85, land: out + 1.69, gone: out + 1.75 };
  let targets = null;
  return {
    el: hook, T,
    render(t) {
      if (t > T.gone) { hook.style.display = 'none'; bars.style.display = 'none'; return; }
      hook.style.display = ''; bars.style.display = '';
      spans.forEach((sp, i) => {
        const p = P(t, at[i], .9, E.out5), o = P(t, out + i * .05, .4, E.in2);
        tf(sp, { y: (1 - p) * 96 - o * 30, o: Math.min(1, p * 1.6) * (1 - o) });
      });
      const cp = P(t, T.collapse, .55, E.io3), cz = P(t, T.zero, .24, E.in2);
      const R = cz > 0 ? lerp(118, 0, cz) : lerp(2300, 118, cp);
      hook.style.clipPath = cp > 0 ? `circle(${R.toFixed(1)}px at ${cx}px ${cy}px)` : 'none';
      const fly = flyTo ? P(t, T.zero, .84, E.io3) : 0, calm = P(t, out - .25, .6, E.io2), intro = P(t, 0.05, .5, E.out3);
      const k = lerp(1, .56, cp);
      if (flyTo && !targets) targets = flyTo();
      hb.forEach((b, i) => {
        const act = 0.55 + 0.6 * vnoise(t * 5.2 + i * 3.7) * (0.6 + 0.4 * Math.sin(t * 9 + i));
        let h = base[i] * lerp(act, 1, calm) * intro * k, w = 32 * k;
        const bx = cx + (i - (hb.length - 1) / 2) * 50.13 * k, tr = targets ? targets[i] : { cx: bx, cy, w, h: 0 };
        const x = lerp(bx, tr.cx, fly), y = lerp(cy, tr.cy, fly) - Math.sin(Math.PI * fly) * 40;
        h = lerp(h, tr.h, fly); w = lerp(w, tr.w, fly);
        b.style.left = (x - w / 2).toFixed(2) + 'px'; b.style.top = (y - h / 2).toFixed(2) + 'px'; b.style.width = w.toFixed(2) + 'px'; b.style.height = Math.max(0, h).toFixed(2) + 'px';
        b.style.opacity = t >= T.land ? 0 : (flyTo ? 1 : 1 - cz);
        b.style.background = fly > .5 ? 'var(--accent)' : 'var(--accent2)';
      });
    },
  };
}

/** A deep card on its own (a stat card, a chapter break): a full-bleed deep ground that fades in and out. */
export function deepCard(parent, { z = 55 } = {}) {
  const el = mk('div', 'hook', '', parent); el.style.zIndex = z; el.style.opacity = 0;
  return { el, render(t, a, b, d = .5) { const o = P(t, a, d, E.io2) * (1 - P(t, b, d, E.io2)); el.style.display = o > 0 ? '' : 'none'; el.style.opacity = o.toFixed(3); } };
}
