/* motion.js: the expressive motion of a piece page, set from the renderer's clock.
   tools/new.sh copies this file into each piece. Load it at the end of <body>, before the page's own script:
     <script src="motion.js"></script>
   It defines window.__seek. Put motion that only this page has in Motion.on(t => { ... }).

   Write the motion on the elements, in seconds of the piece:
     data-split="words|letters" data-at="s" [data-stagger="s"]
                                  each word or letter slides up from behind its own mask (0.7 s)
     data-cue="in,out"            a subtitle, a voice line or a name tag: rises 12 px in, fades out;
                                  each .w[data-w="s"] inside lights from dim as it is said (cues.mjs writes these)
     data-show="a,b[,fade]"       fades in at a and out at b (fade 0.4 s)
     data-pop="s"                 pops in on a spring that overshoots (prices, one word)
     data-settle="s"              settles from 16% larger
     data-focus="s"               comes into focus: from blur and 86% size (a logo)
     data-flip="s"                flips down from its top edge (tiles); an <img> inside pushes in after
     data-wipe="s[,dur[,radius[,slide]]]"
                                  wipes open from the left (0.7 s); radius rounds the moving edge; slide in px
     data-rule="s"                sets --draw from 0 to 1 (0.6 s), for a rule drawn in CSS: transform: scaleX(var(--draw))
     data-draw="s,dur"            an SVG path draws like ink
     data-sheen="s[,s...]"        a light sweeps across this layer (put it last inside the card)
     data-iris="s,dur,x,y"        opens as a circle from x,y; an <svg data-ring="<id>"> holds circles that ride its edge
     data-rise="s"                the calm rise: 22 px, from a 6 px blur, 0.45 s
   For your own motion: Motion.seg(t, at, dur), Motion.spring(s, w, z), Motion.ease.*, Motion.lerp, and
   Motion.blur(px), which sets a vertical motion blur and returns the CSS filter for it ('none' at 0).
   Motion.ready(fn) runs once, after the split and before the paths are measured (build geometry there). */
(() => {
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const seg = (t, at, dur) => clamp((t - at) / dur);
  const lerp = (a, b, p) => a + (b - a) * p;
  const ease = {
    expoOut: p => p >= 1 ? 1 : 1 - Math.pow(2, -10 * p),
    cubicOut: p => 1 - Math.pow(1 - p, 3),
    cubicIn: p => p * p * p,
    inOut: p => p < .5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2,
    ink: p => p < .5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2,
  };
  // a damped spring from 0 to 1 that starts at rest; z under 1 overshoots (z .5: 16%, z .7: 5%, z .8: 2%)
  function spring(s, w = 14, z = 0.6) {
    if (s <= 0) return 0;
    const wd = w * Math.sqrt(1 - z * z);
    return 1 - Math.exp(-z * w * s) * (Math.cos(wd * s) + (z * w / wd) * Math.sin(wd * s));
  }
  const nums = s => s.split(',').map(Number);
  const all = sel => [...document.querySelectorAll(sel)];

  // the base styles go first in <head>, so the page's own styles win
  const style = document.createElement('style');
  style.textContent = `
    .u { display: inline-block; clip-path: inset(-0.35em -0.25em -0.28em -0.25em); }
    .i { display: inline-block; will-change: transform; }
    [data-cue] .w { display: inline-block; }
    [data-sheen] { position: absolute; inset: 0; z-index: 3; pointer-events: none; opacity: 0;
      background: linear-gradient(100deg, transparent 0 41%, rgba(255, 247, 228, .9) 50%, transparent 59% 100%);
      background-size: 300% 100%; }
    [data-iris], [data-ring] { visibility: hidden; }`;
  document.head.prepend(style);

  // Wrap each word or letter in a mask (.u) around the part that moves (.i); keeps <em> and other tags
  function split(el, mode) {
    const walk = node => {
      for (const child of [...node.childNodes]) {
        if (child.nodeType === 1) { walk(child); continue; }
        if (child.nodeType !== 3) continue;
        const parts = mode === 'letters' ? [...child.textContent] : child.textContent.split(/(\s+)/);
        const frag = document.createDocumentFragment();
        for (const part of parts) {
          if (!part) continue;
          if (/^\s+$/.test(part)) { frag.append(part); continue; }
          const u = document.createElement('span'); u.className = 'u';
          const i = document.createElement('span'); i.className = 'i'; i.textContent = part;
          u.append(i); frag.append(u);
        }
        child.replaceWith(frag);
      }
    };
    walk(el);
    return [...el.querySelectorAll('.i')];
  }

  let blurStd = null;
  function blur(px) {
    if (!blurStd) {
      document.body.insertAdjacentHTML('afterbegin', '<svg width="0" height="0" style="position: absolute">' +
        '<filter id="motion-blur" x="-5%" y="-30%" width="110%" height="160%">' +
        '<feGaussianBlur stdDeviation="0 0"/></filter></svg>');
      blurStd = document.querySelector('#motion-blur feGaussianBlur');
    }
    blurStd.setAttribute('stdDeviation', `0 ${px.toFixed(2)}`);
    return px > .3 ? 'url(#motion-blur)' : 'none';
  }

  const hooks = [], setups = [];
  let E = null;
  function setup() {
    E = {
      split: all('[data-split]').map(el => ({
        units: split(el, el.dataset.split), at: +el.dataset.at,
        st: el.dataset.stagger ? +el.dataset.stagger : (el.dataset.split === 'letters' ? .03 : .06) })),
      cue: all('[data-cue]').map(el => ({ el, t: nums(el.dataset.cue), words: [...el.querySelectorAll('.w[data-w]')] })),
    };
    for (const f of setups) f();
    for (const p of all('[data-draw]')) {
      const len = p.getTotalLength();
      p.dataset.len = len;
      p.style.strokeDasharray = `${len} ${len}`;
    }
    for (const k of ['show', 'pop', 'settle', 'focus', 'flip', 'wipe', 'rule', 'draw', 'sheen', 'iris', 'rise'])
      E[k] = all(`[data-${k}]`);
  }

  function seek(t) {
    if (!E) setup();
    for (const p of E.draw) {
      const [at, dur] = nums(p.dataset.draw);
      p.style.strokeDashoffset = +p.dataset.len * (1 - ease.ink(seg(t, at, dur)));
    }
    for (const el of E.show) {
      const [a, b, f = .4] = nums(el.dataset.show);
      el.style.opacity = seg(t, a, f) * (1 - seg(t, b, f));
    }
    for (const r of E.split) {
      r.units.forEach((u, k) => {
        const p = ease.expoOut(seg(t, r.at + k * r.st, .7));
        u.style.opacity = p > 0 ? 1 : 0;
        u.style.transform = p < 1 ? `translateY(${(1 - p) * 130}%)` : 'none';
      });
    }
    for (const { el, t: [a, b], words } of E.cue) {
      el.style.opacity = seg(t, a, .15) * (1 - seg(t, b - .15, .15));
      el.style.transform = `translateY(${12 * (1 - ease.expoOut(seg(t, a, .35)))}px)`;
      for (const w of words) {
        const p = seg(t, +w.dataset.w, .12);
        w.style.opacity = .4 + .6 * p;
        w.style.transform = `translateY(${-3 * Math.sin(Math.PI * p)}px)`;
      }
    }
    for (const el of E.wipe) {
      const [at, dur = .7, r = 0, slide = 0] = nums(el.dataset.wipe);
      const p = ease.expoOut(seg(t, at, dur)), v = r ? '-2px' : '-20%';
      el.style.clipPath = p >= 1 ? 'none' : `inset(${v} ${(1 - p) * 100}% ${v} 0 round ${r}px)`;
      if (slide) el.style.transform = p < 1 ? `translateX(${-slide * (1 - p)}px)` : 'none';
    }
    for (const el of E.rule) el.style.setProperty('--draw', ease.expoOut(seg(t, +el.dataset.rule, .6)));
    for (const el of E.pop) {
      const at = +el.dataset.pop, s = spring(t - at, 15, .5);
      el.style.opacity = seg(t, at, .1);
      el.style.transform = `scale(${1.55 - .55 * s})`;
      el.style.filter = t < at + .3 ? `blur(${(1 - seg(t, at, .3)) * 10}px)` : 'none';
    }
    for (const el of E.settle) {
      const at = +el.dataset.settle, s = spring(t - at, 10, .7);
      el.style.transform = `scale(${1.16 - .16 * s})`;
    }
    for (const el of E.focus) {
      const at = +el.dataset.focus, s = spring(t - at, 10, .8);
      el.style.opacity = seg(t, at, .3);
      el.style.transform = `scale(${.86 + .14 * s})`;
      el.style.filter = t < at + .5 ? `blur(${(1 - seg(t, at, .45)) * 10}px)` : 'none';
    }
    for (const el of E.flip) {
      const at = +el.dataset.flip, s = spring(t - at, 11, .6);
      el.style.opacity = seg(t, at, .12);
      el.style.transform = `rotateX(${-95 * (1 - s)}deg)`;
      const img = el.querySelector('img');
      if (img) img.style.transform = `scale(${1.2 - .2 * ease.cubicOut(seg(t, at, 5))})`;
    }
    for (const el of E.sheen) {
      let o = 0, pos = 0;
      for (const at of nums(el.dataset.sheen)) {
        const p = seg(t, at, 1.1);
        if (p > 0 && p < 1) { o = Math.sin(Math.PI * p); pos = ease.inOut(p); }
      }
      el.style.opacity = o;
      el.style.backgroundPosition = `${100 - 100 * pos}% 0`;
    }
    for (const el of E.iris) {
      const [at, dur, x, y] = nums(el.dataset.iris);
      const p = ease.inOut(seg(t, at, dur)), r = p * 1500;
      el.style.visibility = t >= at ? 'visible' : 'hidden';
      el.style.clipPath = p >= 1 ? 'none' : `circle(${r}px at ${x}px ${y}px)`;
      for (const ring of document.querySelectorAll(`[data-ring="${el.id}"]`)) {
        ring.style.visibility = t >= at && p < 1 ? 'visible' : 'hidden';
        for (const c of ring.querySelectorAll('circle')) {
          c.setAttribute('cx', x); c.setAttribute('cy', y); c.setAttribute('r', r.toFixed(1));
        }
      }
    }
    for (const el of E.rise) {
      const p = ease.cubicOut(seg(t, +el.dataset.rise, .45));
      el.style.opacity = p;
      el.style.transform = p < 1 ? `translateY(${22 * (1 - p)}px)` : 'none';
      el.style.filter = p < 1 ? `blur(${6 * (1 - p)}px)` : 'none';
    }
    for (const f of hooks) f(t);
  }

  window.Motion = { clamp, seg, lerp, ease, spring, blur, seek, on: f => hooks.push(f), ready: f => setups.push(f) };
  window.__seek = seek;
})();
