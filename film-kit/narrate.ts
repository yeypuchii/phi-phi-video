#!/usr/bin/env tsx
/**
 * One narration take, through the ElevenLabs CLI (`elevenlabs text-to-speech convert`).
 *
 *   npx tsx narrate.ts --film <slug> (--text "..." | --text-file <f>)
 *        [--voice <voice id>] [--model eleven_v3] [--lang <code>] [--trailing "<tag>"]
 *        [--name <take>] [--seed N] [--format mp3_44100_192] (--dry-run | --spend)
 *
 * The voice, in this order: --voice, film.json narration.voiceId, then
 * ELEVENLABS_VOICE_ID. The model: --model, film.json narration.modelId, then
 * eleven_v3. The language code: --lang, then film.json narration.languageCode
 * (none: the model detects the language). The settings: film.json
 * narration.stability (0.5) and narration.similarityBoost (0.8).
 *
 * Use only a voice that you have the right to use. Never synthesize or clone the
 * voice of a real person without the consent of that person.
 *
 * Every take is cached in films/<slug>/voice/<name>-<hash>.<ext>. The hash
 * covers the text and every setting. A .json next to the take records the
 * request. A cached take is never generated again. Takes are source: text to
 * speech is not deterministic, and the take that a person approves by listening
 * is the take that ships.
 *
 *   --dry-run  resolve the voice, print the exact CLI call, and run the CLI's own
 *              --dry-run, which validates the request locally and sends nothing.
 *   --spend    generate (skipped when cached), and print the character usage
 *              before and after.
 *   --trailing one element sent after the text and not spoken, for example
 *              `[long pause]`. A v3 take often ends inside its last word, and the
 *              tag lets the voice finish it. The .json records the text without
 *              it as `spoken`, and the tag as `trailing`.
 */
import fs from 'node:fs';
import path from 'node:path';
import { ELEVENLABS, assertFilm, elevenUsage, filmConfig, hashOf, parseArgs, rel, run, shellQuote, tempDir, textArg, voiceDir } from './lib';

const DEFAULT_TTS_MODEL = 'eleven_v3';
const DEFAULTS = { stability: 0.5, similarityBoost: 0.8, format: 'mp3_44100_192' } as const;

export interface VoiceSpec { voiceId: string; modelId: string; languageCode?: string; stability: number; similarityBoost: number; format: string; source: string }

/** The narrator of a film: the command line, then film.json, then the environment. */
export function voiceFor(slug: string, args: ReturnType<typeof parseArgs>): VoiceSpec {
  const n = filmConfig(slug).narration ?? {};
  const str = (v: unknown) => (typeof v === 'string' && v.trim() ? v.trim() : undefined);
  const fromArg = str(args.voice), fromFilm = str(n.voiceId), fromEnv = str(process.env.ELEVENLABS_VOICE_ID);
  const voiceId = fromArg ?? fromFilm ?? fromEnv;
  if (!voiceId) throw new Error('no voice: pass --voice <voice id>, set narration.voiceId in film.json, or set ELEVENLABS_VOICE_ID');
  const source = fromArg ? '--voice' : fromFilm ? 'film.json' : 'ELEVENLABS_VOICE_ID';
  return {
    voiceId,
    modelId: str(args.model) ?? str(n.modelId) ?? DEFAULT_TTS_MODEL,
    languageCode: str(args.lang) ?? str(n.languageCode),
    stability: n.stability ?? DEFAULTS.stability,
    similarityBoost: n.similarityBoost ?? DEFAULTS.similarityBoost,
    format: str(args.format) ?? str(n.format) ?? DEFAULTS.format,
    source,
  };
}

async function main(): Promise<void> {
  const args = parseArgs();
  const slug = assertFilm(args.film as string | undefined);
  if (!args['dry-run'] && !args.spend) throw new Error('pass --dry-run (free) or --spend (generates, costs credits)');
  const text = textArg(args);
  const seed = typeof args.seed === 'string' ? Number(args.seed) : undefined;
  const name = typeof args.name === 'string' ? args.name : 'take';
  if (!/^[a-z0-9][a-z0-9-]*$/i.test(name)) throw new Error('--name has letters, digits and dashes only');
  const trailing = typeof args.trailing === 'string' ? args.trailing.trim() : '';
  if (args.trailing !== undefined && !trailing) throw new Error('--trailing needs a value, for example "[long pause]"');
  const sent = trailing ? `${text} ${trailing}` : text;

  const v = voiceFor(slug, args);
  const request = {
    text: sent, voiceId: v.voiceId, modelId: v.modelId, ...(v.languageCode ? { languageCode: v.languageCode } : {}),
    stability: v.stability, similarityBoost: v.similarityBoost, format: v.format, ...(seed !== undefined ? { seed } : {}),
  };
  const ext = v.format.split('_')[0];
  const out = path.join(voiceDir(slug), `${name}-${hashOf(request)}.${ext}`);
  const cli = [
    'text-to-speech', 'convert',
    '--voice-id', v.voiceId, '--model-id', v.modelId, ...(v.languageCode ? ['--language-code', v.languageCode] : []),
    '--voice-settings.stability', String(v.stability), '--voice-settings.similarity-boost', String(v.similarityBoost),
    '--output-format', v.format, ...(seed !== undefined ? ['--seed', String(seed)] : []),
    '--text', sent, '-o', out,
  ];
  process.stdout.write(`voice    ${v.voiceId} (from ${v.source})\n`);
  process.stdout.write(`model    ${v.modelId}${v.languageCode ? `, language code ${v.languageCode}` : ''}, stability ${v.stability}, similarity boost ${v.similarityBoost}\n`);
  process.stdout.write(`take     ${rel(out)}${fs.existsSync(out) ? ' (cached)' : ''}\n`);
  process.stdout.write(`chars    ${[...sent].length}${trailing ? ` (with the trailing ${trailing})` : ''}\n`);
  process.stdout.write(`command  ${[ELEVENLABS, ...cli].map(shellQuote).join(' ')}\n`);

  if (args['dry-run']) {
    // the CLI checks that the output folder exists, so validate against a temp path: a dry run writes nothing in the tree
    const tmp = tempDir('narrate');
    const { stdout, stderr } = await run(ELEVENLABS, [...cli.slice(0, -1), path.join(tmp, path.basename(out)), '--dry-run'], { quiet: true }).finally(() => fs.rmSync(tmp, { recursive: true, force: true }));
    process.stdout.write(`cli --dry-run (validated locally, nothing sent):\n${(stdout || stderr).trim()}\n`);
    return;
  }
  if (!process.env.ELEVENLABS_API_KEY) process.stdout.write('note: ELEVENLABS_API_KEY is not set; the CLI uses its own login if it has one\n');
  if (fs.existsSync(out)) { process.stdout.write('cached: nothing generated, nothing spent\n'); return; }
  fs.mkdirSync(path.dirname(out), { recursive: true });
  const before = await elevenUsage();
  process.stdout.write(`usage before  ${before.used} / ${before.limit} characters (${before.tier})\n`);
  await run(ELEVENLABS, cli, { quiet: true });
  fs.writeFileSync(out.replace(/\.[^.]+$/, '.json'), `${JSON.stringify({ ...request, ...(trailing ? { spoken: text, trailing } : {}), cli: 'elevenlabs text-to-speech convert', at: new Date().toISOString() }, null, 2)}\n`);
  const after = await elevenUsage();
  process.stdout.write(`usage after   ${after.used} / ${after.limit} characters (+${after.used - before.used})\nwrote ${rel(out)}\n`);
}

if (require.main === module) {
  main().catch((err) => { process.stderr.write(`${err instanceof Error ? err.message : String(err)}\n`); process.exit(1); });
}
