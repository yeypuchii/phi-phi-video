# Channels

A channel is one account or one outlet: an Instagram account, a YouTube channel, a client. Each channel has its own look and its own list of pieces. The folder of a channel is `channels/<name>/`.

## The files of a channel

| File | What it is |
|---|---|
| `PROJECTS.md` | The list of the pieces of the channel, with their status. `tools/new.sh` needs this file. |
| `channel.conf` | The settings: `brand` and `where`. Optional. |
| `template/` | The files that each new piece gets on top of `template/` of the repo. Usually `index.html`, and fonts if the channel has no brand. |
| `template/extras/` | Parts that a piece can copy by hand. `tools/new.sh` does not copy this folder. |
| `<NN>-<slug>/` | The pieces. |

`channel.conf` has one `key=value` on each line. The tool reads it with `sed`. It does not run it as a script.

```
# a folder in brands/. new.sh copies brands/<brand>/web into each piece as brand/.
brand=studio
# the platform and the format. It goes in NOTES.md and in PROJECTS.md.
where=Instagram Reel
```

## The example channels

| Channel | Look |
|---|---|
| `demo-reel` | The `studio` brand: light type on footage, subtitles that light word by word, lines on the picture, a name tag, a sign-off card with the logo. `00-hello` is the example piece. |
| `demo-reel` extras | `template/extras/voice-note/`: a frosted bar that moves with a voice note (an accent dot that beats with the voice, a waveform that fills, a clock). `wave.py` measures the voice. The comment at the top of `voice-note.html` gives the steps. |
| `pov-montage` | No brand. Footage from edge to edge, one hook line in Gelasio, white, with no box. The music goes in the app of the platform, so the render is silent. |

## Make a channel

1. Copy an example channel:
   ```sh
   cp -R channels/demo-reel channels/my-channel
   rm -rf channels/my-channel/00-hello
   ```
2. Edit `channels/my-channel/channel.conf`. Set `brand` to your brand, or remove the line.
3. Remove the rows of the example pieces from `channels/my-channel/PROJECTS.md`. Change the title and the description.
4. Change `channels/my-channel/template/index.html` for the look of the channel.
5. Start a piece: `sh tools/new.sh my-channel first-piece --kind "<kind of video>"`.

## Rules

- To change the look of a channel, change `channels/<channel>/template/`. A piece that exists keeps its own copy.
- Do not change `template/` of the repo for one channel. It is for all channels.
- The channel sets the look, not the motion. The brief of each piece sets the motion ([motion.md](motion.md)).
- Do not put a `?` or a space in the name of a channel folder. They cause problems in the shell.
- Your channels can be private. If you keep your channels in this repo, keep the media out of git (`.gitignore` does this).
