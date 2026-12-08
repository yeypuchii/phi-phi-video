/* The story: the chapter card (a recording with karaoke words, people and
   places, the next question), the library of chapters, and the book that
   closes and zooms into the end card. */
import { E, P, lerp, mk, op, reveal, rng, spring, tf } from './core.js';
import { ICON, wordmark } from './brand.js';

/**
 * chapterCard(parent, { x, y, w, eyebrow, meta, title, voiceLabel, who, quoteLabel,
 *   quote, native, tags: [{ icon: 'person'|'pin'|'cal', text }], nextLabel, next })
 * render(t, { a, playAt, playDur, wordTimes, outAt, shrink, pace }): pins in at a,
 * reveals its blocks one by one (over 1.9 s, times pace), plays the recording
 * from playAt with the words of the quote lit in turn (evenly, or at
 * wordTimes[i] when the audio is aligned). shrink { at, x, y, w } flies it into
 * a library slot.
 */
export function chapterCard(parent, o) {
  const { x = 980, y = 214, w = 700, h, eyebrow = 'Chapter one', meta = '', title, voiceLabel = 'Recording', who = '', quoteLabel = 'Quote', quote, native = false, tags = [], tagsLabel = 'People · places · years', nextLabel = 'Next question', next } = o;
  const el = mk('div', 'page', '', parent);
  el.style.left = x + 'px'; el.style.top = y + 'px'; el.style.width = w + 'px';
  const col = mk('div', '', '', el); col.style.cssText = 'position:absolute;left:52px;right:52px;top:46px;display:flex;flex-direction:column';
  const blk = (cls, html, mt) => { const d = mk('div', cls, html, col); d.style.marginTop = mt + 'px'; return d; };
  const B = {};
  B.eb = blk('plab pmeta', `<span>${eyebrow}</span><span>${meta}</span>`, 0);
  B.title = blk('ptitle', title, 20);
  B.l1 = blk('plab', voiceLabel, 32);
  B.audio = blk('paudio', `<div class="pb"><svg class="pl" width="20" height="22" viewBox="0 0 20 22"><path d="M3 2.2v17.6L18 11z" style="fill:var(--on-deep)"/></svg><svg class="pa" width="20" height="22" viewBox="0 0 20 22" style="display:none"><rect x="3" y="2" width="5" height="18" rx="1.5" style="fill:var(--on-deep)"/><rect x="12" y="2" width="5" height="18" rx="1.5" style="fill:var(--on-deep)"/></svg></div><div class="pw"></div><div class="pd">${who}</div>`, 6);
  if (quote) { B.l2 = blk('plab', quoteLabel, 28); B.quote = blk('pquote' + (native ? ' nat' : ''), '', 6); }
  if (tags.length) { B.l3 = blk('plab', tagsLabel, 30); B.chips = blk('pchips', tags.map(tg => `<span class="tag">${ICON[tg.icon] ?? ''}${tg.text}</span>`).join(''), 6); }
  if (next) { B.l4 = blk('plab', nextLabel, 26); B.next = blk('pnext', `<span>${next}</span>`, 6); }
  const words = quote ? quote.split(' ').map(wd => mk('span', '', wd + ' ', B.quote)) : [];
  const pw = []; const r3 = rng(5); const pwBox = B.audio.querySelector('.pw');
  for (let i = 0; i < 52; i++) { const env = 0.4 + 0.6 * Math.sin(Math.PI * (i + .5) / 52) ** .5; const b = mk('i', '', '', pwBox); b.style.height = (6 + 30 * (0.25 + 0.75 * r3()) * env).toFixed(1) + 'px'; pw.push(b); }
  el.style.height = (h ?? col.offsetHeight + 46 + 46) + 'px';
  const tagEls = B.chips ? [...B.chips.children] : [];
  Object.values(B).forEach(e => op(e, 0));
  const plI = B.audio.querySelector('.pl'), paI = B.audio.querySelector('.pa');
  return {
    el, words, blocks: B,
    render(t, { a, playAt = a + 2.2, playDur = 2.6, wordTimes, outAt = Infinity, shrink, pace = 1 }) {
      if (t < a - .2 || t > outAt + .4) { op(el, 0); return; }
      const u = a + (t - a) / pace;   // the entrance at pace (play, shrink and out stay in film time)
      const pin = P(u, a, .7, E.out4);
      const sh = shrink ? P(t, shrink.at, .8, E.io3) : 0;
      tf(el, { y: (1 - pin) * 26 + sh * (shrink ? shrink.y - y : 0), x: sh * (shrink ? shrink.x - x : 0), s: lerp(.965, 1, pin) * lerp(1, shrink ? shrink.w / w : 1, sh), o: pin * (1 - P(t, outAt, .3)) });
      reveal(B.eb, u, a + .3); reveal(B.title, u, a + .45); reveal(B.l1, u, a + .6); reveal(B.audio, u, a + .7);
      if (B.l2) { reveal(B.l2, u, a + .85); reveal(B.quote, u, a + .95, .8); }
      if (B.l3) { reveal(B.l3, u, a + 1.3); op(B.chips, 1); tagEls.forEach((tg, i) => { const s = spring(u, a + 1.45 + i * .1, 260, 18); tg.style.transform = `scale(${lerp(.6, 1, s).toFixed(3)})`; tg.style.opacity = P(u, a + 1.45 + i * .1, .12, E.lin).toFixed(3); }); }
      if (B.l4) { reveal(B.l4, u, a + 1.75); reveal(B.next, u, a + 1.9); }
      const kp = P(t, playAt, playDur, E.lin), playing = t >= playAt && t < playAt + playDur;
      plI.style.display = playing ? 'none' : ''; paI.style.display = playing ? '' : 'none';
      pw.forEach((b, i) => { b.style.background = (i + .5) / pw.length < kp ? 'var(--accent)' : 'color-mix(in srgb, var(--accent) 32%, transparent)'; });
      const dim = P(t, playAt - .15, .3) * (1 - P(t, playAt + playDur, .35));
      const cur = wordTimes ? wordTimes.filter(wt => t >= wt).length : kp * words.length;
      words.forEach((wd, i) => { const said = i < cur - 1, now = i >= cur - 1 && i < cur; wd.style.color = now && playing ? 'var(--accent)' : 'var(--ink)'; wd.style.opacity = (said || now) ? 1 : lerp(1, .32, dim).toFixed(3); });
    },
  };
}

/**
 * The library: chapter cards in a grid three wide ([{ title, dur }]), a count line,
 * and gather(): the cards close up into the book's footprint (bookAt), all in by
 * gatherAt + .95 * pace, so close the book no earlier than that.
 * render(t, { a, gatherAt, outAt, pace })
 */
export function library(parent, { x = 980, y = 262, items, who = '', count, countY = 784, bookAt = { x: 1134, y: 251, w: 408, h: 548 } }) {
  const nums = ['One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine'];
  const slots = [];
  const minis = items.map(({ title, dur }, i) => {
    const r = rng(20 + i); let wv = ''; for (let k = 0; k < 44; k++) { const env = .4 + .6 * Math.sin(Math.PI * (k + .5) / 44) ** .5; wv += `<i style="height:${(4 + 22 * (.25 + .75 * r()) * env).toFixed(1)}px"></i>`; }
    const m = mk('div', 'mini', `<div class="mc"><div class="mn">Chapter ${nums[i]}</div><div class="mt">${title}</div><div class="mw">${wv}</div><div class="md">${who ? `${who} · ` : ''}${dur}</div></div>`, parent);
    const sx = x + (i % 3) * (268 + 26), sy = y + Math.floor(i / 3) * (222 + 26);
    slots.push({ x: sx, y: sy }); m.style.left = sx + 'px'; m.style.top = sy + 'px';
    return { el: m, mc: m.firstChild };
  });
  const cl = mk('div', 'libc', '', parent); cl.style.left = x + 'px'; cl.style.top = countY + 'px';
  return {
    slots,
    render(t, { a, gatherAt = Infinity, outAt = gatherAt + 1.25, pace = 1 }) {
      const shown = t > a - .1 && t < outAt;
      const u = a + (t - a) / pace, ug = Number.isFinite(gatherAt) ? gatherAt + (t - gatherAt) / pace : t;   // arrival and gather both at pace
      minis.forEach((m, i) => {
        if (!shown) { op(m.el, 0); return; }
        const sl = slots[i]; let mx = sl.x, my = sl.y, r = 0, o = 1, w = 268, h = 222;
        if (i === 0) o = P(u, a, .3, E.lin);
        else { const ta = a + .3 + (i - 1) * .22, s = spring(u, ta, 170, 20); mx += (1 - s) * 70; my += (1 - s) * 110; r = (1 - s) * 7 * (i % 2 ? 1 : -1); o = P(u, ta, .2, E.lin); }
        const g = P(ug, gatherAt + i * .05, .85, E.io3);
        mx = lerp(mx, bookAt.x, g); my = lerp(my, bookAt.y, g); w = lerp(w, bookAt.w, g); h = lerp(h, bookAt.h, g); r = lerp(r, 0, g) + Math.sin(Math.PI * g) * (i - 2.5) * 1.2;
        m.el.style.left = mx.toFixed(2) + 'px'; m.el.style.top = my.toFixed(2) + 'px'; m.el.style.width = w.toFixed(2) + 'px'; m.el.style.height = h.toFixed(2) + 'px';
        m.el.style.transform = `rotate(${r.toFixed(2)}deg)`; m.el.style.opacity = o.toFixed(3);
        m.el.style.borderRadius = lerp(16, 6, g).toFixed(1) + 'px';
        op(m.mc, 1 - P(ug, gatherAt + i * .05, .35, E.lin));
        m.el.style.zIndex = 21 + i;
      });
      const n = minis.filter((_, i) => u >= (i === 0 ? a : a + .3 + (i - 1) * .22)).length;
      if (count) cl.innerHTML = count(n);
      tf(cl, { y: (1 - P(u, a + .2, .6)) * 12, o: count ? P(u, a + .2, .6) * (1 - P(ug, gatherAt - .15, .3)) : 0 });
    },
  };
}

/**
 * The hardcover in the deep colour: pages, a cloth cover with the wordmark and
 * its corners, a title and a subtitle. It closes at `closeAt`, tilts, then zooms
 * until the cover wordmark sits exactly on the end card's wordmark
 * (endCard().mark), and hands over to the end card at closeAt + 1.5 * pace.
 * frame: the reel framing for this scene (reelFramer().at).
 */
export function book(parent, { x = 1130, y = 245, title = 'Title', subtitle = 'A short film' } = {}) {
  const wrap = mk('div', 'bookwrap', '', parent);
  const bk = mk('div', 'book', '', wrap); bk.style.left = x + 'px'; bk.style.top = y + 'px';
  const shadow = mk('div', 'bshadow', '', parent); shadow.style.left = (x - 30) + 'px'; shadow.style.top = (y + 545) + 'px';
  const back = mk('div', '', '', bk); back.style.cssText = 'position:absolute;left:0;top:0;width:420px;height:560px;border-radius:4px 14px 14px 4px;background:var(--deep-lo);transform:translateZ(-38px)';
  const pages = []; for (let i = 7; i >= 0; i--) { const p = mk('div', 'bpage', '', bk); p.style.cssText += ';left:4px;top:6px;width:408px;height:548px'; p.style.transform = `translateZ(${-(3 + i * 4.3).toFixed(1)}px)`; p.style.background = i === 0 ? 'var(--surface)' : (i % 2 ? 'var(--paper-lo)' : 'var(--paper)'); pages.push(p); }
  const edge = mk('div', '', '', bk); edge.style.cssText = 'position:absolute;left:412px;top:6px;width:34px;height:548px;transform-origin:0 50%;transform:translateZ(-2px) rotateY(90deg);background:repeating-linear-gradient(90deg,var(--surface) 0 2.4px,var(--line) 2.4px 3.2px)';
  pages.push(edge);
  const hinge = mk('div', '', '', bk); hinge.style.cssText = 'position:absolute;left:0;top:0;width:420px;height:560px;transform-style:preserve-3d;transform-origin:0 50%';
  const inner = mk('div', '', '<div style="position:absolute;inset:18px;border:1px solid color-mix(in srgb, var(--accent) 35%, transparent);border-radius:6px"></div>', hinge);
  inner.style.cssText = 'position:absolute;inset:0;border-radius:4px 14px 14px 4px;background:var(--paper-lo);transform:rotateY(180deg);backface-visibility:hidden;box-shadow:inset 10px 0 20px -12px rgba(0,0,0,.3)';
  const cover = mk('div', 'bcover', `<canvas class="cl" width="420" height="560"></canvas><div class="spine"></div><div class="bwm" style="position:absolute;left:80px;top:206px"></div><div class="ti">${title}</div><div class="su">${subtitle}</div>`, hinge);
  const cl = cover.querySelector('canvas').getContext('2d'), cr = rng(3), cd = cl.createImageData(420, 560);
  for (let yy = 0; yy < 560; yy++) for (let xx = 0; xx < 420; xx++) { const k = (yy * 420 + xx) * 4; const v = 128 + (cr() - .5) * 90 + ((xx + yy) % 4 === 0 ? 18 : 0) + ((xx - yy + 560) % 4 === 0 ? -14 : 0); cd.data[k] = cd.data[k + 1] = cd.data[k + 2] = v; cd.data[k + 3] = 255; }
  cl.putImageData(cd, 0, 0);
  const bwm = wordmark({ ink: 'var(--on-deep)', accent: 'var(--accent2)', corners: true, width: 260 });
  cover.querySelector('.bwm').appendChild(bwm.svg);
  const oy = 206 + bwm.h / 2;
  bk.style.transformOrigin = `210px ${oy.toFixed(2)}px`;
  const ti = cover.querySelector('.ti'), su = cover.querySelector('.su'), spine = cover.querySelector('.spine');
  // The end card's ground (end.js .endbg), drawn on the cover in the cover's own
  // coordinates; it fades in before the deep ground reaches the cover's edge, so the
  // zoomed cover has no edge against the ground. Above the grain, under the mark.
  const gnd = mk('div', '', '', cover); gnd.style.cssText = 'position:absolute;inset:0;border-radius:inherit;display:none';
  cover.insertBefore(gnd, cover.querySelector('.bwm'));
  let SW, SH;   // the stage's size, read on the first frame that needs it

  const state = (t, c, end, frame) => {
    const F = frame ?? { cx: end.cx, cy: end.cy, X: end.cx, Y: end.cy, s: 1 };
    const TX = F.cx + (end.cx - F.X) / F.s, TY = F.cy + (end.cy - F.Y) / F.s, Sc = end.w / (260 * F.s);
    const tilt = P(t, c + .55, .6, E.io3) * (1 - P(t, c + 1.15, .45, E.io3));
    const zoom = P(t, c + 1.15, 1.15, E.io3);
    const fl = Math.sin((t - c - .55) * 2.2) * 5 * tilt;
    return { tilt, zoom, s: lerp(1, Sc, zoom), dx: lerp(0, TX - (x + 210), zoom), dy: lerp(fl, TY - (y + oy), zoom), cx: lerp(x + 210, TX, zoom), cy: lerp(y + oy + fl, TY, zoom) };
  };
  return {
    /** Where the book's cover mark is (in its own layer) at t: the end card spreads from here. */
    centre: (t, { closeAt, end, frame, pace = 1 }) => { const B = state(closeAt + (t - closeAt) / pace, closeAt, end, frame); return { x: B.cx, y: B.cy }; },
    /** pace < 1 plays the close and zoom faster (a short cut); pass the same pace to endCard. */
    render(t, { closeAt, end, frame, inAt = closeAt - .05, pace = 1 }) {
      t = closeAt + (t - closeAt) / pace;
      if (t < inAt || t > closeAt + 3.1) { op(bk, 0); op(shadow, 0); return; }
      const B = state(t, closeAt, end, frame), flat = t >= closeAt + 1.6;
      const close = P(t, closeAt, .85, E.io3);
      wrap.style.perspective = flat ? 'none' : '2200px';
      bk.style.transformStyle = flat ? 'flat' : 'preserve-3d';
      hinge.style.transformStyle = flat ? 'flat' : 'preserve-3d';
      hinge.style.transform = flat ? 'none' : `rotateY(${lerp(-125, 0, close).toFixed(2)}deg)`;
      pages.forEach(p => { p.style.display = flat ? 'none' : ''; });
      back.style.display = flat ? 'none' : '';
      const ry = -15 * B.tilt, rx = 6 * B.tilt;
      bk.style.transform = flat ? `translate(${B.dx.toFixed(2)}px,${B.dy.toFixed(2)}px) scale(${B.s.toFixed(4)})`
        : `translate3d(${B.dx.toFixed(2)}px,${B.dy.toFixed(2)}px,0) scale(${B.s.toFixed(4)}) rotateY(${ry.toFixed(3)}deg) rotateX(${rx.toFixed(3)}deg)`;
      bk.style.opacity = flat ? (1 - P(t, closeAt + 2.37, .28, E.lin)).toFixed(3) : '1';
      spine.style.opacity = (1 - P(t, closeAt + 1.3, .4)).toFixed(3);
      op(ti, 1 - P(t, closeAt + 1.2, .4)); op(su, 1 - P(t, closeAt + 1.2, .4));
      op(shadow, P(t, closeAt + .4, .6) * (1 - B.zoom * 2));
      // the ground reaches the cover's edge at about closeAt + 1.95 (end starts at closeAt + 1.5)
      const g = P(t, closeAt + 1.55, .3, E.io2);
      if (g > 0) {
        if (!SW) { const stEl = parent.closest('#stage'); SW = stEl?.offsetWidth || 1920; SH = stEl?.offsetHeight || 1080; }
        const F = frame ?? { cx: end.cx, cy: end.cy, X: end.cx, Y: end.cy, s: 1 };
        const gx = F.cx + (SW / 2 - F.X) / F.s, gy = F.cy + (SH * .44 - F.Y) / F.s;
        const u = 210 + (gx - x - 210 - B.dx) / B.s, v = oy + (gy - y - oy - B.dy) / B.s;
        gnd.style.background = `radial-gradient(${(1300 / F.s / B.s).toFixed(2)}px ${(800 / F.s / B.s).toFixed(2)}px at ${u.toFixed(2)}px ${v.toFixed(2)}px, var(--deep-hi) 0%, var(--deep) 58%, var(--deep-lo) 100%)`;
      }
      gnd.style.display = g > 0 ? '' : 'none'; op(gnd, g);
      cover.style.boxShadow = g > 0 ? `inset 10px 0 18px -10px rgba(0,0,0,${(.45 * (1 - g)).toFixed(3)})` : '';
    },
  };
}

