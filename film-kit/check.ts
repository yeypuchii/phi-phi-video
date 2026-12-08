#!/usr/bin/env tsx
/**
 * Check a rendered film before you publish it.
 *
 *   npx tsx check.ts <slug>        (or --film <slug>) [--variant <id>]
 *
 * It reads output/<slug>/bundle/ (render.ts --bundle writes it) and the film
 * folder, and reports:
 *   - duration: every video within one frame (plus 50 ms) of the page's window.DUR
 *   - size budgets: web ≤ 10 MiB, loop ≤ 8 MiB, 720p loop ≤ 3 MiB
 *   - sound: the master, the web file and the reel have audio, the loops are
 *     muted. Loudness by ffmpeg volumedetect: FAIL above -0.3 dB peak, WARN when
 *     the mean is outside -19 to -12 dB.
 *   - loop seam: the last frame of each loop against its first (mean absolute
 *     difference on a grey 64x36 thumbnail, 0 to 255): FAIL above 8, WARN above 3
 *   - copy: none of the forbidden strings (film.json copy.forbid, default the
 *     em-dash) in SCRIPT.md, transcript.md or main.js
 *   - claims (when claims.md exists, or film.json claims.required is true): each
 *     time in the "On-screen copy" table of SCRIPT.md has a claims.md row with a
 *     source, and each file:line that a source names exists under the claims root
 *   - chapters.json, the poster and transcript.md exist; the stills folders
 * With --variant it reads output/<slug>/<id>/ against the length of that
 * variant, and checks the variant file (variants/<id>.json) for forbidden
 * strings. A variant needs only <slug>-web.mp4 (render.ts --variant <id> --fps 30).
 * It checks the master when it exists.
 * In both modes it checks <slug>-share.mp4 when share.ts wrote it: a short side
 * of 720, 30 fps, at most 16 MiB, and SHARE_AUDIO (-14 LUFS within 0.5 LU, true
 * peak at or below -1 dBTP).
 * Exits 1 when anything FAILs.
 */
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import {
  BUDGETS, SHARE_AUDIO, assertFilm, bundleDir, claimsRoot, ebur128, ffmpegBin, filmConfig, filmDir, fmtBytes, launchBrowser, meetsShareAudio, openFilm, outDir, parseArgs, probe, rel, run, serveKit,
} from './lib';

type Level = 'PASS' | 'WARN' | 'FAIL';
const results: { level: Level; what: string; detail: string }[] = [];
const report = (level: Level, what: string, detail: string) => { results.push({ level, what, detail }); };

async function pageDur(slug: string, variant?: string): Promise<number> {
  const server = await serveKit();
  const browser = await launchBrowser();
  try {
    const film = await openFilm(browser, server.origin, slug, { variant });
    return film.dur;
  } finally {
    await browser.close();
    await server.close();
  }
}

/** volumedetect's mean and max, in dB. */
async function loudness(file: string): Promise<{ mean: number; max: number }> {
  const { stderr } = await run(ffmpegBin(), ['-hide_banner', '-nostats', '-i', file, '-vn', '-af', 'volumedetect', '-f', 'null', '-'], { quiet: true });
  const mean = /mean_volume:\s*(-?[\d.]+) dB/.exec(stderr), max = /max_volume:\s*(-?[\d.]+) dB/.exec(stderr);
  if (!mean || !max) throw new Error(`volumedetect gave no reading for ${rel(file)}`);
  return { mean: Number(mean[1]), max: Number(max[1]) };
}

/** A grey 64x36 thumbnail of one frame: the first, or the last. */
async function thumb(file: string, which: 'first' | 'last'): Promise<Buffer> {
  const pre = which === 'last' ? ['-sseof', '-0.25'] : [];
  const { stdout } = await runBinary(ffmpegBin(), ['-hide_banner', '-loglevel', 'error', ...pre, '-i', file, '-vf', 'scale=64:36,format=gray', '-f', 'rawvideo', '-']);
  const size = 64 * 36;
  if (stdout.length < size) throw new Error(`no frame from ${rel(file)}`);
  return which === 'last' ? stdout.subarray(stdout.length - size) : stdout.subarray(0, size);
}

function runBinary(cmd: string, args: string[]): Promise<{ stdout: Buffer }> {
  return new Promise((resolve, reject) => {
    const p = spawn(cmd, args);
    const out: Buffer[] = [], err: Buffer[] = [];
    p.stdout.on('data', (d: Buffer) => out.push(d));
    p.stderr.on('data', (d: Buffer) => err.push(d));
    p.on('close', (code) => (code === 0 ? resolve({ stdout: Buffer.concat(out) }) : reject(new Error(`${cmd} exited ${code}: ${Buffer.concat(err).toString()}`))));
  });
}

/** Rows of the first markdown table after `heading` (or the first table of all), as trimmed cells. */
function tableRows(md: string, heading?: string): string[][] {
  let text = md;
  if (heading) {
    const i = md.search(new RegExp(`^#+\\s*${heading}\\s*$`, 'mi'));
    if (i < 0) return [];
    text = md.slice(i).split('\n').slice(1).join('\n');
  }
  const lines = text.split('\n');
  const start = lines.findIndex((l) => l.trim().startsWith('|'));
  if (start < 0) return [];
  const rows: string[][] = [];
  for (const l of lines.slice(start)) {
    if (!l.trim().startsWith('|')) break;
    const cells = l.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim());
    if (cells.every((c) => /^:?-+:?$/.test(c))) continue;
    rows.push(cells);
  }
  return rows.slice(1); // drop the header
}

function checkCopy(slug: string, variant?: string): void {
  const dir = filmDir(slug);
  const forbid = filmConfig(slug).copy?.forbid ?? ['—'];
  if (!forbid.length) { report('PASS', 'copy', 'no forbidden strings (film.json copy.forbid is empty)'); return; }
  const shown = forbid.map((f) => (f === '—' ? 'em-dash' : JSON.stringify(f))).join(', ');
  for (const f of ['SCRIPT.md', 'transcript.md', 'main.js', ...(variant ? [`variants/${variant}.json`] : [])]) {
    const p = path.join(dir, f);
    if (!fs.existsSync(p)) { report(f === 'main.js' ? 'FAIL' : 'WARN', `copy: ${f}`, `missing (${rel(p)})`); continue; }
    const hits = fs.readFileSync(p, 'utf8').split('\n').flatMap((l, i) => (forbid.some((s) => l.includes(s)) ? [i + 1] : []));
    report(hits.length ? 'FAIL' : 'PASS', `copy: ${f}`, hits.length ? `forbidden string (${shown}) on line ${hits.join(', ')}` : `none of ${shown}`);
  }
}

function checkClaims(slug: string): void {
  const dir = filmDir(slug);
  const scriptP = path.join(dir, 'SCRIPT.md'), claimsP = path.join(dir, 'claims.md');
  const required = filmConfig(slug).claims?.required ?? fs.existsSync(claimsP);
  if (!required) { report('PASS', 'claims', 'off for this film (no claims.md, and film.json does not set claims.required)'); return; }
  if (!fs.existsSync(scriptP) || !fs.existsSync(claimsP)) { report('FAIL', 'claims', `needs ${rel(scriptP)} and ${rel(claimsP)}`); return; }
  const beats = tableRows(fs.readFileSync(scriptP, 'utf8'), 'On-screen copy').map((r) => r[0]).filter(Boolean);
  if (!beats.length) { report('FAIL', 'claims', 'SCRIPT.md has no "## On-screen copy" table'); return; }
  const claims = tableRows(fs.readFileSync(claimsP, 'utf8')).map((r) => ({ time: r[0], claim: r[1] ?? '', source: r[r.length - 1] ?? '' }));
  const unsourced = claims.filter((c) => !c.source || c.source === c.claim);
  const missing = [...new Set(beats)].filter((b) => !claims.some((c) => c.time === b && c.source));
  report(missing.length ? 'FAIL' : 'PASS', 'claims: every beat', missing.length ? `no claims.md row for ${missing.join(', ')}` : `${new Set(beats).size} beats, ${claims.length} rows`);
  if (unsourced.length) report('FAIL', 'claims: sources', `${unsourced.length} rows with no source (${unsourced.map((c) => c.time).join(', ')})`);
  // Each path that a source names exists, and its line is inside the file. A path
  // segment can be a route group or a dynamic segment: app/(site)/blog/[slug]/page.tsx
  const root = claimsRoot(slug);
  const seg = String.raw`(?:[\w@.-]|\([\w-]+\)|\[[\w.-]+\])+`;
  const filePath = new RegExp(String.raw`(${seg}(?:/${seg})*\.[a-z]{2,5})(?::(\d+))?`, 'g');
  const bad: string[] = [];
  let named = 0;
  for (const c of claims) {
    for (const m of c.source.matchAll(filePath)) {
      const [, file, line] = m;
      if (!file.includes('/') && !line) continue;   // a bare word with a dot, not a path
      named++;
      const abs = path.resolve(root, file);
      if (!fs.existsSync(abs)) { bad.push(`${file} (missing)`); continue; }
      if (line && Number(line) > fs.readFileSync(abs, 'utf8').split('\n').length) bad.push(`${file}:${line} (past the end)`);
    }
  }
  report(bad.length ? 'FAIL' : 'PASS', 'claims: source files', bad.length ? `${bad.join('; ')} (root ${rel(root)})` : `${named} file:line sources resolve under ${rel(root) === "." ? "film-kit/" : rel(root)}`);
}

/** One video: its length against the page, its size against a budget, its frame, and its sound. */
async function checkVideo(p: string, label: string, dur: number, o: { budget?: number; sound?: boolean; loop?: boolean; frame?: { short: number; fps: number } } = {}): Promise<void> {
  const pr = await probe(p);
  const tol = 1 / (pr.fps || 30) + 0.05;
  report(Math.abs(pr.duration - dur) <= tol ? 'PASS' : 'FAIL', `${label}: duration`, `${pr.duration.toFixed(3)} s against DUR ${dur} (${pr.width}x${pr.height}, ${pr.fps} fps)`);
  if (o.budget !== undefined) report(pr.size <= o.budget ? 'PASS' : 'FAIL', `${label}: size`, `${fmtBytes(pr.size)} of ${fmtBytes(o.budget)}`);
  else report('PASS', `${label}: size`, `${fmtBytes(pr.size)} (no budget)`);
  if (o.frame) {
    const short = Math.min(pr.width ?? 0, pr.height ?? 0);
    report(short === o.frame.short && Math.round(pr.fps ?? 0) === o.frame.fps ? 'PASS' : 'FAIL', `${label}: frame`, `${pr.width}x${pr.height} at ${pr.fps} fps, needs a short side of ${o.frame.short} at ${o.frame.fps} fps`);
  }
  const sound = o.sound ?? true;
  if (sound !== pr.audio) report('FAIL', `${label}: sound`, sound ? 'no audio stream' : 'the loop must be muted');
  else if (pr.audio) {
    const l = await loudness(p);
    report(l.max > -0.3 ? 'FAIL' : l.mean < -19 || l.mean > -12 ? 'WARN' : 'PASS', `${label}: loudness`, `mean ${l.mean.toFixed(1)} dB, peak ${l.max.toFixed(1)} dB`);
  } else report('PASS', `${label}: sound`, 'muted');
  if (o.loop) {
    const [a, b] = await Promise.all([thumb(p, 'first'), thumb(p, 'last')]);
    let sum = 0; for (let i = 0; i < a.length; i++) sum += Math.abs(a[i] - b[i]);
    const d = sum / a.length;
    report(d > 8 ? 'FAIL' : d > 3 ? 'WARN' : 'PASS', `${label}: loop seam`, `first against last frame ${d.toFixed(2)} / 255`);
  }
}

async function checkBundle(slug: string, dur: number): Promise<void> {
  const out = bundleDir(slug);
  const files = [
    { name: `${slug}.mp4`, sound: true },
    { name: `${slug}-web.mp4`, sound: true, budget: BUDGETS.web },
    { name: `${slug}-loop.mp4`, sound: false, budget: BUDGETS.loop, loop: true },
    { name: `${slug}-loop-720.mp4`, sound: false, budget: BUDGETS.loop720, loop: true },
    { name: `${slug}-reel.mp4`, sound: true, loop: true, optional: true },
  ];
  for (const f of files) {
    const p = path.join(out, f.name);
    if (!fs.existsSync(p)) { if (!f.optional) report('FAIL', f.name, `missing, run render.ts --film ${slug} --bundle`); continue; }
    await checkVideo(p, f.name, dur, f);
  }
  const poster = path.join(out, `${slug}-poster.jpg`);
  report(fs.existsSync(poster) ? 'PASS' : 'FAIL', 'poster', rel(poster));
  const ch = path.join(out, 'chapters.json');
  if (!fs.existsSync(ch)) report('WARN', 'chapters.json', 'missing (the page sets no window.CHAPTERS)');
  else {
    const list = JSON.parse(fs.readFileSync(ch, 'utf8')) as { seek?: number; title?: string }[];
    const ok = Array.isArray(list) && list.length > 0 && list.every((c) => typeof c.seek === 'number' && c.seek < dur && c.title);
    report(ok ? 'PASS' : 'FAIL', 'chapters.json', `${Array.isArray(list) ? list.length : 0} chapters`);
  }
  const tr = path.join(out, 'transcript.md');
  report(fs.existsSync(tr) ? 'PASS' : 'FAIL', 'transcript.md', rel(tr));
}

async function checkVariant(slug: string, variant: string, dur: number): Promise<void> {
  const out = outDir(slug, variant);
  const web = path.join(out, `${slug}-web.mp4`);
  if (fs.existsSync(web)) await checkVideo(web, `${variant}/${slug}-web.mp4`, dur, { budget: BUDGETS.web });
  else report('FAIL', `${variant}/${slug}-web.mp4`, `missing, run render.ts --film ${slug} --variant ${variant} --fps 30`);
  const master = path.join(out, `${slug}.mp4`);
  if (fs.existsSync(master)) await checkVideo(master, `${variant}/${slug}.mp4`, dur);
}

async function checkShare(slug: string, dur: number, variant?: string): Promise<void> {
  const p = path.join(outDir(slug, variant), `${slug}-share.mp4`);
  const label = `${variant ? `${variant}/` : ''}${slug}-share.mp4`;
  if (!fs.existsSync(p)) { report('PASS', label, 'not encoded (share.ts writes it; optional)'); return; }
  await checkVideo(p, label, dur, { budget: BUDGETS.share, frame: { short: 720, fps: 30 } });
  const e = await ebur128(p), a = SHARE_AUDIO;
  report(meetsShareAudio(e) ? 'PASS' : 'FAIL', `${label}: R128`, `${e.i.toFixed(1)} LUFS (needs ${a.lufs} ± ${a.tolerance}), true peak ${e.tp.toFixed(1)} dBTP (needs ≤ ${a.maxTruePeak})`);
}

async function main(): Promise<void> {
  const args = parseArgs();
  const slug = assertFilm((args.film as string | undefined) ?? args._[0]);
  const variant = typeof args.variant === 'string' ? args.variant : undefined;
  if (variant && !fs.existsSync(path.join(filmDir(slug), 'variants', `${variant}.json`))) throw new Error(`no variant ${variant} in ${rel(path.join(filmDir(slug), 'variants'))}`);
  const dur = await pageDur(slug, variant);
  checkCopy(slug, variant);
  checkClaims(slug);
  if (variant) await checkVariant(slug, variant, dur);
  else await checkBundle(slug, dur);
  await checkShare(slug, dur, variant);
  const w = Math.max(...results.map((r) => r.what.length));
  for (const r of results) process.stdout.write(`${r.level.padEnd(4)}  ${r.what.padEnd(w)}  ${r.detail}\n`);
  const out = outDir(slug, variant);
  const stillDirs = fs.existsSync(out) ? fs.readdirSync(out).filter((d) => d.startsWith('stills')) : [];
  for (const d of stillDirs) process.stdout.write(`stills  ${rel(path.join(out, d))} (${fs.readdirSync(path.join(out, d)).filter((f) => f.endsWith('.png')).length} PNGs)\n`);
  if (!stillDirs.length) process.stdout.write(`stills  none yet: render.ts --film ${slug} --stills 2,7.5,13\n`);
  const fails = results.filter((r) => r.level === 'FAIL').length, warns = results.filter((r) => r.level === 'WARN').length;
  process.stdout.write(`\n${slug}${variant ? ` ${variant}` : ''}: ${fails ? `${fails} FAIL` : 'pass'}${warns ? `, ${warns} WARN` : ''}\n`);
  if (fails) process.exit(1);
}

main().catch((err) => { process.stderr.write(`${err instanceof Error ? err.stack ?? err.message : String(err)}\n`); process.exit(1); });
