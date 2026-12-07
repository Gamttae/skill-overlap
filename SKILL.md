---
name: skill-overlap
description: Use when the wrong skill triggers, when installing plugins or copied skill collections, or when the user asks whether any installed skills have overlapping descriptions.
---

# skill-overlap

Run `python3 scripts/skill_overlap.py [dirs...] [--threshold 0.5] [--json]`. For each reported pair, read both descriptions and decide if they really compete. If so, rewrite each so it states when it applies and when it does not, or remove one. Similarity is a wording heuristic; say so when reporting.
