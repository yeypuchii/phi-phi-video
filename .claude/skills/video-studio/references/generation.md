# Generation: references, keyframes, video

All generation goes through Runware with one key (`RUNWARE_API_KEY`). `uv run gen.py models` lists the aliases. `tools/prices.json` holds their Runware IDs, prices, sizes and durations. Prices change: check the Runware model page before each paid call. Runware returns the real cost of each call, and `spend.jsonl` records it.

Each image is cached by the hash of its request (prompt, refs, model, quality). If you edit a prompt and run `key` again, you get a new frame. If you undo the edit, you get the old frame back at no cost. `gen.py` never replaces a keyframe that you put in by hand, unless you use `--redo`. `gen.py` never makes a clip again without `--redo`. But `vid` tells you when the keyframe, prompt or model of a clip changed after the clip was made.

## 1. Consistency: references first

A face drifts between two separate generations. References are the only reliable fix.

- **One reference for each recurring character or place.** Write `refs.<name>.desc` as concrete visual facts: age, build, hair, spectacles, the exact garment and its colour, one special detail. For example: "a woman of about 75, silver bun, round steel spectacles, maroon cotton sari with a thin gold border". Then run `gen.py ref <p> <name>`. It makes a wide sheet with a full figure and a close portrait on a plain ground.
- **Read the sheet** before anything uses it. A sheet with the wrong spectacles puts the wrong spectacles into each shot.
- **Real photos are better than generated sheets.** `gen.py ref <p> <name> --from photo.jpg` imports one. Never import a photo of a real private person without that person's consent, because the image leaves the machine.
- **`key.refs`** lists the names that a shot needs. gen.py uploads each file one time and adds its description to the prompt ("match the reference images exactly"). Sunburst takes up to 16 references. One to three give the best results.
- **`@<shot>` continuity.** `"refs": ["weaver", "@b02s1"]` also conditions a keyframe on an earlier shot. This carries the room, the light and the clothes across a scene. Make the shots that establish a scene first, then the shots that use them.

## 2. Keyframes

A keyframe is the first frame of a gen shot, or the full picture of a still shot. Write it as a note from a director of photography, in this sequence:

1. **Shot size and angle**: wide, medium, close, extreme close, over the shoulder, low angle.
2. **Subject and action, frozen at one moment**: "her hands stop mid-knot", not "she ties a knot".
3. **Place and time**: the specific room, street or roof, the hour, the weather.
4. **Light**: its source, direction and colour, for example "a single tungsten bulb from frame left" or "flat monsoon daylight".
5. **Composition**: where the subject is, what is sharp, and what is soft.

The tools add the `style` and `negative` of the project to each prompt. Do not repeat them. Keep the style concrete: medium, texture, palette and light. Do not write "beautiful, cinematic, 8k".

**Choose the model (`key.model` for one shot, or `image_model` for the project):**

| Alias | When |
|---|---|
| `still` (default) | almost all frames: GPT-Image-2.5 Sunburst at medium. It follows prompts and references best. |
| `flare` | drafts, or many similar frames where the extra quality of Sunburst does not show |
| `still-hq` | the hero frame, a thumbnail, or a still that stays on screen for a long time |
| `nano` | a new pose or new light on a frame that you have, with all else the same. Give the frame as `@shot` and describe only the change. |
| `nano-pro` | legible words in the picture (a shop sign, a letter, a newspaper) |
| `seedream` | photoreal and cinematic looks at a low price |

**Process.** Make one keyframe for each shot, then Read each image. Name each error in words, for example "six fingers on the left hand" or "the sari is blue, the ref is maroon". Then fix the prompt. `--n 2` keeps alternatives in `key.alts` when a choice is open. Show both to the owner. Stills in the animatic get Ken Burns moves. Thus compose them with space for the move: put the subject off the centre, and leave some headroom.

## 3. Video

Video is the expensive step. It starts only after the owner approves the animatic. The animatic sets the length of each shot. `vid` asks the model for that length, rounded up to a length that the model permits.

**Choose the model (`motion.model` for one shot, or `video_model` for the project):**

| Alias | $/s | Lengths | When |
|---|---|---|---|
| `motion` (default) | 0.23 | 4 to 30 | Seedance 2.5 at 720p. The best motion: people who move, hands at work, camera travel. You can set the first and the last frame. |
| `motion-draft` | 0.10 | 4 to 30 | Seedance 2.5 at 480p. Find a good prompt for a difficult motion at low cost, then make the final take at 720p. |
| `motion-fast` | 0.13 | 4 to 15 | Seedance 2.0 Fast at 720p. Good motion for about half the price. |
| `veo` | 0.20, or 0.40 with sound | 4, 6, 8 | Veo 3.1 at 1080p. Realism, physics, world knowledge, and its own sound (ambience, effects, speech). |
| `veo-fast` | 0.10, or 0.15 with sound | 4, 6, 8 | Veo 3.1 Fast at 1080p: most of Veo for half the price. |
| `veo-lite` | 0.03, or 0.05 with sound | 4, 6, 8 | Veo 3.1 Lite at 720p. Ambient motion (smoke, water, leaves, a slow push) and cheap drafts. |

Rules of thumb:
- **Use Seedance for motion.** Use **Veo when the shot needs its own sound** (a street, rain, a pressure cooker) or 1080p detail. Veo can also speak. Never let it speak as a real person without that person's consent (SKILL.md §0).
- **A shot with almost no motion does not need a video model.** Steam, a flicker or a slow push works as a `still` with a `move`, or as `veo-lite` at $0.18 for 6 s.
- **Sound is off by default** (`motion.audio: false`), because the narration and the music carry the film. Turn it on for a shot that the viewer must hear, and set `audio_db` on the shot.
- **A last frame** (`motion.last`: a shot ID or a file) sets where the move ends. Use it to land exactly on the composition of the next shot. Seedance and Veo both accept one.
- **These models do not accept reference images together with a first frame.** Thus they ignore `motion.refs`. The identity comes from the keyframe. This is why the refs in §1 are important.

### Write the motion prompt

The keyframe already sets what is in the picture. The motion prompt says only what **moves**, and **how the camera moves**:

> "Her hands pull the thread tight and it catches the light; the camera stays still, very slight handheld sway."

- **One action and one camera move in each shot.** Two actions in four seconds become a mess.
- **Name the camera move in plain words:** "the camera glides forward", "slowly pushes in", "pans left to follow the kite", "stays locked off". Models draw film jargon literally: "crane shot" made a construction crane.
- **Say what stays still:** "keep exactly one kite in the sky", "the background does not move", "her face does not change". Seedance drifts after about two seconds on busy scenes (fires multiply and skies go neon). Thus beats with almost no motion hold better.
- **`motion_suffix`** in video.json goes at the end of each motion prompt. Put the constants of the film there: "steady camera, natural motion, keep every face unchanged".

### Process and failures

1. `gen.py vid <p> --dry-run` prints each task and the total. Show the total to the owner, as the ★ at step 9 tells you.
2. `gen.py vid <p>` submits each job and logs it before it polls. A job continues to bill if this process stops. Thus `gen.py recover <p>` gets each job that is still open. Never submit a job again if `recover` can still get it.
3. Watch each clip, or read its contact sheet from the critic. Examine the motion, not only the frames: a hand that melts halfway through looks correct in a single frame.
4. When a clip is wrong, change one thing and make only that shot again: `gen.py vid <p> b03s2 --redo`. If the problem is the motion, try the prompt at `motion-draft` first.

**Known failures:**
- **Moderation rejects a scene** (people in distress, anything like violence, some crowds). A new wording rarely helps two times. Stop the spend and make the shot a `still` with a move.
- **Seedance refuses faces of real persons that it can identify.** Thus it can reject a keyframe made from a real photo. Use `veo-fast` for that shot, or keep it a still. A photo of a real private person never goes to a model without that person's consent.
- **Seedance 2.5 availability.** One Runware docs page showed Seedance 2.5 as "coming soon" on 2026-09-30, but the API accepted requests. If the first `motion` job fails with an availability error, set `video_model` to `motion-fast` (Seedance 2.0 Fast) and continue.
- **Keyframe links expire.** Uploads are cached for each project in `build/uploads.json`. If `vid` fails on a missing image, delete that file and run it again.
- **Text in a clip warps** when it moves. Put text in an overlay (HyperFrames) and not in the keyframe.
- **A clip that is shorter than its slot** holds its last frame, and `vid` gives a warning. Veo stops at 8 s. Thus divide a longer shot into two with a cut, or use Seedance.
