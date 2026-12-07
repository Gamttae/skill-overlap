#!/usr/bin/env python3
"""skill-overlap: find co-installed agent skills whose descriptions may compete.

The model picks a skill from names and descriptions alone. When two skills describe
the same job, one can run in place of the other (see "One Skill Too Many: How
Co-Installed Skills Conflict in Coding Agents", https://arxiv.org/html/2610.11647v2).
That paper judged "same job" with an LLM. This tool is a cheap offline screen: TF-IDF
cosine similarity over description + when_to_use, plus exact name collisions.
Similarity measures wording, not behavior: read each reported pair. Zero dependencies.
"""
import argparse, json, math, os, re, sys
from collections import Counter

# Common English words plus boilerplate that appears in many skill descriptions and says nothing
# about the job (found by calibration: "Portable agent skill for ..." made unrelated skills look alike).
STOP = set("""a an and are as at be by can do for from has have how i if in into is it its of on or that the this
to use used using when where which while with you your will not any all also than then them they their these those
before after each every per via only other more most such without first repo repos repository publish
portable agent agents skill skills claude code codex gemini chatgpt github works playbook pasted chat cli""".split())
SHORT_OK = {"ci", "cd", "js", "ts", "md", "db", "ux", "ui", "qa", "pr", "ai", "ml", "go", "os", "io", "id"}
DEFAULT_THRESHOLD = 0.2


def _unquote(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    return v


def parse_frontmatter(text):
    """Return (data, body). Top-level scalar keys; folded (>) and literal (|) blocks are joined."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if text.startswith("\ufeff"):
        text = text[1:]
    if not text.startswith("---"):
        return {}, text
    rest = text[3:].lstrip("\n")
    end = rest.find("\n---")
    if end < 0:
        return {}, text
    head = rest[:end]
    tail = rest[end + 4:]
    body = tail.split("\n", 1)[1] if "\n" in tail else ""
    data, key, buf, mode = {}, None, [], None

    def flush():
        if key is not None:
            sep = "\n" if mode == "|" else " "
            data[key] = sep.join(s.strip() for s in buf).strip()

    for line in head.splitlines():
        if line and not line[0].isspace() and ":" in line:
            flush()
            key, v = line.split(":", 1)
            key, v = key.strip(), v.strip()
            if v in (">", "|", ">-", "|-"):
                mode, buf = v[0], []
            else:
                mode, buf = None, [_unquote(v)]
        elif key is not None:
            buf.append(line)
    flush()
    return data, body.lstrip("\n")


def find_skills(root):
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x != "node_modules")
        if "SKILL.md" in files:
            yield os.path.join(d, "SKILL.md")


def stem(w):
    """Very small suffix stripper: plurals and -ing/-ed. Good enough to match 'tests' with 'test'."""
    if w.endswith(("ses", "xes", "zes", "ches", "shes")):
        return w[:-2]
    if w.endswith("ing") and len(w) - 3 >= 4:
        return w[:-3]
    if w.endswith("ed") and len(w) - 2 >= 4:
        return w[:-2]
    if w.endswith("s") and not w.endswith("ss") and len(w) >= 4:
        return w[:-1]
    return w


def tokens(text):
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        if len(w) > 2 or w in SHORT_OK:
            out.append(stem(w))
    return out


def load(roots):
    skills, seen = [], set()
    for root in roots:
        files = [root] if os.path.isfile(root) else sorted(find_skills(root))
        for f in files:
            real = os.path.realpath(f)
            if real in seen:
                continue
            seen.add(real)
            with open(f, encoding="utf-8") as fh:
                fm, _ = parse_frontmatter(fh.read())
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
        v = {w: (1 + math.log(c)) * math.log((1 + n) / (1 + df[w])) for w, c in d.items()}
        v = {w: x for w, x in v.items() if x > 0}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        vecs.append({w: x / norm for w, x in v.items()})
    return vecs


def cosine(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(w, 0.0) for w, x in a.items())


def analyze(skills, threshold=DEFAULT_THRESHOLD):
    vecs = vectors(skills)
    pairs = []
    for i in range(len(skills)):
        for j in range(i + 1, len(skills)):
            s = cosine(vecs[i], vecs[j])
            if s >= threshold:
                shared = sorted(set(vecs[i]) & set(vecs[j]), key=lambda w: (-(vecs[i][w] * vecs[j][w]), w))[:5]
                pairs.append({"a": skills[i]["name"], "b": skills[j]["name"], "similarity": round(s, 3),
                              "shared_terms": shared, "a_path": skills[i]["path"], "b_path": skills[j]["path"]})
    pairs.sort(key=lambda p: (-p["similarity"], p["a"], p["b"]))
    names = {}
    for s in skills:
        names.setdefault(s["name"], []).append(s["path"])
    dupes = {n: p for n, p in names.items() if len(p) > 1}
    return {"skills": len(skills), "threshold": threshold, "pairs": pairs, "duplicate_names": dupes}


def run(argv=None):
    p = argparse.ArgumentParser(description="Find skills whose descriptions may compete")
    p.add_argument("paths", nargs="*", default=[os.path.expanduser("~/.claude/skills")])
    p.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD,
                   help="cosine similarity cutoff, 0-1 (default %.2f, see README)" % DEFAULT_THRESHOLD)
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


def main(argv=None):
    try:
        return run(argv)
    except BrokenPipeError:
        try:
            sys.stdout = open(os.devnull, "w")
        except OSError:
            pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
