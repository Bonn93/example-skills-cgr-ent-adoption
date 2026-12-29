# Chainguard Adoption Skills — Template Repository

Agent skills that let engineers say **"migrate this project to Chainguard"** in
Claude Code or VS Code + GitHub Copilot and get a correct, policy-compliant
`Dockerfile.chainguard` — multi-stage, minimal (distroless-style) runtime, non-root,
pulling from **your organization's internal registry** and resolving dependencies
through **your** artifact repositories. Alongside the migration skills sit a
**FIPS review** skill and three **Chainguard Libraries** skills, all driven by the
same organization file.

The skills are built for the common enterprise reality: **engineers have no Chainguard
Console or `chainctl` access.** Chainguard Containers arrive through an internal
registry (Harbor, Nexus, JFrog Artifactory), the platform team owns the Chainguard
relationship (entitlements, Custom Assembly, mirror onboarding), and engineers discover
what's available through internal docs — Confluence, wikis, Backstage, readthedocs —
plus the public Chainguard docs for per-image usage guidance. Where an organization
does give engineers `chainctl` for Chainguard Libraries, `organization.md` §13.2 says
so, and only then do the skills use it.

This is a **template**: the skills encode Chainguard best practice generically, and a
single configuration file — [`organization.md`](./organization.md) — is where you
inject everything specific to your organization (internal registry path,
Maven/npm/PyPI/NuGet/Go/RubyGems proxy endpoints, where the internal image catalog is
documented, auth standards, network policy, certificate rules, port policy, labels,
FIPS policy, Chainguard Libraries policy, escalation contact).

## What's here

```
organization.md                          # 🔧 THE customization surface — fill in once
skills/
├── chainguard-java-migration/
│   ├── SKILL.md                         # Maven / Gradle / Spring Boot / plain JAR
│   └── references/
│       └── java-fips.md                 # Java FIPS rules (jdk-fips / jre-fips)
├── chainguard-python-migration/         # pip / poetry / uv / Django / FastAPI
├── chainguard-nodejs-migration/         # npm / yarn / pnpm / Express / Next.js
├── chainguard-dotnet-migration/         # ASP.NET Core / console / worker
├── chainguard-golang-migration/         # pure Go (static) / cgo (glibc-dynamic)
├── chainguard-ruby-migration/           # Bundler / Rails / Rack + Puma
├── chainguard-cpp-migration/            # gcc / Make / CMake / Conan / vcpkg
├── chainguard-fips-review/
│   ├── SKILL.md                         # read-only FIPS 140-3 readiness review
│   └── references/
│       ├── fips-modules.md              # dated snapshot: modules, certificates, checks
│       └── fips-code-patterns.md        # code-scan rules with IDs, per language
├── chainguard-libraries-adoption/       # lockfile hashes: append vs replace, update-hashes
├── chainguard-libraries-verify/         # how much of a project Chainguard built
└── chainguard-libraries-blocked/        # withheld packages: cooldown, malware, policy
```

| Family | Skills | What it produces | What it changes |
|---|---|---|---|
| **Migration** | `chainguard-<language>-migration` — java, python, nodejs, dotnet, golang, ruby, cpp | `Dockerfile.chainguard` and a migration report | Adds one new file; the original Dockerfile is never touched |
| **FIPS review** | `chainguard-fips-review` | Findings as `FIPS:` lines, and the evidence an auditor asks for | Nothing — read-only |
| **Libraries** | `chainguard-libraries-adoption`, `-verify`, `-blocked` | An updated lockfile; a coverage report; the reason a package is withheld and `BLOCKED:` lines | Adoption changes the lockfile only, after a dry run; the other two change nothing |

Install only the families you use. Every skill stands alone; where one mentions
another, it is always "if installed".

There is **one** org-config file for every skill. At runtime each skill locates it by
searching, in order:

1. `.chainguard/organization.md` at the root of the repo being worked on (recommended —
   commit it once per repo; every installed skill reads the same copy),
2. `~/.chainguard/organization.md` (personal/user-level installs),
3. `references/organization.md` inside the skill directory (self-contained bundle).

Updating a registry URL, proxy endpoint, or policy means editing that one file — the
skills themselves never need to change. Each skill reads only the sections listed for
it in the table at the top of `organization.md`, so a team that installs one family
fills in only those sections.

Each migration skill handles the full flow: find the Dockerfile(s) in a project (or
create one from scratch when none exists), analyze the stack, map base images to your
Chainguard catalog, wire dependency resolution to your artifact repositories, write a
new `Dockerfile.chainguard` (never touching the original), and report breaking changes
and follow-ups (compose files, CI, Kubernetes manifests).

## What the migration skills hold to

The migration skills all encode the same Chainguard principles:

- **Multi-stage builds:** a `-dev` image (shell + toolchain) for the build stage, a
  minimal production image for the runtime stage — no shell, no package manager.
- **Non-root everywhere it counts:** the final stage always runs as UID/GID 65532,
  written as a number — the account's name differs between images (`nonroot`, `node`,
  `java`), and a name the image lacks builds cleanly and then fails to start. `USER
  root` is permitted in the build stage only when the build actually needs it.
  Artifacts cross stages with `COPY --chown=65532:65532`.
- **No improvisation:** every image and tag is verified against your internal catalog
  docs or the mirror itself (`docker manifest inspect`) — never against the public
  directory, which says nothing about what your mirror carries. If something is
  missing, the agent emits `MISSING: <name> needed for <reason>` and points at your
  platform contact — it never invents an image name or guesses a URL. The fixed format
  gives the platform team an aggregatable signal for what to onboard into the mirror
  next.
- **Your supply chain, not the public one:** all `FROM` lines pull from your internal
  registry (`cgr.dev` is treated as unreachable); Maven/Gradle, npm, PyPI, NuGet, Go
  modules, RubyGems, and C/C++ packages resolve only through the endpoints in
  `organization.md`.
- **Kubernetes-ready defaults:** privileged ports (< 1024) are rewritten (default
  8080) with the original recorded in a comment — a non-root process can't bind them;
  `HEALTHCHECK` instructions are removed in favor of Kubernetes probes (no shell or
  curl to run them); writable paths stay compatible with a read-only root filesystem.
- **Reproducible and patched:** digest pinning with automated updates (digestabot /
  Renovate / Dependabot) is the recommended default.
- **Safe adoption:** the original Dockerfile is never modified — output always goes to
  a new `Dockerfile.chainguard`.

The skills assume the platform team has **Custom Assembly and mirror onboarding
already in place**: the mirrored images may be customized or renamed, which is why
every image reference is checked against the internal catalog and names can be
remapped in `organization.md` §2. Public Chainguard docs
([images.chainguard.dev](https://images.chainguard.dev/),
[edu.chainguard.dev](https://edu.chainguard.dev/)) are used for how an image behaves —
entrypoints, variants, migration notes — never as evidence that an image is available
internally.

## What the FIPS review and Libraries skills hold to

**FIPS review** (`chainguard-fips-review`) checks whether an application uses only
the validated cryptographic module on a Chainguard `-fips` image:

- **Read-only.** It reports findings with a suggested fix and never rewrites
  cryptographic code — a silent algorithm change can make existing data unreadable.
- **It never calls an application "FIPS compliant".** A certificate covers a module,
  not an application; compliance is your determination, recorded in
  `organization.md` §10.5.
- **Certificates come from the image, not from memory.** The module snapshot in
  `references/fips-modules.md` is dated; a certificate number is quoted only when the
  image under review shows it.
- **Findings are one line each**, `FIPS: <severity> <RULE-ID> <file>:<line> — …`, with
  rule IDs from `references/fips-code-patterns.md`, so they can be aggregated across
  repositories and compared between runs.

**Chainguard Libraries** skills move projects onto Chainguard-built language
dependencies through your own artifact repositories:

- **Your access model decides what runs.** `organization.md` §13.2 declares whether
  engineers have `chainctl`, a Chainguard identity, and a network path to Chainguard.
  Updating lockfile hashes needs only `chainctl` and the internal repository;
  lookups and most verification need all three, and are handed to the platform team
  where engineers do not have them.
- **Append or replace is your decision**, set once in §13.3: *append* keeps the old
  hash beside the new one so nothing breaks during the transition; *replace* leaves
  one hash per entry so only your repository's artifact installs.
- **Never a public registry** — not as a fallback, not as a second index, not copied
  from a tool's own suggestions.
- **Verification is a report, not a gate.** Coverage is tracked, never used to fail a
  build.
- **A block is never worked around.** A withheld package gets another version, a
  wait, a waiver request the engineer chooses to send, or a
  `BLOCKED: <ecosystem> <package>@<version> — <cause> — <need>` line for the platform
  team.

## Instructions are not controls

Everything above is an instruction an agent follows and checks itself against. That
is useful, and it is not the same as a control. Each rule that matters has a
deterministic counterpart a platform team can run in a pipeline, with no agent
involved:

| Rule | Check that does not depend on an agent |
|---|---|
| Images come only from the internal registry; runtime is non-root | A Dockerfile lint or admission policy on `FROM` and `USER` |
| No cryptography outside the validated module | The `MOD` and `CFG` regular expressions in `fips-code-patterns.md`, run with `grep`/`rg` or a rule engine |
| Lockfiles match the internal repository, in the chosen mode | `chainctl libraries update-hashes --dry-run -o json` — `updatedPackages` above zero means drift |
| No dependency on the malware block list | `chainctl libraries packages malware list --package … --version … --exit-code` on changed dependencies |
| No dependency a policy would refuse | `chainctl policy check pkg:<type>/<name>@<version>` — read the result, not only the exit status: it is also non-zero on an error and for a policy still in preview |

## How adoption flows

Two roles, one repo. A **platform admin** forks this template into the organization's
internal git, fills in `organization.md` once, and publishes it as the internal skills
repo. **Consumers** (application teams and individual engineers) then pull that internal
repo into their projects — as a git submodule, a vendored copy, or a personal install —
and talk to their agent in natural language.

```mermaid
flowchart TB
    subgraph upstream["Upstream — Chainguard"]
        T["Template repo<br/>(this repository)"]
    end

    subgraph internal["Internal git — platform admin"]
        F["Forked skills repo<br/>organization.md filled in,<br/>image names verified, skills trimmed"]
    end

    subgraph consumers["Consumers"]
        subgraph projA["App repo A — submodule"]
            SM["third_party/chainguard-skills<br/>(git submodule)"]
            LA[".claude/skills + .github/skills<br/>symlinks into the submodule<br/>.chainguard/organization.md"]
            SM --> LA
        end
        subgraph projB["App repo B — vendored copy"]
            CP[".claude/skills or .github/skills<br/>copied in<br/>.chainguard/organization.md"]
        end
        subgraph personal["Engineer — personal install"]
            P["~/.claude/skills or ~/.copilot/skills<br/>~/.chainguard/organization.md"]
        end
    end

    subgraph runtime["Runtime"]
        A["Agent — Claude Code /<br/>VS Code + Copilot"]
        D["Dockerfile.chainguard<br/>+ migration report"]
    end

    T -- "fork / clone" --> F
    T -. "merge upstream improvements" .-> F
    F -- "git submodule add" --> SM
    F -- "copy skills + organization.md" --> CP
    F -- "copy to home dirs" --> P
    F -. "git submodule update ‑‑remote" .-> SM
    LA -- "'migrate this project to Chainguard'" --> A
    CP --> A
    P --> A
    A --> D
```

## Platform admin: fork, customize, publish

1. **Fork this repository** into your internal git (GitHub Enterprise, GitLab,
   Bitbucket), or clone and push it there:

   ```bash
   git clone git@github.com:fastcast-dev/example-skills-cgr-ent-adoption.git chainguard-skills
   cd chainguard-skills
   git remote rename origin upstream
   git remote add origin git@git.example.com:platform/chainguard-skills.git
   git push -u origin main
   ```

2. **Edit [`organization.md`](./organization.md)** at the repo root. Every value marked
   `EXAMPLE — REPLACE` and every `🔧 CUSTOMIZE` comment is yours to fill in: internal
   registry path, artifact-repository endpoints, auth standards, network policy,
   certificate rules, internal catalog location, port policy, required labels, FIPS
   policy, Chainguard Libraries policy, and the platform-team contact. A skill **stops
   and says what is missing** while any value in the sections it reads is still an
   example; mark what you deliberately do not use as `not used` or `not adopted`, and
   the skills treat that as an answer.
3. **Verify the image references.** Check the default image names and tag forms in each
   skill's "Image selection" table against what your mirror actually carries (your
   internal catalog page, the Harbor/Nexus/Artifactory UI, or
   `docker manifest inspect`), and record any renamed images in `organization.md` §2.
   Trim skills for stacks you don't use.
4. **Commit and push** to the internal repo. That repo is now what consumers pull.

**Staying current with upstream:** because org values live only in `organization.md`
and never in the `SKILL.md` files, upstream skill improvements merge cleanly:

```bash
git fetch upstream
git merge upstream/main     # conflicts, if any, are confined to organization.md/README
git push origin main
```

## Consumers: three ways to pull the skills in

The directory layout is load-bearing in every case — the frontmatter `name:` must match
the skill's parent directory, and `references/` must sit next to `SKILL.md`.

### Option A — git submodule (recommended for repos)

Updates flow in with one command; the skills stay owned by the platform repo.

```bash
git submodule add git@git.example.com:platform/chainguard-skills.git third_party/chainguard-skills

# Wire the org config and the skills you want (symlinks keep them tracking the submodule)
mkdir -p .chainguard .claude/skills .github/skills
ln -s ../third_party/chainguard-skills/organization.md .chainguard/organization.md
ln -s ../../third_party/chainguard-skills/skills/chainguard-java-migration .claude/skills/chainguard-java-migration
ln -s ../../third_party/chainguard-skills/skills/chainguard-java-migration .github/skills/chainguard-java-migration
# ...repeat for the language skills the repo needs

git add .gitmodules third_party .chainguard .claude .github
git commit -m "Add Chainguard migration skills"
```

To pick up platform-repo changes (new org URLs, improved skills):

```bash
git submodule update --remote third_party/chainguard-skills
git commit -am "Bump chainguard-skills"
```

> **Windows note:** if your team checks out on Windows without symlink support, copy
> the directories instead of symlinking (Option B) — everything else is identical.

### Option B — vendored copy (no submodule)

Copy what you need directly into the repo; update by re-copying.

```bash
git clone git@git.example.com:platform/chainguard-skills.git /tmp/cg-skills
mkdir -p .chainguard .claude/skills .github/skills
cp /tmp/cg-skills/organization.md .chainguard/organization.md
cp -r /tmp/cg-skills/skills/chainguard-python-migration .claude/skills/
cp -r /tmp/cg-skills/skills/chainguard-python-migration .github/skills/
```

### Option C — personal install (all repos, one engineer)

No changes to any project repo; the skills follow you everywhere.

```bash
git clone git@git.example.com:platform/chainguard-skills.git ~/src/chainguard-skills
mkdir -p ~/.chainguard ~/.claude/skills ~/.copilot/skills
cp ~/src/chainguard-skills/organization.md ~/.chainguard/organization.md
cp -r ~/src/chainguard-skills/skills/* ~/.claude/skills/
cp -r ~/src/chainguard-skills/skills/* ~/.copilot/skills/
```

Update with `git -C ~/src/chainguard-skills pull` and re-copy.

## Using the skills

Open a project and say *"migrate this project to Chainguard"*. Other phrasings that
trigger the skills: "convert this Dockerfile to Chainguard", "harden this image",
"make this container distroless / non-root", "move this off Docker Hub", "create a
Chainguard Dockerfile for this service". The agent finds the Dockerfile(s), reads the
org config, and writes `Dockerfile.chainguard` plus a report of breaking changes and
follow-ups — the original Dockerfile is never touched.

The other families answer to their own phrasings:

| Say | Skill |
|---|---|
| "Review this service for FIPS" / "what breaks on the `-fips` image?" / "check this pull request for FIPS regressions" | `chainguard-fips-review` |
| "Switch this project to Chainguard Libraries" / "update the lockfile hashes" / "append or replace?" | `chainguard-libraries-adoption` |
| "Are we actually using Chainguard Libraries?" / "what's our coverage?" | `chainguard-libraries-verify` |
| "Why won't this package install?" / "is this version blocked?" / "is this malware?" | `chainguard-libraries-blocked` |

## Customization map

| You want to change… | Edit |
|---|---|
| Registry, proxy endpoints, auth, network, certs, ports, tags, labels, FIPS, contact | The one deployed `organization.md` (`.chainguard/organization.md` in each repo) |
| Image names your catalog uses (Custom Assembly renames) | `organization.md` §2 |
| The migration process itself (rules, procedure, templates) | The relevant `skills/*/SKILL.md` |
| Java FIPS rules | `skills/chainguard-java-migration/references/java-fips.md` |
| FIPS policy: scope, accepted modules, algorithm and TLS rules, evidence, sign-off | `organization.md` §10 |
| The FIPS module snapshot (it is dated — refresh it from Chainguard's FIPS commitment page) | `skills/chainguard-fips-review/references/fips-modules.md` |
| FIPS code-scan rules, including your own in the `ORG-` ID range | `skills/chainguard-fips-review/references/fips-code-patterns.md` |
| Chainguard Libraries: which ecosystems are adopted, what engineers may run, append or replace, repository URLs, verification, exceptions | `organization.md` §13 |

Keeping org values out of the `SKILL.md` files means you can pull upstream improvements
to the skills without re-applying your customizations.

## Porting to another agent stack

The skills are plain Markdown with no harness-specific syntax:

1. Inject `SKILL.md` as a system/context message when the user's request matches the
   skill's "When to use" section (or route on keywords: migrate, Dockerfile,
   Chainguard, distroless, harden; FIPS, crypto; lockfile, hashes, blocked, malware).
2. Make the `references/` files available as fetchable documents — or inline
   `organization.md` into the context alongside the skill.
3. Keep the catalog-verification rule and the fixed line formats (`MISSING:`, `FIPS:`,
   `BLOCKED:`) intact — with smaller models these guardrails matter more, not less.

## References

- [Chainguard Containers overview — Chainguard Academy](https://edu.chainguard.dev/chainguard/chainguard-images/overview/)
- [Migration guides — Chainguard Academy](https://edu.chainguard.dev/chainguard/migration/)
- [Development vs production variants (`-dev`)](https://edu.chainguard.dev/chainguard/chainguard-images/about/differences-development-production/)
- [Custom Assembly](https://edu.chainguard.dev/chainguard/chainguard-images/features/ca-docs/custom-assembly/)
- [Chainguard Containers Directory](https://images.chainguard.dev/)
- [digestabot](https://github.com/chainguard-dev/digestabot)
- [Chainguard's FIPS commitment](https://www.chainguard.dev/legal/fips-commitment) — the
  authority for modules and certificate numbers
- [Chainguard Libraries — Chainguard Academy](https://edu.chainguard.dev/chainguard/libraries/)
- [Use Agent Skills in VS Code](https://code.visualstudio.com/docs/agent-customization/agent-skills)
- [Agent Skills in Claude Code](https://code.claude.com/docs/en/skills)
