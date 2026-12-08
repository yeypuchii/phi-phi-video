/* The web side: a browser card with form pieces, typed text with a blinking
   caret, and the cursor with its click rings. For a product film, copy the text
   on these screens from the product and give each line a claims.md row. */
import { E, P, clamp, lerp, mk, op, rectOf, spring, tf } from './core.js';
import { ICON } from './brand.js';

/** A browser window: traffic lights, a URL pill, and a body you fill. */
export function browserCard(parent, { x = 925, y = 250, w = 880, h = 580, url = 'example.com / app' } = {}) {
  const el = mk('div', 'card', `<div class="chrome"><i></i><i></i><i></i><div class="url">${url}</div></div><div class="body"></div>`, parent);
  el.style.left = x + 'px'; el.style.top = y + 'px'; el.style.width = w + 'px'; el.style.height = h + 'px';
  return {
    el, body: el.querySelector('.body'),
    /** The entrance: rise 60 px and settle from 96.5%. At `fadeAt` it shrinks to 94% and fades. */
    render(t, { inAt, fadeAt = Infinity }) {
      const pin = P(t, inAt, .9, E.out4), fade = P(t, fadeAt, .75, E.io2);
      tf(el, { y: (1 - pin) * 60, s: lerp(.965, 1, pin) * lerp(1, .94, fade), o: pin * (1 - fade) });
      return pin * (1 - fade);
    },
  };
}

/** Eyebrow + title at the top of a card body. */
export const cardHead = (body, { eyebrow, title }) => mk('div', '', `<div class="ceb">${eyebrow}</div><div class="ctitle">${title}</div>`, body);

/** A labelled text field. type(t, text, start, perChar) types into it with a caret. */
export function field(parent, { label, width, flex }) {
  const wrap = mk('div', '', `<label>${label}</label><div class="field"><span></span><span class="caret"></span></div>`, parent);
  if (width) wrap.style.width = width + 'px';
  if (flex) wrap.style.flex = '1';
  const box = wrap.querySelector('.field'), text = box.firstChild, caret = box.lastChild;
  return {
    wrap, box,
    /** Typed from `start` at `perChar` seconds a character; focused (with caret) from focusAt to blurAt. */
    render(t, { value, start, perChar = .1, focusAt = start - .1, blurAt = Infinity }) {
      const n = clamp(Math.floor((t - start) / perChar) + 1, 0, value.length);
      text.textContent = value.slice(0, n);
      const on = t >= focusAt && t < blurAt, typedAt = start + value.length * perChar;
      box.classList.toggle('on', on);
      caret.style.opacity = on ? (t < typedAt ? 1 : (Math.floor((t - typedAt) * 2.4) % 2 === 0 ? 1 : 0)) : 0;
    },
  };
}

/** A row of choice chips ([{ label, font }]); pick(t, i, at) selects one with a spring. */
export function chips(parent, items, { label } = {}) {
  const wrap = mk('div', '', label ? `<label>${label}</label>` : '', parent);
  const row = mk('div', 'chips', '', wrap);
  const els = items.map(({ label: l, font }) => mk('div', 'chip', `<span class="ck">${ICON.check}</span><span${font ? ` style="font-family:'${font}'"` : ''}>${l}</span>`, row));
  return {
    wrap, els,
    render(t, { pick, at }) {
      els.forEach((c, i) => {
        const on = i === pick && t >= at;
        c.classList.toggle('on', on);
        c.firstChild.style.transform = on ? `scale(${spring(t, at, 260, 18).toFixed(3)})` : '';
        c.style.transform = on ? `scale(${(1 + 0.06 * Math.sin(Math.PI * clamp((t - at) / .25))).toFixed(3)})` : 'none';
      });
    },
  };
}

/** The pill button in the deep colour. render(t, { at }) presses it: it dips 5%. */
export function pillButton(parent, { label, arrow = true }) {
  const el = mk('div', 'btn', `<span>${label}</span>${arrow ? ICON.arrow : ''}`, parent);
  return { el, render(t, { at }) { const bp = t >= at && t < at + .3 ? Math.sin(Math.PI * (t - at) / .3) : 0; el.style.transform = `scale(${(1 - .05 * bp).toFixed(3)})`; } };
}

/** A confirmation line under the form (an accent tick and the product's own words). */
export function confirmNote(parent, { html }) {
  const el = mk('div', 'note', `<span class="ok">${ICON.check}</span><span>${html}</span>`, parent);
  return { el, render(t, { at }) { const p = P(t, at, .5, E.out3); tf(el, { y: (1 - p) * 8, o: p }); } };
}

/**
 * The cursor and its click rings. path: [[a, b, from, to]] moves (eased, with a
 * gentle bend); clicks: [t...] press and ring. Points are page coordinates, so
 * measure targets with at(el) during build.
 */
export function cursor(parent, { clicks = [] } = {}) {
  const svg = '<svg class="cursor" width="34" height="44" viewBox="0 0 34 44"><path d="M3 2 L3 34 L11 26.5 L16.5 39.5 L22 37 L16.6 24.4 L27.5 24.4 Z" style="fill:var(--deep);stroke:var(--surface)" stroke-width="2.4" stroke-linejoin="round"/></svg>';
  const holder = mk('div', 'abs', svg, parent);
  const el = holder.firstChild; el.style.transformOrigin = '3px 2px';
  const rings = clicks.map(() => mk('div', 'clickring', '', holder));
  return {
    el,
    at: (target, dx = 0, dy = 0) => { const r = rectOf(target); return { x: r.cx + dx, y: r.cy + dy }; },
    render(t, { path, inAt, outAt }) {
      let pos = null;
      for (const [a, b, f, to] of path) {
        if (t < a) { if (!pos) pos = f; break; }
        if (t <= b) { const p = E.io3((t - a) / (b - a)); const dx = to.x - f.x, dy = to.y - f.y, len = Math.hypot(dx, dy) || 1; const bend = Math.sin(Math.PI * p) * len * .12; pos = { x: lerp(f.x, to.x, p) - dy / len * bend, y: lerp(f.y, to.y, p) + dx / len * bend }; break; }
        pos = to;
      }
      let press = 0;
      clicks.forEach((c, i) => {
        if (t >= c && t < c + .16) press = Math.sin(Math.PI * (t - c) / .16);
        const rg = rings[i], q = clamp((t - c) / .45);
        rg.style.left = pos.x + 'px'; rg.style.top = pos.y + 'px';
        rg.style.opacity = (t >= c && q < 1) ? ((1 - q) * .9).toFixed(3) : 0; rg.style.transform = `scale(${(.3 + q * 1.1).toFixed(3)})`;
      });
      tf(el, { x: pos.x - 3, y: pos.y - 2, s: 1 - press * .12, o: P(t, inAt, .25) * (1 - P(t, outAt, .3)) });
    },
    hide: () => { op(el, 0); rings.forEach(r => op(r, 0)); },
  };
}
