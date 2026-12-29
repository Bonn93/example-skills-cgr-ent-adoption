---
name: chainguard-libraries-blocked
description: 'Work out why a dependency will not install from Chainguard Libraries and what to do about it: decode the installer error (not found, no matching version, 403 naming a reason such as MALWARE_DETECTED, 409, 401), look the package up on the malware block list and in the organization''s blocked-package events with `chainctl` or the API where the organization allows it, then choose a compliant way forward — another version, waiting out a cooldown, a waiver request — or escalate in the organization''s format. Use when a user says "npm install fails with 403", "pip cannot find a version that exists", "is this package blocked", "is this package malware", "when does the cooldown end", "check this dependency before I add it", or "why did a build that worked yesterday fail". Never works around a block.'
argument-hint: 'package@version, or the failing install output (optional)'
---

# Chainguard Libraries — Blocked Packages

Find out **why a dependency is being withheld** and get the build moving again
**without going around the control that withheld it**.

Chainguard Libraries withholds a package version for one of four reasons: it is on
the malware block list, its malware scan has not finished, it is still inside the
cooldown that applies to newly published versions, or another policy the organization
enabled denies it. The installer rarely says which. A version that is merely too new
and a version carrying a credential stealer usually produce the same "not found".

## Organization configuration — read first

Locate the organization configuration file **before doing anything** — check, in
order:

1. `.chainguard/organization.md` at the root of the repository/workspace you are
   working in (recommended: one shared copy per repo, read by every installed skill),
2. `~/.chainguard/organization.md` (personal/user-level installs),
3. `references/organization.md` inside this skill's directory (self-contained bundle).

Use the first file found. This skill reads §11 (escalation), **§13.1 (adoption
status, where public packages come from, and the cooldown), §13.2 (access model: who
may look things up and who may request a waiver), §13.3 (the repository URL for the
ecosystem), and §13.5 (lookup path, exception process, who a blocked version already
in a project is reported to, and the `BLOCKED:` format)**. If no file is found, or
any value in those sections is still marked `EXAMPLE — REPLACE`, stop and tell the
user the skill is not yet configured for their organization.

## When to use

- An install fails with "not found", "no matching version", `403`, or `409` for a
  package that exists.
- "Is `<package>` blocked?" / "Is this malware?" / "When can we use this version?"
- "Check this dependency before I add it."
- A build that passed yesterday fails today on a dependency nobody changed.

## Guardrails — always apply

1. **Never go around a block.** Do not point the build, the lockfile, or a single
   install command at another registry; do not add a second index; do not download
   the package by hand, vendor it, or copy it from another machine; do not turn
   integrity or hash checking off. If the compliant options below do not unblock the
   work, the answer is a `BLOCKED:` line, not a workaround.
2. **A version on the malware block list is never requested as an exception.** Choose
   another version. If that version is already in a lockfile, installed, or in an
   image, follow "If malware is already in the project" below before anything else.
3. **Look up only what §13.2 allows.** If L4 says lookups are the platform team's, do
   not run them, do not sign in to Chainguard, and do not ask the user for a token.
   If L1 does not make `chainctl` available where you are running, do not install
   it. Diagnose from the evidence in the repository and write the `BLOCKED:` line.
4. **Never create, approve, or extend an override.** Where L5 lets engineers request a
   waiver, prepare the request and let the user decide whether to send it: it is a
   request made in their name, to an approver, on the record.
5. **A different version is a dependency change.** Propose it; do not apply it
   silently. It changes the manifest or the lockfile and gets its own review.
6. **Do not guess the cause.** If no lookup was possible, the cause is `unknown`.
   "Probably the cooldown" is not a finding.
7. **Do not retry in a loop**, and do not clear caches hoping for a different answer.
   A withheld version stays withheld until its cause changes.
8. **Tokens never appear.** Never run `chainctl auth token` on its own: it prints the
   token. Where the API path is used, the token is captured into a variable in the
   same command that uses it, and is never echoed, logged, or written to a file.
9. **Check the name before the status.** A `404` for a package that "should exist" is
   often a misspelling — and installing the nearest match is how typosquats get in.
   Confirm the exact name against the project's manifest and, if needed, with the
   user. A lookup on a misspelled name returns nothing, which reads as "clear".

## Step 1 — read the error

| The installer shows | Most likely meaning |
|---|---|
| npm: `403` naming a reason, for example `MALWARE_DETECTED` | The version is withheld, and npm passes the reason through. Quote the reason as shown |
| pnpm, Yarn, pip, uv, Poetry, Maven, Gradle: "not found" or "no matching version found", for a version that exists | The version may be withheld. These tools do not show a reason |
| `409` | Every version of the package is blocked for malware |
| `401` | A credential is missing or expired: yours for the internal repository, or the repository's own for Chainguard — the second is the platform team's to fix |
| `403` with no reason given | The organization is not entitled to that ecosystem, or the internal repository denies you access |
| `404` | The package or version does not exist. Check the spelling (rule 9) |

A repository manager sitting between the build and Chainguard may flatten any of
these into its own "not found". Through a proxy, treat "not found" for a version that
exists as *cause unknown* until a lookup says otherwise.

Two things that are not errors but explain surprises:

- Where §13.1 says public packages come from `Chainguard only`, a withheld version is
  also **left out of version listings**. A range such as `^4.2.0` simply resolves to
  the newest version that is served; only an exact pin or an existing lockfile entry
  fails. Where the organization keeps its own public remote behind Chainguard,
  listings still show withheld versions and the repository may serve them unchecked —
  there, only a lookup tells.
- **The block list is updated continuously.** A version served yesterday can be
  blocked today, which is why an unchanged lockfile can start failing.

## Step 2 — look it up (when §13.2 allows)

All of these need `chainctl`, a Chainguard identity, and network access to Chainguard
(L1, L2, L3), and L4 must name engineers or the job you are running in. A permission
error means the identity lacks that capability: report it, do not try another
identity.

**Is it on the malware block list?** This list is global — the same for every
organization.

```bash
chainctl libraries packages malware list \
    --ecosystem JAVASCRIPT --package <name> --version <version>
```

Rows returned mean blocked; `No malware blocklist entries found.` means the name and
version asked for are not on the list. The columns are `ECOSYSTEM`, `PACKAGE`,
`VERSION`, `BLOCKED` (when), `MAL ID`, and `SIGNALS DETECTED`. Leave out `--version`
to see every blocked version of the package, which is how to find one that is not.
`--ecosystem` takes `JAVASCRIPT`, `PYTHON`, `JAVA`, `DOTNET`, or `GO`.

`--package` is an exact match, so the form of the name decides the answer:

| Ecosystem | Name to pass |
|---|---|
| JavaScript | As written in `package.json`, scope included: `@scope/name` |
| Python | Any spelling of the project name; case, `-`, `_`, and `.` are treated alike |
| Java | `group:artifact` on the malware list. (The blocked-versions command below writes the same package as `group/artifact`) |

An empty result clears a version only when the name was formed this way. Put the
exact name queried in the report.

**Is the organization's policy withholding it, and until when?**

```bash
chainctl libraries packages blocked --parent {{CHAINGUARD_ORG}} \
    --ecosystem JAVASCRIPT --package <name>
```

This lists versions withheld in the last 30 days. (`--requested-only` narrows it to
versions a client asked for by name and was refused. It drops versions that were only
left out of a listing, so do not add it when checking whether one particular version
is withheld.) Read the `UNBLOCKS` column:

| `UNBLOCKS` | Cause for the `BLOCKED:` line | Way forward |
|---|---|---|
| A date | `cooldown` | Wait until that date, use an older version, or request a waiver if §13.5 allows one |
| `never (flagged)` | `malware` | Another version. No exception (rule 2) |
| `only if cleared` | `malware` | Another version. No exception (rule 2) |
| `only if the scan completes clean` | `scan-pending` | Wait, or use an older version |
| `never (policy)` | `policy` | Another version, or the exception process in §13.5 |

**Will a version be allowed, before adding it?**

```bash
chainctl policy check pkg:npm/<name>@<version> --parent {{CHAINGUARD_ORG}}
chainctl policy check pkg:pypi/<name>@<version> --parent {{CHAINGUARD_ORG}}
```

It evaluates that one version against every active policy and exits non-zero when
any of them blocks it **or returns an error** — whatever mode the policy is in. A
non-zero exit is therefore not yet "blocked": read which policy answered, whether it
is enforced or only in preview, and whether the result is a block or an error.
Policies are an opt-in feature: where they are not enabled for the organization,
`chainctl policy` commands return an error. Report that and rely on the malware
lookup.

**Which policy refused it?** Needed for a waiver request:

```bash
chainctl policy decision list --parent {{CHAINGUARD_ORG}} \
    --artifact-id pkg:npm/<name> --result BLOCKED --mode ENFORCE \
    --since 7d --show-decision-details
```

**Through the API** — only where L4 names this path. The token is minted and used in
one command, so it is never displayed (rule 8):

```bash
TOKEN=$(chainctl auth token --audience=https://console-api.enforce.dev) && \
curl -s -H "Authorization: Bearer $TOKEN" \
  "https://console-api.enforce.dev/libraries/v1/malware/blocklist?ecosystem=NPM&packageName=<name>"
```

The API names ecosystems differently from the CLI (`NPM`, `PYPI`); `since=<RFC 3339
time>` and `page_size=<n>` narrow the result. Chainguard's API reference is the
authority for the rest.

## Step 3 — choose a way forward

In this order:

1. **Another version that is served.** Ask the internal repository what it offers,
   with the package manager's own listing against the §13.3 URL — for example:

   ```bash
   npm view <name> versions --json --registry {{LIBRARIES_JS_URL}}
   ```

   Under `Chainguard only` (§13.1) that listing already leaves withheld versions
   out. Under the other arrangement it does not: check the version you intend to
   propose with the malware lookup first, and if no lookup is permitted, say in the
   proposal that the version's status could not be confirmed. Pick the newest version
   that satisfies the project's range and propose the change (rule 5).
2. **Wait**, when the cause is `cooldown` or `scan-pending` and the work can use the
   current version meanwhile. Give the date when the lookup supplied one.
3. **Request a waiver**, only when §13.5 allows it for this cause and L5 lets the
   requester file one. Prepare the command for the user to run:

   ```bash
   chainctl policy waiver create --parent {{CHAINGUARD_ORG}} \
       --artifact-id pkg:npm/<name>@<version> --policy <policy name> \
       --category <category> --reason "<why this version is needed now>" \
       --ticket <reference> --duration 7d
   ```

   `--category` is one of `false-positive`, `compensating-control`, `emergency-fix`,
   `accepted-risk`, or `other`. A library waiver must name the policy. Filing changes
   nothing by itself: the version stays blocked until an approver decides, an
   undecided request lapses after 7 days, and an approved one lasts 7 days unless a
   longer `--duration`, at most 90 days, was requested.
4. **Escalate.** One line per package, in the format from §13.5, to
   `{{PLATFORM_CONTACT}}`:

   ```text
   BLOCKED: <ecosystem> <package>@<version> — <cause> — <what the build needs>
   ```

   `<ecosystem>` is `javascript`, `python`, `java`, `dotnet`, or `go`. `<cause>` is
   one of:

   | Cause | Use it when |
   |---|---|
   | `cooldown` | A lookup shows the version is inside the cooldown. Add the date it ends |
   | `malware` | A lookup, or the installer's own message, shows the version is on the malware block list |
   | `scan-pending` | A lookup shows the malware scan has not finished |
   | `policy` | A lookup shows another policy denies it |
   | `not-available` | A lookup shows the version is not withheld, and the repository still does not serve it |
   | `unknown` | No lookup was possible or permitted. A "not found" on its own is always `unknown` |

## If malware is already in the project

When a version on the malware block list is in a lockfile, an installed tree, a cache,
or a built image, the question is no longer how to install it:

1. **Stop.** Do not run the install, the build, or the project's scripts again — many
   malicious packages act from an install script.
2. **Record where it is**: the lockfile and line, and which direct dependency brings
   it in. Read this from the lockfile; do not run the project's tooling to find out.
3. **Tell the user to report it** to the contact §13.5 names for a blocked version
   found already in a project, with the package, the version, and the signals the
   block list shows. Whether credentials on the affected machines or runners need
   rotating is that contact's call, not the agent's.
4. **Then** propose the version change that removes it, as a normal reviewed change.

## Checking dependencies in review and CI

- **A pull request that adds or bumps dependencies.** For each added or changed
  `package@version` in the lockfile diff, run the malware lookup with `--exit-code`:
  it exits non-zero when the version is on the list. That flag exists so the command
  can be used as a gate, and unlike coverage from `chainctl libraries verify`, it is
  meant to be one.
- **Without an agent.** `malware list --exit-code` is deterministic and can run in a
  pipeline on the changed dependencies: a control that does not depend on an agent
  following instructions. `policy check` can run there too, with the caveat above —
  it also exits non-zero on an error and for a policy still in preview, so a pipeline
  that gates on it should read the result, not only the exit status.
- **For the platform team.** `chainctl libraries packages blocked --mode PREVIEW` shows
  what a policy still in preview would have withheld — the way to see what a cooldown
  would break before enforcing it.

## QC checks

- [ ] organization.md §13.2 and §13.5 read; what lookups were permitted is stated at
      the top of the report.
- [ ] The package name was confirmed against the manifest before its status was
      looked up, and the exact name queried is in the report.
- [ ] No registry, index, or source other than the §13.3 repository was added or
      suggested, and no integrity check was switched off.
- [ ] No lookup was run that §13.2 does not allow; no token or credential printed.
- [ ] The cause comes from a lookup or from the installer's own message — otherwise it
      is reported as `unknown`.
- [ ] A non-zero `policy check` was read for which policy, which mode, and block or
      error before the version was called blocked.
- [ ] No waiver, override, or exception was created by the agent; any waiver command
      was handed to the user, and none was prepared for a malware block.
- [ ] Any version change is proposed, not applied silently.
- [ ] A blocked version already present in the project was handled as an incident
      first.
- [ ] Every unresolved package has a `BLOCKED:` line in the §13.5 format.

## Report format

1. **What failed.** Package, version, ecosystem, and the installer's message as shown.
2. **Lookups.** Which were permitted (§13.2), which ran, the exact name queried, and
   what each returned — or "not permitted here" and who can run them.
3. **Cause**, per package, from the table in step 3 — with the end date for a
   cooldown.
4. **Way forward.** The proposed version, the wait, or the prepared waiver request,
   with the reason for choosing it.
5. **Escalation.** The `BLOCKED:` lines for `{{PLATFORM_CONTACT}}`.
6. **If malware was found in the project:** where, what brings it in, and that the
   user was told to report it to the contact §13.5 names.
