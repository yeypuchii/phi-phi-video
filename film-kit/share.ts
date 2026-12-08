#!/usr/bin/env tsx
/**
 * Encode the share file of a film: a small file for chat apps and phones.
 * The short side is 720, at 30 fps, H.264 High 4.0, limited-range BT.709,
 * AAC 160k, faststart, and the sound at one loudness for every film.
 *
 *   npx tsx share.ts --film <slug> [--variant <id>] [--out <file.mp4>] [--sound-only]
 *
 * It reads the 60 fps master (so the picture is compressed only once) and its
 * soundtrack.wav: output/<slug>/bundle/<slug>.mp4 or output/<slug>/<slug>.mp4,
 * or output/<slug>/<id>/<slug>.mp4 with --variant. It writes
 * output/<slug>/[<id>/]<slug>-share.mp4, or --out.
 *
 * The sound: one gain brings the soundtrack to SHARE_AUDIO.lufs (-14 LUFS), and
 * a lookahead limiter holds the few peaks that the gain lifts above
 * SHARE_AUDIO.limitDb. The tool measures the loudness again after the limiter
 * and corrects the gain once. It exits 1 when the file misses the loudness or
 * the true peak.
 *
 * --sound-only keeps the picture of the file that is already at the output
 * path (a stream copy) and replaces only its sound. Use it on an approved file,
 * because a new x264 encode of the same master is not bit-identical.
 */
import fs from 'node:fs';
import path from 'node:path';
import { SHARE_AUDIO, assertFilm, bundleDir, ebur128, ffmpeg, fmtBytes, meetsShareAudio, outDir, parseArgs, probe, rel, tempDir, variantArg } from './lib';

const PICTURE = [
  '-vf', "scale='if(gt(iw,ih),-2,720)':'if(gt(iw,ih),720,-2)':flags=lanczos,fps=30,format=yuv420p,colorspace=space=bt709:ispace=bt470bg:primaries=bt709:iprimaries=bt709:trc=bt709:itrc=bt709:irange=pc:range=tv:format=yuv420p",
  '-color_range', 'tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
  '-c:v', 'libx264', '-profile:v', 'high', '-level:v', '4.0', '-preset', 'slow', '-crf', '23', '-maxrate', '1200k', '-bufsize', '2400k',
];

/** `level=0`: the limiter's auto level would raise every film to the limit. `latency=1` keeps the sound on the picture. */
const sound = (gainDb: number) =>
  `volume=${gainDb.toFixed(2)}dB,alimiter=limit=${(10 ** (SHARE_AUDIO.limitDb / 20)).toFixed(4)}:attack=5:release=50:level=0:latency=1`;

async function main(): Promise<void> {
  const args = parseArgs();
  const slug = assertFilm(typeof args.film === 'string' ? args.film : args._[0]);
  const variant = variantArg(args.variant);
  const src = outDir(slug, variant);
  const wav = path.join(src, 'soundtrack.wav');
  const masters = [path.join(bundleDir(slug, variant), `${slug}.mp4`), path.join(src, `${slug}.mp4`)];
  const master = masters.find((f) => fs.existsSync(f));
  if (!master) throw new Error(`no master at ${masters.map(rel).join(' or ')}: run render.ts --film ${slug}${variant ? ` --variant ${variant}` : ''}`);
  if (!fs.existsSync(wav)) throw new Error(`missing ${rel(wav)}: the film needs an audio.py (audio.ts --film ${slug})`);
  const out = typeof args.out === 'string' ? path.resolve(args.out) : path.join(src, `${slug}-share.mp4`);

  const before = await ebur128(wav);
  let gain = SHARE_AUDIO.lufs - before.i;
  gain += SHARE_AUDIO.lufs - (await ebur128(wav, sound(gain))).i;

  const soundArgs = ['-af', sound(gain), '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-ac', '2', '-movflags', '+faststart'];
  if (args['sound-only']) {
    if (!fs.existsSync(out)) throw new Error(`--sound-only needs the file at ${rel(out)}`);
    const tmp = path.join(tempDir('share'), path.basename(out));
    await ffmpeg(['-i', out, '-i', wav, '-map', '0:v:0', '-map', '1:a:0', '-shortest', '-c:v', 'copy', ...soundArgs, tmp]);
    fs.copyFileSync(tmp, out);
    fs.rmSync(path.dirname(tmp), { recursive: true, force: true });
  } else {
    fs.mkdirSync(path.dirname(out), { recursive: true });
    await ffmpeg(['-i', master, '-i', wav, '-map', '0:v:0', '-map', '1:a:0', '-shortest', ...PICTURE, ...soundArgs, out]);
  }

  const [e, pr] = await Promise.all([ebur128(out), probe(out)]);
  const ok = meetsShareAudio(e);
  process.stdout.write(
    `${rel(out)}: ${pr.duration.toFixed(3)} s, ${pr.width}x${pr.height}, ${fmtBytes(pr.size)}; soundtrack ${before.i.toFixed(1)} LUFS, gain ${gain >= 0 ? '+' : ''}${gain.toFixed(2)} dB; `
    + `file ${e.i.toFixed(1)} LUFS, true peak ${e.tp.toFixed(1)} dBTP: ${ok ? 'pass' : `FAIL (needs ${SHARE_AUDIO.lufs} ± ${SHARE_AUDIO.tolerance} LUFS, true peak ≤ ${SHARE_AUDIO.maxTruePeak})`}\n`,
  );
  if (!ok) process.exit(1);
}

main().catch((err) => { process.stderr.write(`${err instanceof Error ? err.stack ?? err.message : String(err)}\n`); process.exit(1); });
