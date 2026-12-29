# Organization Configuration — Chainguard Skills

> 🔧 **This file is the single customization surface for every skill in this
> repository.** The skills describe the *how* of working with Chainguard (multi-stage
> builds, minimal runtime images, non-root, dependency wiring); this file supplies the
> *where and under what rules* for **your organization** — registry, artifact
> repositories, authentication, network policy, certificates, ports, tags, labels, FIPS,
> and escalation.
>
> **To adopt:** fill this file in once and commit it at
> **`.chainguard/organization.md`** in each repository where the skills are installed
> (or `~/.chainguard/organization.md` for personal installs). Every skill looks that
> file up at runtime — one copy serves every skill, and updating a URL or policy
> means editing one file, never the skills themselves. A copy placed at
> `references/organization.md` inside a skill directory also works, as a
> self-contained fallback.

## How the skills use this file

Every skill instructs the agent to **locate and read this file before generating
anything**, searching in order: `.chainguard/organization.md` at the workspace root →
`~/.chainguard/organization.md` → `references/organization.md` inside the skill. Tokens
written as `{{TOKEN}}` in the skills resolve to the values defined below. Policy sections
(Authentication, Network policy, Certificates, and so on) are followed as written — put
your organization's real rules and processes in them.

You only need to fill in the sections the skills you deploy actually read:

| Skill | Sections it reads |
|---|---|
| `chainguard-<language>-migration` (java, python, nodejs, dotnet, golang, ruby, cpp) | §1–§9, §11, §12, the §4 rows for that language, §10.6 (crypto check mode), and §10.1–§10.2 for FIPS workloads |
| `chainguard-fips-review` | §1, §2, §10.1–§10.5, §11 |
| `chainguard-libraries-adoption` | §3.2–§3.3, §11, §13.1–§13.3, §13.5, and the §4 rows for the project's ecosystem |
| `chainguard-libraries-verify` | §11, §13.1, §13.2, §13.4 |
| `chainguard-libraries-blocked` | §11, §13.1–§13.3, §13.5 |

**Agent rule:** before doing anything, check the sections your skill reads. If a value
there is still marked `EXAMPLE — REPLACE`, the organization has not configured that
part: stop, tell the user which values are missing, and never work from example values.
Values in sections your skill does not read do not block you. A row or section the
organization has deliberately switched off is marked `not used` or `not adopted` — that
is an answer, not a gap: say the capability is not available here and point the user at
`{{PLATFORM_CONTACT}}` (§11).

---

## 1. Registry

Engineers do **not** pull from Chainguard directly and have no access to the Chainguard
Console or `chainctl` (§13.2 records any exception an organization makes for Chainguard
Libraries tooling). Chainguard Containers reach engineers through the organization's
internal registry — a Harbor project, or a Nexus / JFrog Artifactory remote or virtual
Docker repository — managed by the platform team.

| Token | Value |
|---|---|
| `{{ORG_REGISTRY}}` | `registry.example.com/chainguard` <!-- EXAMPLE — REPLACE: the internal registry path engineers pull Chainguard Containers from, e.g. harbor.example.com/chainguard, artifacts.example.com/docker-chainguard, nexus.example.com/chainguard --> |

Rules:

- Every `FROM` line in a generated Dockerfile pulls from `{{ORG_REGISTRY}}` — never from
  Docker Hub, `mcr.microsoft.com`, `cgr.dev` (in any form), or any other registry.
  `cgr.dev` is not reachable from build environments; only the platform team's mirror
  is.
- <!-- 🔧 CUSTOMIZE: add your registry rules here. Examples: "Production workloads pull
  only through the Artifactory virtual repo `docker-prod`."; "Harbor projects are
  environment-scoped: use chainguard-dev/ for dev, chainguard/ for prod."; "Image pull
  secrets are provisioned by the platform team via <process>." -->

## 2. Image catalog — what's available and where to look

The **internal documentation is the source of truth** for which Chainguard Containers
(and which tags) the organization mirrors. The Chainguard Console is not available to
engineers; availability is whatever the platform team has onboarded into the mirror.

| Token | Value |
|---|---|
| `{{CATALOG}}` | `https://confluence.example.com/x/chainguard-image-catalog` <!-- EXAMPLE — REPLACE: where engineers find the list of mirrored images and tags — a Confluence page, internal wiki, Backstage catalog, or readthedocs site. If no page exists, name the registry UI (e.g. the Harbor/Artifactory browse URL for the Chainguard repo) --> |

Where to look, in order:

1. **Internal catalog docs** (`{{CATALOG}}`) — the authoritative list of onboarded
   images, approved tags, and any org-specific guidance per image.
   <!-- 🔧 CUSTOMIZE: if you document images individually (e.g. one Backstage/Confluence
   page per image), describe the naming/location convention here so the agent can find
   the per-image page. -->
2. **The registry itself** — browse the Harbor/Nexus/Artifactory UI for the Chainguard
   repo, or verify a specific reference non-destructively:
   `docker manifest inspect {{ORG_REGISTRY}}/<image>:<tag>` (or `crane digest`, if
   available). A successful response proves the image and tag exist in the mirror.
3. **Public Chainguard docs — for usage, never for availability.** Per-image
   documentation (entrypoints, variants, migration notes) is public at
   `https://images.chainguard.dev/` (Chainguard Containers Directory) and
   `https://edu.chainguard.dev/`. Use these to understand *how an image behaves*; an
   image appearing there does **not** mean the organization mirrors it.

Rules:

- The platform team manages the Chainguard relationship (entitlements, Custom
  Assembly). Mirrored images may therefore carry organization-specific names or extra
  packages (for example a `custom-jre` built from `jre`). Before finishing a migration,
  verify that every image **and tag** referenced actually exists per the lookup order
  above — never invent or guess an image name.
- If the organization renamed any of the default images the skills reference, record
  the mapping here so the agent uses your names:

| Default Chainguard name | Your catalog name |
|---|---|
| *(none — using default names)* <!-- 🔧 CUSTOMIZE: e.g. `jre` → `custom-jre` --> | |

## 3. Authentication

There is no `chainctl` and no Chainguard identity for engineers — authentication is
whatever the internal registry and artifact repositories require. (The one place an
organization may decide otherwise is Chainguard Libraries tooling; §13.2 records it.)

### 3.1 Registry authentication (pulling images)

<!-- 🔧 CUSTOMIZE with your real registry auth standards. -->

- **Developer workstations:** `EXAMPLE — REPLACE` (e.g. `docker login
  registry.example.com` with SSO credentials, Harbor CLI secret, or an Artifactory
  identity token).
- **CI/CD:** `EXAMPLE — REPLACE` (e.g. Harbor robot accounts, Artifactory/Nexus service
  accounts from the secret store, or the CI platform's registry credential
  integration).
- **Kubernetes:** `EXAMPLE — REPLACE` (e.g. imagePullSecrets provisioned by <team/tool>).

### 3.2 Build-time credentials (artifact repositories)

If the repositories in §4 require authentication, credentials enter the build in this
preference order. Generated Dockerfiles use the highest option the organization
supports.

<!-- 🔧 CUSTOMIZE: state which options apply here, where credentials come from
(secret store path, CI variable names), and delete the rest. -->

**1. No credential in the build at all** — `EXAMPLE — REPLACE` (e.g. the proxy allows
unauthenticated reads from build subnets, or the CI runner injects auth at the network
layer). Preferred: the Dockerfile stays credential-free.

**2. BuildKit secret mounts** — the standard when a credential must reach a build step.
The secret is available only to that `RUN` instruction and is **never written to an
image layer or the build cache**. Two details make the mounts work on every image:

- **`uid=65532,gid=65532` on every mount.** A secret file is owned by root with mode
  `0400` by default, and most `-dev` build images run as UID 65532, which cannot read
  it otherwise. Keep the option in stages that run as root too — root reads the file
  either way.
- **Never mount into a home directory.** The build user's home differs by image
  (`/home/nonroot`, `/home/node`, `/home/java`), so a file mounted at
  `/home/nonroot/.npmrc` is simply not read on an image whose home is elsewhere.
  Leave the secret at its default path, `/run/secrets/<id>`, and name that path to
  the tool with the variable or flag it provides.

```dockerfile
# syntax=docker/dockerfile:1

# Maven — mount a settings.xml that carries <server> credentials
RUN --mount=type=secret,id=maven_settings,uid=65532,gid=65532 \
    mvn -s /run/secrets/maven_settings dependency:go-offline

# npm — mount an .npmrc with an auth token
RUN --mount=type=secret,id=npmrc,uid=65532,gid=65532 \
    NPM_CONFIG_USERCONFIG=/run/secrets/npmrc npm ci

# pip / Go — mount a .netrc for the index/proxy host
RUN --mount=type=secret,id=netrc,uid=65532,gid=65532 \
    NETRC=/run/secrets/netrc pip install --no-cache-dir -r requirements.txt

# NuGet — mount a NuGet.config containing packageSourceCredentials
RUN --mount=type=secret,id=nuget_config,target=/src/NuGet.config,uid=65532,gid=65532 \
    dotnet restore --configfile /src/NuGet.config

# Bundler — mount a Bundler config that carries the gem-repository credential
RUN --mount=type=secret,id=bundle_config,uid=65532,gid=65532 \
    BUNDLE_USER_CONFIG=/run/secrets/bundle_config bundle install
```

Supplied at build time from a file or an environment variable (CI):

```bash
docker build --secret id=npmrc,src=$HOME/.npmrc -f Dockerfile.chainguard .
docker build --secret id=netrc,env=NETRC_CONTENTS -f Dockerfile.chainguard .
```

**3. Short-lived CI-issued tokens** — `EXAMPLE — REPLACE` (e.g. the pipeline exchanges
its workload identity for a 1-hour Artifactory token and passes it via option 2's
`env=` form). Fine, as long as the token still enters the build as a secret mount, not
an `ARG`/`ENV`.

**4. Build args — last resort, non-secret values only.** `ARG` is acceptable for
configuration (proxy URLs, versions): those values are visible in `docker history` and
provenance, which is fine for non-secrets. Passing a **credential** through `ARG` is a
leak — it persists in image metadata and cache — and requires explicit approval from
`{{PLATFORM_CONTACT}}`. If a legacy pipeline forces it: scope the `ARG` to the build
stage only, never reference it in the final stage, use a short-lived token, and rotate
it after migration. The generated Dockerfile must carry a comment marking it as a
deviation to fix.

### 3.3 Rules the agent must follow

- Never `COPY` a credential file (`.npmrc`, `.netrc`, `settings.xml` with passwords,
  `NuGet.config` with keys) into any stage — even the build stage: copied files persist
  in that stage's layers and cache. Config files without credentials may be copied;
  files with credentials are always mounted.
- Never put secrets in `ENV`, `LABEL`, or the final stage in any form. Runtime secrets
  arrive at deploy time (Kubernetes Secrets, CSI/vault mounts), never baked in.
- Never embed credentials inline in URLs (`https://user:token@artifacts...`) in
  Dockerfiles, lockfiles, or committed config.
- If a build cannot authenticate, point the user at this section (and the credential
  source the organization filled in above) rather than improvising.

## 4. Artifact repositories

All build-time dependency resolution goes through the organization's artifact
repositories — builds must not fetch from public upstreams directly.

| Token | Ecosystem | Value |
|---|---|---|
| `{{MAVEN_REPO_URL}}` | Maven / Gradle dependencies | `https://artifacts.example.com/maven` <!-- EXAMPLE — REPLACE --> |
| `{{MAVEN_DISTRIBUTION_URL}}` | Maven distributions (wrapper downloads / archives) | `https://artifacts.example.com/maven-dist` <!-- EXAMPLE — REPLACE, or "not proxied" --> |
| `{{GRADLE_DISTRIBUTION_URL}}` | Gradle distributions (wrapper downloads / archives) | `https://artifacts.example.com/gradle-dist` <!-- EXAMPLE — REPLACE, or "not proxied" --> |
| `{{NPM_REGISTRY_URL}}` | npm / yarn / pnpm | `https://artifacts.example.com/npm` <!-- EXAMPLE — REPLACE --> |
| `{{PYPI_INDEX_URL}}` | pip / uv / poetry | `https://artifacts.example.com/pypi/simple` <!-- EXAMPLE — REPLACE --> |
| `{{NUGET_FEED_URL}}` | NuGet | `https://artifacts.example.com/nuget/v3/index.json` <!-- EXAMPLE — REPLACE --> |
| `{{GOPROXY_URL}}` | Go modules | `https://artifacts.example.com/goproxy` <!-- EXAMPLE — REPLACE --> |
| `{{RUBYGEMS_URL}}` | RubyGems / Bundler | `https://artifacts.example.com/rubygems` <!-- EXAMPLE — REPLACE, or "not used" --> |
| `{{CONAN_REMOTE_URL}}` | Conan (C/C++ packages) | `https://artifacts.example.com/conan` <!-- EXAMPLE — REPLACE, or "not used" --> |
| `{{VCPKG_ASSET_CACHE_URL}}` | vcpkg asset cache (C/C++ source downloads) | `https://artifacts.example.com/vcpkg-assets` <!-- EXAMPLE — REPLACE, or "not used" --> |
| `{{APK_REPO_URL}}` | apk packages installed in build stages (`apk add`) | `https://artifacts.example.com/apk/chainguard` <!-- EXAMPLE — REPLACE, or "not used" --> |

**apk in build stages.** Chainguard `-dev` images ship with their apk repository set
to Chainguard's own (`https://apk.cgr.dev/...`), which build environments cannot
reach. State which of these applies, so the skills know how to install a build tool
(CMake, native-extension headers) the image lacks:

- `EXAMPLE — REPLACE` — one of: "the mirrored `-dev` images are rebuilt to point at
  `{{APK_REPO_URL}}`, so a plain `apk add` works"; "they are not — pass the repository
  explicitly: `apk add --repositories-file /dev/null --repository {{APK_REPO_URL}}
  <packages>`"; or "`apk add` is not permitted in builds — every tool comes from a
  catalog image".

<!-- 🔧 CUSTOMIZE: add rows for anything else your builds fetch (OS packages, container
tooling, an internal git mirror for vendored sources), plus notes such as
checksum/GOSUMDB behavior behind your proxy, scoped npm registries, or authenticated
feeds and where their credentials come from. -->

Agent rule: if an ecosystem is needed and no repository is listed for it, emit a
`MISSING:` line (see §11) — do not guess a URL and do not fall back to the public
internet.

## 5. Network policy

<!-- 🔧 CUSTOMIZE this section with your real build/runtime network rules. Examples:
- "Build environments have no direct internet egress; everything routes through the
  artifact repositories in §4."
- "Runtime egress is default-deny; new external endpoints require <process>."
- "Local docker builds on workstations may reach the internet, CI may not." -->

`EXAMPLE — REPLACE: describe where builds run and what network access they have.`

**What the migration skills apply whatever is written above: no egress.** A build may
use the registry (§1), the artifact repositories (§4), and any host this section names
as allowed. Every other host is treated as unreachable. A step in an existing
Dockerfile that downloads from anywhere else (`curl`, `wget`, `ADD <url>`,
`git clone`, an installer piped into a shell, a package installed from a URL) is never
carried into `Dockerfile.chainguard`: it is replaced with the internal source, or left
out and reported with a `MISSING:` line (§11). To allow a host, name it here.

## 6. Certificates

Certificate handling happens **once, at the platform level** — not per-Dockerfile.
Legacy Dockerfiles accumulate ad-hoc cert fixes (`COPY ca.crt`,
`update-ca-certificates`, `keytool -import`, disabled TLS checks); this section exists
to end that. Declare below what the platform already provides, and the skills derive
what a generated Dockerfile needs — usually: **no certificate steps at all**.

### 6.1 Platform declarations — what is already done for engineers

<!-- 🔧 CUSTOMIZE: answer each row Yes or No. These declarations drive agent
behavior — an unanswered row is treated as unknown and escalated, not guessed. -->

| # | Declaration | Yes/No |
|---|---|---|
| D1 | The mirrored images (§1) already trust the internal CA — baked in by the platform team (Custom Assembly or platform rebuild), present in the system bundle (`/etc/ssl/certs`) of build **and** runtime images | `EXAMPLE — REPLACE` |
| D2 | The JVM truststore (`cacerts`) in the mirrored `jdk`/`jre` images includes the internal CA (Java does not read the system bundle) | `EXAMPLE — REPLACE` |
| D3 | The endpoints in §1 and §4 (registry, artifact repositories) present certificates the build environment already trusts | `EXAMPLE — REPLACE` |
| D4 | A TLS-inspecting proxy re-signs build-time traffic, and its CA is covered by D1/D3 | `EXAMPLE — REPLACE` / `no proxy` |
| D5 | Runtime service-to-service trust is handled outside the image (service mesh, mounted trust bundles, cert-manager) | `EXAMPLE — REPLACE` |

**How the skills use this:** when D1–D3 are Yes, generated Dockerfiles contain **no
certificate handling**, and any cert steps found in the source Dockerfile are treated
as legacy — dropped from `Dockerfile.chainguard` and listed in the migration report as
removed. When a declaration is No or unanswered and the build/runtime would hit an
internal endpoint, use §6.2 or escalate per §11 — the durable fix is the platform team
baking the CA into the mirrored images, not another per-Dockerfile patch.

### 6.2 Approved interim pattern — only when the platform does not bake the CA

| Token | Value |
|---|---|
| `{{CA_BUNDLE_SOURCE}}` | `https://artifacts.example.com/pki/internal-ca-bundle.pem` <!-- EXAMPLE — REPLACE: the ONLY approved source for the internal CA bundle (artifact repo path or internal PKI endpoint). Public CA certificates only — never private keys. --> |

If a build stage must trust the internal CA and D1/D3 are No, fetch the bundle from
`{{CA_BUNDLE_SOURCE}}` (never an arbitrary URL) in the **build stage** and point the
tool at it — language-level trust settings beat rebuilding system bundles:

- **System-bundle consumers (Go, .NET, curl-style tools):** `SSL_CERT_FILE=<bundle>`.
- **Python:** `REQUESTS_CA_BUNDLE=<bundle>` / `PIP_CERT=<bundle>`.
- **Node:** `NODE_EXTRA_CA_CERTS=<bundle>`.
- **Java:** import into a copy of `cacerts` with `keytool -importcert` in the build
  stage; if the *runtime* needs it, ship that truststore and set
  `-Djavax.net.ssl.trustStore` — and file the gap with the platform team.

Every use of this pattern carries a marker comment so it can be cleaned up later:
`# TEMP(cert): internal CA per organization.md §6.2 — remove once baked into mirrored images`
and is listed in the migration report.

### 6.3 Hard rules

- Never disable TLS verification to get past a certificate error —
  `NODE_TLS_REJECT_UNAUTHORIZED=0`, `PIP_TRUSTED_HOST`, `strict-ssl=false`,
  `GIT_SSL_NO_VERIFY`, `GOFLAGS=-insecure`, `--insecure`/`-k`, disabled cert validation
  in code. Fix trust (this section) or escalate per §11.
- CA material comes only from `{{CA_BUNDLE_SOURCE}}` — never fetched from arbitrary
  URLs, pasted inline, or copied out of an old image.
- Public CA certificates only. Anything with a private key (client certs, keystores
  with keys) is a **secret** and follows §3 (mounted, never copied into layers).
- Do not add certificate steps the declarations make unnecessary — and strip the ones
  migration finds in source Dockerfiles, reporting each removal.

## 7. Ports

Chainguard runtime images run as a non-root user, UID/GID 65532. (The account's name
differs between images — `nonroot`, `node`, `java` — so Dockerfiles always refer to it
by number.) A non-root process cannot bind ports below 1024 on Kubernetes by default.

- **Default policy:** if the source exposes a privileged port (< 1024, e.g. 80/443),
  rewrite it to **8080** and record the original in a comment above the `EXPOSE` line.
  Remind the user to update Service/ingress `targetPort` and any port the application
  binds in its own config.
- Non-privileged ports are preserved exactly.
- <!-- 🔧 CUSTOMIZE: replace 8080 with your standard application port, or document the
  exception process (NET_BIND_SERVICE capability / ip_unprivileged_port_start sysctl)
  if your platform permits privileged ports. -->

## 8. Tags and digests

- Derive the image tag from the version the source Dockerfile used (e.g.
  `python:3.12-slim` → `python:3.12`; `eclipse-temurin:21-jre` → `jre:openjdk-21`), then
  **verify the tag exists in the mirror** per §2 (internal catalog docs, or
  `docker manifest inspect {{ORG_REGISTRY}}/<image>:<tag>`). The mirror is
  authoritative: it may sync only a subset of upstream tags, use different tag forms,
  or lag upstream — and not every image publishes every version or a `-dev` variant.
- Prefer **digest pinning** (`@sha256:...`) with automated updates (Renovate,
  Dependabot, or digestabot pointed at the internal registry) over mutable tags:
  reproducible builds that still inherit daily CVE patches. Pull-through caches
  preserve upstream digests; repositories that re-push images may not — pin the digest
  as it appears in **your** registry.
- <!-- 🔧 CUSTOMIZE: your pinning standard and update automation, e.g. "digest pinning
  is mandatory in production repos; Renovate is configured against Artifactory and PRs
  auto-merge on green CI." Also note your mirror's tag-sync behavior (all tags vs an
  approved subset) and refresh cadence, since a stale mirror means stale CVE patches. -->

## 9. Image labels

<!-- 🔧 CUSTOMIZE: your required OCI labels, or delete this block if you have none. -->

Every generated Dockerfile carries these labels in the **final stage**:

```dockerfile
LABEL org.opencontainers.image.authors="platform-team@example.com" \
      org.opencontainers.image.description="<service> on Chainguard <base>" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.base.name="{{ORG_REGISTRY}}/<runtime-image>:<tag>"
```

`EXAMPLE — REPLACE the authors address and adjust the required set to your standard.`

## 10. FIPS

<!-- 🔧 CUSTOMIZE: your organization's FIPS policy. The migration skills read §10.1,
§10.2 and §10.6; the chainguard-fips-review skill reads §10.1–§10.5. If FIPS does not
apply to your organization, write "not used" under §10.1, answer §10.6 (the crypto
check still has a mode), and leave the rest. -->

### 10.1 When FIPS applies

- **When FIPS is required:** `EXAMPLE — REPLACE` (e.g. "any service handling
  `<regulated data class>`", "services in the `<env>` environment").
- Chainguard publishes `-fips` variants of most images (e.g. `jre-fips`, `go-fips`,
  `dotnet-fips`). FIPS workloads must build on the `-fips` images the platform team has
  onboarded into the mirror (verify per §2) — never "add FIPS" to a standard image by
  installing crypto packages.
- If a required `-fips` image is not in the mirror, emit a `MISSING:` line (§11).
- A FIPS image proves the validated module is present, not that the application uses
  only that module. After migrating a workload that is in scope, run the
  `chainguard-fips-review` skill if it is installed.

### 10.2 Accepted modules and versions

| Decision | Value |
|---|---|
| Standard required | `EXAMPLE — REPLACE` (e.g. "FIPS 140-3; historical 140-2 modules not accepted") |
| Module certificates accepted | `EXAMPLE — REPLACE` (e.g. "any module listed as active on Chainguard's FIPS commitment page", or the explicit list of CMVP certificate numbers your compliance team has approved) |
| Go FIPS toolchain | `EXAMPLE — REPLACE` (e.g. "`go-fips`, OpenSSL-backed, runtime on `glibc-openssl-fips`", or the Go-native FIPS toolchain image your catalog carries) |
| Newer OpenSSL FIPS provider by opt-in | `EXAMPLE — REPLACE` (e.g. "image default only", or "teams may opt in where the image carries the matching `-optin` indicator") |
| Modules still in process at NIST (`NIST-MIP-` indicators) | `EXAMPLE — REPLACE` (e.g. "not accepted in production") |
| Host kernel in FIPS mode | `EXAMPLE — REPLACE` (e.g. "not required — images are kernel-independent", or "required for `<workload class>`") |

### 10.3 Algorithm and protocol policy

- **MD5 and SHA-1 digests for non-security use** (checksums, cache keys, ETags, file
  formats): `EXAMPLE — REPLACE` (e.g. "tolerated when the review report documents the
  use as non-security", or "not tolerated — replace with SHA-256 or a
  non-cryptographic hash").
- **Password storage:** `EXAMPLE — REPLACE` (e.g. "PBKDF2 only", or "bcrypt / Argon2
  accepted for user passwords with compliance sign-off").
- **Minimum TLS:** `EXAMPLE — REPLACE` (e.g. "TLS 1.2 with Extended Master Secret; TLS
  1.3 preferred").
- **Peers that cannot meet the TLS floor:** `EXAMPLE — REPLACE` (name the process —
  upgrade plan, or exception under §10.5).
- <!-- 🔧 CUSTOMIZE: anything stricter than the module's defaults, e.g. "no SHA-1
  anywhere", minimum RSA size, approved curves. -->

### 10.4 Evidence

- **What a FIPS review attaches:** `EXAMPLE — REPLACE` (e.g. "image digest and its
  `NIST-` indicators; module self-test output; the review report; open findings with
  owners").
- **Where it is filed:** `EXAMPLE — REPLACE` (e.g. the GRC system, a ticket type, a
  repository path).

### 10.5 Exceptions and sign-off

- **Who decides** findings marked `decision`, **who approves** an exception, and how
  it is recorded: `EXAMPLE — REPLACE`.

The skills never grant an exception and never declare a service compliant: they report
findings and point here.

### 10.6 Crypto check in every migration

<!-- 🔧 CUSTOMIZE: decide whether weak cryptography found while migrating a service
stops the migration or is only reported. This applies to every migration, whether or
not the workload is in FIPS scope (§10.1). -->

| Token | Value |
|---|---|
| `{{FIPS_CHECK_MODE}}` | `info` <!-- EXAMPLE — REPLACE with `mandatory`, `info`, or `not used` --> |

Every `chainguard-<language>-migration` skill carries a short list of weak-crypto
patterns for its language: broken digests and ciphers, short keys, predictable random
numbers used for secrets, and TLS verification switched off. During a migration the
skill searches the service for them and reports each confirmed hit as a `FIPS:` line,
in the same format the full review uses. This setting decides what happens next:

| Mode | What the migration skills do |
|---|---|
| `mandatory` | Run the check on every migration. A migration with an open `blocker` finding is reported as **not complete** until the finding is fixed in a change of its own, or the user confirms it was accepted under §10.5 |
| `info` | Run the check on every migration and list the findings for information. Nothing is held up |
| `not used` | Do not run the check during migrations |

- The check is read-only. The skills report weak cryptography; they never rewrite it.
- It is a quick check, not a FIPS review. A workload §10.1 puts in scope still needs
  the full `chainguard-fips-review` — dependencies that bypass the validated module,
  keystores, protocol settings, evidence — whatever this setting says.
- This setting does not change the `chainguard-fips-review` skill itself, which runs in
  full whenever it is asked.

## 11. Escalation

| Token | Value |
|---|---|
| `{{PLATFORM_CONTACT}}` | `#platform-team` <!-- EXAMPLE — REPLACE: Slack channel, email, or ticket queue for the team that owns the Chainguard mirror and the relationship with Chainguard (onboarding new images, tags, Custom Assembly changes) --> |

When a migration needs an image, tag, `-dev` variant, artifact repository, or FIPS path
that this file, the internal catalog docs, or the mirror does not provide, the agent
reports it in this exact format so requests can be aggregated — engineers cannot
onboard images themselves:

```text
MISSING: <image, tag, or repository> needed for <reason>
```

Do not invent names, guess URLs, or substitute unapproved images. Flag it, leave a
clearly marked `TODO` in the output if partial progress is still useful, and direct the
user to `{{PLATFORM_CONTACT}}`.

A dependency that the repositories refuse to serve is a different request with its own
format, `BLOCKED:`, defined in §13.5.

## 12. Local developer loop — verifying a migration

A migration is not done when `Dockerfile.chainguard` is written — it is done when the
image **builds, starts, and serves**. This section defines what engineers can do on
their machines and the standard verify loop the skills run (or hand to the engineer).

<!-- 🔧 CUSTOMIZE: state what is actually possible on developer workstations. -->

- **Container tooling on workstations:** `EXAMPLE — REPLACE` (e.g. Docker Desktop,
  Rancher Desktop, podman; BuildKit available for §3.2 secret mounts).
- **Reachability from workstations:** `EXAMPLE — REPLACE` (e.g. the mirror (§1) and the
  artifact repositories (§4) are reachable on VPN; registry login per §3.1).
- **Org-standard run helper, if any:** `EXAMPLE — REPLACE` (e.g. "use `make verify`",
  a shared compose file, or "plain docker commands below").
- **If workstations cannot build or pull:** `EXAMPLE — REPLACE` (name the alternative,
  e.g. "push a branch; the `container-verify` CI job builds and smoke-tests" — the
  skills then report verification as *delegated to CI*, not skipped).

### The loop

1. **Build** (add `--secret` flags per §3.2 when the repositories require auth):

   ```bash
   docker build -f Dockerfile.chainguard -t <app>:cg-verify .
   ```

2. **Run**, publishing the port the Dockerfile exposes (§7):

   ```bash
   docker run --rm -d --name cg-verify -p 8080:8080 <app>:cg-verify
   ```

3. **Smoke-test from the host.** The runtime image has no shell, so testing happens
   from outside the container — `docker exec ... sh` or in-container `curl` failing is
   **expected**, not a defect:

   ```bash
   curl -fsS http://localhost:8080/<health-or-root-path>
   docker logs cg-verify        # app logs must stream to stdout/stderr
   ```

4. **Confirm the runtime posture**, then clean up:

   ```bash
   docker image inspect <app>:cg-verify | grep '"User"'   # expect 65532
   docker stop cg-verify
   ```

### What "verified" means

- The build completes using only the endpoints in §4 — no fallback to public sources.
- The container starts, stays up, and answers on the (possibly rewritten §7) port.
- Logs arrive via `docker logs` — stdout/stderr, not file-only logging you can't reach
  without a shell.
- The final image runs as UID 65532, set by number.
- Debugging urges aside: the fix for "I can't shell in" is host-side testing or an
  ephemeral debug container at the platform's discretion — never switching the runtime
  stage to a `-dev` image.

Agent rule: after writing `Dockerfile.chainguard`, run this loop when the environment
permits it (and the user agrees), reporting each step's outcome; otherwise report
which steps were skipped or delegated and why. Every generated Dockerfile ends with
the "verify locally" comment block so engineers can rerun the loop by hand.

## 13. Chainguard Libraries

<!-- 🔧 CUSTOMIZE: this section drives the chainguard-libraries-* skills. If your
organization does not use Chainguard Libraries, write "not adopted" in every row of
§13.1 and leave the rest. -->

Chainguard Libraries are language dependencies that Chainguard rebuilds from source —
Java, JavaScript, and Python, with Go and .NET in beta — served behind a malware block
list and, where the organization enables it, a protected fallback to the public
registry with a cooldown on newly published versions. Engineers consume them the way
they consume everything else in §4: through the organization's artifact repositories.

### 13.1 Adoption status

| Ecosystem | Status |
|---|---|
| JavaScript (npm, pnpm, Yarn, Bun) | `EXAMPLE — REPLACE` (`adopted`, `pilot: <teams or repositories>`, or `not adopted`) |
| Python (pip, uv, Poetry, PDM, Pipenv) | `EXAMPLE — REPLACE` |
| Java (Maven, Gradle) | `EXAMPLE — REPLACE` |
| .NET (NuGet) — beta | `EXAMPLE — REPLACE` |
| Go modules — beta | `EXAMPLE — REPLACE` |

- **Where public packages come from:** `EXAMPLE — REPLACE` — one of the two below. The
  repository itself is named in §13.3.
  - `Chainguard only` — Chainguard Libraries is the repository's only source of public
    packages (a package Chainguard has not built arrives through Chainguard's
    protected upstream fallback, or not at all). A version Chainguard withholds is
    refused and is missing from version listings.
  - `Chainguard first, our own public remote behind it` — a version Chainguard
    withholds can still be served from the organization's own remote of the public
    registry, without Chainguard's malware and cooldown checks. Version listings then
    include withheld versions, and a lookup is the only way to tell.
- **Cooldown on newly published versions:** `EXAMPLE — REPLACE` (e.g. "7 days", or
  "none") — so a refused install of a brand-new version is recognised as expected.

### 13.2 Access model — what engineers can run

The Libraries skills never assume an engineer can reach Chainguard. Answer each row;
the skills do only what these answers allow and hand the rest to
`{{PLATFORM_CONTACT}}`.

| # | Declaration | Answer |
|---|---|---|
| L1 | `chainctl` is available to engineers, and where it is installed from | `EXAMPLE — REPLACE` (e.g. "yes — the internal `chainctl` package from `<repository>`", "in the CI image only", "no") |
| L2 | Engineers hold a Chainguard identity that may run Libraries commands, and with which role | `EXAMPLE — REPLACE` (e.g. "yes — SSO sign-in, with `<role>`", "no — platform team only") |
| L3 | Workstations and CI can reach Chainguard directly (`libraries.cgr.dev` and the storage host Chainguard's network-requirements page lists beside it, `console-api.enforce.dev`, `issuer.enforce.dev`, `tuf-repo-cdn.sigstore.dev`) | `EXAMPLE — REPLACE` (e.g. "no — only the repositories in §4", "CI runners only") |
| L4 | Who may look up blocked packages and the malware block list | `EXAMPLE — REPLACE` (e.g. "engineers, with `chainctl`", "the `<name>` CI job", "platform team only") |
| L5 | Who may request a policy waiver, and who approves one | `EXAMPLE — REPLACE` (e.g. "engineers request, security approves", "platform team only, by ticket") |

| Token | Value |
|---|---|
| `{{CHAINGUARD_ORG}}` | `example.com` <!-- EXAMPLE — REPLACE, or "not used": the Chainguard organization name engineers pass as `--parent` when L2 is yes --> |

What each answer unlocks:

- **L1 alone** — updating lockfile hashes (§13.3). With `--registry-url` the command
  talks only to the internal repository and needs no Chainguard sign-in. Checking
  NuGet packages and NuGet lockfiles also works: that check reads the package's own
  signature.
- **L1, L2 and L3** — verification for Java, JavaScript, and Python (§13.4), blocked
  package and malware lookups, and waiver requests (§13.5).
- **None of them** — the skills still diagnose from lockfiles and installer output, and
  write the `BLOCKED:` lines the platform team needs.

For L2, check the role against the commands you expect engineers to run: every
`chainctl` command's `--help` ends with the capabilities it requires. Verification
needs a Libraries pull permission for the ecosystem (or the Owner role); the lookup
and waiver commands each list their own.

### 13.3 Lockfile hashes — `chainctl libraries update-hashes`

Chainguard's builds have different checksums from the public registry's, so a lockfile
written against the public registry fails its integrity check once the repository
serves Chainguard's build. `update-hashes` rewrites the lockfile's hashes and source
URLs to match what a repository serves, without re-resolving versions. It covers
JavaScript and Python lockfiles.

| Token | Value |
|---|---|
| `{{LIBRARIES_HASH_MODE}}` | `append` <!-- EXAMPLE — REPLACE with `append` or `replace` (see below) --> |
| `{{LIBRARIES_JS_URL}}` | `https://artifacts.example.com/npm` <!-- EXAMPLE — REPLACE, or "not used": the repository a JavaScript project on Chainguard Libraries installs from. `update-hashes` reads its hashes from this same URL. Normally identical to `{{NPM_REGISTRY_URL}}`. Artifactory form: https://<host>/artifactory/api/npm/<repo>/ ; Nexus form: https://<host>/repository/<repo>/ --> |
| `{{LIBRARIES_PYTHON_URL}}` | `https://artifacts.example.com/pypi/simple` <!-- EXAMPLE — REPLACE, or "not used": the simple-index URL a Python project on Chainguard Libraries installs from, and the one `update-hashes` reads. Normally identical to `{{PYPI_INDEX_URL}}`. Artifactory form: https://<host>/artifactory/api/pypi/<repo>/simple --> |

One URL per ecosystem serves both purposes on purpose: hashes taken from one
repository and installs made from another do not match. Where this URL differs from
the §4 one, a project being moved onto Chainguard Libraries uses this one.

<!-- 🔧 CUSTOMIZE: if the mode differs by ecosystem or by stage of the rollout, say so
here in a sentence (e.g. "Python: replace. JavaScript: append until <date>."). Where
this text and the token disagree for an ecosystem, the text wins. -->

The two modes:

- **`append`** — the hash the repository serves is added beside the one already in the
  lockfile. An install succeeds with either artifact, so nothing breaks while caches,
  pipelines, and teams move over: the transition mode. It does not show where an
  install came from — `chainctl libraries verify` reports such entries as *attested but
  not bound* when they resolve through an internal repository.
- **`replace`** — one hash per entry. An install succeeds only with the artifact the
  repository serves; an environment still handing out the old artifact (a stale proxy
  cache, a second repository) fails with an integrity error. The enforcement mode: use
  it once every environment that installs the project is served by the repositories
  in §4.

Lockfile formats that hold a single hash per file (`uv.lock`, `pdm.lock`,
`pylock.toml`) are always replaced, whatever the mode says.

- **Credential `update-hashes` uses for the repository:** `EXAMPLE — REPLACE` — one
  of: "none needed — pass `--no-auth`"; "the engineer's repository credential in
  `CHAINCTL_REGISTRY_USERNAME` and `CHAINCTL_REGISTRY_PASSWORD`, obtained from
  `<where>`"; or "a `.netrc` entry for the repository host". Chainguard credentials
  are never sent to an internal repository, and a repository credential is never
  passed on the command line.
- **The organization's own JavaScript packages, when the repository above does not
  hold them:** `EXAMPLE — REPLACE` (e.g. "it holds them — nothing to do", or "pass
  `--fallback-registry-url <URL of the repository that holds only our own
  packages>`"). That option is never a public registry or a remote of one, and never
  the answer for a public package the repository does not serve: that package may be
  withheld (§13.5).
- **npm scopes:** `EXAMPLE — REPLACE` (e.g. "`@ourco` is private and stays on its own
  registry" — scopes that `.npmrc` routes elsewhere are left alone unless listed here
  as ones to reroute).
- **When a package manager rejects the appended two-hash form:** `EXAMPLE — REPLACE`
  (e.g. "that lockfile may use `replace`", or "stop and ask `{{PLATFORM_CONTACT}}`").
- **How the change lands:** `EXAMPLE — REPLACE` (e.g. "a pull request of its own,
  containing only the lockfile", plus the checks that must pass).

### 13.4 Verification — `chainctl libraries verify`

`verify` reports how many of a project's dependencies Chainguard built from source. It
is a report, not a pass/fail: its exit status does not reflect the count.

- **Where it runs:** `EXAMPLE — REPLACE` (e.g. "on workstations", "in the `<name>` CI
  job — engineers read its report", "platform team only").
- **What the organization expects from it:** `EXAMPLE — REPLACE` (e.g. "coverage
  recorded on each release", "trend reported monthly; no threshold").
- **Evidence kept, and where:** `EXAMPLE — REPLACE` (e.g. "the JSON report as a build
  artifact", "attestations and SBOMs saved with `--output-attestations` to `<path>`").

### 13.5 Blocked packages, malware lookups, and exceptions

A package version can be withheld because it is inside the cooldown, is on the malware
block list, has a malware scan still pending, or is denied by another policy. The
installer usually just says the version was not found.

- **Lookup path:** per L4 in §13.2.
- **Exception process:** `EXAMPLE — REPLACE` (who requests per L5, what justification
  and ticket are required, the longest duration granted).
- **A blocked version found already in a lockfile, an install, or an image is reported
  to:** `EXAMPLE — REPLACE` (the security contact or incident process).

When a build needs something the repositories refuse or do not have, the agent reports
it in this exact format so requests can be aggregated:

```text
BLOCKED: <ecosystem> <package>@<version> — <cause> — <what the build needs>
```

`<ecosystem>` is `javascript`, `python`, `java`, `dotnet`, or `go`. `<cause>` is one
of:

| Cause | Use it when |
|---|---|
| `cooldown` | A lookup shows the version is inside the cooldown. Add the date it ends |
| `malware` | A lookup, or the installer's own message, shows the version is on the malware block list |
| `scan-pending` | A lookup shows the malware scan has not finished |
| `policy` | A lookup shows another policy denies it |
| `not-available` | A lookup shows the version is not withheld, and the repository still does not serve it |
| `unknown` | No lookup was possible or permitted. A "not found" on its own is always `unknown` |

Rules:

- A block is never worked around by pointing a build, a lockfile, or a package manager
  at another registry, by copying the package in by hand, or by switching integrity
  checking off.
- A version on the malware block list is not a candidate for an exception. Choose
  another version and tell `{{PLATFORM_CONTACT}}` what asked for it.
- The skills never approve, create, or extend an override. Where L5 lets engineers
  request a waiver, the skill prepares the request and the user decides whether to
  send it.
