/* The end card (the wordmark with corners, the tagline, the URL) with the deep
   ground that spreads out from a point (usually the book), and the reel framing
   helper. The tagline and the URL come from BRAND (brand.js) unless you pass them. */
import { E, P, clamp, lerp, mk, op, spring, tf, vnoise } from './core.js';
import { BARS, BRAND, setBar, wordmark } from './brand.js';

/**
 * endCard(st, { w, cx, cy, tagline, url }) builds the deep ground (inside #vis,
 * so the book stays above it) and the mark, tagline and URL (above everything).
 * render(t, { a, from, frame }): the deep ground spreads from `from` (a point in
 * #vis, usually book().centre) at a. The card is on at a + .65: the bars dance,
 * the tagline arrives word by word, the bars settle, the URL lands. With ?loop
 * the card fades back to the plain ground at a + 4.55, so the film loops.
 * pace < 1 plays it all faster (a short cut): the card then needs END_HOLD * pace seconds.
 */
export function endCard(st, { w = st.reel ? 760 : 700, cx = st.W / 2, cy = st.reel ? 860 : 470, tagTop = st.reel ? 1000 : 640, urlTop = st.reel ? 1100 : 735, tagline = BRAND.tagline, url = BRAND.url.toUpperCase() } = {}) {
  const bg = mk('div', 'endbg', '', st.vis);
  const end = mk('div', 'endcard', '', st.el);
  const mark = wordmark({ ink: 'var(--on-deep)', accent: 'var(--accent2)', corners: true, width: w });
  const box = mk('div', 'abs', '', end); box.style.left = (cx - w / 2) + 'px'; box.style.top = (cy - mark.h / 2).toFixed(2) + 'px'; box.appendChild(mark.svg);
  const tag = mk('div', 'endtag', tagline.split(' ').map(x => `<span>${x}</span>`).join(' '), end); tag.style.top = tagTop + 'px';
  const words = [...tag.children];
  const u = mk('div', 'endurl', url, end); u.style.top = urlTop + 'px';
  return {
    /** Where the book's cover mark must land (screen coordinates). */
    mark: { cx, cy, w },
    render(t, { a, from = { x: st.W / 2, y: st.H / 2 }, frame, pace = 1 }) {
      t = a + (t - a) / pace;
      const F = frame ?? { cx: 0, cy: 0, X: 0, Y: 0, s: 1 };
      // the ground covers the screen, expressed in #vis coordinates
      bg.style.right = bg.style.bottom = 'auto';
      bg.style.left = (F.cx - F.X / F.s).toFixed(1) + 'px'; bg.style.top = (F.cy - F.Y / F.s).toFixed(1) + 'px';
      bg.style.width = (st.W / F.s).toFixed(1) + 'px'; bg.style.height = (st.H / F.s).toFixed(1) + 'px';
      bg.style.backgroundSize = '100% 100%'; bg.style.backgroundImage = `radial-gradient(${(1300 / F.s).toFixed(1)}px ${(800 / F.s).toFixed(1)}px at 50% 44%, var(--deep-hi) 0%, var(--deep) 58%, var(--deep-lo) 100%)`;
      const wp = P(t, a, .85, E.in2);
      if (t < a) op(bg, 0);
      else { op(bg, 1); const ox = from.x - (F.cx - F.X / F.s), oy = from.y - (F.cy - F.Y / F.s); bg.style.clipPath = wp >= 1 ? 'none' : `circle(${lerp(140, st.reel ? 1000 : 1500, wp).toFixed(1)}px at ${ox.toFixed(1)}px ${oy.toFixed(1)}px)`; }
      const on = a + .65;
      op(end, P(t, on, .2, E.lin));
      if (t < on) return;
      const rec = P(t, a + 1.15, .3) * (1 - P(t, a + 3.35, .25));
      const settle = t >= a + 3.35 ? spring(t, a + 3.35, 200, 11) : 0;
      mark.bars.forEach((b, i) => {
        const base = BARS[i].h, act = 0.45 + 1.05 * vnoise(t * 6.5 + i * 4.1) * (0.7 + 0.3 * Math.sin(t * 11 + i * 2));
        let h = lerp(base, base * act, rec);
        if (t >= a + 3.35) h = base * (1 + (1 - settle) * .6);
        setBar(b, Math.max(2, h));
      });
      words.forEach((wd, i) => { const p = P(t, a + 1.55 + i * .15, .7, E.out3); tf(wd, { y: (1 - p) * 14, o: p, blur: (1 - p) * 6 }); });
      const up = P(t, a + 3.6, .7); tf(u, { y: (1 - up) * 10, o: up });
      const lf = st.loop ? 1 - P(t, a + 4.55, .5, E.io2) : 1;
      mark.svg.style.opacity = lf.toFixed(3); tag.style.opacity = lf.toFixed(3); u.style.opacity = (up * lf).toFixed(3);
      end.style.transform = `scale(${(1 + P(t, a + 1.05, 4.05, E.lin) * .025).toFixed(4)})`;
    },
  };
}

/** How long the end card needs after its ground starts, loop fade included (a + this = the film's end). */
export const END_HOLD = 5.1;

/**
 * Reel framing (?reel): each scene is framed separately. shots: { name: { cx, cy,
 * X, Y, s } } puts landscape point (cx, cy) at screen (X, Y) at scale s; cuts:
 * [[t, d, from, to]] eases between them. In landscape everything is identity.
 */
export function reelFramer(st, shots, cuts) {
  const first = shots[cuts[0]?.[2]] ?? Object.values(shots)[0];
  const at = t => {
    if (!st.reel) return null;
    let cur = first;
    for (const [a, d, f, to] of cuts) { if (t < a) break; const p = E.io3(clamp((t - a) / d)); const A = shots[f], B = shots[to]; cur = {}; for (const k in A) cur[k] = lerp(A[k], B[k], p); }
    return cur;
  };
  return {
    at,
    apply(t) { const c = at(t); if (!c) return; st.vis.style.transform = `translate(${(c.X - c.cx * c.s).toFixed(2)}px,${(c.Y - c.cy * c.s).toFixed(2)}px) scale(${c.s.toFixed(4)})`; },
    /** A point in #vis coordinates, on screen at t. */
    toScreen(p, t) { const c = at(t); return c ? { x: c.X + (p.x - c.cx) * c.s, y: c.Y + (p.y - c.cy) * c.s } : p; },
  };
}
