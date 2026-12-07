---
name: skill-overlap
description: Use when the wrong skill triggers, when installing plugins or copied skill collections, or when the user asks whether any installed skills have overlapping descriptions.
---

# skill-overlap

Screens installed skills for competing descriptions.

Run `python3 scripts/skill_overlap.py [dirs...] [--threshold 0.2] [--json]`.
Exit code 0 nothing found, 1 findings, 2 bad path.

## Reading the output

- `DUPLICATE NAME`: two skills share a name. Rename one. Docs: enterprise beats personal beats project.
- Pairs are ranked by TF-IDF cosine similarity. Default threshold 0.2 gives a short list; use 0.15 to see more.
- The shared terms show why a pair scored high.

## What to do with a pair

1. Read both descriptions. Do they do the same job, or only share vocabulary?
2. If they compete, rewrite each to say when it applies and when it does not, or remove one.
3. Put the trigger in the first sentence.

## Limits

Similarity measures wording, not behavior. Say so when reporting. Source for why this matters: the paper
"One Skill Too Many" (https://arxiv.org/html/2610.11647v2), which judged conflicts with an LLM, not TF-IDF.
