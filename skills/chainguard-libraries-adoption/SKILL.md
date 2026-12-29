---
name: chainguard-libraries-adoption
description: 'Move a project onto Chainguard Libraries through the organization''s artifact repositories: check the package-manager configuration, update lockfile integrity hashes with `chainctl libraries update-hashes` against the internal JFrog Artifactory or Sonatype Nexus repository in the mode the organization has chosen (append or replace), reinstall cleanly, and confirm. Use when a user asks to "adopt Chainguard Libraries", "switch this project to Chainguard Libraries", "update the lockfile hashes", "run update-hashes", "should I append or replace hashes", or hits integrity, checksum, or EINTEGRITY errors after the registry changed. Covers npm, pnpm, Yarn, and Bun lockfiles and pip-tools, Poetry, uv, PDM, Pipenv, and pylock files, with the cache-refresh steps for Maven, Gradle, and NuGet.'
argument-hint: 'project path or lockfile (optional)'
---

# Chainguard Libraries Adoption

Move one project onto **Chainguard Libraries** — language dependencies Chainguard
rebuilds from source — by way of the organization's own artifact repositories.

The work is small but easy to get subtly wrong. Chainguard's build of a package has a
different checksum from the public registry's build, so a lockfile written against the
public registry fails its integrity check the moment the repository starts serving
Chainguard's build. `chainctl libraries update-hashes` rewrites the lockfile to match
what the repository serves, without changing a single version. This skill runs it the
way the organization has decided it should be run.

## Organization configuration — read first

Locate the organization configuration file **before changing anything** — check, in
order:

1. `.chainguard/organization.md` at the root of the repository/workspace you are
   working in (recommended: one shared copy per repo, read by every installed skill),
2. `~/.chainguard/organization.md` (personal/user-level installs),
3. `references/organization.md` inside this skill's directory (self-contained bundle).

Use the first file found. This skill reads §3.2–§3.3 (credentials), the §4 rows for
the project's ecosystem, §11 (escalation), **§13.1–§13.3 (Libraries adoption status,
access model, and lockfile hash policy)**, and §13.5 (the `BLOCKED:` format). If no
file is found, or any value in those sections is still marked `EXAMPLE — REPLACE`,
stop and tell the user the skill is not yet configured for their organization. An
ecosystem marked `not adopted` in §13.1 is an answer, not a gap: say so and stop.

## When to use

- "Switch this project to Chainguard Libraries."
- "Update the lockfile hashes" / "run `update-hashes`."
- "Should we append or replace?"
- Integrity errors (`EINTEGRITY`, "hash mismatch", "checksum mismatch") that began
  when the repository started serving Chainguard Libraries.

## The two modes

The mode is the one organization.md §13.3 gives for this ecosystem: the
`{{LIBRARIES_HASH_MODE}}` token, unless the sentence under the token table says
otherwise for this ecosystem or stage of the rollout. It is the organization's
decision, not the engineer's and not the agent's.

| | `append` (the command's default) | `replace` (`--replace`) |
|---|---|---|
| What the lockfile records | The hash it already had **and** the one the repository serves | Only the hash the repository serves |
| An install succeeds with | Either artifact | Only the repository's artifact |
| An environment still serving the old artifact | Keeps working | Fails with an integrity error |
| What it is for | Transition: nothing breaks while caches, pipelines, and teams move over | Enforcement: the lockfile admits one artifact per entry |
| What `chainctl libraries verify` says of a JavaScript lockfile | *Attested but not bound* when entries resolve through an internal repository | Bound, for every entry whose hash Chainguard attests |

Formats that hold a single hash per file — `uv.lock`, `pdm.lock`, `pylock.toml` — are
**always replaced**, whatever the mode. Say so before applying when the mode is
`append`.

In `package-lock.json`, append looks like two values in one field; in a pip-tools
`requirements.txt` it is extra `--hash` lines:

```text
"integrity": "sha512-<the hash already there> sha512-<the repository's hash>"
```

## Guardrails — always apply

1. **The mode comes from organization.md.** Never switch from `append` to `replace` or
   back on your own, including to get past an error. The one case §13.3 may provide
   for — a package manager that rejects the appended form — is handled the way §13.3
   says, and not otherwise.
2. **Always pass `--registry-url`**, with the URL §13.3 gives for the ecosystem.
   Without the flag the command queries `libraries.cgr.dev` instead: it sends that
   host any `CHAINCTL_REGISTRY_USERNAME` / `CHAINCTL_REGISTRY_PASSWORD` pair set in
   the environment, and with no credential it stops to ask for a Chainguard
   organization and tries to obtain a pull token there.
3. **Dry run first, then ask.** Run with `--dry-run`, show the diff and the summary,
   and write the lockfile only after the user agrees. The lockfile is the only file
   this command changes.
4. **Credentials never appear.** Use the method §13.3 names: `--no-auth`, or the
   `CHAINCTL_REGISTRY_USERNAME` / `CHAINCTL_REGISTRY_PASSWORD` variables already set
   in the user's shell, or a `.netrc` entry. Never pass `--password` or a literal
   `--token` on the command line, never ask for a credential in chat, never print
   one, and never write one into a file. Chainguard credentials are not sent to an
   internal repository and are not a substitute.
5. **Do not copy the command's "Next steps".** After it runs, the command prints
   generic follow-up advice that names `libraries.cgr.dev` and, for packages it did
   not find, a public index such as `pypi.org`. Those lines are written for someone
   installing from Chainguard directly. Here, the registry or index is the §13.3
   repository and nothing else.
6. **Never add a public registry** — not as `--fallback-registry-url`, not as an extra
   index, not in `.npmrc`, `pip.conf`, or `pyproject.toml`.
   `--fallback-registry-url` is used only for the organization's own packages, and
   only with the URL §13.3 gives for them.
7. **A public package the repository does not serve may be withheld.** A version
   inside a cooldown or on the malware block list looks exactly like a package that
   is merely absent. Never route such an entry anywhere else, and do not write the
   lockfile or run an install while one remains (see "Reading the result").
8. **Read the summary for what it is.** "Updated" means the entry now matches the
   repository. "Not in Chainguard" means the URL queried returned nothing for that
   package. Against a repository that also serves public packages, every entry is
   "updated" and none is "not in Chainguard" — neither number says how much of the
   project Chainguard built. That question belongs to `chainctl libraries verify`.
9. **Versions do not move.** Do not delete and regenerate the lockfile, and do not run
   `npm update`, `poetry lock`, `uv lock --upgrade`, or the like as part of this
   change. Upgrading dependencies is a separate change with its own review.
10. **Review the whole lockfile, not only the diff.** The command rewrites source URLs
    (`resolved`, the uv `registry` and file `url` fields) as well as hashes, and it
    leaves untouched every entry the repository did not serve. Afterwards no entry,
    changed or not, may point at a public host or carry a credential in its URL, and
    entries for private scopes must be as they were.
11. **Claim only what was done.** This change makes the lockfile accept what the
    repository serves. It does not show that a dependency was built by Chainguard, and
    the report must not say it does.
12. **Report what is missing in the organization's format.** A repository, URL, or
    credential source the file does not provide is a `MISSING:` line (§11). A package
    the repository does not serve is a `BLOCKED:` line (§13.5), with the cause
    `unknown` — this skill performs no lookup:

    ```text
    BLOCKED: <ecosystem> <package>@<version> — unknown — <what the build needs>
    ```

## Procedure

1. **Read organization.md.** Confirm the ecosystem's status (§13.1) covers this
   project, the mode (§13.3), the repository URL, the credential method, and what L1
   in §13.2 says about `chainctl`. If L1 does not make `chainctl` available where you
   are running, do not install it and do not go looking for a copy: give the user the
   exact command for the place L1 names, and report the change as *delegated*.
2. **Inventory.** Lockfiles (table below); package-manager configuration checked into
   the project (`.npmrc`, `.yarnrc.yml`, `pip.conf`, index and source entries in
   `pyproject.toml`, `uv.toml`); registry settings in CI files; and Dockerfiles that
   install dependencies.
3. **Check where the project installs from.** Every registry or index URL in project
   configuration is the §13.3 repository for that ecosystem (normally the same URL as
   in §4). Report public hosts (`registry.npmjs.org`, `registry.yarnpkg.com`,
   `pypi.org`, `files.pythonhosted.org`) and any second index (`--extra-index-url`, an
   additional `[[tool.uv.index]]`, a second Poetry source). Offer to correct
   project-level configuration; machine-level configuration (`~/.npmrc`,
   `~/.config/pip`) is the user's to change.
4. **Check the preconditions.** `chainctl version` runs. The credential §13.3 names is
   present — test that a variable is set without printing it. The lockfile has no
   uncommitted changes, so this change stands alone and can be reverted.
5. **Dry run.**

   ```bash
   chainctl libraries update-hashes --dry-run \
     --registry-url {{LIBRARIES_JS_URL}} \
     <credential flag> <mode flag> package-lock.json
   ```

   | Setting | Flag |
   |---|---|
   | Mode `append` | none |
   | Mode `replace` | `--replace` |
   | Credential: none needed | `--no-auth` |
   | Credential: environment variables or `.netrc` | none — they are read automatically |
   | Python lockfile | `--registry-url {{LIBRARIES_PYTHON_URL}}` |

   The URL is used exactly as given; nothing is appended to it. `--remediated` and
   `--cuda` cannot be combined with `--registry-url`: with an internal repository,
   the catalog is chosen by which repository URL the organization configured.
6. **Read the result** (next section) and resolve everything it raises before
   writing.
7. **Apply.** With the user's agreement, run the same command without `--dry-run`.
8. **Install cleanly through the §13.3 repository and run the tests** — after
   confirming rule 10 holds for the whole lockfile. Clean means no `node_modules` or
   virtual environment and no warm package cache; a fresh CI runner or container is
   the simplest way. Use the project's own locked install, the one that fails instead
   of rewriting the lockfile (`npm ci`, `pnpm install --frozen-lockfile`,
   `yarn install --immutable`, `pip install --require-hashes -r requirements.txt`,
   `uv sync --frozen`, `poetry install`). In `append` mode existing installs stay
   valid, but a clean install is still what shows the repository serves something
   the lockfile accepts.
9. **Hand off.** Land the change the way §13.3 says. Commit or push only when the user
   asks. If the `chainguard-libraries-verify` skill is installed and §13.2 allows
   verification, run it next: that is what shows how much of the project Chainguard
   built.

### Lockfiles `update-hashes` supports

| Ecosystem | Lockfiles |
|---|---|
| JavaScript | `package-lock.json` (npm lockfile v2/v3), `yarn.lock` (Classic and Berry), `pnpm-lock.yaml`, `bun.lock` |
| Python | `requirements.txt` in pip-tools form (with `--hash`), `poetry.lock`, `uv.lock`, `pdm.lock`, `Pipfile.lock`, `pylock.toml` |

With no path given, the command looks for a lockfile in the current directory. In a
monorepo, run it once per lockfile and name each path.

## Reading the result

```text
Format: npm
Packages: 42 total, 40 updated, 0 already current, 2 not in Chainguard
```

| What you see | What it means | What to do |
|---|---|---|
| `N updated` | Those entries' hash or source URL now match the repository | Review them (rule 10) |
| `N already current` | Nothing to change for those entries | Nothing |
| `N not in Chainguard` | The repository returned nothing for those packages; their entries are left exactly as they were | Find them: they are the entries whose source URL did not change. Then sort each one as below |
| The command stops with a list of packages that need a fallback URL | The same thing, for entries the command cannot leave as they are | Sort each one as below. Do not supply a fallback URL to make the error go away |
| `failed to get credentials: no credentials available from any provider` | No credential source and no `--no-auth`; nothing was sent | Set up the method §13.3 names. Do not try other authentication flags |
| Lookup errors with `401` or `403` | The repository rejected the credential, or it lacks read access to that repository | §3.2 for the credential source, then `{{PLATFORM_CONTACT}}` |
| The diff touches a private scope | A scope `.npmrc` routes to another registry is being rerouted | Stop. Scopes are left alone by default; `--include-scope` is only for scopes §13.3 lists, and `--include-all-scopes` is never used |
| `0 updated`, all current | The lockfile already matches the repository | Nothing to apply |

Sorting a package the repository did not serve:

- **Not a registry package** — the project itself or a workspace member in a uv or
  Poetry lockfile, a path or git dependency. Ignore it.
- **One of the organization's own packages.** Handle it the way §13.3 says for the
  organization's own packages.
- **A public package.** Treat it as possibly withheld (rule 7). Do not apply and do
  not install while the entry remains. Write its `BLOCKED:` line, and if the
  `chainguard-libraries-blocked` skill is installed, use it to find the cause and a
  version that is served. Changing that version is the user's decision and a change
  of its own (rule 9).

`--log-level debug` prints one line per package acted on. `-o json` returns the counts
and the diff as fields (`totalPackages`, `updatedPackages`, `alreadyCurrent`,
`notInChainguard`, `dryRun`, `diff`).

## When the install fails afterwards

| Symptom | Likely cause | What to do |
|---|---|---|
| Integrity or hash mismatch in `replace` mode | The build received a different artifact from the one the lockfile now names: an older copy cached in the proxy, a build that installs from a different repository than `--registry-url` named, or Chainguard has since published its own build of a version first served from the public fallback | Compare the URL the build uses with the §13.3 URL. Re-run the dry run to see which entries changed. A hash that changes for a version that did not is worth a line in the pull request and a note to `{{PLATFORM_CONTACT}}` — pinning which build is served is a platform-side control |
| The package manager rejects an entry carrying two hashes in `append` mode | Some package-manager versions do not accept the two-hash form | Do what §13.3 says for this case. If it says nothing, stop and report to `{{PLATFORM_CONTACT}}` (rule 1) |
| `401` / `403` during install | Build credential missing or wrong | §3.2 — in a Dockerfile, a BuildKit secret mount |
| "Not found", "no matching version", `403` naming a reason, or `409` | The version is withheld or does not exist | The `chainguard-libraries-blocked` skill if installed; otherwise a `BLOCKED:` line. Never another registry (rule 6) |

## Ecosystems without `update-hashes`

- **Java (Maven, Gradle).** There are no lockfile hashes to rewrite in a default
  project. Confirm the build resolves from `{{MAVEN_REPO_URL}}`, then force a fresh
  resolve so cached public artifacts are not reused —
  `mvn dependency:purge-local-repository -DmanualInclude="<groupId>:<artifactId>:<version>"`
  or `./gradlew build --refresh-dependencies` — and rebuild. A project that pins
  dependency checksums in a file of its own has to regenerate that file with its
  build tool; say so and leave the choice to the user.
- **.NET (NuGet), beta.** A `packages.lock.json` written against the public feed does
  not match packages restored from Chainguard's feed, because the content hashes
  differ. Regenerate it after the feed changes (`dotnet restore --force-evaluate`),
  and review the diff: versions should not move.
- **Go modules, beta.** This skill has no procedure for `go.sum`. Follow whatever §4
  says about checksum behaviour behind the proxy, or ask `{{PLATFORM_CONTACT}}`.

## Using this in CI, without an agent

`chainctl libraries update-hashes --dry-run -o json` with the same `--registry-url`
and mode is a deterministic drift check: `updatedPackages` greater than zero means the
committed lockfile no longer matches the repository — usually because someone
regenerated it against another registry. Run with `--replace` where the mode is
`replace`, and it also flags a lockfile that still carries appended hashes. A second
run on an up-to-date lockfile reports zero, so a platform team can fail a pipeline on
anything else without any agent involved.

## QC checks

- [ ] organization.md §13 read; ecosystem status, mode, repository URL, and credential
      method stated at the top of the report.
- [ ] `--registry-url` passed on every run, with the §13.3 URL.
- [ ] Dry run shown and agreed before the lockfile was written.
- [ ] Mode flag matches the mode §13.3 gives for this ecosystem; single-hash formats
      called out as always replaced.
- [ ] No credential on a command line, in output, or in any file.
- [ ] Nothing from the command's "Next steps" copied into project configuration.
- [ ] No public registry or second index added anywhere; none left in project
      configuration without being reported.
- [ ] Only the lockfile changed (plus any project configuration correction the user
      agreed to); no version changed.
- [ ] The whole lockfile checked, not only the diff: no entry points at a public host,
      no credential in a URL, private scopes untouched.
- [ ] Every package the repository did not serve is named and sorted; public ones have
      a `BLOCKED:` line, and the lockfile was not written or installed while one
      remained.
- [ ] Clean locked install and tests run, or reported as not run with the reason.
- [ ] The report does not claim dependencies are Chainguard-built.

## Report format

1. **Configuration applied.** Ecosystem and status, mode, repository URL, credential
   method (by name, never the value).
2. **What changed.** Lockfile path, the summary line, and the diff's shape: how many
   entries gained or changed a hash, how many source URLs were rewritten.
3. **Not served by the repository.** Package and version for each, how each was
   sorted, and the `BLOCKED:` lines.
4. **Configuration findings.** Public hosts or extra indexes found in project or CI
   configuration, and what was corrected.
5. **Verification.** Clean install and test results, or what was not run and why.
6. **Next steps.** How the change lands (§13.3), the verify skill if available, and
   anything for `{{PLATFORM_CONTACT}}`.
