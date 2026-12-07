#!/usr/bin/env python3
"""skill-overlap: find co-installed agent skills whose descriptions compete.

The model picks a skill from names and descriptions alone. When two skills describe
the same job, one can run in place of the other (see "One Skill Too Many: How
Co-Installed Skills Conflict in Coding Agents", https://arxiv.org/html/2610.11647v2).
This tool compares descriptions offline with TF-IDF cosine similarity and lists the
pairs most likely to compete, plus exact name collisions. Zero dependencies.
Similarity is a heuristic about wording, not a measure of behavior: review each pair.
"""
import argparse, json, math, os, re, sys
from collections import Counter

STOP = set("a an and are as at be by can do for from has have how i if in into is it its of on or that the this to use used using when where which while with you your will not any all also than then them they their these those".split())


def parse_frontmatter(text):
    """Return a dict of top-level scalar keys; folded/block scalars (>, |) are joined."""
    if not text.startswith("---"):
        return {}
    rest = text[3:].lstrip("\r\n")
    end = rest.find("\n---")
    if end < 0:
        return {}
    lines = rest[:end].splitlines()
    data, key, buf, mode = {}, None, [], None

    def flush():
        if key is not None:
            sep = "\n" if mode == "|" else " "
            data[key] = sep.join(s.strip() for s in buf).strip()

    for line in lines:
        if line and not line[0].isspace() and ":" in line:
            flush()
            key, v = line.split(":", 1)
            key, v = key.strip(), v.strip()
            if v in (">", "|", ">-", "|-"):
                mode, buf = v[0], []
            else:
                mode, buf = None, [v.strip('"').strip("'")]
        elif key is not None:
            buf.append(line)
    flush()
    return data


def find_skills(root):
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in (".git", "node_modules")]
        if "SKILL.md" in files:
            yield os.path.join(d, "SKILL.md")


def tokens(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 2]


def load(roots):
    skills = []
    for root in roots:
        files = [root] if os.path.isfile(root) else sorted(find_skills(root))
        for f in files:
            with open(f, encoding="utf-8") as fh:
                fm = parse_frontmatter(fh.read())
            name = fm.get("name") or os.path.basename(os.path.dirname(os.path.abspath(f)))
            text = (fm.get("description", "") + " " + fm.get("when_to_use", "")).strip()
            skills.append({"name": name, "path": f, "text": text})
    return skills


def vectors(skills):
    docs = [Counter(tokens(s["text"])) for s in skills]
    df = Counter(w for d in docs for w in d)
    n = len(docs)
    vecs = []
    for d in docs:
        v = {w: (1 + math.log(c)) * (math.log((1 + n) / (1 + df[w])) + 1) for w, c in d.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        vecs.append({w: x / norm for w, x in v.items()})
    return vecs


def cosine(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(w, 0.0) for w, x in a.items())


def analyze(skills, threshold=0.5):
    vecs = vectors(skills)
    pairs = []
    for i in range(len(skills)):
        for j in range(i + 1, len(skills)):
            s = cosine(vecs[i], vecs[j])
            if s >= threshold:
                shared = sorted(set(vecs[i]) & set(vecs[j]), key=lambda w: -(vecs[i][w] * vecs[j][w]))[:5]
                pairs.append({"a": skills[i]["name"], "b": skills[j]["name"], "similarity": round(s, 3),
                              "shared_terms": shared, "a_path": skills[i]["path"], "b_path": skills[j]["path"]})
    pairs.sort(key=lambda p: -p["similarity"])
    names = {}
    for s in skills:
        names.setdefault(s["name"], []).append(s["path"])
    dupes = {n: p for n, p in names.items() if len(p) > 1}
    return {"skills": len(skills), "threshold": threshold, "pairs": pairs, "duplicate_names": dupes}


def main(argv=None):
    p = argparse.ArgumentParser(description="Find skills whose descriptions compete")
    p.add_argument("paths", nargs="*", default=[os.path.expanduser("~/.claude/skills")])
    p.add_argument("--threshold", type=float, default=0.5, help="cosine similarity cutoff, 0-1 (default 0.5)")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    missing = [x for x in a.paths if not os.path.exists(x)]
    if missing:
        for m in missing:
            print("error: %s: no such file or directory" % m, file=sys.stderr)
        return 2
    r = analyze(load(a.paths), a.threshold)
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        print("%d skills, threshold %.2f" % (r["skills"], r["threshold"]))
        for n, ps in r["duplicate_names"].items():
            print("DUPLICATE NAME %s: %s" % (n, ", ".join(ps)))
        for x in r["pairs"]:
            print("%.2f  %s <-> %s  (%s)" % (x["similarity"], x["a"], x["b"], ", ".join(x["shared_terms"])))
        if not r["pairs"] and not r["duplicate_names"]:
            print("no competing pairs found")
    return 1 if (r["pairs"] or r["duplicate_names"]) else 0


if __name__ == "__main__":
    sys.exit(main())
