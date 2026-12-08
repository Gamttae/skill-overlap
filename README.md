# skill-overlap

Screen your installed agent skills for descriptions that may compete, before the model picks the wrong one.
## Install

```bash
pip install skill-overlap
# or, without pip (needs Python 3.9+ on PATH):
npx skill-overlap
```


## Why

The model chooses a skill from names and descriptions alone. The paper
[One Skill Too Many: How Co-Installed Skills Conflict in Coding Agents](https://arxiv.org/html/2610.11647v2)
(UNSW, Oct 2026) studies pairs of similar skills in Claude Code. It reports that when a similar skill is co-installed,
the installed skill can lose its core functions because the other one runs in its place, while the task still looks
completed. Skills often arrive in bulk from teams, plugins and copied collections.

## Usage

```
python3 scripts/skill_overlap.py                                   # scans ~/.claude/skills
python3 scripts/skill_overlap.py ~/.claude/skills .claude/skills --threshold 0.15
python3 scripts/skill_overlap.py ~/.claude/skills --json
```

Prints exact name collisions and pairs ranked by TF-IDF cosine similarity of `description` + `when_to_use`, with the
shared terms behind each score. Exit code 0 nothing found, 1 pairs or duplicate names found, 2 bad path.
Paths that overlap are read once.

## What this is not

The paper judged "same job" with an LLM. TF-IDF over wording is a cheap offline screen, not a proof: two skills with
different words can still compete, and similar wording can be fine when the skills cover different cases. Read each pair.

## Why the default threshold is 0.2

Boilerplate words ("portable agent skill", tool names such as claude/codex/gemini/github) are ignored, because
"Portable agent skill for ..." made unrelated skills look alike. After that, I scored 29 SKILL.md files from one author's skill repos (snapshot taken 2026-12-07; the set grows, so
re-measure on yours; no ground truth, so this is a calibration, not a benchmark). Of 406 pairs, 4 reached 0.2 or more:
a11y-check vs design-audit 0.27, debug-method vs debug-repro 0.23, a11y-check vs seo-audit 0.22 and
license-check vs readme 0.20. The first two are pairs a human would call close. license-check vs readme is a likely false
positive: they share license/publish/release words but do different jobs (generic repo words are now stopwords, and it
still sits right at the threshold). So 0.2 gives a short list to review; lower it (0.15) to see more, raise it to see less.
Skills with long, varied descriptions score low even when they compete.

Known limits: "not" is a stopword, so "do not use for X" and "use for X" look the same. Tokens like `.docx` are matched as
the word "docx", so a skill that says "Word documents" and one that says ".docx" do not match. I tried four synthetic
descriptions written like the paper's docx/doc/pdf/xlsx examples (my paraphrase, not the paper's text): docx vs doc scored
0.14, below docx vs xlsx at 0.17, so the tool misses that pair at the default threshold. I have not run the paper's own data.

## Which one wins on a name clash

For the same name, the Claude Code docs say enterprise beats personal and personal beats project
([skills docs](https://code.claude.com/docs/en/skills), "Resolve skills that share a name"). Duplicate names found here are
worth renaming either way.

## Related tools

[claude-skills-doctor](https://github.com/gulmezeren2-byte/claude-skills-doctor) also reports description collisions as part of a
whole-system health check, with its own method (I did not verify how). skill-overlap is a minimal zero-dependency,
single-file alternative using TF-IDF, and reads plain directories, so it also works on Codex or Gemini skill layouts.

Others that cover overlap or trigger testing (descriptions are from their repo pages as read on 2026-12-07; I did not run them):
[google/skill-reach](https://github.com/google/skill-reach) (evaluation suite for skill triggering and collision detection),
[TanbirRamim/skill-trigger-bench](https://github.com/TanbirRamim/skill-trigger-bench) (overlap lint, description budget and trigger-rate eval),
[acus9345/triggerspec](https://github.com/acus9345/triggerspec) (offline trigger tests and collision reports).
skill-overlap does not test triggering. It only compares descriptions with each other.

## Install as a skill

Copy this folder to `~/.claude/skills/`, `~/.codex/skills/` or `~/.gemini/skills/`.

## Tests

```
python3 -m unittest discover tests
```

MIT licensed.
