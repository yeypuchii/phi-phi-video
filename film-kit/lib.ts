/**
 * Shared plumbing for the film kit's command-line tools (render, audio, check,
 * share, narrate, align). README.md is the manual.
 *
 * Nothing here knows about one film or one language. A film is a folder
 * films/<slug>/ whose index.html exposes `window.render(t)`, `window.DUR` and
 * `window.__ready`. Every generated file goes to output/<slug>/ or to a temp
 * dir for each run, never into the source tree. The one exception is
 * narration: text to speech is not deterministic and a person approves a take
 * by listening, so a take is source. It is kept in the film's own voice/
 * folder with its alignment and its cues.
 */
import { spawn, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import dotenv from 'dotenv';
import type { Browser, Page } from 'playwright-core';

/** film-kit/: the tools, kit/, films/ and output/. The static server serves this folder. */
export const KIT_DIR = __dirname;
/** The repository root: its .env holds the keys (never commit it). */
export const REPO_DIR = path.resolve(KIT_DIR, '..');
export const FILMS_DIR = path.join(KIT_DIR, 'films');
export const OUTPUT_DIR = path.join(KIT_DIR, 'output');
export const VENV_PYTHON = path.join(KIT_DIR, '.venv', 'bin', 'python');

/** Keys and paths come from the shell first, then <repo>/.env, then film-kit/.env. dotenv never overrides a set variable. */
export function loadEnv(): void {
  dotenv.config({ path: path.join(REPO_DIR, '.env'), quiet: true });
  dotenv.config({ path: path.join(KIT_DIR, '.env'), quiet: true });
}
loadEnv();

export const filmDir = (slug: string) => path.join(FILMS_DIR, slug);
/** Where the renders of a film go. A `--variant` render gets its own folder under it. */
export const outDir = (slug: string, variant?: string) => path.join(OUTPUT_DIR, slug, ...(variant ? [variant] : []));
/** The published set of a film (render.ts --bundle). */
export const bundleDir = (slug: string, variant?: string) => path.join(outDir(slug, variant), 'bundle');
/** A path for a message: relative to film-kit/ when it is inside it. */
export const rel = (p: string) => {
  const r = path.relative(KIT_DIR, p);
  return !r.startsWith('..') && !path.isAbsolute(r) ? r || '.' : p;
};

/* ---------------- film.json ---------------- */

/**
 * The optional film.json of a film. Only the tools read it; the page sets its
 * own look with boot({ brand }).
 *   narration  the ElevenLabs voice and model for narrate.ts
 *   claims     the claims gate of check.ts: required (default: claims.md exists)
 *              and root (the folder that file:line sources resolve against)
 *   copy       forbid: strings that must not occur in the copy (default: the em-dash)
 */
export interface FilmConfig {
  title?: string;
  narration?: { voiceId?: string; modelId?: string; languageCode?: string; stability?: number; similarityBoost?: number; format?: string };
  claims?: { required?: boolean; root?: string };
  copy?: { forbid?: string[] };
}

export function filmConfig(slug: string): FilmConfig {
  const p = path.join(filmDir(slug), 'film.json');
  if (!fs.existsSync(p)) return {};
  try {
    return JSON.parse(fs.readFileSync(p, 'utf8')) as FilmConfig;
  } catch (err) {
    throw new Error(`${rel(p)} is not valid JSON: ${String(err)}`);
  }
}

/**
 * The folder that the file:line sources of claims.md resolve against: film.json
 * claims.root (relative to the film folder), then CLAIMS_ROOT (relative to
 * film-kit/ when not absolute), then the film folder.
 */
export function claimsRoot(slug: string): string {
  const cfg = filmConfig(slug);
  if (cfg.claims?.root) return path.resolve(filmDir(slug), cfg.claims.root);
  if (process.env.CLAIMS_ROOT) return path.resolve(KIT_DIR, process.env.CLAIMS_ROOT);
  return filmDir(slug);
}

/**
 * `--variant <id>`: one version of a film from the same source (for example a
 * language in one narrator voice, `<film>/variants/<id>.json`). render.ts puts
 * it in the page's query as `v=<id>`, audio.ts in the env of audio.py as
 * FILM_VARIANT. The id has lower-case letters, digits and dashes, and never
 * contains "reel" or "loop", because core.js looks for those words in the query.
 */
export function variantArg(v: unknown): string | undefined {
  if (v === undefined) return undefined;
  if (typeof v !== 'string' || !/^[a-z0-9][a-z0-9-]*$/.test(v) || /reel|loop/.test(v)) throw new Error(`--variant needs an id like en-female (lower-case letters, digits, dashes; never "reel" or "loop"), got ${String(v)}`);
  return v;
}

export function assertFilm(slug: string | undefined): string {
  if (!slug || !/^[a-z0-9][a-z0-9-]*$/.test(slug)) throw new Error(`--film <slug> is required (got ${slug ?? 'nothing'})`);
  const index = path.join(filmDir(slug), 'index.html');
  if (!fs.existsSync(index)) throw new Error(`No film at ${rel(index)}`);
  return slug;
}

export type Args = { _: string[]; [k: string]: string | boolean | string[] };

/** `--key value`, `--key=value` and bare `--flag` (true). Positionals go in `_`. */
export function parseArgs(argv = process.argv.slice(2)): Args {
  const out: Args = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith('--')) { out._.push(a); continue; }
    const eq = a.indexOf('=');
    if (eq > 0) { out[a.slice(2, eq)] = a.slice(eq + 1); continue; }
    const next = argv[i + 1];
    if (next !== undefined && !next.startsWith('--')) { out[a.slice(2)] = next; i++; } else out[a.slice(2)] = true;
  }
  return out;
}

export const num = (v: unknown, fallback?: number): number | undefined => {
  if (v === undefined || v === true || v === false) return fallback;
  const n = Number(v);
  if (!Number.isFinite(n)) throw new Error(`Not a number: ${String(v)}`);
  return n;
};

/* ---------------- binaries ---------------- */

function onPath(bin: string): string | null {
  const r = spawnSync(process.platform === 'win32' ? 'where' : 'which', [bin], { encoding: 'utf8' });
  return r.status === 0 ? r.stdout.split('\n')[0].trim() : null;
}

let ffmpegCache: string | undefined;
/** FFMPEG_PATH, then Homebrew's ffmpeg, then ffmpeg on PATH. */
export function ffmpegBin(): string {
  if (ffmpegCache) return ffmpegCache;
  const candidates = [process.env.FFMPEG_PATH, '/opt/homebrew/bin/ffmpeg', '/usr/local/bin/ffmpeg', onPath('ffmpeg')];
  for (const c of candidates) if (c && fs.existsSync(c)) return (ffmpegCache = c);
  throw new Error('ffmpeg not found: install it (brew install ffmpeg, apt install ffmpeg) or set FFMPEG_PATH');
}

/** ffprobe next to ffmpeg, or on PATH. Without it, probe() reads `ffmpeg -i`. */
export function ffprobeBin(): string | null {
  const sibling = path.join(path.dirname(ffmpegBin()), 'ffprobe');
  if (fs.existsSync(sibling)) return sibling;
  return onPath('ffprobe');
}

export function run(cmd: string, args: string[], opts: { cwd?: string; env?: NodeJS.ProcessEnv; quiet?: boolean } = {}): Promise<{ stdout: string; stderr: string }> {
  return new Promise((resolve, reject) => {
    const p = spawn(cmd, args, { cwd: opts.cwd, env: opts.env ?? process.env });
    let stdout = '', stderr = '';
    p.stdout.on('data', (d) => { stdout += d; if (!opts.quiet) process.stdout.write(d); });
    p.stderr.on('data', (d) => { stderr += d; });
    p.on('error', reject);
    p.on('close', (code) => {
      if (code === 0) resolve({ stdout, stderr });
      else reject(new Error(`${path.basename(cmd)} exited ${code}\n${stderr.slice(-2000)}`));
    });
  });
}

export const ffmpeg = (args: string[]) => run(ffmpegBin(), ['-y', '-hide_banner', '-loglevel', 'error', ...args], { quiet: true });

export interface Probe { duration: number; width?: number; height?: number; fps?: number; frames?: number; audio: boolean; size: number }

export async function probe(file: string): Promise<Probe> {
  const size = fs.statSync(file).size;
  const fp = ffprobeBin();
  if (fp) {
    const { stdout } = await run(fp, ['-v', 'error', '-show_entries', 'format=duration:stream=codec_type,width,height,avg_frame_rate,nb_frames', '-of', 'json', file], { quiet: true });
    const j = JSON.parse(stdout) as { format: { duration: string }; streams: { codec_type: string; width?: number; height?: number; avg_frame_rate?: string; nb_frames?: string }[] };
    const v = j.streams.find((s) => s.codec_type === 'video');
    const [a, b] = (v?.avg_frame_rate ?? '0/1').split('/').map(Number);
    return { duration: Number(j.format.duration), width: v?.width, height: v?.height, fps: b ? a / b : undefined, frames: v?.nb_frames ? Number(v.nb_frames) : undefined, audio: j.streams.some((s) => s.codec_type === 'audio'), size };
  }
  const r = spawnSync(ffmpegBin(), ['-hide_banner', '-i', file], { encoding: 'utf8' });
  const m = /Duration: (\d+):(\d+):([\d.]+)/.exec(r.stderr);
  const dim = /Video: .*?, (\d{2,5})x(\d{2,5})/.exec(r.stderr);
  const fps = /([\d.]+) fps/.exec(r.stderr);
  return {
    duration: m ? Number(m[1]) * 3600 + Number(m[2]) * 60 + Number(m[3]) : NaN,
    width: dim ? Number(dim[1]) : undefined, height: dim ? Number(dim[2]) : undefined,
    fps: fps ? Number(fps[1]) : undefined, audio: /Audio: /.test(r.stderr), size,
  };
}

/* ---------------- the page ---------------- */

export interface FilmMeta { canvas: { w: number; h: number }; reel: { w: number; h: number } | null; stillsOnly: boolean }

/**
 * The canvas of a film comes from `<meta name="film-canvas" content="1920x1080">`
 * and its vertical framing from `<meta name="film-reel" content="1080x1920">`.
 * The default canvas is 1920x1080. A film without `film-reel` has no reel in
 * the bundle (an explicit --reel still works).
 */
export function filmMeta(slug: string): FilmMeta {
  const html = fs.readFileSync(path.join(filmDir(slug), 'index.html'), 'utf8');
  const size = (name: string) => {
    const m = new RegExp(`<meta\\s+name="${name}"\\s+content="(\\d+)x(\\d+)"`).exec(html);
    return m ? { w: Number(m[1]), h: Number(m[2]) } : null;
  };
  return { canvas: size('film-canvas') ?? { w: 1920, h: 1080 }, reel: size('film-reel'), stillsOnly: /<meta\s+name="film-stills-only"/.test(html) };
}

const MIME: Record<string, string> = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png',
  '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.woff2': 'font/woff2', '.woff': 'font/woff',
  '.ttf': 'font/ttf', '.otf': 'font/otf', '.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.txt': 'text/plain; charset=utf-8',
};

/**
 * Serve film-kit/ over HTTP on a free port. HTTP, not file://, because the
 * pages load ES modules, and Chromium refuses them from file://. A page at
 * films/<slug>/index.html links ../../kit/ and the fonts in ../../node_modules/.
 * The server refuses .venv, output and any .env file.
 */
export async function serveKit(): Promise<{ origin: string; close: () => Promise<void> }> {
  const root = KIT_DIR;
  const blocked = [path.join(root, '.venv'), path.join(root, 'output')];
  const server = http.createServer((req, res) => {
    const url = new URL(req.url ?? '/', 'http://x');
    let file = path.join(root, decodeURIComponent(url.pathname));
    if (url.pathname.endsWith('/')) file = path.join(file, 'index.html');
    const inside = file.startsWith(root + path.sep);
    const refused = blocked.some((b) => file === b || file.startsWith(b + path.sep)) || /(^|[\\/])\.env/.test(path.relative(root, file));
    if (!inside || refused || !fs.existsSync(file) || !fs.statSync(file).isFile()) {
      res.writeHead(404); res.end(); return;
    }
    res.writeHead(200, { 'content-type': MIME[path.extname(file).toLowerCase()] ?? 'application/octet-stream', 'cache-control': 'no-store' });
    fs.createReadStream(file).pipe(res);
  });
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address() as { port: number };
  return {
    origin: `http://127.0.0.1:${port}`,
    close: () => new Promise((resolve) => { server.closeAllConnections(); server.close(() => resolve()); }),
  };
}

function playwrightCache(): string {
  if (process.env.PLAYWRIGHT_BROWSERS_PATH) return process.env.PLAYWRIGHT_BROWSERS_PATH;
  if (process.platform === 'darwin') return path.join(os.homedir(), 'Library', 'Caches', 'ms-playwright');
  if (process.platform === 'win32') return path.join(os.homedir(), 'AppData', 'Local', 'ms-playwright');
  return path.join(os.homedir(), '.cache', 'ms-playwright');
}

/** The newest chrome-headless-shell in the Playwright cache, for when it is not the revision that playwright-core pins. */
function installedHeadlessShell(): string | null {
  const cache = playwrightCache();
  if (!fs.existsSync(cache)) return null;
  const dirs = fs.readdirSync(cache)
    .map((d) => /^chromium_headless_shell-(\d+)$/.exec(d))
    .filter((m): m is RegExpExecArray => !!m)
    .sort((a, b) => Number(b[1]) - Number(a[1]));
  for (const m of dirs) {
    const base = path.join(cache, m[0]);
    for (const sub of fs.readdirSync(base)) {
      for (const name of ['chrome-headless-shell', 'chrome-headless-shell.exe']) {
        const bin = path.join(base, sub, name);
        if (sub.startsWith('chrome-headless-shell-') && fs.existsSync(bin)) return bin;
      }
    }
  }
  return null;
}

let chromiumPath: string | undefined;
/**
 * Headless Chromium. The revision that playwright-core pins is not always the
 * one installed, so fall back to the newest installed headless shell, or use
 * FILM_CHROMIUM_PATH when it is set.
 */
export async function launchBrowser(): Promise<Browser> {
  const { chromium } = await import('playwright-core');
  const explicit = process.env.FILM_CHROMIUM_PATH?.trim() || chromiumPath;
  if (explicit) return chromium.launch({ executablePath: explicit });
  try {
    return await chromium.launch();
  } catch (err) {
    if (!/Executable doesn't exist/.test(String(err))) throw err;
    const bin = installedHeadlessShell();
    if (!bin) throw new Error(`No Chromium found. Run \`npx playwright-core install chromium-headless-shell\` or set FILM_CHROMIUM_PATH.\n${String(err)}`);
    chromiumPath = bin;
    return chromium.launch({ executablePath: bin });
  }
}

export interface Variant { reel?: boolean; loop?: boolean; draft?: boolean; variant?: string }

export const queryOf = (v: Variant) => {
  const flags = [v.reel && 'reel', v.loop && 'loop', v.variant && `v=${v.variant}`].filter(Boolean);
  return flags.length ? `?${flags.join('&')}` : '';
};

/** A draft renders the same layout at half the pixels: 960x540 for a 1920x1080 film. */
export const DRAFT_SCALE = 0.5;

export interface OpenFilm { page: Page; dur: number; errors: string[]; logs: string[]; size: { w: number; h: number } }

/** Open a film at its canvas size, wait for `__ready`, and return `DUR`. */
export async function openFilm(browser: Browser, origin: string, slug: string, v: Variant): Promise<OpenFilm> {
  const meta = filmMeta(slug);
  const size = v.reel ? (meta.reel ?? { w: 1080, h: 1920 }) : meta.canvas;
  const page = await browser.newPage({ viewport: { width: size.w, height: size.h }, deviceScaleFactor: v.draft ? DRAFT_SCALE : 1 });
  const errors: string[] = [], logs: string[] = [];
  page.on('console', (m) => logs.push(m.text()));
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.goto(`${origin}/films/${slug}/index.html${queryOf(v)}`);
  const ready = page.evaluate('window.__ready');
  const timeout = new Promise((_, reject) => setTimeout(() => reject(new Error(`${slug}: window.__ready did not resolve in 60 s. ${errors.join(' | ')}`)), 60_000));
  await Promise.race([ready, timeout]);
  const dur = await page.evaluate('window.DUR') as number;
  if (!(typeof dur === 'number' && dur > 0)) throw new Error(`${slug}: window.DUR is not a positive number (${String(dur)})`);
  return { page, dur, errors, logs, size };
}

export function tempDir(prefix: string): string {
  return fs.mkdtempSync(path.join(os.tmpdir(), `film-${prefix}-`));
}

/** Sizes in MiB (2^20 bytes), the unit of the budgets. */
const MiB = 1_048_576;
export const fmtBytes = (n: number) => `${(n / MiB).toFixed(2)} MiB`;

/**
 * Size budgets of the published files, in MiB: a web file that starts fast,
 * a muted background loop, a small 720p loop, and the share file (16 MiB is
 * the common attachment limit of chat apps).
 */
export const BUDGETS = { web: 10 * MiB, loop: 8 * MiB, loop720: 3 * MiB, share: 16 * MiB } as const;

/**
 * The sound of a share file (share.ts writes it, check.ts reads it). Every film
 * plays at one loudness: `lufs` within `tolerance` LU, and a true peak at or
 * below `maxTruePeak` dBTP. The limiter holds sample peaks at `limitDb` dBFS.
 */
export const SHARE_AUDIO = { lufs: -14, tolerance: 0.5, limitDb: -1.5, maxTruePeak: -1.0 } as const;

/** True when a reading meets SHARE_AUDIO. */
export function meetsShareAudio(e: { i: number; tp: number }): boolean {
  return Math.abs(e.i - SHARE_AUDIO.lufs) <= SHARE_AUDIO.tolerance && e.tp <= SHARE_AUDIO.maxTruePeak;
}

/** EBU R128 integrated loudness (LUFS) and true peak (dBTP) of the sound of a file, after an optional audio filter. */
export async function ebur128(file: string, af?: string): Promise<{ i: number; tp: number }> {
  const { stderr } = await run(ffmpegBin(), ['-hide_banner', '-nostats', '-i', file, '-vn', '-af', `${af ? `${af},` : ''}ebur128=peak=true`, '-f', 'null', '-'], { quiet: true });
  const s = stderr.slice(stderr.lastIndexOf('Summary:'));
  const i = /I:\s*(-?[\d.]+) LUFS/.exec(s), tp = /Peak:\s*(-?[\d.]+) dBFS/.exec(s);
  if (!i || !tp) throw new Error(`ebur128 gave no reading for ${rel(file)}`);
  return { i: Number(i[1]), tp: Number(tp[1]) };
}

/* ---------------- narration (narrate.ts, align.ts) ---------------- */

/** The ElevenLabs CLI. It reads ELEVENLABS_API_KEY from the environment. */
export const ELEVENLABS = process.env.ELEVENLABS_CLI?.trim() || 'elevenlabs';
export const voiceDir = (slug: string) => path.join(filmDir(slug), 'voice');

/** A short content hash: the cache key of a take (the text and every setting). */
export const hashOf = (o: unknown) => createHash('sha256').update(JSON.stringify(o)).digest('hex').slice(0, 12);

/** Quote one argument for a shell, so that you can paste a printed command as it is. */
export const shellQuote = (a: string) => (/^[\w@%+=:,./-]+$/.test(a) ? a : `'${a.replace(/'/g, `'\\''`)}'`);

/** --text "..." or --text-file <path>, trimmed. Audio tags like [warmly] pass through. */
export function textArg(args: Args): string {
  const t = typeof args['text-file'] === 'string' ? fs.readFileSync(path.resolve(args['text-file']), 'utf8') : typeof args.text === 'string' ? args.text : '';
  if (!t.trim()) throw new Error('--text "..." or --text-file <path> is required');
  return t.trim();
}

/** Character usage from `elevenlabs user subscription get` (a read: it costs nothing). */
export async function elevenUsage(): Promise<{ used: number; limit: number; tier: string }> {
  const { stdout } = await run(ELEVENLABS, ['user', 'subscription', 'get', '--format', 'json'], { quiet: true });
  const s = JSON.parse(stdout) as { character_count: number; character_limit: number; tier: string };
  return { used: s.character_count, limit: s.character_limit, tier: s.tier };
}
