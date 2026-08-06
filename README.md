# Chainguard Migration Skills — Template Repository

Agent skills that let engineers say **"migrate this project to Chainguard"** in
Claude Code or VS Code + GitHub Copilot and get a correct, policy-compliant
`Dockerfile.chainguard` — multi-stage, minimal (distroless-style) runtime, non-root,
pulling from **your organization's internal registry** and resolving dependencies
through **your** artifact repositories.

The skills are built for the common enterprise reality: **engineers have no Chainguard
Console or `chainctl` access.** Chainguard Containers arrive through an internal
registry (Harbor, Nexus, JFrog Artifactory), the platform team owns the Chainguard
relationship (entitlements, Custom Assembly, mirror onboarding), and engineers discover
what's available through internal docs — Confluence, wikis, Backstage, readthedocs —
plus the public Chainguard docs for per-image usage guidance.

This is a **template**: the skills encode Chainguard best practice generically, and a
single configuration file — [`organization.md`](./organization.md) — is where you
inject everything specific to your organization (internal registry path,
Maven/npm/PyPI/NuGet/Go proxy endpoints, where the internal image catalog is
documented, auth standards, network policy, certificate rules, port policy, labels,
FIPS, escalation contact).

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
└── chainguard-golang-migration/         # pure Go (static) / cgo (glibc-dynamic)
```

There is **one** org-config file for all five skills. At runtime every skill locates it
by searching, in order:

1. `.chainguard/organization.md` at the root of the repo being worked on (recommended —
   commit it once per repo; every installed skill reads the same copy),
2. `~/.chainguard/organization.md` (personal/user-level installs),
3. `references/organization.md` inside the skill directory (self-contained bundle).

Updating a registry URL, proxy endpoint, or policy means editing that one file — the
skills themselves never need to change.

Each skill handles the full flow: find the Dockerfile(s) in a project (or create one
from scratch when none exists), analyze the stack, map base images to your Chainguard
catalog, wire dependency resolution to your artifact repositories, write a new
`Dockerfile.chainguard` (never touching the original), and report breaking changes and
follow-ups (compose files, CI, Kubernetes manifests).

## What the skills enforce

All five skills encode the same Chainguard principles:

- **Multi-stage builds:** a `-dev` image (shell + toolchain) for the build stage, a
  minimal production image for the runtime stage — no shell, no package manager.
- **Non-root everywhere it counts:** the final stage always runs as `nonroot`
  (UID/GID 65532); `USER root` is permitted in the build stage only when the build
  actually needs it. Artifacts cross stages with `COPY --chown=nonroot:nonroot`.
- **No improvisation:** every image and tag is verified against your internal catalog
  docs or the mirror itself (`docker manifest inspect`) — never against the public
  directory, which says nothing about what your mirror carries. If something is
  missing, the agent emits `MISSING: <name> needed for <reason>` and points at your
  platform contact — it never invents an image name or guesses a URL. The fixed format
  gives the platform team an aggregatable signal for what to onboard into the mirror
  next.
- **Your supply chain, not the public one:** all `FROM` lines pull from your internal
  registry (`cgr.dev` is treated as unreachable); Maven/Gradle, npm, PyPI, NuGet, and
  Go modules resolve only through the endpoints in `organization.md`.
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

## Adopting these skills

1. **Clone this repository.**
2. **Edit [`organization.md`](./organization.md)** at the repo root. Every value marked
   `EXAMPLE — REPLACE` and every `🔧 CUSTOMIZE` comment is yours to fill in: internal
   registry path, artifact-repository endpoints, auth standards, network policy,
   certificate rules, internal catalog location, port policy, required labels, FIPS
   policy, and the platform-team contact. The skills **refuse to generate Dockerfiles**
   while example values remain.
3. **Verify the image references.** Check the default image names and tag forms in each
   skill's "Image selection" table against what your mirror actually carries (your
   internal catalog page, the Harbor/Nexus/Artifactory UI, or
   `docker manifest inspect`), and record any renamed images in `organization.md` §2.
   Trim skills for stacks you don't use.
4. **Install** (the directory layout is load-bearing — the frontmatter `name:` must
   match the skill's parent directory, and `references/` must sit next to `SKILL.md`):
   - **The org config:** commit your filled-in `organization.md` to
     `.chainguard/organization.md` at the root of each target repo (or place it at
     `~/.chainguard/organization.md` for personal installs). One copy serves every
     skill.
   - **Claude Code:** copy each `skills/<skill-name>/` directory into
     `.claude/skills/<skill-name>/` in the target repo (or `~/.claude/skills/` for
     personal use).
   - **VS Code + GitHub Copilot:** copy into `.github/skills/<skill-name>/` in the
     repo (or `~/.copilot/skills/` for personal use).
5. **Try it:** open a project and say *"migrate this project to Chainguard"*.

Other phrasings that trigger the skills: "convert this Dockerfile to Chainguard",
"harden this image", "make this container distroless / non-root", "move this off
Docker Hub", "create a Chainguard Dockerfile for this service".

## Customization map

| You want to change… | Edit |
|---|---|
| Registry, proxy endpoints, auth, network, certs, ports, tags, labels, FIPS, contact | The one deployed `organization.md` (`.chainguard/organization.md` in each repo) |
| Image names your catalog uses (Custom Assembly renames) | `organization.md` §2 |
| The migration process itself (rules, procedure, templates) | The relevant `skills/*/SKILL.md` |
| Java FIPS rules | `skills/chainguard-java-migration/references/java-fips.md` |

Keeping org values out of the `SKILL.md` files means you can pull upstream improvements
to the skills without re-applying your customizations.

## Porting to another agent stack

The skills are plain Markdown with no harness-specific syntax:

1. Inject `SKILL.md` as a system/context message when the user's request matches the
   skill's "When to use" section (or route on keywords: migrate, Dockerfile,
   Chainguard, distroless, harden).
2. Make the `references/` files available as fetchable documents — or inline
   `organization.md` into the context alongside the skill.
3. Keep the catalog-verification rule and the `MISSING:` escalation format intact —
   with smaller models these guardrails matter more, not less.

## References

- [Chainguard Containers overview — Chainguard Academy](https://edu.chainguard.dev/chainguard/chainguard-images/overview/)
- [Migration guides — Chainguard Academy](https://edu.chainguard.dev/chainguard/migration/)
- [Development vs production variants (`-dev`)](https://edu.chainguard.dev/chainguard/chainguard-images/about/differences-development-production/)
- [Custom Assembly](https://edu.chainguard.dev/chainguard/chainguard-images/features/ca-docs/custom-assembly/)
- [Chainguard Containers Directory](https://images.chainguard.dev/)
- [digestabot](https://github.com/chainguard-dev/digestabot)
- [Use Agent Skills in VS Code](https://code.visualstudio.com/docs/agent-customization/agent-skills)
- [Agent Skills in Claude Code](https://docs.claude.com/en/docs/claude-code/skills)
