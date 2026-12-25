"""The GitHub owner this repo names, as one substitution point (org migration O5).

GitHub Actions does not follow repo redirects for `uses:`, so the reusable workflows' pins of this
repo's own action, and every other `<owner>/<repo>` coordinate, must change in the same commit as
the repo moves owner. OWNER below is the one place that decides it; FILES is the complete list of
files that may spell it out, and `check` (part of `make workflows-check`) fails on an owner anywhere else.

    python3 tools/owner.py check       exit 1 on an owner literal outside FILES, a listed file
                                       that names another owner (or none), or FILES out of date
    python3 tools/owner.py set NEW     the cut-over: rewrite OWNER here and in every listed file

A line that names every KNOWN owner is a deliberate dual-owner line (a matcher that must accept
both during the migration): `check` accepts it in a DUAL file and `set` leaves it alone.
Context: https://github.com/Richard-Lynch/IaaC/issues/935. Stdlib only.
"""

import re
import subprocess
import sys
from pathlib import Path

OWNER = "code-is-magic"
# Every owner this repo has lived under or will: the literals `check` looks for.
KNOWN = ("Richard-Lynch", "code-is-magic")
# Files template-core owns say so in their first lines. They follow its answer `repo_owner`
# (`make update ARGS="-d repo_owner=NEW"`), so `check` skips them and `set` leaves them alone.
TEMPLATE = "managed by template-core"
ANSWERS = ".copier-answers.yml"
# The only files allowed to name OWNER (`set` rewrites them); this file and its test aside.
FILES = (
    ".github/workflows/web.yml",
    "README.md",
    "REPO.md",
)
# Files that may carry a dual-owner line.
DUAL: tuple[str, ...] = ()
# Repos that stay under another owner: this repo is the organisation's working copy of the
# original, and these have not been copied or moved. `check` does not count such a coordinate
# and `set` leaves it alone; everything else on the same line is treated as usual.
EXTERNAL: tuple[str, ...] = (
    "Richard-Lynch/template-core",
)

ROOT = Path(__file__).resolve().parents[1]
# MIGRATED_FROM.md records the original's address, so it names the old owner for good.
SELF = ("tools/owner.py", "tools/test_owner.py", "MIGRATED_FROM.md")


def literal(owner: str) -> re.Pattern[str]:
    """`owner` as a whole word, any case (GitHub owners are case-insensitive; GHCR is lowercase)."""
    return re.compile(rf"(?<![\w-]){re.escape(owner)}(?![\w-])", re.IGNORECASE)


def dual(line: str) -> bool:
    return all(literal(owner).search(line) for owner in KNOWN)


def external() -> re.Pattern[str] | None:
    """The EXTERNAL coordinates as whole `owner/repo` words, any case; None when there are none."""
    if not EXTERNAL:
        return None
    names = "|".join(re.escape(name) for name in EXTERNAL)
    return re.compile(rf"(?<![\w-])(?:{names})(?![\w.-])", re.IGNORECASE)


def without_external(line: str) -> str:
    pattern = external()
    return pattern.sub("", line) if pattern else line


def tracked(root: Path) -> list[str]:
    out = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [path for path in out.split("\0") if path]


def template_owned(path: str, text: str) -> bool:
    return path == ANSWERS or any(TEMPLATE in line for line in text.splitlines()[:3])


def problems(
    root: Path, owner: str, files: tuple[str, ...], duals: tuple[str, ...]
) -> list[str]:
    found: list[str] = []
    listed = set(files)
    others = [
        (known, literal(known)) for known in KNOWN if known.lower() != owner.lower()
    ]
    mine = literal(owner)
    paths = tracked(root)
    for path in sorted(listed - set(paths)):
        found.append(f"{path}: listed in FILES but not tracked")
    for path in paths:
        if path in SELF:
            continue
        try:
            text = (root / path).read_text()
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        if template_owned(path, text):
            continue
        named = False
        for number, full in enumerate(text.splitlines(), 1):
            line = without_external(full)
            if dual(line):
                if path not in duals:
                    found.append(f"{path}:{number}: dual-owner line outside DUAL")
                continue
            if mine.search(line):
                named = True
                if path not in listed:
                    found.append(f"{path}:{number}: names {owner} but is not in FILES")
            for known, other in others:
                if other.search(line):
                    found.append(f"{path}:{number}: names {known} instead of {owner}")
        if path in listed and not named:
            found.append(
                f"{path}: in FILES but never names {owner} (drop it from the list)"
            )
    return found


def substitute(text: str, old: str, new: str) -> str:
    """Every single-owner mention of `old` becomes `new` (lowercase stays lowercase)."""
    pattern = literal(old)

    def swap(match: re.Match[str]) -> str:
        word = match.group(0)
        return new.lower() if word == word.lower() and word != old else new

    keep = external()

    def rewrite(line: str) -> str:
        if dual(without_external(line)):
            return line
        if keep is None:
            return pattern.sub(swap, line)
        # re.split with no group drops the matches; findall gives them back in order
        parts = [pattern.sub(swap, part) for part in keep.split(line)]
        kept = [*keep.findall(line), ""]
        return "".join(part + same for part, same in zip(parts, kept, strict=True))

    return "".join(rewrite(line) for line in text.splitlines(keepends=True))


def set_owner(root: Path, old: str, new: str, files: tuple[str, ...]) -> list[str]:
    if new not in KNOWN:
        raise SystemExit(f"owner: {new} is not in KNOWN {KNOWN}; add it there first")
    changed = []
    for path in (*files, "tools/owner.py"):
        file = root / path
        text = file.read_text()
        if path == "tools/owner.py":
            after = re.sub(
                r'^OWNER = ".*"$', f'OWNER = "{new}"', text, count=1, flags=re.M
            )
        else:
            after = substitute(text, old, new)
        if after != text:
            file.write_text(after)
            changed.append(path)
    return changed


def main(argv: list[str]) -> int:
    if argv[:1] == ["check"] and len(argv) == 1:
        found = problems(ROOT, OWNER, FILES, DUAL)
        for line in found:
            print(f"owner: {line}", file=sys.stderr)
        if not found:
            print(f"owner: {OWNER} named only in the {len(FILES)} listed files")
        return 1 if found else 0
    if argv[:1] == ["set"] and len(argv) == 2:
        for path in set_owner(ROOT, OWNER, argv[1], FILES):
            print(f"owner: rewrote {path}")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
