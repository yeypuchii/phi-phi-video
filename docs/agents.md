# Agents

phi-phi-video is made for AI agents that write code. The agent writes the code of each piece. You give the brief, look at the stills, and give feedback.

## The rules

| File | Who reads it |
|---|---|
| `CLAUDE.md` | Claude Code. It has the rules of the repo for each agent. |
| `AGENTS.md` | Agents that read `AGENTS.md` (Codex, Antigravity, and others). It points to `CLAUDE.md`. |
| `GEMINI.md` | Gemini-based agents. It loads `CLAUDE.md`. |

Change the rules in `CLAUDE.md` only. The other two files point to it.

## The skills

A skill is a folder with a `SKILL.md`. The agent loads it when the task fits its description.

| Skill | Path | What it does |
|---|---|---|
| `open-edit` | `.claude/skills/open-edit/` | The use of the open-edit CLI: render, transcribe, cut, mix. `tools/setup.sh` copies it from the CLI package. |
| `content-bank` | `.claude/skills/content-bank/` | Process new B-roll, find B-roll for a piece, change a description. |
| `video-studio` | `.claude/skills/video-studio/` | A full generated film from a prompt ([video-studio.md](video-studio.md)). |

`.agents/skills/` has links to the same skills for other agents. Thus the two agents read one file.

## The film agent

`.claude/agents/film.md` defines a sub-agent for one scoped task on one film of the film kit (a storyboard, a scene, a render). The brief names the film and the files that the agent can change. Read [film-kit.md](film-kit.md).

## A good request

Give the agent:

- The channel. If you do not know it, the agent asks you.
- The kind of video and the motion.
- The clips (a path) and the people in them.
- The length and the platform.
- The hook and the end.

Example:

> New piece in demo-reel, organic Reel, about 25 s: a talk to camera with subtitles, expressive motion. Clips: ~/Movies/take-3.mov. Hook: "Nobody tells you this about moving abroad." End on the sign-off card.

The agent shows you a sheet of stills before the full render. Give feedback on the stills. The agent writes each piece of feedback, with its date, in `NOTES.md`.

## Paid calls

The rules tell the agent to give you the service, the model and the cost before each paid call, and to wait for your yes. Read [providers.md](providers.md).
