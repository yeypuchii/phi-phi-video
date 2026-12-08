# Brands

A brand is a kit for the text in a video: the fonts, the colours, the text styles, the logo, the safe zones, and a cue tool. A brand is a folder in `brands/`. `brands/studio/` is the example.

## The files of a brand

| Path | What it is |
|---|---|
| `web/theme.css` | The fonts (`@font-face`), the colours, the sizes for each canvas, each text style, and the calm motion. |
| `web/fonts/` | The fonts as `woff2` files, with their licences. |
| `web/logo/logo-light.svg`, `web/logo/logo-dark.svg` | The logo for dark grounds and for light grounds. |
| `web/grain.png` | A fine grain for the cards (optional). |
| `cues.mjs` | Makes subtitle cues from a word-timed transcript, with the class names of the brand. |
| `theme.json` | The same values as the CSS, for tools that are not a web page. |
| `README.md` | The rules of the brand: which style for which text, the colours over footage, the logo, what not to do. |

`tools/new.sh` copies `web/` into each piece as `brand/`. Thus the page loads the fonts and the logo from the piece, and a render does not need the internet.

The pages link `brand/theme.css` and `brand/logo/logo-light.svg`. Keep these names in your brand, and the channel templates work with each brand.

## Make a brand

1. Copy the example:
   ```sh
   cp -R brands/studio brands/acme
   ```
2. Change the colours in `brands/acme/web/theme.css` (the `:root` block) and in `theme.json`.
3. Put your fonts in `web/fonts/`. Change the `@font-face` lines and the three font tokens: `--pp-display`, `--pp-lyric`, `--pp-sans`. Get each font with its licence. Fonts from Google Fonts are under the SIL Open Font License: put the `OFL.txt` next to the files. Use `npx openedit fonts` to get a Google Font as local files.
4. Put your logo in `web/logo/` as `logo-light.svg` and `logo-dark.svg`.
5. Write the rules of your brand in `brands/acme/README.md`.
6. Set `brand=acme` in the `channel.conf` of your channel.
7. Make a new piece and render stills. Make sure that all type is in the safe zone.

## Class names

The class names start with `pp-` (for phi-phi). The canvas class on `#stage` is the brand name: `studio studio--reel`. In your brand, you can keep the `pp-` names. Then the templates and `cues.mjs` work without a change. If you change the names, change `cues.mjs` and `channels/<channel>/template/index.html` too.

## Rules for each brand

- Keep all type in the safe zone of the canvas. The sizes are in the canvas classes of `theme.css`.
- Use the logo from its file. Do not type the brand name in a font.
- Do not use the brand of a real company that is not yours. Do not use a logo or a trademark without permission.
- The brand sets the look. It does not set the motion.
- If your brand has an official source (a design system, a brand book), write in `README.md` that the source wins when the two do not agree.

## A private brand

Your brand can be private. Keep it in a private repo, or in a folder that git does not keep. Then link it:

```sh
ln -s ~/my-private-brand brands/acme     # brands/acme is a link to a folder outside the repo
echo "/brands/acme" >> .git/info/exclude
```
