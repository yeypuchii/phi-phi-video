/* Motion: a camera pan across a world wider than the frame, a voice note that
   travels in an arc between two devices, words that float up out of a point,
   and the warm sun glow that shows time passing. */
import { E, P, lerp, mk, spring, tf, vnoise } from './core.js';

/**
 * The camera: a world layer wider than the frame (for example a browser card at
 * the left and a phone off to the right) that pans by dx from a over d seconds.
 * Lay both devices out in world coordinates.
 */
export function camera(parent, { w = 4000, h = 1080, z = 10 } = {}) {
  const el = mk('div', 'abs', '', parent); el.style.width = w + 'px'; el.style.height = h + 'px'; el.style.zIndex = z;
  return {
    el,
    render(t, { a, d = 1.5, dx }) { const x = dx * P(t, a, d, E.io3); el.style.transform = `translate3d(${(-x).toFixed(2)}px,0,0)`; return x; },
  };
}

/**
 * The travelling voice note: it springs out at `emergeAt`, flies a quadratic arc
 * from `from` to `to` (control point `ctrl`, default high above the midpoint),
 * leaves a dotted accent trail, and lands at `landAt`.
 */
export function voiceNote(parent, { w = 4000, h = 1080 } = {}) {
  const svg = mk('div', 'abs', `<svg class="arc" width="${w}" height="${h}"><path d="" fill="none" style="stroke:var(--accent)" stroke-width="2.5" stroke-linecap="round" stroke-dasharray="0.1 12" opacity="0"/></svg>`, parent);
  const path = svg.querySelector('path');
  const hs = [10, 22, 15, 22, 11];
  const el = mk('div', 'vnote', `<div class="pill">${hs.map(x => `<i style="height:${x}px"></i>`).join('')}</div>`, parent);
  const bars = [...el.querySelectorAll('i')];
  return {
    el,
    render(t, { from, to, ctrl, emergeAt, flyAt = emergeAt + .17, flyDur = 1.62, landAt = flyAt + flyDur - .04, trailOut = landAt + .3 }) {
      const C = ctrl ?? { x: (from.x + to.x) / 2, y: -60 };
      const emerge = spring(t, emergeAt, 200, 15), u = P(t, flyAt, flyDur, E.io3);
      const bx = (1 - u) * (1 - u) * from.x + 2 * (1 - u) * u * C.x + u * u * to.x, by = (1 - u) * (1 - u) * from.y + 2 * (1 - u) * u * C.y + u * u * to.y;
      const land = P(t, landAt, .16, E.in2);
      tf(el, { x: bx - 46, y: by - 24, s: emerge * lerp(1, 1.12, Math.sin(Math.PI * u)) * (1 - land * .6), o: (t >= emergeAt && t < landAt + .2) ? (1 - land) : 0 });
      bars.forEach((b, i) => { b.style.height = (hs[i] * (0.55 + 0.6 * vnoise(t * 7 + i * 5))).toFixed(1) + 'px'; });
      if (u > 0 && t < trailOut + 1.5) {
        const p1x = lerp(from.x, C.x, u), p1y = lerp(from.y, C.y, u);
        path.setAttribute('d', `M${from.x.toFixed(1)} ${from.y.toFixed(1)} Q${p1x.toFixed(1)} ${p1y.toFixed(1)} ${bx.toFixed(1)} ${by.toFixed(1)}`);
        path.setAttribute('opacity', (0.75 * (1 - P(t, trailOut, .9))).toFixed(3));
      } else path.setAttribute('opacity', 0);
    },
  };
}

/**
 * Words that lift out of a point (a phone's mic) and drift up:
 * words [{ text, x, y, at, accent }] land at (x, y) and all leave at `outAt`.
 */
export function floatWords(parent, words) {
  const items = words.map(w => ({ ...w, el: mk('div', 'fword' + (w.accent ? ' g' : ''), w.text, parent) }));
  return {
    render(t, { from, outAt }) {
      items.forEach(w => {
        const p = P(t, w.at, 1.1, E.out3), drift = Math.max(0, t - w.at), out = P(t, outAt, .6, E.in2);
        const x = lerp(from.x - 60, w.x, p), y = lerp(from.y - 160, w.y, p) - drift * 9;
        tf(w.el, { x, y, s: lerp(.55, 1, p), o: Math.min(1, p * 1.8) * (1 - out) * (t >= w.at ? 1 : 0), blur: (1 - p) * 6 + out * 4 });
      });
    },
  };
}

/**
 * The sun glow that shows time passing: it rises into view at `a`, arcs down
 * over `d` seconds and warms from yellow to evening orange, and fades at `outAt`.
 * Pair it with paperGround's setDusk for the evening wash.
 */
export function sunGlow(parent, { x, y0 = 210, y1 = 700, size = 520 } = {}) {
  const el = mk('div', 'sun', '', parent); el.style.width = el.style.height = size + 'px';
  return {
    el,
    render(t, { a, d = 5.8, outAt }) {
      const sp = P(t, a, d, E.io2);
      tf(el, { x: x + sp * 40, y: lerp(y0, y1, sp) - size / 2, o: P(t, a, .8) * (1 - P(t, outAt, 1.2)) * .9 });
      el.style.background = `radial-gradient(circle at 50% 50%, ${sp < .5 ? '#F6C66B' : '#F2A65A'} 0%, ${sp < .5 ? '#F2B35C' : '#EC8F5A'} 52%, rgba(236,143,90,0) 71%)`;
      return sp;
    },
  };
}

/** The dusk wash for a sunGlow beat, 0..1 (feed paperGround().setDusk). */
export const duskAt = (t, a, outAt) => P(t, a + .1, 1.6, E.io2) * (1 - P(t, outAt, 1.6, E.io2));
