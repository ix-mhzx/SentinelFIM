import json
import os
import tempfile
import unittest
from pathlib import Path

from sentinelfim.cli import main
from sentinelfim.core import (
    SentinelError,
    build_baseline,
    compare,
    hash_file,
    load_baseline,
    save_baseline,
    scan,
)


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "target"
        write(self.root / "a.txt", "alpha")
        write(self.root / "sub" / "b.txt", "bravo")
        write(self.root / "__pycache__" / "x.pyc", "junk")

    def tearDown(self):
        self.tmp.cleanup()

    def test_hash_known_value(self):
        p = self.root / "a.txt"
        self.assertEqual(
            hash_file(p),
            "8ed3f6ad685b959ead7022518e1af76cd816f8e8ec7ccdda1ed4018e8f2223f8",
        )

    def test_unknown_algorithm_rejected(self):
        with self.assertRaises(SentinelError):
            hash_file(self.root / "a.txt", "md1")

    def test_scan_respects_default_ignore(self):
        files = scan(self.root)
        self.assertEqual(sorted(files), ["a.txt", "sub/b.txt"])

    def test_detects_modified_added_removed(self):
        base = scan(self.root)
        write(self.root / "a.txt", "ALPHA!")
        write(self.root / "new.txt", "fresh")
        (self.root / "sub" / "b.txt").unlink()
        diff = compare(base, scan(self.root))
        kinds = {c.path: c.kind for c in diff.changes}
        self.assertEqual(kinds, {"a.txt": "modified", "new.txt": "added", "sub/b.txt": "removed"})
        self.assertFalse(diff.clean)

    def test_clean_when_nothing_changed(self):
        base = scan(self.root)
        diff = compare(base, scan(self.root))
        self.assertTrue(diff.clean)
        self.assertEqual(diff.unchanged, 2)

    def test_tampered_baseline_is_rejected(self):
        bpath = Path(self.tmp.name) / "base.json"
        save_baseline(build_baseline(self.root), bpath)
        data = json.loads(bpath.read_text())
        data["files"]["a.txt"]["hash"] = "0" * 64
        bpath.write_text(json.dumps(data))
        with self.assertRaises(SentinelError):
            load_baseline(bpath)

    def test_missing_baseline(self):
        with self.assertRaises(SentinelError):
            load_baseline(Path(self.tmp.name) / "nope.json")

    @unittest.skipIf(os.name == "nt", "symlinks need privileges on Windows")
    def test_symlinks_are_not_followed(self):
        os.symlink(self.root / "a.txt", self.root / "link.txt")
        self.assertNotIn("link.txt", scan(self.root))


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root = base / "target"
        self.baseline = str(base / "base.json")
        write(self.root / "a.txt", "alpha")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        return main([*args, "--no-color"] if args[0] != "--version" else list(args))

    def test_full_flow_exit_codes(self):
        self.assertEqual(self.run_cli("init", str(self.root), "-b", self.baseline), 0)
        self.assertEqual(self.run_cli("check", str(self.root), "-b", self.baseline), 0)
        write(self.root / "a.txt", "tampered")
        self.assertEqual(self.run_cli("check", str(self.root), "-b", self.baseline), 1)

    def test_init_refuses_overwrite_without_force(self):
        self.assertEqual(self.run_cli("init", str(self.root), "-b", self.baseline), 0)
        self.assertEqual(self.run_cli("init", str(self.root), "-b", self.baseline), 2)
        self.assertEqual(self.run_cli("init", str(self.root), "-b", self.baseline, "--force"), 0)

    def test_check_without_baseline_is_error(self):
        self.assertEqual(self.run_cli("check", str(self.root), "-b", self.baseline), 2)

    def test_reports_written(self):
        self.run_cli("init", str(self.root), "-b", self.baseline)
        write(self.root / "a.txt", "changed <b>")
        out = Path(self.tmp.name)
        self.run_cli("check", str(self.root), "-b", self.baseline, "-r", str(out / "r.html"))
        self.run_cli("check", str(self.root), "-b", self.baseline, "-r", str(out / "r.json"))
        html_text = (out / "r.html").read_text()
        self.assertIn("INTEGRITY VIOLATION", html_text)
        data = json.loads((out / "r.json").read_text())
        self.assertFalse(data["clean"])
        self.assertEqual(data["summary"]["modified"], 1)

    def test_bad_report_extension(self):
        self.run_cli("init", str(self.root), "-b", self.baseline)
        self.assertEqual(
            self.run_cli("check", str(self.root), "-b", self.baseline, "-r", str(Path(self.tmp.name) / "r.txt")), 2
        )

    def test_baseline_inside_target_is_ignored(self):
        inside = str(self.root / ".baseline.json")
        self.assertEqual(self.run_cli("init", str(self.root), "-b", inside), 0)
        self.assertEqual(self.run_cli("check", str(self.root), "-b", inside), 0)


if __name__ == "__main__":
    unittest.main()
