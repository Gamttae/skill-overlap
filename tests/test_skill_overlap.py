import io, json, os, sys, tempfile, unittest
from contextlib import redirect_stdout, redirect_stderr
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import skill_overlap as so


def write(root, folder, name, desc):
    d = os.path.join(root, folder)
    os.makedirs(d)
    with open(os.path.join(d, "SKILL.md"), "w") as f:
        f.write("---\nname: %s\ndescription: %s\n---\nbody\n" % (name, desc))


PR1 = "Review pull requests for bugs, style problems and missing tests before merge."
PR2 = "Review a pull request for bugs, style issues and missing tests before merging."
SQL = "Lint SQL migrations for DELETE without WHERE and DROP without IF EXISTS."
DBG1 = "Turn a vague bug report into a reproducible one: isolate the error, find the fix, bisect the commit."
DBG2 = "Find the root cause of a bug: reproduce the error, isolate the failing change, then fix it."
DOCKER = "Lint a Dockerfile for unpinned base images, root user and bloated layers."
BOILER = "Portable agent skill for {}. Works in Claude Code, Codex and Gemini CLI as a skill."


class T(unittest.TestCase):
    def test_tokens_stopwords_whitelist_stem(self):
        self.assertEqual(so.tokens("Use the PR to do it"), ["pr"])
        self.assertIn("ci", so.tokens("Fix CI and JS builds"))
        self.assertIn("js", so.tokens("Fix CI and JS builds"))
        self.assertEqual(so.tokens("Review Pull requests"), ["review", "pull", "request"])
        self.assertEqual(so.tokens("Portable agent skill for Claude Codex Gemini ChatGPT GitHub"), [])

    def test_stem(self):
        self.assertEqual([so.stem(w) for w in ("notes", "tests", "linting", "tested", "class", "boxes")],
                         ["note", "test", "lint", "test", "class", "box"])

    def test_boilerplate_alone_is_not_similarity(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "a", "a", BOILER.format("checking licenses"))
            write(d, "b", "b", BOILER.format("quizzing notes"))
            write(d, "c", "c", BOILER.format("diffing json"))
            r = so.analyze(so.load([d]), 0.05)
            self.assertEqual(r["pairs"], [])

    def test_cosine_identical_and_disjoint(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "a", "a", PR1); write(d, "b", "b", PR1); write(d, "c", "c", SQL)
            v = so.vectors(so.load([d]))
            self.assertAlmostEqual(so.cosine(v[0], v[1]), 1.0, places=5)
            self.assertLess(so.cosine(v[0], v[2]), 0.1)

    def test_known_similar_pairs_surface_at_default_threshold(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "pr-review", "pr-review", PR1); write(d, "code-review", "code-review", PR2)
            write(d, "debug-repro", "debug-repro", DBG1); write(d, "debug-method", "debug-method", DBG2)
            write(d, "dockerfile-lint", "dockerfile-lint", DOCKER); write(d, "sql-guard", "sql-guard", SQL)
            r = so.analyze(so.load([d]), so.DEFAULT_THRESHOLD)
            found = {frozenset((p["a"], p["b"])) for p in r["pairs"]}
            self.assertIn(frozenset(("pr-review", "code-review")), found)
            self.assertIn(frozenset(("debug-repro", "debug-method")), found)
            self.assertNotIn(frozenset(("dockerfile-lint", "sql-guard")), found)
            top = [p for p in r["pairs"] if {p["a"], p["b"]} == {"pr-review", "code-review"}][0]
            self.assertGreaterEqual(top["similarity"], so.DEFAULT_THRESHOLD)
            self.assertIn("review", top["shared_terms"])

    def test_shared_terms_deterministic(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "a", "a", "alpha beta gamma delta epsilon zeta"); write(d, "b", "b", "alpha beta gamma delta epsilon zeta")
            write(d, "c", "c", "unrelated words only here")
            runs = [so.analyze(so.load([d]), 0.5)["pairs"][0]["shared_terms"] for _ in range(3)]
            self.assertEqual(runs[0], sorted(runs[0]))
            self.assertEqual(runs[0], runs[1])

    def test_threshold_changes_result(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "a", "a", PR1); write(d, "b", "b", PR2); write(d, "c", "c", SQL)
            self.assertEqual(len(so.analyze(so.load([d]), 0.999)["pairs"]), 0)
            self.assertEqual(len(so.analyze(so.load([d]), 0.3)["pairs"]), 1)

    def test_duplicate_names(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as e:
            write(d, "x", "same", PR1); write(e, "y", "same", SQL)
            self.assertIn("same", so.analyze(so.load([d, e]), 0.99)["duplicate_names"])

    def test_overlapping_paths_deduped(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "a", "a", PR1)
            sk = so.load([d, os.path.join(d, "a"), os.path.join(d, "a", "SKILL.md")])
            self.assertEqual(len(sk), 1)
            self.assertEqual(so.analyze(sk, 0.1)["duplicate_names"], {})

    def test_empty_and_single(self):
        self.assertEqual(so.analyze([], 0.5)["pairs"], [])
        with tempfile.TemporaryDirectory() as d:
            write(d, "a", "a", PR1)
            self.assertEqual(so.analyze(so.load([d]), 0.01)["pairs"], [])

    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = so.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_main_codes_and_json(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "a", "a", PR1); write(d, "b", "b", SQL)
            self.assertEqual(self.run_main([d])[0], 0)
            write(d, "c", "c", PR2)
            code, out, _ = self.run_main([d, "--json"])
            self.assertEqual(code, 1)
            self.assertEqual(set(json.loads(out)), {"skills", "threshold", "pairs", "duplicate_names"})

    def test_missing_path_exit_2(self):
        self.assertEqual(self.run_main(["/no/such"])[0], 2)

    def test_broken_pipe_is_handled(self):
        orig = so.run
        so.run = lambda argv=None: (_ for _ in ()).throw(BrokenPipeError())
        try:
            real = sys.stdout
            code = so.main([])
            sys.stdout = real
            self.assertEqual(code, 1)
        finally:
            so.run = orig


if __name__ == "__main__":
    unittest.main()
