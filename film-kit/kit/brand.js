/* The brand of a film: its name, tagline, URL, fonts and colours, and the
   placeholder wordmark (a five-bar mark and the name in type).

   To change the brand of one film, call setBrand() before boot(), or pass
   boot({ brand }). setBrand() writes the colours and the fonts as CSS custom
   properties on :root, so kit.css and every primitive follow them. To change the
   default brand of every film, edit BRAND below and the :root block of kit.css.
   To draw your own logo, replace wordmark() and keep its return shape
   ({ svg, gL, gB, gC, bars, w, h }): the hook, the end card and the book use it. */

export const BRAND = {
  name: 'phi-phi',
  tagline: 'Made frame by frame.',
  url: 'example.com',
  fonts: { sans: 'Inter', display: 'Fraunces' },
  colors: {
    paper: '#F4F3EF', paperHi: '#FFFFFF', paperLo: '#E6E4DD', surface: '#FFFFFF', line: '#DCDAD3',
    ink: '#17181C', ink2: '#4A4D55', mute: '#8A8D95',
    deep: '#16181D', deepHi: '#262A33', deepLo: '#0C0D10', onDeep: '#F4F3EF',
    accent: '#E4572E', accent2: '#F28C5B',
    chatBg: '#E9ECF0', chatIn: '#FFFFFF', chatOut: '#DCE7FF', chatBar: '#F6F7F9', chatAction: '#2F6FEB', tick: '#2F6FEB', link: '#2F6FEB',
  },
};

/** colors.deepHi becomes --deep-hi. */
const cssName = k => '--' + k.replace(/[A-Z]/g, c => '-' + c.toLowerCase());

/** Merge `over` into BRAND (colors and fonts key by key) and write the CSS custom properties. */
export function setBrand(over = {}) {
  const { colors, fonts, ...rest } = over;
  Object.assign(BRAND, rest);
  if (colors) Object.assign(BRAND.colors, colors);
  if (fonts) Object.assign(BRAND.fonts, fonts);
  const root = document.documentElement.style;
  for (const [k, v] of Object.entries(BRAND.colors)) root.setProperty(cssName(k), v);
  root.setProperty('--font-sans', `'${BRAND.fonts.sans}'`);
  root.setProperty('--font-display', `'${BRAND.fonts.display}'`);
  return BRAND;
}

/* ---------------- the placeholder wordmark ----------------
   Units of the viewBox: the name is set at FS on the baseline BL, after five
   rounded bars centred on BCY. The box runs from LX0 to the end of the name,
   and from LY0 to LY1 (ascenders to descenders). */
export const FS = 80, BL = 96, TX = 74;
export const BARS = [{ x: 0, h: 20 }, { x: 12, h: 38 }, { x: 24, h: 56 }, { x: 36, h: 38 }, { x: 48, h: 20 }];
export const BW = 7, BCY = 74, LX0 = 0, LY0 = 32, LY1 = 116;
export const NS = 'http://www.w3.org/2000/svg';
export function setBar(r, h) { r.setAttribute('y', (BCY - h / 2).toFixed(3)); r.setAttribute('height', h.toFixed(3)); }

let measureCtx;
/** The advance width of the name in viewBox units (the font must be loaded: boot() loads it before build()). */
export function nameWidth(name = BRAND.name, font = BRAND.fonts.sans) {
  measureCtx ??= document.createElement('canvas').getContext('2d');
  measureCtx.font = `700 ${FS}px '${font}'`;
  return measureCtx.measureText(name).width;
}

/**
 * The wordmark as an SVG: gL holds the name, gB the five bars (bars: their
 * rects), gC the two corner brackets when corners is true. Give height, or
 * width (the height follows). ink and accent take any CSS colour, var() too.
 */
export function wordmark({ ink = 'var(--deep)', accent = 'var(--accent)', corners = false, height = 30, width, ct = 6, cn = 22, px = 24, py = 16, name = BRAND.name } = {}) {
  const tw = nameWidth(name), LX1 = TX + tw;
  const vb = corners ? [LX0 - px, LY0 - py, (LX1 + px) - (LX0 - px), (LY1 + py) - (LY0 - py)] : [LX0, LY0, LX1 - LX0, LY1 - LY0];
  if (width) height = width * vb[3] / vb[2];
  const w = height * vb[2] / vb[3];
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', vb.map(v => v.toFixed(3)).join(' '));
  svg.setAttribute('width', w.toFixed(3)); svg.setAttribute('height', height.toFixed(3));
  svg.style.display = 'block'; svg.style.overflow = 'visible';
  const gL = document.createElementNS(NS, 'g');
  const text = document.createElementNS(NS, 'text');
  text.setAttribute('x', TX); text.setAttribute('y', BL);
  text.setAttribute('textLength', tw.toFixed(3)); text.setAttribute('lengthAdjust', 'spacingAndGlyphs');
  text.setAttribute('style', `fill:${ink};font:700 ${FS}px '${BRAND.fonts.sans}';font-kerning:normal`);
  text.textContent = name;
  gL.appendChild(text);
  const gB = document.createElementNS(NS, 'g');
  const bars = BARS.map(b => { const r = document.createElementNS(NS, 'rect'); r.setAttribute('x', b.x); r.setAttribute('width', BW); r.setAttribute('rx', BW / 2); r.setAttribute('style', `fill:${accent}`); setBar(r, b.h); gB.appendChild(r); return r; });
  svg.appendChild(gL); svg.appendChild(gB);
  let gC = null;
  if (corners) {
    const L = LX0 - px, T = LY0 - py, R = LX1 + px, B = LY1 + py;
    const c = (x, y, sx, sy) => `M${x.toFixed(3)} ${y.toFixed(3)}h${sx * cn}v${sy * ct}h${-sx * (cn - ct)}v${sy * (cn - ct)}h${-sx * ct}z`;
    gC = document.createElementNS(NS, 'path'); gC.setAttribute('style', `fill:${accent}`); gC.setAttribute('d', c(L, T, 1, 1) + c(R, B, -1, -1)); svg.appendChild(gC);
  }
  return { svg, gL, gB, gC, bars, w, h: height };
}

/** The five bars alone, in a size x size square (an avatar, a voice-note icon). */
export function noteIcon(size, color = 'var(--accent2)') {
  let h = `<svg width="${size}" height="${size}" viewBox="0 0 34 34">`;
  BARS.forEach((b, i) => { const x = 3.7 + i * 6; const hh = b.h * 0.42; h += `<rect x="${x}" y="${(17 - hh / 2).toFixed(2)}" width="3.6" height="${hh.toFixed(2)}" rx="1.8" style="fill:${color}"/>`; });
  return h + '</svg>';
}

const A = 'style="stroke:var(--accent)"';
export const ICON = {
  person: `<svg width="16" height="16" viewBox="0 0 16 16"><circle cx="8" cy="5.2" r="3" fill="none" ${A} stroke-width="1.6"/><path d="M2.5 14.2c.6-3 2.8-4.6 5.5-4.6s4.9 1.6 5.5 4.6" fill="none" ${A} stroke-width="1.6" stroke-linecap="round"/></svg>`,
  pin: `<svg width="16" height="16" viewBox="0 0 16 16"><path d="M8 14.6s4.6-4.3 4.6-8A4.6 4.6 0 0 0 3.4 6.6c0 3.7 4.6 8 4.6 8z" fill="none" ${A} stroke-width="1.6"/><circle cx="8" cy="6.5" r="1.7" style="fill:var(--accent)"/></svg>`,
  cal: `<svg width="16" height="16" viewBox="0 0 16 16"><rect x="2.2" y="3.2" width="11.6" height="10.6" rx="2" fill="none" ${A} stroke-width="1.6"/><path d="M2.5 6.8h11M5.4 1.8v2.6M10.6 1.8v2.6" ${A} stroke-width="1.6" stroke-linecap="round"/></svg>`,
  arrow: '<svg width="22" height="14" viewBox="0 0 22 14"><path d="M1 7h19M14 1.5 20 7l-6 5.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  mic: (c = '#fff', s = 20) => `<svg width="${s}" height="${s}" viewBox="0 0 20 20"><rect x="7" y="2" width="6" height="10.5" rx="3" style="fill:${c}"/><path d="M4.5 9.5a5.5 5.5 0 0 0 11 0M10 15v3" fill="none" style="stroke:${c}" stroke-width="1.8" stroke-linecap="round"/></svg>`,
  check: '<svg width="12" height="12" viewBox="0 0 12 12"><path d="M2.5 6.3 5 8.6 9.6 3.6" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  pinS: '<svg width="14" height="16" viewBox="0 0 14 16"><path d="M7 15s5-4.6 5-8.6A5 5 0 0 0 2 6.4C2 10.4 7 15 7 15z" style="fill:var(--accent)"/><circle cx="7" cy="6.4" r="1.9" style="fill:var(--paper)"/></svg>',
};
