#!/usr/bin/env tsx
/**
 * Render a film: stills, drafts, single files, or the whole published bundle.
 *
 *   npx tsx render.ts --film <slug> [--reel] [--loop] [--fps 30|60]
 *        [--draft] [--stills 2,7.5,13] [--from s --to s] [--workers N] [--mute]
 *        [--out file.mp4] [--compare some.mp4] [--bundle] [--keep] [--variant id]
 *
 * The page contract: the page exposes `window.render(t)` (paint the frame at t
 * seconds, deterministically), `window.DUR` and `window.__ready`. N workers each
 * open the page in their own headless Chromium, call `render(i / fps)` and take
 * a JPEG screenshot at quality 95. ffmpeg then encodes libx264, preset slow,
 * yuv420p, +faststart. Frames go to a temp dir for each run, so parallel runs
 * never collide.
 *
 * The CRF of each file: the master 16, the web file 21, the loop 22, the 720p
 * loop 23. Reels and drafts use the web's 21.
 *
 *   (no flag)     <slug>.mp4, the 60 fps master, with sound when the film has audio.py
 *   --fps 30      <slug>-web.mp4, the "watch with sound" file for a web page
 *   --loop        <slug>-loop.mp4, 30 fps, muted (unless --reel), the page in its `&loop` mode
 *   --reel        <slug>-reel.mp4, 30 fps, the page in its `?reel` mode (1080x1920)
 *   --draft       <slug>-draft.mp4, 15 fps at half size (960x540), for iteration
 *   --from/--to   render only that window (the name gets -<from>-<to>s)
 *   --stills T,.. one PNG for each time in output/<slug>/stills[-reel|-loop|-draft]/
 *   --compare M   with --stills: pull the same times out of M and write a
 *                 side-by-side sheet (ours | M | difference x4) with PSNR for each row
 *   --bundle      the whole published set in output/<slug>/bundle/: master, web,
 *                 loop, loop-720, poster, reel (when the page declares
 *                 <meta name="film-reel">), chapters.json (from window.CHAPTERS)
 *                 and transcript.md
 *   --variant id  one version of the film from the same source (for example a
 *                 language in one voice): the page gets ?v=<id>, audio.py gets
 *                 FILM_VARIANT=<id>, and every file goes to output/<slug>/<id>/.
 * A page that declares <meta name="film-stills-only"> (films/kit-test/) renders
 * --stills only.
 *
 * Size budgets (BUDGETS in lib.ts) apply to the web file (10 MiB), the loop
 * (8 MiB) and the 720p loop (3 MiB). When a file is over its budget, the encode
 * steps the CRF up until it fits, and says so.
 */
import fs from 'node:fs';
import path from 'node:path';
import type { Browser } from 'playwright-core';
import { buildSoundtrack, soundtrackStale } from './audio';
import {
  BUDGETS, DRAFT_SCALE, type Variant, assertFilm, bundleDir, ffmpeg, ffmpegBin, filmDir, filmMeta, fmtBytes, launchBrowser, num, openFilm,
  outDir, parseArgs, probe, rel, run, serveKit, tempDir, variantArg,
} from './lib';

const JPEG_QUALITY = 95;
export const CRF = { master: 16, web: 21, loop: 22, loop720: 23 } as const;
const MAX_CRF = 30;
const AUDIO = ['-c:a', 'aac', '-b:a', '160k'];

interface Frames { dir: string; fps: number; n0: number; count: number; dur: number; size: { w: number; h: number } }

/** Screenshot frames [from*fps, to*fps) with `workers` browsers, interleaved. */
async function renderFrames(slug: string, v: Variant, fps: number, opts: { from?: number; to?: number; workers: number; origin: string }): Promise<Frames> {
  const dir = tempDir(slug);
  const probeBrowser = await launchBrowser();
  const first = await openFilm(probeBrowser, opts.origin, slug, v);
  const { dur, size } = first;
  await probeBrowser.close();
  const n0 = Math.trunc((opts.from ?? 0) * fps);
  const n1 = Math.trunc((opts.to ?? dur) * fps);
  if (n1 <= n0) throw new Error(`Nothing to render between ${opts.from ?? 0} s and ${opts.to ?? dur} s`);
  const idx = Array.from({ length: n1 - n0 }, (_, k) => n0 + k);
  const chunks = Array.from({ length: opts.workers }, (_, k) => idx.filter((_, j) => j % opts.workers === k));
  const errors: string[] = [];
  const t0 = Date.now();
  let done = 0;
  const tick = setInterval(() => process.stdout.write(`  ${done}/${idx.length} frames\r`), 2000);
  try {
    await Promise.all(chunks.map(async (frames) => {
      if (!frames.length) return;
      const browser = await launchBrowser();
      try {
        const film = await openFilm(browser, opts.origin, slug, v);
        for (const i of frames) {
          await film.page.evaluate(`render(${(i / fps).toFixed(6)})`);
          await film.page.screenshot({ path: path.join(dir, `f${String(i).padStart(5, '0')}.jpg`), type: 'jpeg', quality: JPEG_QUALITY });
          done++;
        }
        errors.push(...film.errors);
      } finally {
        await browser.close();
      }
    }));
  } finally {
    clearInterval(tick);
  }
  if (errors.length) throw new Error(`Page errors while rendering ${slug}:\n  ${[...new Set(errors)].join('\n  ')}`);
  const w = v.draft ? Math.round(size.w * DRAFT_SCALE) : size.w, h = v.draft ? Math.round(size.h * DRAFT_SCALE) : size.h;
  process.stdout.write(`frames ${idx.length} secs ${((Date.now() - t0) / 1000).toFixed(1)} (${fps} fps, ${w}x${h}${v.reel ? ', reel' : ''}${v.loop ? ', loop' : ''})\n`);
  return { dir, fps, n0, count: idx.length, dur, size: { w, h } };
}

interface EncodeOpts { crf: number; wav?: string | null; vf?: string; outFps?: number; budget?: number }

/** The ffmpeg encode. It steps the CRF up only when the file is over a size budget. */
async function encode(fr: Frames, out: string, o: EncodeOpts): Promise<{ crf: number; size: number }> {
  const outFps = o.outFps ?? fr.fps;
  const outFrames = Math.round(fr.count * outFps / fr.fps);
  const from = fr.n0 / fr.fps;
  for (let crf = o.crf; crf <= MAX_CRF; crf++) {
    const args = ['-framerate', String(fr.fps), '-start_number', String(fr.n0), '-i', path.join(fr.dir, 'f%05d.jpg')];
    if (o.wav) args.push('-ss', from.toFixed(6), '-t', (fr.count / fr.fps).toFixed(6), '-i', o.wav);
    const vf = [o.outFps && o.outFps !== fr.fps ? `fps=${o.outFps}` : '', o.vf ?? ''].filter(Boolean).join(',');
    if (vf) args.push('-vf', vf);
    args.push('-frames:v', String(outFrames), '-c:v', 'libx264', '-preset', 'slow', '-crf', String(crf), '-pix_fmt', 'yuv420p', '-movflags', '+faststart');
    if (o.wav) args.push('-map', '0:v', '-map', '1:a', ...AUDIO);
    args.push(out);
    await ffmpeg(args);
    const size = fs.statSync(out).size;
    if (!o.budget || size <= o.budget) {
      const note = crf === o.crf ? '' : `: CRF ${o.crf} was over the ${fmtBytes(o.budget!)} budget`;
      process.stdout.write(`wrote ${rel(out)} ${fmtBytes(size)} (CRF ${crf}${note})\n`);
      return { crf, size };
    }
  }
  throw new Error(`${rel(out)} is over its ${fmtBytes(o.budget!)} budget even at CRF ${MAX_CRF}`);
}

function nameFor(slug: string, v: Variant, fps: number, from?: number, to?: number): string {
  let name = slug;
  if (v.reel) name += '-reel';
  if (v.loop) name += '-loop';
  if (v.draft) name += '-draft';
  else if (!v.reel && !v.loop && fps === 30) name += '-web';
  if (from !== undefined || to !== undefined) name += `-${from ?? 0}-${to ?? 'end'}s`;
  return name;
}

async function soundtrackFor(slug: string, mute: boolean, variant?: string): Promise<string | null> {
  if (mute || !fs.existsSync(path.join(filmDir(slug), 'audio.py'))) return null;
  if (soundtrackStale(slug, variant)) return buildSoundtrack(slug, variant);
  return path.join(outDir(slug, variant), 'soundtrack.wav');
}

/* ---------------- stills ---------------- */

async function stills(slug: string, v: Variant, times: number[], origin: string, compare?: string): Promise<string> {
  const suffix = [v.reel && 'reel', v.loop && 'loop', v.draft && 'draft'].filter(Boolean).join('-');
  const dir = path.join(outDir(slug, v.variant), suffix ? `stills-${suffix}` : 'stills');
  fs.mkdirSync(dir, { recursive: true });
  const browser = await launchBrowser();
  const files: { t: number; file: string }[] = [];
  try {
    const film = await openFilm(browser, origin, slug, v);
    for (const t of times) {
      await film.page.evaluate(`render(${t})`);
      const file = path.join(dir, `t${t.toFixed(2).padStart(5, '0')}.png`);
      await film.page.screenshot({ path: file });
      files.push({ t, file });
    }
    for (const m of film.logs) process.stdout.write(`${m}\n`);
    for (const e of film.errors) process.stdout.write(`ERR ${e}\n`);
    process.stdout.write(`stills ${files.length} in ${rel(dir)}\n`);
    if (compare) await compareSheet(browser, dir, files, compare);
  } finally {
    await browser.close();
  }
  return dir;
}

/**
 * Pull the same instants out of an existing render and lay ours | theirs | diff
 * side by side. PSNR is reported twice: raw (our lossless PNG against a decoded
 * yuv420p frame, where the paper grain and the encoder dominate), and
 * structure (both blurred at sigma 2 first, which removes grain and encode
 * noise and leaves layout, copy and colour). The difference column (x4) is
 * taken after the same blur, so a moved or changed element shows as an outline.
 */
async function compareSheet(browser: Browser, dir: string, files: { t: number; file: string }[], mp4: string): Promise<void> {
  const cmp = path.join(dir, 'compare');
  fs.mkdirSync(cmp, { recursive: true });
  const psnrOf = async (a: string, b: string, blur: boolean) => {
    const lavfi = blur ? '[0:v]gblur=sigma=2[a];[1:v]gblur=sigma=2[b];[a][b]psnr' : 'psnr';
    const res = await run(ffmpegBin(), ['-hide_banner', '-i', a, '-i', b, '-lavfi', lavfi, '-f', 'null', '-'], { quiet: true });
    return /average:([\d.]+|inf)/.exec(res.stderr)?.[1] ?? '?';
  };
  const x4 = 'lutrgb=r=min(val*4\\,255):g=min(val*4\\,255):b=min(val*4\\,255)';
  const rows: { t: number; ours: string; ref: string; diff: string; raw: string; structure: string }[] = [];
  for (const { t, file } of files) {
    const k = t.toFixed(2);
    const ref = path.join(cmp, `ref-${k}.png`), diff = path.join(cmp, `diff-${k}.png`);
    await ffmpeg(['-ss', String(t), '-i', mp4, '-frames:v', '1', ref]);
    await ffmpeg(['-i', file, '-i', ref, '-filter_complex', `[0:v]format=gbrp,gblur=sigma=2[a];[1:v]format=gbrp,gblur=sigma=2[b];[a][b]blend=all_mode=difference,${x4}`, '-frames:v', '1', diff]);
    const raw = await psnrOf(file, ref, false), structure = await psnrOf(file, ref, true);
    rows.push({ t, ours: file, ref, diff, raw, structure });
    process.stdout.write(`  t=${k}  PSNR raw ${raw} dB, structure ${structure} dB\n`);
  }
  const img = (p: string) => `data:image/png;base64,${fs.readFileSync(p).toString('base64')}`;
  const html = `<!doctype html><meta charset="utf-8"><style>
    body{margin:0;background:#16181D;font:500 18px system-ui;color:#F4F3EF;padding:24px}
    h1{font:600 22px system-ui;margin:0 0 6px}p{margin:0 0 18px;color:#F28C5B}
    .row{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:16px}
    .row img{width:100%;display:block;border-radius:4px}.lab{grid-column:1/-1;font-weight:600}
  </style><h1>ours (render.ts) | ${path.basename(mp4)} | difference x4</h1><p>${rel(mp4)}</p>
  ${rows.map((r) => `<div class="row"><div class="lab">t = ${r.t.toFixed(2)} s &nbsp; PSNR ${r.raw} dB raw, ${r.structure} dB structure</div><img src="${img(r.ours)}"><img src="${img(r.ref)}"><img src="${img(r.diff)}"></div>`).join('')}`;
  const page = await browser.newPage({ viewport: { width: 1920, height: 400 } });
  await page.setContent(html);
  const sheet = path.join(cmp, 'sheet.png');
  await page.screenshot({ path: sheet, fullPage: true });
  await page.close();
  process.stdout.write(`sheet ${rel(sheet)}\n`);
}

/* ---------------- the published set ---------------- */

async function bundle(slug: string, workers: number, origin: string, variant?: string): Promise<void> {
  const out = bundleDir(slug, variant);
  fs.mkdirSync(out, { recursive: true });
  const meta = filmMeta(slug);
  const wav = await buildSoundtrack(slug, variant);
  const shortSide = `scale='if(gt(iw,ih),-2,720)':'if(gt(iw,ih),720,-2)':flags=lanczos`;
  const temps: string[] = [];
  try {
    const master = await renderFrames(slug, { variant }, 60, { workers, origin });
    temps.push(master.dir);
    await encode(master, path.join(out, `${slug}.mp4`), { crf: CRF.master, wav });
    await encode(master, path.join(out, `${slug}-web.mp4`), { crf: CRF.web, wav, outFps: 30, budget: BUDGETS.web });

    const loop = await renderFrames(slug, { loop: true, variant }, 30, { workers, origin });
    temps.push(loop.dir);
    await encode(loop, path.join(out, `${slug}-loop.mp4`), { crf: CRF.loop, budget: BUDGETS.loop });
    await encode(loop, path.join(out, `${slug}-loop-720.mp4`), { crf: CRF.loop720, vf: shortSide, budget: BUDGETS.loop720 });

    if (meta.reel) {
      const reel = await renderFrames(slug, { reel: true, loop: true, variant }, 30, { workers, origin });
      temps.push(reel.dir);
      await encode(reel, path.join(out, `${slug}-reel.mp4`), { crf: CRF.web, wav });
    }

    const browser = await launchBrowser();
    try {
      const film = await openFilm(browser, origin, slug, { variant });
      const posterT = (await film.page.evaluate('window.POSTER_T')) as number | undefined;
      const t = typeof posterT === 'number' ? posterT : Math.min(3.8, film.dur / 2);
      await film.page.evaluate(`render(${t})`);
      const poster = path.join(out, `${slug}-poster.jpg`);
      await film.page.screenshot({ path: poster, type: 'jpeg', quality: 85 });
      process.stdout.write(`wrote ${rel(poster)} (t = ${t} s)\n`);
      const chapters = await film.page.evaluate('window.CHAPTERS');
      if (Array.isArray(chapters)) {
        fs.writeFileSync(path.join(out, 'chapters.json'), `${JSON.stringify(chapters, null, 2)}\n`);
        process.stdout.write(`wrote ${rel(path.join(out, 'chapters.json'))} (${chapters.length} chapters)\n`);
      } else process.stdout.write('no window.CHAPTERS: chapters.json not written\n');
    } finally {
      await browser.close();
    }
    const transcript = path.join(filmDir(slug), 'transcript.md');
    if (fs.existsSync(transcript)) {
      fs.copyFileSync(transcript, path.join(out, 'transcript.md'));
      process.stdout.write(`wrote ${rel(path.join(out, 'transcript.md'))}\n`);
    } else process.stdout.write(`no ${rel(transcript)}: transcript.md not written\n`);
  } finally {
    for (const d of temps) fs.rmSync(d, { recursive: true, force: true });
  }
}

/* ---------------- main ---------------- */

async function main(): Promise<void> {
  const args = parseArgs();
  const slug = assertFilm(args.film as string | undefined);
  const v: Variant = { reel: !!args.reel, loop: !!args.loop, draft: !!args.draft, variant: variantArg(args.variant) };
  const workers = num(args.workers, 3)!;
  if (filmMeta(slug).stillsOnly && typeof args.stills !== 'string') throw new Error(`${slug} is a stills-only page (film-stills-only): render it with --stills, never as a video`);
  const server = await serveKit();
  try {
    if (args.bundle) { await bundle(slug, workers, server.origin, v.variant); return; }
    if (typeof args.stills === 'string') {
      const times = args.stills.split(',').map((s) => num(s.trim())!);
      await stills(slug, v, times, server.origin, typeof args.compare === 'string' ? path.resolve(args.compare) : undefined);
      return;
    }
    const fps = v.draft ? 15 : num(args.fps, v.reel || v.loop ? 30 : 60)!;
    const from = num(args.from), to = num(args.to);
    const out = typeof args.out === 'string' ? path.resolve(args.out) : path.join(outDir(slug, v.variant), `${nameFor(slug, v, fps, from, to)}.mp4`);
    fs.mkdirSync(path.dirname(out), { recursive: true });
    const wav = await soundtrackFor(slug, !!args.mute || (!!v.loop && !v.reel), v.variant);
    const fr = await renderFrames(slug, v, fps, { from, to, workers, origin: server.origin });
    try {
      const crf = !v.reel && !v.loop && !v.draft && fps === 60 ? CRF.master : v.loop && !v.reel ? CRF.loop : CRF.web;
      const budget = v.draft || v.reel || from !== undefined || to !== undefined ? undefined : v.loop ? BUDGETS.loop : fps === 30 ? BUDGETS.web : undefined;
      // a draft is the page at half scale: an odd side (4:5 gives 540x675) is cropped to even, as libx264 needs
      await encode(fr, out, { crf, wav, budget, vf: v.draft ? 'crop=trunc(iw/2)*2:trunc(ih/2)*2' : undefined });
      const p = await probe(out);
      process.stdout.write(`${rel(out)}: ${p.duration.toFixed(3)} s, ${p.width}x${p.height}, ${p.fps} fps, ${p.audio ? 'with sound' : 'muted'}\n`);
    } finally {
      if (args.keep) process.stdout.write(`frames kept in ${fr.dir}\n`);
      else fs.rmSync(fr.dir, { recursive: true, force: true });
    }
  } finally {
    await server.close();
  }
}

main().catch((err) => { process.stderr.write(`${err instanceof Error ? err.stack ?? err.message : String(err)}\n`); process.exit(1); });
