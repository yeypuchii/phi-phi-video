# Changelog

All the changes to phi-phi-video that a user can see. The format is from https://keepachangelog.com.

## [Unreleased]

### Added

- Test the frame count, hold colour, loudness and true peak of the media from `prep.py`.

## [0.1.0] - 2026-12-08

The first public release.

### Added

- The piece workflow: `tools/new.sh`, `template/` (`prep.py`, `build.sh`, `NOTES.md`, `motion.js`), `tools/transcribe.sh`, `tools/tidy.sh`.
- Channels (`channels/demo-reel`, `channels/pov-montage`) with `channel.conf`.
- The example brand `studio` (`brands/studio/`): `theme.css`, OFL fonts, a logo, `cues.mjs`, `theme.json`.
- The example piece `channels/demo-reel/00-hello`, which builds with no footage and no keys.
- The motion library `motion.js` (expressive and calm motion).
- The content bank (`tools/bank.sh`, `tools/bank.py`) and its agent skill.
- The film kit (`film-kit/`) with a demo film.
- The `video-studio` agent skill.
- Tools: `setup.sh`, `doctor.sh`, `check.sh`, `fetch_commons.py`, `prompts.py`.
- Documentation in `docs/`, and CI.
