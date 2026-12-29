# How the skills work

This page is the detail behind the [README](../README.md): what each family of skills
does, the rules it keeps to, and how to back those rules with checks that do not
depend on an agent.

## The idea in one picture

A skill is a Markdown file of instructions. It holds the **how**: Chainguard good
practice for one job. `organization.md` holds the **where and under what rules**: your
registry, your artifact repositories, your policy. The agent reads both and then does
the work.

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 400}}}%%
flowchart LR
    ask(["🧑‍💻 You ask<br/>'migrate this project<br/>to Chainguard'"])
    gate{"organization.md<br/>filled in?"}
    stop["🛑 Stop and say<br/>which value is missing"]

    subgraph work["The migration"]
        direction TB
        look["🔎 Find the Dockerfile,<br/>work out the stack"]
        map["🗂️ Match base images<br/>to your internal catalog"]
        write["✍️ Write Dockerfile.chainguard<br/>the original is left alone"]
        crypto["🔐 Crypto check,<br/>in the mode you set"]
        look --> map --> write --> crypto
    end

    report["📋 Report<br/>what changed,<br/>what may break,<br/>what is missing"]

    ask --> gate
    gate -- "no" --> stop
    gate -- "yes" --> work
    work --> report

    classDef person fill:#E8F0FE,stroke:#4C6EF5,color:#1B2559
    classDef step fill:#F3F0FF,stroke:#7950F2,color:#2B1B66
    classDef halt fill:#FFE3E3,stroke:#E03131,color:#5C0F0F
    classDef done fill:#E6FCF5,stroke:#12B886,color:#0B4F3C
    class ask person
    class look,map,write,crypto,gate step
    class stop halt
    class report done
    style work fill:none,stroke:#7950F2,stroke-dasharray:4 4
```

## Migration skills

`chainguard-java-migration`, `chainguard-python-migration`,
`chainguard-nodejs-migration`, `chainguard-dotnet-migration`,
`chainguard-golang-migration`, `chainguard-ruby-migration` and
`chainguard-cpp-migration` each handle the whole job for one language: find the
Dockerfile (or write one where there is none), work out the stack, match base images
to your catalog, point dependency downloads at your artifact repositories, write
`Dockerfile.chainguard`, and report what may break and what to follow up (compose
files, CI, Kubernetes manifests).

They all keep to the same rules:

- **Multi-stage builds.** A `-dev` image, with a shell and the toolchain, for the
  build stage. A minimal image with no shell and no package manager for the runtime
  stage.
- **Non-root.** The final stage runs as UID and GID 65532, written as a number. The
  account's name differs between images (`nonroot`, `node`, `java`), and a name the
  image lacks builds cleanly and then fails to start. `USER root` is allowed in the
  build stage only when the build needs it. Files cross stages with
  `COPY --chown=65532:65532`.
- **Nothing is invented.** Every image and tag is checked against your internal
  catalog or the mirror itself (`docker manifest inspect`), never against the public
  directory, which says nothing about what your mirror carries. When something is
  missing the agent prints a `MISSING:` line and points at your platform contact.
- **Your supply chain, not the public one.** Every `FROM` line pulls from your
  internal registry; `cgr.dev` is treated as unreachable. Maven and Gradle, npm, PyPI,
  NuGet, Go modules, RubyGems and C/C++ packages resolve only through the endpoints in
  `organization.md`.
- **No egress.** A build may reach the registry, the artifact repositories, and any
  host `organization.md` §5 names as allowed. Nothing else. A step in the old
  Dockerfile that downloads from anywhere else (`curl`, `wget`, `ADD <url>`,
  `git clone`, an installer piped into a shell) is never carried over, with or without
  TLS verification. It is replaced with the internal source, or left out and reported
  with a `MISSING:` line.
- **Ready for Kubernetes.** Ports below 1024 are rewritten (8080 by default) with the
  original kept in a comment, because a non-root process cannot bind them.
  `HEALTHCHECK` instructions are removed in favor of Kubernetes probes, because there
  is no shell or `curl` to run them. Writable paths stay compatible with a read-only
  root filesystem.
- **Reproducible and patched.** Pinning by digest, with automated updates (digestabot,
  Renovate or Dependabot), is the recommended default.
- **Safe to try.** The original Dockerfile is never modified. Output always goes to a
  new `Dockerfile.chainguard`.

The skills assume the platform team already has **Custom Assembly and mirror
onboarding** in place. Mirrored images may be customized or renamed, which is why
every image reference is checked against the internal catalog and why names can be
remapped in `organization.md` §2. The public Chainguard documentation is used for how
an image behaves (entrypoints, variants, migration notes), never as evidence that an
image is available internally.

### The crypto check in every migration

Every migration skill also carries a short list of weak-cryptography patterns for its
language: broken digests and ciphers, short keys, predictable random numbers used for
secrets, and TLS verification switched off. During a migration the skill searches the
service for them and reports each confirmed hit as a `FIPS:` line.

One setting in `organization.md` §10.6, `{{FIPS_CHECK_MODE}}`, decides what happens
next:

| Mode | What the migration skills do |
|---|---|
| `mandatory` | Run the check on every migration. A migration with an open `blocker` finding is reported as **not complete** until the finding is fixed in a change of its own, or the user confirms it was accepted under §10.5 |
| `info` | Run the check on every migration and list the findings for information. Nothing is held up |
| `not used` | Do not run the check during migrations |

Three things to know about it:

- It is read-only. The skills report weak cryptography; they never rewrite it.
- It applies to every migration, whether or not the workload is in FIPS scope.
- It is a quick check, not a FIPS review. A workload your policy puts in scope still
  needs the full `chainguard-fips-review`, which also covers dependencies that bypass
  the validated module, keystores, protocol settings and evidence.

Every pattern is tested: `tests/crypto-check/` holds a line of weak code and a safe
equivalent for each one, and [the repository's checks](./ci.md) fail if a pattern stops
matching the first or starts matching the second.

## FIPS review skill

`chainguard-fips-review` checks whether an application uses only the validated
cryptographic module on a Chainguard `-fips` image.

- **Read-only.** It reports findings with a suggested fix and never rewrites
  cryptographic code. A silent algorithm change can make existing data unreadable.
- **It never calls an application "FIPS compliant".** A certificate covers a module,
  not an application. Compliance is your determination, recorded under
  `organization.md` §10.5.
- **Certificates come from the image, not from memory.** The module snapshot in
  `references/fips-modules.md` is dated. A certificate number is quoted only when the
  image under review shows it.
- **One line per finding**, with rule IDs from `references/fips-code-patterns.md`, so
  findings can be added up across repositories and compared between runs.

## Chainguard Libraries skills

`chainguard-libraries-adoption`, `chainguard-libraries-verify` and
`chainguard-libraries-blocked` move projects onto Chainguard-built language
dependencies through your own artifact repositories.

- **Your access model decides what runs.** `organization.md` §13.2 says whether
  engineers have `chainctl`, a Chainguard identity, and a network path to Chainguard.
  Updating lockfile hashes needs only `chainctl` and the internal repository. Lookups
  and most verification need all three, and are handed to the platform team where
  engineers do not have them.
- **Append or replace is your decision**, set once in §13.3. *Append* keeps the old
  hash beside the new one, so nothing breaks during the move. *Replace* leaves one
  hash per entry, so only your repository's artifact installs.
- **Never a public registry.** Not as a fallback, not as a second index, not copied
  from a tool's own suggestions.
- **Verification is a report, not a gate.** Coverage is tracked, never used to fail a
  build.
- **A block is never worked around.** A withheld package gets another version, a wait,
  a waiver request the engineer chooses to send, or a `BLOCKED:` line for the platform
  team.

## Fixed line formats

The skills report the things a platform team wants to count in fixed, one-line
formats. They are easy to search for across many repositories.

| Line | Printed when | Format |
|---|---|---|
| `MISSING:` | An image, tag or value the work needs is not available internally | `MISSING: <name> needed for <reason>` |
| `FIPS:` | The crypto check or the FIPS review finds something | `FIPS: <severity> <RULE-ID> <file>:<line> — <what was found> — <what to do>` |
| `BLOCKED:` | A package is withheld by a cooldown, the malware list or a policy | `BLOCKED: <ecosystem> <package>@<version> — <cause> — <what the build needs>` |

`FIPS:` severities are `blocker`, `breaks`, `decision` and `gap`.

## Instructions are not controls

Everything above is an instruction that an agent follows and checks itself against.
That is useful, and it is not the same as a control. Each rule that matters has a
counterpart a platform team can run in a pipeline, with no agent involved:

| Rule | Check that does not depend on an agent |
|---|---|
| Images come only from the internal registry; runtime is non-root | A Dockerfile lint or admission policy on `FROM` and `USER` |
| No egress from a build | Build runners with no route out, plus a Dockerfile lint that rejects any URL whose host is not on your allowlist |
| No cryptography outside the validated module | The `MOD` and `CFG` regular expressions in `fips-code-patterns.md`, run with `grep` or `rg`, or in a rule engine |
| Lockfiles match the internal repository, in the chosen mode | `chainctl libraries update-hashes --dry-run -o json`: `updatedPackages` above zero means drift |
| No dependency on the malware block list | `chainctl libraries packages malware list --package … --version … --exit-code` on changed dependencies |
| No dependency a policy would refuse | `chainctl policy check pkg:<type>/<name>@<version>`. Read the result, not only the exit status: it is also non-zero on an error and for a policy still in preview |

## Using the skills with another agent

The skills are plain Markdown with nothing specific to one tool:

1. Put `SKILL.md` into the agent's context when the request matches the skill's "When
   to use" section. You can also route on keywords: migrate, Dockerfile, Chainguard,
   distroless, harden; FIPS, crypto; lockfile, hashes, blocked, malware.
2. Make the `references/` files available to fetch, or place `organization.md` in the
   context beside the skill.
3. Keep the catalog check and the fixed line formats (`MISSING:`, `FIPS:`, `BLOCKED:`)
   as they are. With smaller models these guardrails matter more, not less.

## References

- [Chainguard Containers overview](https://edu.chainguard.dev/chainguard/chainguard-images/overview/)
- [Migration guides](https://edu.chainguard.dev/chainguard/migration/)
- [Development and production variants (`-dev`)](https://edu.chainguard.dev/chainguard/chainguard-images/about/differences-development-production/)
- [Custom Assembly](https://edu.chainguard.dev/chainguard/chainguard-images/features/ca-docs/custom-assembly/)
- [Chainguard Containers Directory](https://images.chainguard.dev/)
- [digestabot](https://github.com/chainguard-dev/digestabot)
- [Chainguard's FIPS commitment](https://www.chainguard.dev/legal/fips-commitment), the
  authority for modules and certificate numbers
- [Chainguard Libraries](https://edu.chainguard.dev/chainguard/libraries/)
- [Agent Skills in VS Code](https://code.visualstudio.com/docs/agent-customization/agent-skills)
- [Agent Skills in Claude Code](https://code.claude.com/docs/en/skills)
