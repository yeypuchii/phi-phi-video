#!/usr/bin/env tsx
/**
 * Synthesize the soundtrack of a film: run films/<slug>/audio.py inside the
 * kit's venv (numpy and scipy, pinned in requirements.txt) and leave the result
 * at output/<slug>/soundtrack.wav, where render.ts muxes it.
 *
 *   npx tsx audio.ts --film <slug> [--variant <id>]
 *
 * With --variant, audio.py gets FILM_VARIANT=<id> and the soundtrack goes to
 * output/<slug>/<id>/.
 *
 * audio.py runs with output/<slug>/ as its working directory, so
 * `S.write(mix)` writes soundtrack.wav there and never next to the source.
 * PYTHONPATH holds kit/, so a film can `import sound as S`. The env also gives
 * FFMPEG (the ffmpeg binary, for sound.load()) and FILM_DIR (the film folder,
 * for a narration take in voice/).
 *
 * The venv is made on first use with FILM_PYTHON (default python3):
 * python -m venv .venv, then pip install -r requirements.txt.
 */
import fs from 'node:fs';
import path from 'node:path';
import { KIT_DIR, VENV_PYTHON, assertFilm, ffmpegBin, filmDir, outDir, parseArgs, rel, run, variantArg } from './lib';

export async function ensureVenv(): Promise<string> {
  if (fs.existsSync(VENV_PYTHON)) return VENV_PYTHON;
  const venv = path.dirname(path.dirname(VENV_PYTHON));
  const python = process.env.FILM_PYTHON?.trim() || 'python3';
  process.stdout.write(`Making the audio venv at ${rel(venv)} with ${python}\n`);
  await run(python, ['-m', 'venv', venv]);
  await run(VENV_PYTHON, ['-m', 'pip', 'install', '--quiet', '-r', path.join(KIT_DIR, 'requirements.txt')]);
  return VENV_PYTHON;
}

/** The soundtrack is stale when audio.py or the kit's sound.py is newer than it. */
export function soundtrackStale(slug: string, variant?: string): boolean {
  const wav = path.join(outDir(slug, variant), 'soundtrack.wav');
  const src = path.join(filmDir(slug), 'audio.py');
  if (!fs.existsSync(src)) return false;
  if (!fs.existsSync(wav)) return true;
  const built = fs.statSync(wav).mtimeMs;
  return [src, path.join(KIT_DIR, 'kit', 'sound.py')].some((f) => fs.existsSync(f) && fs.statSync(f).mtimeMs > built);
}

export async function buildSoundtrack(slug: string, variant?: string): Promise<string | null> {
  const src = path.join(filmDir(slug), 'audio.py');
  if (!fs.existsSync(src)) return null;
  const py = await ensureVenv();
  const out = outDir(slug, variant);
  fs.mkdirSync(out, { recursive: true });
  const env = {
    ...process.env,
    ...(variant ? { FILM_VARIANT: variant } : {}),
    PYTHONPATH: [path.join(KIT_DIR, 'kit'), process.env.PYTHONPATH].filter(Boolean).join(path.delimiter),
    FFMPEG: ffmpegBin(),
    FILM_DIR: filmDir(slug),
    // kit/sound.py is imported from the source tree: keep __pycache__ out of it.
    PYTHONDONTWRITEBYTECODE: '1',
  };
  const t0 = Date.now();
  await run(py, [src], { cwd: out, env });
  const wav = path.join(out, 'soundtrack.wav');
  if (!fs.existsSync(wav)) throw new Error(`${rel(src)} ran but wrote no soundtrack.wav in ${rel(out)}`);
  process.stdout.write(`soundtrack ${rel(wav)} (${((Date.now() - t0) / 1000).toFixed(1)} s)\n`);
  return wav;
}

async function main(): Promise<void> {
  const args = parseArgs();
  const slug = assertFilm(args.film as string | undefined);
  const wav = await buildSoundtrack(slug, variantArg(args.variant));
  if (!wav) throw new Error(`${slug} has no audio.py`);
}

if (require.main === module) {
  main().catch((err) => { process.stderr.write(`${err instanceof Error ? err.message : String(err)}\n`); process.exit(1); });
}
