/* The chat phone: a generic smartphone with a chat app. Bubbles (text, voice
   note with waveform and duration, a message with buttons), the recording bar
   with its mic, the "recording audio…" header, and chat scrolling that keeps the
   newest bubble in view. The look is generic on purpose: it is not the look of
   one real chat app. For a product film, copy the message text from the product. */
import { E, P, hash, lerp, mk, op, pop, rectOf, spring, vnoise, waveHTML } from './core.js';
import { BRAND, ICON, noteIcon } from './brand.js';

const STATUS_ICONS = `<span style="display:flex;gap:6px;align-items:center">
  <svg width="18" height="12" viewBox="0 0 18 12"><rect x="0" y="8" width="3" height="4" rx="1" fill="#111"/><rect x="5" y="5.5" width="3" height="6.5" rx="1" fill="#111"/><rect x="10" y="3" width="3" height="9" rx="1" fill="#111"/><rect x="15" y="0" width="3" height="12" rx="1" fill="#111"/></svg>
  <svg width="16" height="12" viewBox="0 0 16 12"><path d="M8 11.5 5.6 9a3.4 3.4 0 0 1 4.8 0zM3.4 6.8a6.5 6.5 0 0 1 9.2 0l-1.5 1.5a4.4 4.4 0 0 0-6.2 0zM1.2 4.6a9.6 9.6 0 0 1 13.6 0l-1.5 1.5a7.5 7.5 0 0 0-10.6 0z" fill="#111"/></svg>
  <svg width="27" height="13" viewBox="0 0 27 13"><rect x=".5" y=".5" width="22" height="12" rx="3.5" fill="none" stroke="#111" opacity=".4"/><rect x="2.5" y="2.5" width="16" height="8" rx="2" fill="#111"/><rect x="24" y="4.5" width="2" height="4" rx="1" fill="#111" opacity=".4"/></svg></span>`;
const BTN_ICON = {
  link: '<svg width="16" height="16" viewBox="0 0 16 16"><path d="M9 2.5h4.5V7M13.3 2.7 7.5 8.5M11.5 9.5v3a1 1 0 0 1-1 1h-7a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1h3" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  reply: '<svg width="16" height="16" viewBox="0 0 16 16"><path d="M6.5 3.5 2.5 7.5l4 4M3 7.5h6.5a4 4 0 0 1 4 4v1" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
};

/**
 * phone(parent, { x, y, contact, status, clock, avatar, date })
 * contact: the name in the header (default: BRAND.name). avatar: HTML for the
 * round avatar (default: the accent bars on the deep colour), or { src } for a
 * picture. Add bubbles in order, call done() once, then render(t, opts) every frame.
 */
export function phone(parent, { x = 1328, y = 115, contact = BRAND.name, status = 'online', clock = '11:02', avatar, date = 'Today' } = {}) {
  const ava = avatar?.src ? `<img src="${avatar.src}" alt="">` : (avatar ?? noteIcon(30));
  const el = mk('div', 'phone', `<div class="screen"><div class="status"><span class="clk">${clock}</span>${STATUS_ICONS}</div><div class="island"></div>
    <div class="chathead"><span class="back">‹</span><div class="ava">${ava}</div><div><div class="nm">${contact}</div><div class="st">${status}</div></div></div>
    <div class="chat"><div class="chatin"><div class="datechip">${date}</div></div></div>
    <div class="inbar"><div class="fld"><span>Message</span><div class="rec"><span class="rd"></span><span class="tm">0:00</span><div class="lw"></div></div></div><div class="micb">${ICON.mic('#fff', 21)}</div></div>
    <div class="homeind"></div></div>`, parent);
  el.style.left = x + 'px'; el.style.top = y + 'px';
  const q = s => el.querySelector(s);
  const chat = q('.chat'), chatIn = q('.chatin'), st = q('.st'), clk = q('.clk'), rec = q('.rec'), rtm = q('.tm'), micb = q('.micb');
  const lw = []; for (let i = 0; i < 64; i++) lw.push(mk('i', '', '', q('.lw')));
  const bubbles = [];
  let scrollEv = [], nextTop = 50;
  const ringsBox = mk('div', 'abs', '', parent); const rings = []; for (let i = 0; i < 4; i++) rings.push(mk('div', 'ring', '', ringsBox));
  let mic = null;

  const add = (b, gap) => {
    b.el.style.top = nextTop + 'px';
    nextTop = b.el.offsetTop + b.el.offsetHeight + (gap ?? 10);
    bubbles.push(b); return b;
  };
  const voiceIn = ({ dur, time, native, en, seed = 17, bars = 27, width = 322, at, play, heardAt, gap }) => {
    const e = mk('div', 'bub in', `<div class="vrow"><div class="vava">${noteIcon(30)}<div class="mic">${ICON.mic('#9AA3A8', 12)}</div></div><div class="pbox"><div class="play"></div><div class="pause"><i></i><i></i></div></div><div class="wave">${waveHTML(bars, seed)}<div class="dot"></div></div></div><div class="meta"><span>${dur}</span><span>${time}</span></div>${native || en ? `<div class="tr">${native ? `<div class="nat">${native}</div>` : ''}${en ? `<div class="en">${en}</div>` : ''}</div>` : ''}`, chatIn);
    e.style.width = width + 'px';
    return add({ kind: 'voiceIn', el: e, at, play, heardAt, bars: [...e.querySelectorAll('.wave i')], dot: e.querySelector('.dot'), wave: e.querySelector('.wave'), playI: e.querySelector('.play'), pause: e.querySelector('.pause'), mic: e.querySelector('.mic') }, gap);
  };
  const voiceOut = ({ dur, time, seed = 99, bars = 28, width = 300, initial = 'N', at, readAt, gap }) => {
    const e = mk('div', 'bub out', `<div class="vrow"><div class="play" style="margin-left:4px"></div><div class="wave">${waveHTML(bars, seed)}</div><div class="vava who">${initial}<div class="mic">${ICON.mic('var(--tick)', 12)}</div></div></div><div class="meta"><span>${dur}</span><span>${time}<span class="tk">✓✓</span></span></div>`, chatIn);
    e.style.width = width + 'px';
    return add({ kind: 'voiceOut', el: e, at, readAt, bars: [...e.querySelectorAll('.wave i')], tk: e.querySelector('.tk') }, gap);
  };
  const textIn = ({ text, time, native = false, width = 300, at, gap }) => {
    const e = mk('div', 'bub in', `<div class="txt${native ? ' nat' : ''}">${text}</div><div class="meta end"><span>${time}</span></div>`, chatIn);
    e.style.maxWidth = width + 'px';
    return add({ kind: 'textIn', el: e, at }, gap);
  };
  const textOut = ({ text, time, native = false, width = 280, at, readAt, gap }) => {
    const e = mk('div', 'bub out', `<div class="txt${native ? ' nat' : ''}">${text}</div><div class="meta end"><span>${time}<span class="tk">✓✓</span></span></div>`, chatIn);
    e.style.maxWidth = width + 'px';
    return add({ kind: 'textOut', el: e, at, readAt, tk: e.querySelector('.tk') }, gap);
  };
  /** A message with buttons (a bot or a business message): optional bold header, body, grey footer, then button rows. */
  const template = ({ header, body, footer, buttons = [], time, native = false, width = 322, at, tapAt, tap = 0, gap }) => {
    const e = mk('div', 'bub in tpl', `<div class="bd">${header ? `<div class="txt${native ? ' nat' : ''}"><b>${header}</b></div>` : ''}<div class="txt${native ? ' nat' : ''}">${body}</div>${footer ? `<div class="ft">${footer}</div>` : ''}</div><div class="meta end"><span>${time}</span></div>${buttons.map(bt => `<div class="tplbtn">${bt.icon ? BTN_ICON[bt.icon] : ''}<span${native ? ' class="dev"' : ''}>${bt.label}</span></div>`).join('')}`, chatIn);
    e.style.width = width + 'px';
    return add({ kind: 'template', el: e, at, tapAt, tap, btns: [...e.querySelectorAll('.tplbtn')] }, gap);
  };

  return {
    el, chat, voiceIn, voiceOut, textIn, textOut, template,
    setClock: s => { clk.textContent = s; },
    /** Measure (at identity) once every bubble is added: the scroll plan and the mic's centre for the rings. */
    done() {
      const H = chat.clientHeight; let prev = 0; scrollEv = [];
      bubbles.forEach(b => { const need = Math.max(prev, b.el.offsetTop + b.el.offsetHeight + 14 - H); if (need > prev) scrollEv.push({ t: b.at, d: need - prev }); prev = need; });
      const r = rectOf(micb), pr = rectOf(ringsBox); mic = { x: r.cx - pr.x, y: r.cy - pr.y };
      return this;
    },
    /** The mic's centre in the parent layer (where floating words and rings start). */
    micPoint: () => mic,
    /**
     * recs: [[a, b, secs, rings?]] recording spans (the bar, timer, live wave, mic pulse).
     * typing: [[a, b]] spans where the header reads "recording audio…" (the contact is recording).
     */
    render(t, { recs = [], typing = [] } = {}) {
      bubbles.forEach(b => {
        if (b.at === undefined) { op(b.el, 1); return; }
        pop(b.el, t, b.at);
        if (b.kind === 'voiceIn') {
          const [pa, pd] = b.play ?? [Infinity, 1];
          const pp = P(t, pa, pd, E.lin), playing = t >= pa && t < pa + pd;
          b.playI.style.opacity = playing ? 0 : 1; b.pause.style.opacity = playing ? 1 : 0;
          b.dot.style.left = (pp * ((b.wave.offsetWidth || 190) - 6)).toFixed(1) + 'px';
          b.bars.forEach((x, i) => { x.style.background = (i + .5) / b.bars.length < pp ? '#51606A' : '#B7C0C4'; });
          b.mic.innerHTML = ICON.mic(t > (b.heardAt ?? pa + pd) ? 'var(--tick)' : '#9AA3A8', 12);
        }
        if (b.tk) b.tk.style.color = t > (b.readAt ?? Infinity) ? 'var(--tick)' : '#A0A9AD';
        if (b.kind === 'template') b.btns.forEach((x, i) => x.classList.toggle('on', i === b.tap && t >= (b.tapAt ?? Infinity) && t < b.tapAt + .35));
      });
      let sc = 0; scrollEv.forEach(e => { sc += e.d * P(t, e.t - .04, .42, E.io3); });
      chatIn.style.transform = `translate3d(0,${(-sc).toFixed(2)}px,0)`;
      const rA = typing.some(([a, b]) => t >= a && t < b);
      st.textContent = rA ? 'recording audio…' : 'online'; st.style.color = rA ? 'var(--chat-action)' : '#7a7a7a';
      // the recording bar: timer, live accent wave, mic pulse
      const rc = recs.find(([a, b]) => t >= a && t < b) || recs.filter(([a]) => t >= a).pop() || recs[0];
      if (!rc) { op(rec, 0); micb.style.transform = ''; micb.style.background = 'var(--chat-action)'; rings.forEach(r => op(r, 0)); return; }
      const on = t >= rc[0] && t < rc[1];
      op(rec, on ? P(t, rc[0], .12, E.lin) : 0);
      const mp = Math.max(...recs.map(([a, b]) => spring(t, a - .1, 220, 16) * (1 - spring(t, b, 220, 20))));
      micb.style.transform = `scale(${(1 + .32 * mp).toFixed(3)})`;
      micb.style.background = on ? 'var(--accent2)' : 'var(--chat-action)';
      const secs = lerp(0, rc[2], P(t, rc[0] + .05, rc[1] - rc[0] - .05, E.io2));
      rtm.textContent = `${Math.floor(secs / 60)}:${String(Math.floor(secs % 60)).padStart(2, '0')}`;
      const W = 150, off = Math.max(0, t - rc[0]) * 95;
      lw.forEach((b, k) => { const kk = Math.floor(off / 5) - k; const x = W - (off - kk * 5); if (kk < 0 || x < -4 || x > W) { b.style.opacity = 0; return; } const h = 4 + 22 * (0.2 + 0.8 * hash(kk * 1.7)) * (0.5 + 0.5 * vnoise(kk * .3)); b.style.opacity = 1; b.style.left = x.toFixed(1) + 'px'; b.style.height = h.toFixed(1) + 'px'; b.style.marginTop = (-h / 2).toFixed(1) + 'px'; });
      // accent rings breathe out of the mic during the recording
      const span = recs.find(r => r[3] && t >= r[0]);
      rings.forEach((rg, i) => {
        if (!span || !mic) { op(rg, 0); return; }
        const per = 1.3, t0 = span[0] + .05 + i * per / rings.length;
        if (t < t0) { op(rg, 0); return; }
        const cyc = Math.floor((t - t0) / per), start = t0 + cyc * per, ph = (t - start) / per;
        if (start > span[1]) { op(rg, 0); return; }
        const R = 30 + E.out2(ph) * 330;
        rg.style.left = (mic.x - R) + 'px'; rg.style.top = (mic.y - R) + 'px'; rg.style.width = rg.style.height = (2 * R) + 'px';
        rg.style.opacity = ((1 - ph) * .5).toFixed(3);
      });
    },
  };
}
