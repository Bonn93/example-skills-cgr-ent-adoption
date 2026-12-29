# Crypto check samples

These files are **test data**. Nothing here is built, run or copied into a project.

Each migration skill carries a table of weak-cryptography patterns (regular
expressions). `scripts/lint.py` tests every pattern against two files for its language:

| File | Holds | The pattern must |
|---|---|---|
| `<language>.bad.txt` | One line of code the check is meant to catch | Match it |
| `<language>.good.txt` | The safe way to write the same thing | Not match it |

So a line such as `RUN curl -k https://artifacts.internal.example/tool` in a `.bad.txt`
file is an example of what gets **reported** (TLS verification switched off). It is
not something a skill writes.

Hosts in these files end in `.internal.example`, a made-up internal name. The lint
rejects any other host: the skills never download from outside the organization, and
the samples should not suggest otherwise.

To add a pattern, add its row to the skill's "Crypto check" table, a matching line to
the `.bad.txt` file, and the safe equivalent to the `.good.txt` file.
