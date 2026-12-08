#!/usr/bin/env tsx
/**
 * Word timings for a narration take, through `elevenlabs forced-alignment`, so
 * the burned-in captions (kit/captions.js subtitles()) follow the voice.
 *
 *   npx tsx align.ts --film <slug> --audio <take> (--text "..." | --text-file <f>)
 *        [--offset s] [--max-chars 42] (--dry-run | --spend)
 *   npx tsx align.ts --film <slug> --from <alignment.json> [--offset s] [--max-chars 42]
 *
 * Writes, beside the take in films/<slug>/voice/:
 *   <take>.align.json  the CLI's response, as returned, plus the text's hash
 *   <take>.cues.json   [{ a, b, words: [{ w, a }] }] in film seconds (the take
 *                      starts at --offset), split at sentence ends, a
 *                      sentence past --max-chars into balanced lines, ready
 *                      for subtitles(parent, cues)
 * An alignment whose text hash matches is never requested again.
 *
 *   --from     re-cue an alignment already on disk (the CLI's JSON as printed, or
 *              an .align.json), offline and free: writes <name>.cues.json beside it
 *
 *   --dry-run  print the exact CLI call and run the CLI's own --dry-run (it validates
 *              the request locally and sends nothing)
 *   --spend    align (skipped when cached), and print the character usage before and after
 *
 * The ElevenLabs CLI reads ELEVENLABS_API_KEY (lib.ts loads <repo>/.env).
 */
import fs from 'node:fs';
import path from 'node:path';
import { ELEVENLABS, assertFilm, elevenUsage, filmDir, hashOf, num, parseArgs, rel, run, shellQuote, textArg } from './lib';

interface Word { text: string; start: number; end: number }
export interface Cue { a: number; b: number; words: { w: string; a: number }[] }

const width = (ws: Word[]) => ws.map((w) => w.text.trim()).join(' ').length;

/** Words into lines of at most `limit` characters, filling each line in turn. */
function fill(ws: Word[], limit: number): Word[][] {
  const lines: Word[][] = [[]];
  for (const w of ws) {
    const line = lines[lines.length - 1];
    if (line.length && width([...line, w]) > limit) lines.push([w]);
    else line.push(w);
  }
  return lines;
}

/** A sentence past maxChars as the fewest lines, as even as they come (no one-word tail). */
function balance(ws: Word[], maxChars: number): Word[][] {
  const total = width(ws);
  if (total <= maxChars) return [ws];
  for (let n = Math.ceil(total / maxChars); n < ws.length; n++) {
    for (let limit = Math.ceil(total / n); limit <= maxChars; limit++) {
      const lines = fill(ws, limit);
      if (lines.length <= n) return lines;
    }
  }
  return fill(ws, maxChars);
}

/** Group aligned words into caption lines: one per sentence (. ! ? and the danda), balanced past maxChars. */
export function cuesFrom(words: Word[], { offset = 0, maxChars = 42 } = {}): Cue[] {
  const sentences: Word[][] = [[]];
  for (const w of words.filter((x) => x.text.trim())) {
    sentences[sentences.length - 1].push(w);
    if (/[.!?।]["”’]?$/.test(w.text.trim())) sentences.push([]);
  }
  const cues: Cue[] = sentences.filter((s) => s.length).flatMap((s) => balance(s, maxChars)).map((line) => ({
    a: +(line[0].start + offset).toFixed(3),
    b: +(line[line.length - 1].end + offset + 0.25).toFixed(3),
    words: line.map((w) => ({ w: w.text.trim(), a: +(w.start + offset).toFixed(3) })),
  }));
  for (let i = 0; i + 1 < cues.length; i++) cues[i].b = Math.min(cues[i].b, cues[i + 1].a);
  return cues;
}

/** Cue an alignment already on disk: the CLI's JSON as printed, or align.ts's own .align.json. */
function cueFile(src: string, opts: { offset: number; maxChars: number }): void {
  const doc = JSON.parse(fs.readFileSync(src, 'utf8')) as { words?: Word[]; response?: { words?: Word[] } };
  const words = doc.response?.words ?? doc.words;
  if (!Array.isArray(words)) throw new Error(`${rel(src)} has no words[]: expected the JSON of \`elevenlabs forced-alignment create --format json\``);
  const out = `${src.replace(/(\.align|\.alignment)?\.json$/, '')}.cues.json`;
  const cues = cuesFrom(words, opts);
  fs.writeFileSync(out, `${JSON.stringify(cues, null, 2)}\n`);
  process.stdout.write(`wrote ${rel(out)} (${cues.length} lines, ${words.length} words) from ${rel(src)}; nothing requested, nothing spent\n`);
}

async function main(): Promise<void> {
  const args = parseArgs();
  const slug = assertFilm(args.film as string | undefined);
  const offset = num(args.offset, 0)!, maxChars = num(args['max-chars'], 42)!;
  const inVoice = (f: string) => (path.isAbsolute(f) ? f : fs.existsSync(path.resolve(f)) ? path.resolve(f) : path.join(filmDir(slug), 'voice', f));
  if (typeof args.from === 'string') { cueFile(inVoice(args.from), { offset, maxChars }); return; }
  if (!args['dry-run'] && !args.spend) throw new Error('pass --dry-run (free) or --spend (aligns, costs credits)');
  if (typeof args.audio !== 'string') throw new Error('--audio <take> is required (a file in the film\'s voice/ folder)');
  const audio = inVoice(args.audio);
  const text = textArg(args);
  const base = audio.replace(/\.[^.]+$/, '');
  const alignP = `${base}.align.json`, cuesP = `${base}.cues.json`;
  const key = hashOf({ text, audio: path.basename(audio) });
  const cli = ['forced-alignment', 'create', '--file', audio, '--text', text, '--format', 'json'];
  process.stdout.write(`audio    ${rel(audio)}${fs.existsSync(audio) ? '' : ' (not generated yet)'}\n`);
  process.stdout.write(`writes   ${rel(alignP)}, ${rel(cuesP)}\n`);
  process.stdout.write(`command  ${[ELEVENLABS, ...cli].map(shellQuote).join(' ')}\n`);

  if (args['dry-run']) {
    if (!fs.existsSync(audio)) { process.stdout.write('cli --dry-run skipped: the CLI validates the file, and the take does not exist yet\n'); return; }
    const { stdout, stderr } = await run(ELEVENLABS, [...cli, '--dry-run'], { quiet: true });
    process.stdout.write(`cli --dry-run (validated locally, nothing sent):\n${(stdout || stderr).trim()}\n`);
    return;
  }
  if (!fs.existsSync(audio)) throw new Error(`no take at ${rel(audio)}; run narrate.ts first`);
  let res: { words: Word[] } & Record<string, unknown>;
  const cached = fs.existsSync(alignP) ? (JSON.parse(fs.readFileSync(alignP, 'utf8')) as { key?: string; response: typeof res }) : null;
  if (cached?.key === key) { res = cached.response; process.stdout.write('cached: nothing requested, nothing spent\n'); }
  else {
    const before = await elevenUsage();
    process.stdout.write(`usage before  ${before.used} / ${before.limit} characters (${before.tier})\n`);
    const { stdout } = await run(ELEVENLABS, cli, { quiet: true });
    res = JSON.parse(stdout) as typeof res;
    fs.writeFileSync(alignP, `${JSON.stringify({ key, text, at: new Date().toISOString(), response: res }, null, 2)}\n`);
    const after = await elevenUsage();
    process.stdout.write(`usage after   ${after.used} / ${after.limit} characters (+${after.used - before.used})\n`);
  }
  const cues = cuesFrom(res.words, { offset, maxChars });
  fs.writeFileSync(cuesP, `${JSON.stringify(cues, null, 2)}\n`);
  process.stdout.write(`wrote ${rel(cuesP)} (${cues.length} lines, ${res.words.length} words)\n`);
}

if (require.main === module) {
  main().catch((err) => { process.stderr.write(`${err instanceof Error ? err.message : String(err)}\n`); process.exit(1); });
}
