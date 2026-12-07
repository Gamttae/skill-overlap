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


class T(unittest.TestCase):
    def test_tokens_drop_stopwords_and_short(self):
        self.assertEqual(so.tokens("Use the PR to do it"), [])
        self.assertEqual(so.tokens("Review Pull requests"), ["review", "pull", "requests"])

    def test_cosine_identical_and_disjoint(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "a", "a", PR1); write(d, "b", "b", PR1); write(d, "c", "c", SQL)
            sk = so.load([d]); v = so.vectors(sk)
            self.assertAlmostEqual(so.cosine(v[0], v[1]), 1.0, places=5)
            self.assertLess(so.cosine(v[0], v[2]), 0.1)

    def test_similar_pair_found_dissimilar_not(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "pr-review", "pr-review", PR1); write(d, "code-review", "code-review", PR2); write(d, "sql-guard", "sql-guard", SQL)
            r = so.analyze(so.load([d]), 0.5)
            self.assertEqual(len(r["pairs"]), 1)
            self.assertEqual({r["pairs"][0]["a"], r["pairs"][0]["b"]}, {"pr-review", "code-review"})
            self.assertIn("review", r["pairs"][0]["shared_terms"])

    def test_threshold_changes_result(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "a", "a", PR1); write(d, "b", "b", PR2)
            self.assertEqual(len(so.analyze(so.load([d]), 0.99)["pairs"]), 0)

    def test_duplicate_names(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as e:
            write(d, "x", "same", PR1); write(e, "y", "same", SQL)
            r = so.analyze(so.load([d, e]), 0.99)
            self.assertIn("same", r["duplicate_names"])

    def test_empty_and_single(self):
        self.assertEqual(so.analyze([], 0.5)["pairs"], [])
        with tempfile.TemporaryDirectory() as d:
            write(d, "a", "a", PR1)
            self.assertEqual(so.analyze(so.load([d]), 0.1)["pairs"], [])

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


if __name__ == "__main__":
    unittest.main()
