"""Tests for tools/owner.py: the repo passes `check`, and the W1 switch (`set`) leaves a clean tree.

Run: python3 -m unittest discover -s tools -p 'test_*.py' (part of `make workflows-check`). Stdlib only.
"""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import owner

# The owner `set` switches to: the other KNOWN one (W1 on main, a switch back on the W1 branch).
NEW = next(known for known in owner.KNOWN if known != owner.OWNER)


def copy_repo(dest: Path) -> None:
    """The tracked tree (plus owner.py and this test) in a fresh git repo, so `tracked()` works."""
    for path in {*owner.tracked(owner.ROOT), *owner.SELF}:
        source = owner.ROOT / path
        if source.is_file():
            (dest / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dest / path)
    subprocess.run(["git", "init", "--quiet", str(dest)], check=True)
    subprocess.run(["git", "-C", str(dest), "add", "-A"], check=True)


class Check(unittest.TestCase):
    def test_repo_names_owner_only_in_listed_files(self) -> None:
        self.assertEqual(
            owner.problems(owner.ROOT, owner.OWNER, owner.FILES, owner.DUAL), []
        )

    def test_owner_is_known(self) -> None:
        self.assertIn(owner.OWNER, owner.KNOWN)
        self.assertIn(NEW, owner.KNOWN)

    def test_stray_literal_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_repo(root)
            (root / "stray.md").write_text(f"see {owner.OWNER.lower()}/elsewhere\n")
            (root / "other.md").write_text(f"see {NEW}/elsewhere\n")
            subprocess.run(["git", "-C", tmp, "add", "-A"], check=True)
            found = owner.problems(root, owner.OWNER, owner.FILES, owner.DUAL)
            self.assertTrue(
                any(line.startswith("stray.md:1:") for line in found), found
            )
            self.assertTrue(
                any(line.startswith("other.md:1:") for line in found), found
            )

    def test_template_files_are_skipped_by_header_only(self) -> None:
        self.assertTrue(owner.template_owned("x.yml", f"# {owner.TEMPLATE}: x\n"))
        self.assertTrue(owner.template_owned(owner.ANSWERS, ""))
        self.assertFalse(owner.template_owned("x.yml", f"a\nb\nc\n# {owner.TEMPLATE}\n"))

    def test_dual_line_only_in_dual_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_repo(root)
            (root / "both.md").write_text(" ".join(owner.KNOWN) + "\n")
            subprocess.run(["git", "-C", tmp, "add", "-A"], check=True)
            found = owner.problems(root, owner.OWNER, owner.FILES, owner.DUAL)
            self.assertIn("both.md:1: dual-owner line outside DUAL", found)


class Switch(unittest.TestCase):
    """`set` is the W1 cut-over: after it, the tree names only the new owner and passes `check`."""

    def test_set_rewrites_every_listed_file_and_passes_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_repo(root)
            changed = owner.set_owner(root, owner.OWNER, NEW, owner.FILES)
            self.assertEqual(set(changed), {*owner.FILES, "tools/owner.py"})
            self.assertIn(f'OWNER = "{NEW}"', (root / "tools/owner.py").read_text())
            self.assertEqual(owner.problems(root, NEW, owner.FILES, owner.DUAL), [])
            old = owner.literal(owner.OWNER)
            for path in owner.FILES:
                for line in (root / path).read_text().splitlines():
                    if not owner.dual(line):
                        self.assertIsNone(old.search(line), f"{path}: {line}")

    def test_set_round_trips(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_repo(root)
            before = {
                p: (root / p).read_text() for p in (*owner.FILES, "tools/owner.py")
            }
            owner.set_owner(root, owner.OWNER, NEW, owner.FILES)
            owner.set_owner(root, NEW, owner.OWNER, owner.FILES)
            after = {p: (root / p).read_text() for p in before}
            self.assertEqual(after, before)

    def test_substitute_keeps_case_and_dual_lines(self) -> None:
        old = owner.OWNER
        # a lowercase spelling (GHCR) stays lowercase; an all-lowercase old owner cannot tell them apart
        lower = NEW.lower() if old != old.lower() else NEW
        text = (
            f"uses: {old}/x@v1\nimage: ghcr.io/{old.lower()}/x\n"
            f'match: ["/^{old}//", "/^{NEW}//"]\nnot-{old}-word\n'
        )
        self.assertEqual(
            owner.substitute(text, old, NEW),
            f"uses: {NEW}/x@v1\nimage: ghcr.io/{lower}/x\n"
            f'match: ["/^{old}//", "/^{NEW}//"]\nnot-{old}-word\n',
        )

    def test_external_coordinates_stay(self) -> None:
        other = "Richard-Lynch/some-external-repo"
        before = owner.EXTERNAL
        owner.EXTERNAL = (other,)
        try:
            # the external coordinate stays; the rest of its line and a longer name do not
            text = f"a {other} b Richard-Lynch/x\nc {other}-more\n"
            self.assertEqual(
                owner.substitute(text, "Richard-Lynch", "code-is-magic"),
                f"a {other} b code-is-magic/x\nc code-is-magic/some-external-repo-more\n",
            )
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                copy_repo(root)
                (root / "fine.md").write_text(f"see {other}\n")
                (root / "stray.md").write_text(f"see {other}-more\n")
                subprocess.run(["git", "-C", tmp, "add", "-A"], check=True)
                found = owner.problems(root, owner.OWNER, owner.FILES, owner.DUAL)
                self.assertFalse(any(line.startswith("fine.md") for line in found), found)
                self.assertTrue(any(line.startswith("stray.md:1:") for line in found), found)
        finally:
            owner.EXTERNAL = before

    def test_unknown_owner_refused(self) -> None:
        with self.assertRaises(SystemExit):
            owner.set_owner(owner.ROOT, owner.OWNER, "someone-else", owner.FILES)


if __name__ == "__main__":
    unittest.main()
