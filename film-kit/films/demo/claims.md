# Film kit demo: claims ledger

Each beat on screen has a row, with the file that makes it true. In a product film, the source is the product code or a dated read of the product. In this demo, the source is the kit code that draws the beat. `film.json` sets the claims root to `film-kit/` (`"root": "../.."`), so each `file:line` resolves from there.

| Time | Claim | Source |
|---|---|---|
| 0:00 | The hook card: two lines, then five bars fly into the wordmark | kit/ground.js:26 |
| 0:01.2 | Step caption and step rail | kit/captions.js:12, kit/captions.js:54 |
| 0:01.2 | Browser card with a typed field, language chips and a button | kit/browser.js:8, kit/browser.js:26, kit/browser.js:45, kit/browser.js:63 |
| 0:02.95 | The voice note flies while the camera pans | kit/motion.js:11, kit/motion.js:24 |
| 0:03.9 | The chat phone gets a message with buttons | kit/phone.js:24, kit/phone.js:66 |
| 0:04.95 | Step caption three | kit/captions.js:12 |
| 0:05.0 | The chapter card with quote, tags and next question | kit/story.js:16 |
| 0:06.05 | The library gathers into the book | kit/story.js:65, kit/story.js:108 |
| 0:07.65 | The end card with the wordmark, tagline and URL from BRAND | kit/end.js:16, kit/brand.js:10 |
