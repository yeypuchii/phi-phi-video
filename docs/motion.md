# Motion

The motion of a piece comes from `motion.js`. `tools/new.sh` copies it into each piece, and the page templates load it. The file sets each element from the clock of the renderer. Thus each frame is the same each time that you render it.

Write the motion as `data-` attributes on the elements, in seconds of the piece.

## Kind of video and motion

The channel and the brand set the look: the type, the colours, the logo, and the safe zone. They do not set the motion. The brief of each piece sets the motion, in the `Motion` row of `NOTES.md`.

| Motion | What it is |
|---|---|
| `expressive` (the default) | Kinetic type (each word or letter moves, with masks and scale), camera moves and parallax, springs, wipes and match cuts, a word-by-word highlight on the subtitles, light and particles. `motion.js` has it ready. |
| `calm` | Subtitles fade in and out over 0.15 s. Lines rise 22 px from a 6 px blur over 0.45 s. Cross-fades of 0.6 to 0.8 s, and a push-in of 3% at most. Use `data-rise` and `cues.mjs --motion calm`. |
| `cut to the beat` | A montage. Each cut is on a beat of the song, with one hook line (the `pov-montage` channel). |
| `library <slug>` | The motion of one prompt from the prompt library ([prompt-library.md](prompt-library.md)). |

Write the limits of the piece with the motion. Example: "expressive, but no count-up on the prices".

## The attributes

| Attribute | Motion |
|---|---|
| `data-split="words"` or `"letters"`, `data-at="s"`, `data-stagger="s"` | Each word or letter slides up from behind its mask (0.7 s). Use it for hooks, lines, card titles, and the sign-off line. |
| `data-cue="in,out"` | A subtitle, a quoted line, or a name tag rises in and fades out. Each `.w` with `data-w="s"` in it lights when it is said. `cues.mjs` writes these. |
| `data-show="a,b[,fade]"` | The element fades in at a and out at b (fade 0.4 s). |
| `data-pop="s"` | The element pops in on a spring that overshoots. Use it for a price or one word. |
| `data-settle="s"` | The element settles from 16% larger. |
| `data-focus="s"` | The element comes into focus from a blur and 86% size. Use it for a logo. |
| `data-flip="s"` | A tile flips down from its top edge. An `<img>` in it pushes in after. |
| `data-wipe="s[,dur[,radius[,slide]]]"` | The element wipes open from the left (0.7 s). `radius` rounds the edge that moves. `slide` is in px. |
| `data-rule="s"` | Sets `--draw` from 0 to 1 (0.6 s), for a rule in CSS: `transform: scaleX(var(--draw))`. |
| `data-draw="s,dur"` | An SVG path draws like ink. |
| `data-sheen="s[,s…]"` | A light sweeps across a card. Put this layer last in the card. |
| `data-iris="s,dur,x,y"` | A card opens as a circle from x,y. An `<svg data-ring="<id>">` gives the ring on its edge. |
| `data-rise="s"` | The calm rise: 22 px, from a 6 px blur, 0.45 s. |

## Your own motion

For motion that only one piece has (a camera move, a whip pan, a morph), use the API of `Motion` in the page:

```html
<script src="motion.js"></script>
<script>
  const cut = document.getElementById('cut');
  Motion.on(t => {
    // a slow push-in on the footage over the first 15 s
    cut.style.transform = `scale(${1 + 0.04 * Motion.seg(t, 0, 15)})`;
  });
</script>
```

| Function | What it does |
|---|---|
| `Motion.on(fn)` | Calls `fn(t)` on each frame, with `t` in seconds. |
| `Motion.ready(fn)` | Calls `fn()` one time, after the split and before the paths are measured. Make geometry there. |
| `Motion.seg(t, at, dur)` | The progress from 0 to 1 of a segment that starts at `at` and lasts `dur`. |
| `Motion.spring(s, w, z)` | A damped spring from 0 to 1. `z` less than 1 overshoots (0.5: 16%, 0.7: 5%, 0.8: 2%). |
| `Motion.ease.expoOut`, `cubicOut`, `cubicIn`, `inOut`, `ink` | Easing curves. |
| `Motion.lerp(a, b, p)` | Linear interpolation. |
| `Motion.blur(px)` | Sets a vertical motion blur and gives the CSS filter for it (`'none'` at 0). |

`channels/demo-reel/00-hello/index.html` uses most of the attributes. Read it as an example.

## Rules for the clock

- The renderer controls the clock: `requestAnimationFrame`, `performance.now`, timers, CSS animations, GSAP, and a seeded `Math.random`. Canvas, GSAP, Three.js (WebGL), and a simulation that keeps state from frame to frame all render correctly.
- A frame that you calculate from `t` alone is easier to change and to check.
- A render has no user. An interactive page must play itself.
- Do not fade a block in the middle of the frame with a CSS animation. Use `data-show`. Read [lessons.md](lessons.md).

## Change the default motion

To change the motion of all new pieces, change `template/motion.js`. Each piece keeps its own copy, so earlier pieces do not change.
