# Chainguard Adoption Skills

**Teach your AI coding agent to move projects onto Chainguard, the way your
organization does it.**

An engineer opens a project in Claude Code, or in VS Code with GitHub Copilot, and
types:

> migrate this project to Chainguard

The agent writes a new `Dockerfile.chainguard` that is small, runs as non-root, and
pulls only from **your** internal registry and package repositories. The original
Dockerfile is left alone. The same approach covers FIPS reviews and the move to
Chainguard Libraries.

This repository is a **template**. Your platform team copies it, fills in one file,
and shares the result inside your company.

## How it works

Two kinds of file do the work:

- A **skill** is a Markdown file of instructions for one job, such as "migrate a
  Python service". It knows Chainguard good practice. It knows nothing about your
  company.
- **`organization.md`** is one file that holds everything about your company: the
  registry address, the package repositories, sign-in rules, ports, FIPS policy, and
  who to ask for help.

The agent reads both, and then does the work.

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 400}}}%%
flowchart LR
    you(["🧑‍💻 You ask<br/>'migrate this project<br/>to Chainguard'"])
    skill["📘 A skill<br/>how to do the job well"]
    org["🏢 organization.md<br/>your registry and rules"]
    agent{{"🤖 Your AI agent<br/>Claude Code or Copilot"}}
    out["📄 Dockerfile.chainguard<br/>and a report"]

    you --> agent
    skill --> agent
    org --> agent
    agent --> out

    classDef person fill:#E8F0FE,stroke:#4C6EF5,color:#1B2559
    classDef input fill:#FFF4E5,stroke:#F59F00,color:#5C3D00
    classDef brain fill:#7950F2,stroke:#5F3DC4,color:#FFFFFF
    classDef done fill:#E6FCF5,stroke:#12B886,color:#0B4F3C
    class you person
    class skill,org input
    class agent brain
    class out done
```

Because your details live in one file, a changed URL or policy is one edit, and the
skills can be improved without touching your settings.

## What's included

Eleven skills in three families. Each one stands alone, so install only what you need.

### 1. Move a service onto Chainguard images

Say **"migrate this project to Chainguard"**. You get a `Dockerfile.chainguard` and a
report of what changed, what might break, and what to follow up.

| Skill | Covers |
|---|---|
| `chainguard-java-migration` | Maven, Gradle, Spring Boot, plain JAR |
| `chainguard-python-migration` | pip, Poetry, uv, Django, FastAPI |
| `chainguard-nodejs-migration` | npm, Yarn, pnpm, Express, Next.js |
| `chainguard-dotnet-migration` | ASP.NET Core, console apps, workers |
| `chainguard-golang-migration` | Pure Go and cgo |
| `chainguard-ruby-migration` | Bundler, Rails, Rack with Puma |
| `chainguard-cpp-migration` | gcc, Make, CMake, Conan, vcpkg |

Every migration also looks for weak cryptography (MD5, SHA-1, DES, switched-off TLS
checks and similar) and calls out what it finds. Your organization decides whether a
finding holds the migration up (`mandatory`), is only reported (`info`), or is not
checked at all (`not used`).

### 2. Check a service for FIPS

| Skill | Say | You get |
|---|---|---|
| `chainguard-fips-review` | "Review this service for FIPS" · "What breaks on the `-fips` image?" | A list of findings, each with a file, a line and a suggested fix. Nothing is changed |

### 3. Adopt Chainguard Libraries

| Skill | Say | You get |
|---|---|---|
| `chainguard-libraries-adoption` | "Switch this project to Chainguard Libraries" · "Update the lockfile hashes" | An updated lockfile, after a dry run you can read first |
| `chainguard-libraries-verify` | "What's our Chainguard Libraries coverage?" | A report of how much of the project Chainguard built. Nothing is changed |
| `chainguard-libraries-blocked` | "Why won't this package install?" · "Is this version malware?" | The reason the package is held back, and what to do next. Nothing is changed |

## Get started

### I'm an engineer, and my company has already set this up

Install from **your company's** copy of this repository. Ask your platform team for
its address and use it in place of the example one below.

```bash
git clone git@git.example.com:platform/chainguard-skills.git ~/src/chainguard-skills
mkdir -p ~/.chainguard ~/.claude/skills ~/.copilot/skills
cp ~/src/chainguard-skills/organization.md ~/.chainguard/organization.md
cp -r ~/src/chainguard-skills/skills/* ~/.claude/skills/      # Claude Code
cp -r ~/src/chainguard-skills/skills/* ~/.copilot/skills/     # GitHub Copilot
```

Then open any project and say **"migrate this project to Chainguard"**.

That installs the skills for you alone. To share them with everyone who works on a
repository, see [Installing the skills](docs/install.md).

### I'm setting this up for my company

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 400}}}%%
flowchart LR
    template["📦 This template"]
    fork["🏢 Your internal copy<br/>organization.md filled in"]
    teams["👥 Teams and engineers<br/>install the skills"]
    result["📄 Work done your way"]

    template -- "1 · copy" --> fork
    fork -- "2 · publish" --> teams
    teams -- "3 · ask the agent" --> result

    classDef src fill:#FFF4E5,stroke:#F59F00,color:#5C3D00
    classDef own fill:#F3F0FF,stroke:#7950F2,color:#2B1B66
    classDef people fill:#E8F0FE,stroke:#4C6EF5,color:#1B2559
    classDef done fill:#E6FCF5,stroke:#12B886,color:#0B4F3C
    class template src
    class fork own
    class teams people
    class result done
```

1. **Copy** this repository into your internal git.
2. **Fill in** [`organization.md`](organization.md). Every value marked
   `EXAMPLE — REPLACE` is yours to set. Write `not used` for anything you do not use.
3. **Check** the image names in the skills against what your registry really carries.
4. **Publish** the copy, and send teams the install instructions.
5. **Merge** improvements from this template whenever you like. Your settings are in
   one file, so they do not get in the way.

The full walkthrough is in
[Bringing the skills into your organization](docs/enterprise-setup.md).

## What the skills will and won't do

The skills are written to be safe to try on a real project.

- ✅ **They add a new file.** Your existing Dockerfile is never edited.
- ✅ **They check before they write.** Every image name is checked against your
  internal catalog. When something is not available, the agent prints
  `MISSING: <name> needed for <reason>` and points you to your platform team.
- ✅ **They use your supply chain.** Images and packages come only from the registry
  and repositories in `organization.md`, never from a public one.
- ✅ **No egress.** A build reaches only the hosts `organization.md` names. A
  `curl`, `wget` or `git clone` from the internet in your old Dockerfile is never
  carried over: it is replaced with the internal source or reported as `MISSING:`.
- ✅ **They stop when they don't know.** If `organization.md` has not been filled in
  for the job at hand, the skill says which value is missing and stops.
- ❌ **They never invent** an image name, a tag or a URL.
- ❌ **They never rewrite cryptographic code**, and never call a service "FIPS
  compliant". They report; your compliance team decides.
- ❌ **They never work around a blocked package.**

One caution: an instruction to an agent is not a security control. For each rule that
matters, [How the skills work](docs/how-the-skills-work.md#instructions-are-not-controls)
lists a check your pipeline can run with no agent involved.

## Checks on this repository

Every pull request is checked before it can reach engineers: the skill format, values
missing from `organization.md`, broken links, the weak-crypto patterns (each one is
tested against real examples), Markdown, and leaked secrets. The checks run on
[Chainguard Checks](https://www.chainguard.dev/docs/chainguard/checks/overview/), each
in its own microVM with no network access.

Prefer GitHub Actions? A workflow with the same checks is kept beside them. It uses
[Chainguard Actions](https://github.com/chainguard-actions) pinned to commit SHAs,
with StepSecurity Harden-Runner on every job.

Run the main check yourself with `python3 scripts/lint.py`. Details are in
[Checks and CI](docs/ci.md).

## Learn more

| Page | Read it when you want to |
|---|---|
| [Installing the skills](docs/install.md) | Install for yourself or for a whole repository, and keep the skills up to date |
| [Bringing the skills into your organization](docs/enterprise-setup.md) | Copy the template, fill in `organization.md`, publish it, and stay current |
| [How the skills work](docs/how-the-skills-work.md) | See the rules each skill keeps to, the crypto check, and the pipeline checks that back them up |
| [Checks and CI](docs/ci.md) | Understand the checks, run them on Chainguard Checks or GitHub Actions in your own copy |
| [`organization.md`](organization.md) | Set your organization's values and policy |
