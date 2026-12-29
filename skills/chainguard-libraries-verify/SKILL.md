---
name: chainguard-libraries-verify
description: 'Report how much of a project''s dependencies Chainguard built from source, using `chainctl libraries verify`: choose the right input for the ecosystem (lockfile, installed packages, package cache, JAR files, wheel, NuGet package, or container image), run it where the organization allows, and explain the result — verified, attested but not bound, not verified, unchecked. Use when a user asks "are we actually using Chainguard Libraries", "verify our dependencies", "what is our Chainguard Libraries coverage", "why is coverage 0%", "what does attested but not bound mean", or needs provenance evidence (attestations, SBOMs) for an audit. Works for JavaScript, Python, Java, and .NET. Read-only: it never changes a lockfile and never gates a build on the result.'
argument-hint: 'lockfile, directory, artifact, or image to verify (optional)'
---

# Chainguard Libraries Verify

Answer one question with evidence: **how much of what this project depends on did
Chainguard build from source?**

`chainctl libraries verify` answers it by checking signatures and signed provenance
for the artifacts it is given. The skill's job is to give it the right input, run it
where the organization permits, and read the answer correctly — the most common
mistakes are verifying the wrong thing (a fat JAR, a lockfile whose entries carry two
hashes) and reading a service problem as a provenance problem.

## Organization configuration — read first

Locate the organization configuration file **before running anything** — check, in
order:

1. `.chainguard/organization.md` at the root of the repository/workspace you are
   working in (recommended: one shared copy per repo, read by every installed skill),
2. `~/.chainguard/organization.md` (personal/user-level installs),
3. `references/organization.md` inside this skill's directory (self-contained bundle).

Use the first file found. This skill reads §11 (escalation), **§13.1 (adoption
status), §13.2 (access model), and §13.4 (where verification runs, what is expected
of it, what evidence is kept)**. If no file is found, or any value in those sections
is still marked `EXAMPLE — REPLACE`, stop and tell the user the skill is not yet
configured for their organization.

## When to use

- "Are we actually getting Chainguard's builds?" / "What's our coverage?"
- After a lockfile or registry change moved a project onto Chainguard Libraries, to
  see what it achieved.
- "Why does verify say 0%?" / "What does *attested but not bound* mean?"
- "Collect the provenance and SBOMs for this release."

## What verification needs

| Input | `chainctl` (L1) | Chainguard identity (L2) | Network to Chainguard (L3) |
|---|---|---|---|
| NuGet package, NuGet global packages folder, `packages.lock.json`, a published app's `.deps.json` | yes | no | no |
| JavaScript, Python, and Java inputs; container images; anything with `--fetch-missing` or `--output-attestations` | yes | yes — a Libraries pull permission for the ecosystem, or the Owner role | yes — `libraries.cgr.dev`, the sign-in endpoints, and `tuf-repo-cdn.sigstore.dev` for the signature trust root |

If §13.2 does not grant what a row needs, do not attempt it — and if L1 does not make
`chainctl` available where you are running, do not install it. Give the user the
exact command and input for wherever §13.4 says verification runs, and report it as
*delegated*. If a report from that run is supplied, read it with the rules below.

## Guardrails — always apply

1. **A report, never a gate.** The command's exit status does not reflect the count,
   and its own help text says gating a build on the count is not the intended use.
   Do not write a pipeline step that fails on coverage, and do not present
   anything short of 100% as a failure. A package Chainguard does not build is not a
   defect.
2. **Read-only for the project's source.** Never edit a lockfile, a manifest, or
   package-manager configuration as part of verifying. What this skill may create is
   the report, the files `--output-attestations` saves when evidence is asked for,
   and — with the user's agreement — a directory of dependencies inside the build
   tool's own output directory. None of them goes into version control.
3. **Run only what §13.2 allows, where §13.4 says.** For inputs that need a Chainguard
   identity, pass `--parent {{CHAINGUARD_ORG}}` so the command does not stop to ask
   which organization. For the NuGet inputs that need none, leave `--parent` out:
   nothing should start a sign-in that the check does not need. Never sign in to
   Chainguard in a way the organization has not declared.
4. **Say exactly what was verified**: which input, at which commit or image digest. A
   lockfile result describes what the lockfile permits, not what was installed — no
   downloaded bytes are examined, and platform, optional dependencies, overrides, and
   registry configuration still decide what a package manager selects.
5. **Keep the four outcomes apart.** *Unchecked* is a service or credential problem,
   not a finding. *Not verified* means no Chainguard attestation covers the artifact;
   it does not mean the artifact is unsafe.
6. **Project tooling runs only with the user's agreement.** A project's configuration
   can choose which binary runs and what it does. To find a cache, ask the package
   manager from the home directory, not from inside the project:
   `"$(cd ~ && npm config get cache)"`, `"$(cd ~ && pnpm store path)"`. Commands that
   must run inside the project — `poetry env info --path`, a Maven or Gradle task
   that copies dependencies — are proposed to the user first, not run on the skill's
   own initiative.
7. **Credentials never appear.** A `jfrog:` input reads its key from
   `ARTIFACT_API_KEY` or `JFROG_API_KEY`; never print either, and never put a
   credential in a URL.
8. **Reports and evidence stay out of the source tree.** Write the report where §13.4
   says evidence is kept; if it names no place, to a directory outside the
   repository. `--output-attestations` writes to `./attestations` by default, so
   always name an `--output-dir`.
9. **Claim only what the numbers say.** "23 of 31 runtime JARs verified as built by
   Chainguard" — never "the application is secure" or "all dependencies are from
   Chainguard" on partial coverage.

## Choosing the input

Each input answers a different question. Prefer the one closest to what ships, and say
which one was used.

| Ecosystem | Input | What it tells you |
|---|---|---|
| JavaScript | The lockfile: `package-lock.json`, `npm-shrinkwrap.json`, `pnpm-lock.yaml`, `yarn.lock`, `bun.lock` | Which entries permit only an artifact Chainguard attests. No install needed |
| JavaScript | `./node_modules` (npm; needs its hidden `.package-lock.json`), the npm cache, a pnpm store (pnpm 10 or later), a Yarn Classic cache (`yarn:` or `yarn:<path>`) | What was actually installed or downloaded on this machine |
| Python | The virtual environment directory (`./venv/`), or individual wheel files | What was installed. Wheels carry their provenance, so this is fast |
| Java | The individual JAR files, **before** packaging: `~/.m2/repository`, the Gradle cache, or a directory of runtime dependencies (below) | Which libraries Chainguard built. WAR, EAR, ZIP, and TAR archives that still contain whole JARs are opened and checked too |
| .NET | A `.nupkg`, the NuGet global packages folder, `packages.lock.json` after `dotnet restore`, or `<app>.deps.json` after `dotnet publish` | Which packages carry Chainguard's package signature |
| Any | A container image the user names: a registry reference, `localhost/<image>:<tag>`, or `docker-archive:/path/image.tar` | What ships. The image is downloaded and unpacked, so it is the slowest input |

Inputs that cannot be verified, and what to do instead:

- **Fat, uber, or shaded JARs** report 0%: merging class files erases the boundaries
  between libraries. Verify the individual JARs before assembly. For Maven, with the
  user's agreement (rule 6):

  ```bash
  mvn -q dependency:copy-dependencies -DincludeScope=runtime \
      -DoutputDirectory=target/chainguard-verify
  chainctl libraries verify --parent {{CHAINGUARD_ORG}} -o json --detailed \
      target/chainguard-verify/*.jar > <report path>
  ```

- **Bundled or minified JavaScript, and Python packaged with tools that inline
  dependencies**: verify the packages before bundling, not the output.
- **`node_modules` without `.package-lock.json`**, images built with npm before
  version 7, **pnpm 9 or earlier**, and **single-file .NET apps** are not recognised.
- **Linked and git dependencies, and Yarn Berry's own checksum format**, are never
  counted as built by Chainguard, whatever their source.

## Procedure

1. **Read organization.md.** Establish what §13.2 permits and where §13.4 says
   verification runs.
2. **Choose the input** from the table, with the user. State the commit or digest.
3. **Run it**, with machine-readable output kept as the record:

   ```bash
   chainctl libraries verify --parent {{CHAINGUARD_ORG}} -o json --detailed \
       <input> > <report path>
   ```

   `<report path>` follows rule 8. Leave `--parent` out for the NuGet inputs that
   need no identity (rule 3). Several inputs can be given in one command.
   `--detailed` gives per-artifact results; `--verbose` adds the steps taken.
4. **Read the result** (next section). Sort every artifact into one of the four
   outcomes, then explain each group that is not *verified*.
5. **Collect evidence** when §13.4 asks for it: add `--output-attestations` and an
   `--output-dir`. Signed provenance and SBOMs are saved per verified artifact, for
   Java, JavaScript, Python wheels, and NuGet packages.
6. **Report** (format below), including what was not verified and why.

## Reading the result

The JSON report carries overall coverage (`artifactVerificationCoverage`,
`verifiedItems`, `totalItems`), a summary (`fullyVerified`, `partiallyVerified`,
`notVerified`), and one entry per artifact with a `details` string.

| Outcome | What it means | What to do |
|---|---|---|
| **Verified** | A Chainguard signature or attestation covers this exact artifact; for a lockfile entry, the entry admits *only* that artifact | Nothing |
| **Attested but not bound** (JavaScript lockfiles) | Chainguard attests one of the hashes in the entry, but the entry lists more than one, so an install could also be satisfied by a different artifact. Entries that carry two hashes and resolve through an internal repository always read this way | Not a fault, and not something this skill changes. Whether lockfiles carry one hash or two is the organization's decision — its lockfile hash policy is in organization.md §13.3, for the user to consult |
| **Not verified** | No Chainguard attestation covers it | Classify before reporting: an internal or private package (expected); a package Chainguard has not built, served from the public registry or through the fallback (expected, and worth listing); a bundled artifact (verify the parts instead); or a package that *should* be Chainguard's — see below |
| **Unchecked** | The service could not answer: an outage, rejected credentials, or for NuGet a package missing from the packages folder | Fix access or restore the packages and run again. Never report these as unverified |

When coverage is lower than the adoption status in §13.1 suggests, the usual causes,
in order: the project still installs from somewhere other than the repository the
organization set up for Chainguard Libraries; an artifact cached before the switch is
being reused (a local cache, or the proxy's); the lockfile's entries carry two
hashes; or the input was the wrong one (a fat JAR). The first two are adoption work —
the `chainguard-libraries-adoption` skill, if it is installed. The third is the
organization's choice, not a defect to fix.

A NuGet lockfile written against the public feed does not match packages restored
from Chainguard's feed — the content hashes differ — so its entries will not verify
until the lockfile is regenerated after the feed change.

## Using this in CI, without an agent

Run the command in step 3 as a pipeline step and keep the report as a build artifact,
so coverage can be tracked release by release. Do not gate on it (rule 1). Where the
organization wants a pass/fail control on dependencies, the commands built for that
are the malware and policy checks — described in the `chainguard-libraries-blocked`
skill, if it is installed.

## QC checks

- [ ] organization.md §13.2 and §13.4 read; access and run location stated at the top
      of the report.
- [ ] No lockfile, manifest, or configuration file was modified; no report,
      attestation, or copied-dependency directory is left where it would be
      committed.
- [ ] The input is named, with its commit or image digest, and it is one the command
      can verify (no fat JAR, bundle, or unsupported cache).
- [ ] `--parent` passed only for inputs that need a Chainguard identity.
- [ ] Results sorted into verified, attested but not bound, not verified, and
      unchecked — with unchecked never counted as not verified.
- [ ] Every not-verified group is classified: private, not built by Chainguard,
      bundled, or unexpected.
- [ ] No pipeline step, script, or recommendation gates on the coverage number.
- [ ] No credential printed; no project tooling run without the user's agreement.
- [ ] Statements about coverage match the numbers, and say which input they describe.
- [ ] Anything not run is reported as delegated or not verified, with the reason.

## Report format

1. **Scope.** The input, its commit or digest, where the command ran, and the access
   used (§13.2).
2. **Coverage.** Verified over total, and the four outcome counts.
3. **Not verified, by cause.** Private packages; packages Chainguard has not built;
   bundled artifacts; unexpected ones, each named with its version.
4. **Attested but not bound**, if any: how many entries carry more than one hash, and
   that the single-hash decision is the organization's (organization.md §13.3).
5. **Unchecked**, with the error, and whether a re-run is needed.
6. **Evidence.** Where the report and any saved attestations and SBOMs are, against
   what §13.4 requires.
7. **Next steps.** Adoption work that would raise coverage, and anything for
   `{{PLATFORM_CONTACT}}`.
