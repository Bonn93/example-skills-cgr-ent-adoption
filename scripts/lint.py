#!/usr/bin/env python3
"""Consistency checks for this repository. Python standard library only.

Run from anywhere:

    python3 scripts/lint.py

What it checks:

1. Every skill has front matter, and its name matches its directory.
2. Every {{TOKEN}} a skill uses is defined in organization.md.
3. Every skill has a row in organization.md's "Sections it reads" table and is
   listed in README.md.
4. Every relative link in a Markdown file points at a file that exists.
5. Every pattern in a migration skill's "Crypto check" table matches the weak
   sample for its language and stays quiet on the safe one (tests/crypto-check),
   and every rule ID it uses exists in the FIPS review reference.
6. Every migration skill carries the "No egress" guardrail, and no test sample
   shows a download from anything but a placeholder internal host.
7. Every skill has a `chainctl skills validate` step in the Chainguard Checks
   file (.chainguard/ci/repo.yaml), when that file exists.

Exit status is 0 when everything passes, 1 otherwise.
"""

from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
ORG = ROOT / "organization.md"
README = ROOT / "README.md"
FIXTURES = ROOT / "tests" / "crypto-check"
FIPS_REFERENCE = SKILLS / "chainguard-fips-review" / "references" / "fips-code-patterns.md"
CHECKS = ROOT / ".chainguard" / "ci" / "repo.yaml"

TOKEN = re.compile(r"\{\{([A-Z][A-Z0-9_]*)\}\}")
RULE_ID = re.compile(r"^[A-Z]+-[A-Z]+-\d+$")
MIGRATION = re.compile(r"^chainguard-([a-z]+)-migration$")
URL_HOST = re.compile(r"https?://([^/\s\"')]+)")
MAX_DESCRIPTION = 1024

errors: list[str] = []


def fail(message: str) -> None:
    errors.append(message)


def rel(path: pathlib.Path) -> str:
    return str(path.relative_to(ROOT))


def skill_dirs() -> list[pathlib.Path]:
    return sorted(p for p in SKILLS.iterdir() if p.is_dir())


def check_front_matter() -> None:
    for skill in skill_dirs():
        path = skill / "SKILL.md"
        if not path.is_file():
            fail(f"{rel(skill)}: no SKILL.md")
            continue
        text = path.read_text()
        match = re.match(r"---\n(.*?)\n---\n", text, re.S)
        if not match:
            fail(f"{rel(path)}: no front matter block")
            continue
        fields = dict(re.findall(r"^([a-z-]+):\s*(.*)$", match.group(1), re.M))
        name = fields.get("name", "").strip("'\"")
        if name != skill.name:
            fail(f"{rel(path)}: name '{name}' does not match the directory '{skill.name}'")
        description = fields.get("description", "").strip()
        if not description:
            fail(f"{rel(path)}: no description")
        elif len(description) > MAX_DESCRIPTION:
            fail(f"{rel(path)}: description is {len(description)} characters (limit {MAX_DESCRIPTION})")


def check_tokens() -> None:
    defined = set(re.findall(r"^\| `\{\{([A-Z][A-Z0-9_]*)\}\}` \|", ORG.read_text(), re.M))
    for skill in skill_dirs():
        for path in sorted(skill.rglob("*.md")):
            used = set(TOKEN.findall(path.read_text())) - {"TOKEN"}
            for token in sorted(used - defined):
                fail(f"{rel(path)}: {{{{{token}}}}} is not defined in organization.md")


def check_listed() -> None:
    org = ORG.read_text()
    start = org.find("| Skill | Sections it reads |")
    if start < 0:
        fail("organization.md: no 'Sections it reads' table")
        return
    table = org[start:].split("\n\n", 1)[0]
    languages: set[str] = set()
    row = re.search(r"`chainguard-<language>-migration` \(([^)]*)\)", table)
    if row:
        languages = {name.strip() for name in row.group(1).split(",")}
    readme = README.read_text()
    for skill in skill_dirs():
        migration = MIGRATION.match(skill.name)
        if migration:
            if migration.group(1) not in languages:
                fail(f"organization.md: '{migration.group(1)}' is missing from the migration row of the 'Sections it reads' table")
        elif f"`{skill.name}`" not in table:
            fail(f"organization.md: no 'Sections it reads' row for {skill.name}")
        if skill.name not in readme:
            fail(f"README.md: {skill.name} is not listed")


def markdown_files() -> list[pathlib.Path]:
    skip = {".git", "node_modules", "tests"}
    found = []
    for path in ROOT.rglob("*.md"):
        if not skip.intersection(path.relative_to(ROOT).parts):
            found.append(path)
    return sorted(found)


def check_links() -> None:
    link = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
    for path in markdown_files():
        in_code = False
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if line.lstrip().startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                continue
            for target in link.findall(re.sub(r"`[^`]*`", "", line)):
                if re.match(r"[a-z][a-z0-9+.-]*:", target) or target.startswith("#"):
                    continue
                file_part = target.split("#", 1)[0]
                if not (path.parent / file_part).exists():
                    fail(f"{rel(path)}:{number}: link target '{target}' does not exist")


def grep(pattern: str, path: pathlib.Path) -> int:
    """0 when the pattern matches a line of the file, 1 when it does not, 2 on error."""
    result = subprocess.run(
        ["grep", "-qE", "-e", pattern, str(path)],
        env={**os.environ, "LC_ALL": "C"},
        capture_output=True,
        check=False,
    )
    return min(result.returncode, 2)


def check_crypto_patterns() -> int:
    known_ids: set[str] = set()
    if FIPS_REFERENCE.is_file():
        known_ids = set(re.findall(r"^\| `([A-Z]+-[A-Z]+-\d+)` \|", FIPS_REFERENCE.read_text(), re.M))
    tested = 0
    for skill in skill_dirs():
        migration = MIGRATION.match(skill.name)
        if not migration:
            continue
        language = migration.group(1)
        path = skill / "SKILL.md"
        text = path.read_text()
        section = re.search(r"^## Crypto check.*?(?=^## )", text, re.S | re.M)
        if not section:
            fail(f"{rel(path)}: no 'Crypto check' section")
            continue
        if "{{FIPS_CHECK_MODE}}" not in section.group(0):
            fail(f"{rel(path)}: the 'Crypto check' section does not read {{{{FIPS_CHECK_MODE}}}}")
        bad = FIXTURES / f"{language}.bad.txt"
        good = FIXTURES / f"{language}.good.txt"
        if not bad.is_file() or not good.is_file():
            fail(f"{rel(FIXTURES)}: missing {language}.bad.txt or {language}.good.txt")
            continue
        rows = 0
        for line in section.group(0).splitlines():
            cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", line)]
            if len(cells) < 4 or not RULE_ID.match(cells[1].strip("`")):
                continue
            rule = cells[1].strip("`")
            rows += 1
            if known_ids and rule not in known_ids:
                fail(f"{rel(path)}: rule {rule} is not in {rel(FIPS_REFERENCE)}")
            patterns = [p.replace("\\|", "|") for p in re.findall(r"`([^`]+)`", cells[2])]
            if not patterns:
                fail(f"{rel(path)}: rule {rule} has no pattern")
            for pattern in patterns:
                tested += 1
                on_bad = grep(pattern, bad)
                on_good = grep(pattern, good)
                if 2 in (on_bad, on_good):
                    fail(f"{rel(path)}: rule {rule}: grep -E rejects the pattern {pattern}")
                    continue
                if on_bad != 0:
                    fail(f"{rel(path)}: rule {rule}: {pattern} matches nothing in {rel(bad)}")
                if on_good == 0:
                    fail(f"{rel(path)}: rule {rule}: {pattern} matches safe code in {rel(good)}")
        if rows == 0:
            fail(f"{rel(path)}: the 'Crypto check' table has no rule rows")
    return tested


def check_no_egress() -> None:
    """The no-egress guardrail is present, and no sample suggests an outside download."""
    for skill in skill_dirs():
        if not MIGRATION.match(skill.name):
            continue
        path = skill / "SKILL.md"
        guardrails = re.search(r"^## Guardrails.*?(?=^## )", path.read_text(), re.S | re.M)
        if not guardrails or "**No egress.**" not in guardrails.group(0):
            fail(f"{rel(path)}: the Guardrails section has no 'No egress' rule")
    for sample in sorted(FIXTURES.glob("*.txt")):
        for number, line in enumerate(sample.read_text().splitlines(), 1):
            for host in URL_HOST.findall(line):
                name = host.split(":")[0]
                if name != "localhost" and not name.endswith(".internal.example"):
                    fail(f"{rel(sample)}:{number}: {host} is not a placeholder internal host; use a name ending in .internal.example")


def check_checks_cover_skills() -> None:
    """Every skill has a validate step in the Chainguard Checks file.

    The public chainctl image has no shell, so the file lists one step for each
    skill instead of looping over the directory. A copy of this repository that
    does not use Chainguard Checks can delete the file, and this check is skipped.
    """
    if not CHECKS.is_file():
        return
    validated = set(re.findall(r"validate, --strict, skills/([A-Za-z0-9_-]+)\]", CHECKS.read_text()))
    on_disk = {skill.name for skill in skill_dirs()}
    for name in sorted(on_disk - validated):
        fail(f"{rel(CHECKS)}: no 'chainctl skills validate' step for skills/{name}")
    for name in sorted(validated - on_disk):
        fail(f"{rel(CHECKS)}: a step validates skills/{name}, which does not exist")


def main() -> int:
    check_front_matter()
    check_tokens()
    check_listed()
    check_links()
    tested = check_crypto_patterns()
    check_no_egress()
    check_checks_cover_skills()
    skills = len(skill_dirs())
    if errors:
        for message in errors:
            print(f"FAIL  {message}")
        print(f"\n{len(errors)} problem(s) in {skills} skills.")
        return 1
    print(f"OK  {skills} skills, {len(markdown_files())} Markdown files, {tested} crypto patterns tested.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
