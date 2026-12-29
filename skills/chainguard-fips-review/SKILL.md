---
name: chainguard-fips-review
description: 'Review a repository, Dockerfile, pull request, or built image for FIPS 140-3 readiness on Chainguard FIPS images: finds cryptography that runs outside the validated module (bundled, vendored, or statically linked), non-approved algorithms and key sizes, keystore and TLS settings that fail in approved-only mode, and configuration that switches the module off, then lists the evidence an auditor asks for. Use when a user asks "is this FIPS compliant", "review this for FIPS", "FIPS code scan", "what breaks when we move to -fips images", "check the crypto in this service", wants a pull request checked for FIPS regressions, or needs FIPS evidence for an audit. Works for Java, Go, Python, Node.js, .NET, Ruby, and C/C++. Read-only: reports findings and never edits code.'
argument-hint: 'path, Dockerfile, diff, or image to review (optional)'
---

# Chainguard FIPS Review

Review an application for **FIPS 140-3 readiness on Chainguard FIPS images**, and
produce findings a developer can act on and evidence a compliance team can file.

A FIPS certificate covers a **cryptographic module** — never an application. What an
application can do is use *only* that module, in approved mode, for every security
function. This skill checks exactly that, in four passes:

1. **Is the module there?** The workload runs on a `-fips` image whose module the
   organization accepts.
2. **Is anything going around it?** Bundled, vendored, pure-language, or statically
   linked cryptography never reaches the validated module.
3. **Will it be refused?** Non-approved algorithms, key sizes, keystore formats, and
   TLS settings throw at runtime in approved-only mode.
4. **Is anything switching it off?** Environment variables, JVM flags, and config files
   that load other providers or weaken the module.

## Organization configuration — read first

Locate the organization configuration file **before reviewing anything** — check, in
order:

1. `.chainguard/organization.md` at the root of the repository/workspace you are
   working in (recommended: one shared copy per repo, read by every installed skill),
2. `~/.chainguard/organization.md` (personal/user-level installs),
3. `references/organization.md` inside this skill's directory (self-contained bundle).

Use the first file found. This skill reads §1 and §2 (registry and catalog, to check
image references), **§10.1–§10.5 (FIPS policy: scope, accepted modules, algorithm and
TLS policy, evidence, exceptions)**, and §11 (escalation). If no file is found, or any
value in those sections is still marked `EXAMPLE — REPLACE`, stop and tell the user the
skill is not yet configured for their organization — a FIPS review against example
policy is worse than none.

## When to use

- "Is this service FIPS compliant?" / "Review this repo for FIPS."
- "What will break when we move this to the `-fips` image?"
- "Scan the code for non-approved crypto."
- "Review this pull request for FIPS regressions."
- "Put together the FIPS evidence for this service."
- After a `chainguard-<language>-migration` run on a workload that §10 puts in scope.

## Guardrails — always apply

1. **Read-only.** Report findings with a suggested fix. Never rewrite cryptographic
   code, swap an algorithm, change a key size, or edit a Dockerfile as part of a
   review — a silent algorithm change can make existing data unreadable and existing
   signatures unverifiable.
2. **Never call an application "FIPS compliant", "FIPS validated", or "FIPS
   certified".** Say what was checked, what was found, and what was not checked. The
   strongest statement this skill makes is: *no cryptography outside the validated
   module was found in the reviewed scope*. Compliance is the organization's
   determination (organization.md §10.5).
3. **Certificates come from the source, not from memory.** The authority for module
   names, versions, and CMVP certificate numbers is Chainguard's FIPS commitment page
   and the `NIST-` indicator packages in the image itself.
   [`references/fips-modules.md`](./references/fips-modules.md) is a dated snapshot:
   use it to know what to look for, quote a certificate number only when the image
   under review shows it, and report any difference between the two.
4. **Never recommend getting past a FIPS failure by weakening the module.** Switching
   to a non-FIPS image, loading the OpenSSL `legacy` or `default` provider for a
   security function, `--openssl-legacy-provider`, turning approved-only mode off,
   replacing `JAVA_TOOL_OPTIONS`, or setting a toolchain's FIPS switch to off are all
   **findings**, not fixes. A FIPS image cannot be switched to non-FIPS operation, and
   the review does not suggest trying.
5. **Classify before you judge.** A digest computed on its own — a checksum, cache key,
   ETag, or file-format field — is not a security function, and MD5 or SHA-1 there is
   a *decision* for the organization (§10.3), not automatically a violation. The same
   algorithm inside a MAC, signature, key derivation, password hash, or TLS is a
   blocker. When the purpose cannot be established from the code, say so and ask.
6. **Findings depend on the module version.** Newer modules remove algorithms older
   ones approved (SHA-1 is non-approved from the OpenSSL FIPS provider 3.6.0). Name
   the module and version each finding was assessed against.
7. **Images come from the organization's registry.** FIPS workloads run on `-fips`
   images verified per organization.md §2. Never suggest "adding FIPS" to a standard
   image by installing packages. A missing image is a `MISSING:` line (§11).
8. **Key material stays private.** Report the path and type of a key, keystore, or
   certificate file; never print its contents, and never send code or key material to
   an external service to analyse it.
9. **Say what a static review cannot see:** cipher suites negotiated at runtime,
   configuration injected at deploy time, cryptography inside closed-source
   dependencies, and what a peer system supports. List these as open items rather
   than implying they were covered.

## Procedure

1. **Establish scope and policy.** Read organization.md §10. Confirm the workload is
   in scope (§10.1), which modules and versions are accepted (§10.2), the algorithm
   and TLS policy (§10.3), and what evidence is required (§10.4). Decide the review
   mode with the user:
   - **Repository review** — everything in the repository.
   - **Change review** — a diff or pull request: report only findings the change
     introduces or touches, with `file:line` on the changed lines.
   - **Image review** — a built image: module presence and self-tests (step 7) only.
2. **Inventory.** Languages and runtimes; every Dockerfile and base image;
   dependency manifests and lockfiles; cryptographic and TLS libraries (direct and
   transitive); TLS and connection configuration; key, certificate, and keystore
   files; environment variables and flags set in Dockerfiles, compose files, Helm
   charts, Kubernetes manifests, and CI.
3. **Images and build** (`IMG` rules). Every runtime stage is a `-fips` image from
   `{{ORG_REGISTRY}}`. A build stage must also be the FIPS toolchain wherever the
   build decides which cryptography the binary uses: Go always, C/C++ at link time,
   native extensions for Python, Node.js, and Ruby.
4. **Cryptography outside the module** (`MOD` rules) — the highest-value pass, and the
   one runtime errors will never reveal: code that bypasses the module simply keeps
   working. Check dependencies against the per-language lists in
   [`references/fips-code-patterns.md`](./references/fips-code-patterns.md), then
   confirm in the build stage what the binary or package actually links.
5. **Algorithms, keys, random numbers** (`ALG`, `KEY`, `RNG` rules). Search the source
   with the patterns in the reference. For each hit, record the purpose (rule 5).
6. **TLS, protocols, and configuration** (`TLS`, `CFG` rules). Protocol versions,
   cipher and curve lists, verification switches, peer requirements, and every
   variable or flag that changes how the module is loaded.
7. **Verify on the image**, when the environment permits and the user agrees — the
   commands are in [`references/fips-modules.md`](./references/fips-modules.md):
   module self-test, the `NIST-` indicators in the package database, and for TLS
   endpoints a handshake at the organization's floor. Record each command and its
   output as evidence. If a step cannot run, report it as not verified, with the
   reason.
8. **Report** (format below).

## Severity

| Severity | Meaning | Examples |
|---|---|---|
| `blocker` | A security function runs outside the validated module, uses a non-approved algorithm, or the module is switched off or weakened | PyPI `cryptography` wheel with its own OpenSSL; `bcprov-jdk18on` on the classpath; HMAC-MD5; `--openssl-legacy-provider`; RSA-1024 |
| `breaks` | Acceptable in intent, but will fail at runtime on a FIPS image | JKS or PKCS#12 keystore on `jre-fips`; a PEM key encrypted with the legacy MD5-based scheme; a peer limited to TLS 1.1 |
| `decision` | Allowed or not depending on purpose and on organization.md §10.3 | MD5 as a cache key; SHA-1 for a content address; password hashing with bcrypt; keys drawn from the operating system's random source |
| `gap` | Could not be determined by this review | Runtime-negotiated cipher suites; a closed-source driver; an image the reviewer could not pull |

Emit one line per finding, in this exact format, so findings can be aggregated across
repositories and compared between runs:

```text
FIPS: <severity> <RULE-ID> <file>:<line> — <what was found> — <what to do>
```

`RULE-ID` comes from the reference (`MOD-PY-01`, `ALG-GO-03`, …). Use `-:-` for the
location of a finding that is not in a file (an image, a missing control).

## Using this in code review and CI

- **Pull requests.** Run in change-review mode. New `blocker` findings are the ones to
  stop a merge on; `decision` findings go to whoever §10.5 names. Do not re-report
  findings that already exist on the base branch unless the change touches them.
- **Without an agent.** The patterns in the reference are plain regular expressions on
  purpose. A platform team can run the `MOD` and `CFG` ones in CI with `grep`, `rg`,
  or a rule engine, as a control that does not depend on an agent following
  instructions. The agent adds what a regex cannot: purpose classification and
  transitive reasoning.
- **After migration.** A `Dockerfile.chainguard` on a `-fips` base proves the module is
  present, nothing more. Run this review before calling a FIPS migration done.

## What this skill does not do

- It does not certify, attest, or grant exceptions — §10.5 names who does.
- It does not assess the host: a few workloads still need a kernel in FIPS mode (see
  the reference); the organization's policy for that is in §10.2.
- It does not replace the module's own documentation. Each certificate has a security
  policy that states the approved algorithms and the conditions on them; when a
  finding turns on a fine point, that document is the authority.

## QC checks

- [ ] organization.md §10 read; scope, accepted modules, and algorithm policy stated
      at the top of the report.
- [ ] Nothing in the repository was modified.
- [ ] The application is nowhere described as compliant, validated, or certified.
- [ ] Every runtime stage checked for a `-fips` image from `{{ORG_REGISTRY}}`, and
      build stages checked where the build selects the cryptography.
- [ ] Dependencies checked against the `MOD` lists for every language present,
      including transitive ones from lockfiles.
- [ ] Each algorithm finding states its purpose (security function or not) and the
      module version it was assessed against.
- [ ] Environment variables and flags checked in Dockerfiles **and** in compose, Helm,
      Kubernetes, and CI files.
- [ ] No certificate number quoted that the image under review did not show.
- [ ] No fix suggested that weakens or bypasses the module.
- [ ] No key material printed; paths and types only.
- [ ] Verification commands that ran are listed with output; ones that did not are
      listed as not verified.
- [ ] Every finding emitted as a `FIPS:` line with a rule ID and location.
- [ ] Missing images reported as `MISSING: <name> needed for <reason>`.

## Report format

1. **Scope and policy.** What was reviewed (paths, commit, image digests), the review
   mode, and the §10 policy applied: accepted modules, algorithm and TLS policy.
2. **Module in use.** Image references, the module and version found, the `NIST-`
   indicators shown by the image — or "not verified" with the reason.
3. **Findings**, as `FIPS:` lines grouped by severity, blockers first. For each
   `decision`, the question the organization has to answer.
4. **Not covered.** Everything rule 9 applies to, plus any language or component the
   reference has no rules for.
5. **Evidence collected** against the list in §10.4: commands run and their output.
6. **Next steps.** Fixes in priority order, who decides each `decision` (§10.5), and
   `MISSING:` lines for the platform team (`{{PLATFORM_CONTACT}}`).
