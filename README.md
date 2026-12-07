# skill-overlap

Find co-installed agent skills whose descriptions compete, before the model picks the wrong one.

## Why

The model chooses a skill from names and descriptions alone. The paper
[One Skill Too Many: How Co-Installed Skills Conflict in Coding Agents](https://arxiv.org/html/2610.11647v2)
(UNSW, Oct 2026) studies pairs of similar skills in Claude Code. It reports that when a similar skill is
co-installed, the installed skill can lose its core functions because the other skill runs in its place, and the task
still looks completed, so the loss is hard to see. Skills often arrive in bulk from teams, plugins and copied collections.
This tool checks your installed skills for pairs likely to collide.

## Usage

```
python3 scripts/skill_overlap.py                                   # scans ~/.claude/skills
python3 scripts/skill_overlap.py ~/.claude/skills .claude/skills --threshold 0.4
python3 scripts/skill_overlap.py ~/.claude/skills --json
```

Prints exact name collisions and pairs ranked by TF-IDF cosine similarity of `description` + `when_to_use`, with the shared
terms that drive the score. Exit code 0 means nothing found, 1 means pairs or duplicate names, 2 means a bad path.

## Limits

Similarity measures wording, not behavior. Two skills with different words can still compete, and two similar
descriptions can be fine if they cover different cases. Treat each pair as something to read, then fix by making each
description say when it applies and when it does not. Offline, reads only files on disk, no model calls.

## Install as a skill

Copy this folder to `~/.claude/skills/`, `~/.codex/skills/` or `~/.gemini/skills/`.

## Tests

```
python3 -m unittest discover tests
```

MIT licensed.
