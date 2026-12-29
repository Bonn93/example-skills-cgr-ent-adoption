---
name: chainguard-dotnet-migration
description: 'Migrate a .NET / C# project or Dockerfile (ASP.NET Core, console/worker services, Blazor) to Chainguard Containers: multi-stage, minimal distroless runtime, non-root, pulled from the organization''s Chainguard registry, with NuGet packages resolved through the organization''s feed. Use when a user asks to migrate/convert/harden a .NET project or Dockerfile to Chainguard, move off mcr.microsoft.com/dotnet base images (sdk, aspnet, runtime), make a .NET container distroless or non-root, or says "migrate this project to Chainguard" in a .NET repository. Also creates a Dockerfile.chainguard for .NET projects that have no Dockerfile yet. Always writes a new Dockerfile.chainguard and never edits the original.'
argument-hint: 'path to the Dockerfile or project to migrate (optional)'
---

# Chainguard .NET Migration

Convert a .NET project or Dockerfile that uses public base images
(`mcr.microsoft.com/dotnet/sdk`, `mcr.microsoft.com/dotnet/aspnet`,
`mcr.microsoft.com/dotnet/runtime`, `ubuntu`, `alpine`, etc.) into a **Chainguard
Containers** build: **multi-stage**, **minimal distroless runtime**, **non-root**,
pulling every image from the organization's Chainguard registry and resolving every
NuGet package through the organization's feed.

## Organization configuration — read first

Locate the organization configuration file **before generating anything** — check, in
order:

1. `.chainguard/organization.md` at the root of the repository/workspace you are
   working in (recommended: one shared copy per repo, read by every installed skill),
2. `~/.chainguard/organization.md` (personal/user-level installs),
3. `references/organization.md` inside this skill's directory (self-contained bundle).

Use the first file found. It defines every `{{TOKEN}}` used below (registry, NuGet feed, catalog
location) and the organization's policies for authentication, network, certificates,
ports, tags/digests, labels, FIPS, and escalation. If no file is found, or any value this skill
needs (organization.md lists the sections each skill reads) is still marked
`EXAMPLE — REPLACE`, stop and tell the user the skill is not yet configured for
their organization — never generate from example values.

## When to use

- "Migrate / convert / harden this project (or Dockerfile) to Chainguard."
- "Move this image off MCR / Docker Hub to our Chainguard registry."
- "Make this .NET container distroless / non-root / near-zero-CVE."
- "Create a Chainguard Dockerfile for this .NET service."

## Guardrails — always apply

1. **Never modify the original Dockerfile.** Write the result to a **new file named
   `Dockerfile.chainguard`** next to the source Dockerfile (or at the project root when
   creating from scratch). If that file already exists, append a numeric suffix
   (`Dockerfile.chainguard.2`).
2. **Registry is fixed.** Every `FROM` line pulls from `{{ORG_REGISTRY}}/...` per
   organization.md §1. Never pull from MCR, Docker Hub, `cgr.dev` (in any form), or any
   other registry.
3. **Never invent an image name or tag.** Use only images verified against the
   organization's internal catalog docs or mirror per organization.md §2, including any
   name overrides recorded there. Anything missing → `MISSING:` line per organization.md §11.
4. **NuGet packages resolve through the organization's feed** (`{{NUGET_FEED_URL}}`;
   see organization.md §4). No direct calls to nuget.org during the build.
5. **Always multi-stage:** the `dotnet-sdk:<tag>-dev` image for the build stage (has a
   shell and the SDK), a minimal runtime image (`dotnet-runtime` or `aspnet-runtime`)
   for the final stage (no shell, no package manager, no SDK).
6. **The `-dev` build image runs as non-root (UID 65532) by default.** Restores and
   publishes under `WORKDIR` usually just work; add `USER root` at the top of the
   **build stage only** if it runs `apk add` or writes outside `WORKDIR`. Nothing from
   the build stage's user carries over. `COPY` always writes files as root, so give a
   build-stage `COPY` `--chown=65532:65532` when the build must modify what it copied.
7. **Never `USER root` in the final stage.** The runtime runs as UID/GID 65532: write
   `USER 65532`, never a user name. The account behind that UID is named differently
   from image to image (`nonroot`, `node`, `java`), and a name the image does not have
   still builds, then fails when the container starts (`unable to find user`).
8. **No `RUN`, package installs, `chmod`, `curl`, or shell steps in the final stage.**
   All restore/publish/prepare work happens in the build stage.
9. **Ports follow organization.md §7.** Default: privileged ports (< 1024) are rewritten
   to 8080 with the original recorded in a comment above `EXPOSE`; remind the user to
   update Service/ingress `targetPort`. Non-privileged ports are preserved. Note:
   Chainguard's `aspnet-runtime` already defaults to `ASPNETCORE_HTTP_PORTS=8080`, so
   most web apps need no extra URL configuration — setting `ASPNETCORE_URLS` on top
   works but logs an override warning.
10. **Copy artifacts with ownership:** `COPY --chown=65532:65532 --from=build ...`.
11. **`HEALTHCHECK` never survives migration.** The runtime image has no shell or curl;
    remove the instruction and recommend Kubernetes liveness/readiness HTTP probes.
12. **Apply the organization's label, tag/digest, certificate, and network policies**
    (organization.md §5, §6, §8, §9).
13. **FIPS:** if the workload matches the FIPS policy in organization.md §10, use the
    `-fips` .NET images from the mirror (e.g. `dotnet-runtime-fips`,
    `aspnet-runtime-fips`; verify per organization.md §2), or emit a `MISSING:` line if
    absent.
14. **No egress.** Nothing in `Dockerfile.chainguard`, or in a script it runs, reaches a
    host outside the organization. The only hosts a build may use are the registry
    (organization.md §1), the artifact repositories (§4), and any host §5 names as
    allowed. A step in the source Dockerfile that downloads from anywhere else —
    `curl`, `wget`, `ADD <url>`, `git clone`, an installer piped into a shell, a
    package installed from a URL — is **never carried over**, with or without TLS
    verification. Replace it with the internal source organization.md defines. Where
    there is none, leave the step out, mark the place with a comment, and emit a
    `MISSING:` line (organization.md §11). Never add a download of your own.

## Procedure

1. **Locate the source.** Use the path the user provided, or search the workspace for
   `Dockerfile*` (also check `docker-compose*.yml` and CI pipelines for Dockerfile
   paths). If multiple Dockerfiles exist, list them and confirm which to migrate. If the
   project has **no Dockerfile**, determine the target framework and entry assembly
   from the `.csproj`/`.sln` and create `Dockerfile.chainguard` from scratch using the
   template below.
2. **Read and analyze.** Identify: .NET version (`TargetFramework`, `FROM` tags), app
   type (ASP.NET web/API vs console/worker), every base image and tag, build vs.
   runtime steps, OS package installs, `USER`, `EXPOSE` ports, `ASPNETCORE_URLS`/
   `ASPNETCORE_HTTP_PORTS`, `HEALTHCHECK`, `ENTRYPOINT`/`CMD`, use of
   fonts/`System.Drawing`/globalization (ICU), and any runtime shell-outs.
3. **Map the base images** using the table below, applying any catalog name overrides.
4. **Wire package resolution** to `{{NUGET_FEED_URL}}` (snippet below).
5. **Generate `Dockerfile.chainguard`:** restore + publish in the `-dev` stage, only
   the publish output crossing into the minimal runtime stage, `USER 65532`, ports
   per rule 9, `COPY --chown`, labels per organization.md §9.
6. **Verify.** Confirm every image and tag exists per organization.md §2 (internal
   catalog docs, or `docker manifest inspect` against the mirror). Then run the local
   developer loop per organization.md §12 when the environment permits: **build** the
   image, **run** the container, and **smoke-test** the application from the host on
   its port. Report each step's outcome; if a step cannot run locally, report it as
   skipped or delegated (e.g. to CI) per §12 — never silently.
7. **Crypto check** (section below), in the mode organization.md §10.6 sets.
8. **Report** (format below).

## Image selection

Default Chainguard image names. Availability is defined by the organization's internal
catalog docs and mirror — verify per organization.md §2 (internal docs at `{{CATALOG}}`
first, then `docker manifest inspect` against the registry) and apply any §2 name
overrides. Per-image usage documentation is public at <https://images.chainguard.dev/> —
useful for how an image behaves, never proof the organization mirrors it. All names are
relative to `{{ORG_REGISTRY}}/`.

| Original (public) | Build stage (`-dev`) | Runtime stage |
|---|---|---|
| `mcr.microsoft.com/dotnet/sdk:<v>` | `dotnet-sdk:<major>-dev` | — |
| `mcr.microsoft.com/dotnet/aspnet:<v>` | `dotnet-sdk:<major>-dev` | `aspnet-runtime:<major>` |
| `mcr.microsoft.com/dotnet/runtime:<v>` | `dotnet-sdk:<major>-dev` | `dotnet-runtime:<major>` |
| FIPS-required workload | `dotnet-sdk-fips:<major>-dev` | `aspnet-runtime-fips:<major>` / `dotnet-runtime-fips:<major>` |

- Use `aspnet-runtime` for web/API apps and `dotnet-runtime` for console/worker apps.
- `dotnet-aspnet` does not exist as a Chainguard name — the web runtime is
  `aspnet-runtime`.
- For self-contained/AOT single-binary publishes, the runtime can be a smaller base
  (`static`/`glibc-dynamic`) if your catalog carries it — verify before using.
- `<major>` is the .NET major version (e.g. `aspnet:8.0` → `aspnet-runtime:8`).
  **Verify what your catalog actually publishes** and follow the tag/digest policy in
  organization.md §8. Note: Chainguard `dotnet-sdk` tags track the `1xx` SDK feature
  band (e.g. `9.0.109`), not other bands.

## Package resolution

Ship a `NuGet.config` next to the solution and copy it in before restoring:

```xml
<configuration>
  <packageSources>
    <clear />
    <add key="org-feed" value="{{NUGET_FEED_URL}}" />
  </packageSources>
</configuration>
```

Feed authentication follows organization.md §3: a `NuGet.config` with
`packageSourceCredentials` enters the build via a BuildKit secret mount (§3.2) — the
credential-free `NuGet.config` above may be copied, a credential-bearing one never. No
API keys in the Dockerfile, committed `NuGet.config`, or build args, and never disable
TLS validation (see organization.md §6).

## Rules specific to .NET

- Do `dotnet restore` and `dotnet publish -c Release` in the `-dev` build stage; only
  the publish output crosses into the runtime stage.
- Framework-dependent publish (`--self-contained false`) is the default; the runtime
  image supplies the framework.
- If the app uses fonts or `System.Drawing`, the minimal runtime lacks font packages —
  check the internal catalog (organization.md §2) for a fonts variant or a Custom Assembly image that adds them;
  otherwise emit `MISSING: fonts-enabled aspnet-runtime needed for System.Drawing`.
- Globalization: minimal images may run invariant-culture by default; if the app needs
  full ICU, verify the runtime image includes it or flag it.
- Writable paths are limited to `/tmp` or an explicit volume — relevant for data
  protection keys (`ASPNETCORE` key ring) and temp file usage; persist keys outside the
  container in production.

## Target template (ASP.NET Core web app)

```dockerfile
ARG APP_VERSION=1.0.0

# --- Build stage: -dev image has the shell + SDK tooling ---
FROM {{ORG_REGISTRY}}/dotnet-sdk:8-dev AS build
# USER root  # uncomment only if this stage runs `apk add` or writes outside WORKDIR
WORKDIR /src
COPY NuGet.config .
COPY *.csproj .
RUN dotnet restore
COPY . .
RUN dotnet publish -c Release --self-contained false -o /src/publish --no-restore

# --- Runtime stage: minimal ASP.NET runtime, no shell, non-root ---
FROM {{ORG_REGISTRY}}/aspnet-runtime:8
ARG APP_VERSION
# LABEL block per organization.md §9
WORKDIR /app
USER 65532
COPY --chown=65532:65532 --from=build /src/publish .
# Original image used port 80; a non-root process cannot bind ports <1024 on Kubernetes.
# aspnet-runtime already defaults to ASPNETCORE_HTTP_PORTS=8080.
EXPOSE 8080
ENTRYPOINT ["dotnet", "MyApi.dll"]

# --- Verify locally (organization.md §12) ---
# docker build -f Dockerfile.chainguard -t <app>:cg-verify .
# docker run --rm -d --name cg-verify -p 8080:8080 <app>:cg-verify
# curl -fsS http://localhost:8080/<health-path> && docker logs cg-verify   # no shell inside; test from the host
```

Replace `MyApi.dll` with the actual entry assembly and `8` with the project's .NET
major version. For console/worker apps, swap the runtime `FROM` to
`dotnet-runtime:<major>` (no port/URL concerns).

## Crypto check — every migration

organization.md §10.6 sets `{{FIPS_CHECK_MODE}}`. Unless it is `not used`, search the
service for weak cryptography before writing the report — on every migration, whether
or not the workload is in FIPS scope. The check is read-only: report what you find,
and never rewrite cryptographic code as part of a migration.

Search the source, the Dockerfiles, entrypoint scripts, and CI files with the patterns
below. They are extended regular expressions for `grep -rnE` or `rg`; inside the table
an alternation bar is written `\|` — type it as a plain `|`. A match is a lead, not a
finding: read the code first, and leave out vendored and generated files.

| ID | Look for | Why it matters |
|---|---|---|
| `ALG-NET-01` | `\b(MD5\|SHA1)\.(Create\|HashData)\(`; `new (MD5\|SHA1)(CryptoServiceProvider\|Managed)` | Weak digests. Broken for signatures, MACs, and passwords; a plain checksum or cache key is a `decision` |
| `ALG-NET-02` | `\b(DES\|TripleDES\|RC2\|DSA)\.Create\(`; `HMACMD5`; `PasswordDeriveBytes` | Broken ciphers, a MAC over MD5, and a legacy key derivation |
| `ALG-NET-03` | `RSA\.Create\((512\|1024)\)` | RSA keys shorter than 2048 bits |
| `RNG-NET-01` | `new Random\(`; `Random\.Shared` | A predictable generator. A finding only when it produces a secret — use `RandomNumberGenerator` |
| `TLS-NET-01` | `SslProtocols\.(Ssl2\|Ssl3\|Tls\b\|Tls11)`; `ServerCertificateCustomValidationCallback` | TLS below 1.2, or a custom certificate check that may accept anything |
| `TLS-ANY-03` | `DangerousAcceptAnyServerCertificateValidator`; `curl (.* )?-[a-zA-Z]*k\b`; `curl .*--insecure\b` | Certificate verification switched off in code, or in a Dockerfile, script, or CI step |

Report each confirmed hit as one line, in the format the full FIPS review uses:

```text
FIPS: <severity> <RULE-ID> <file>:<line> — <what was found> — <what to do>
```

`<severity>` is `blocker` when a security function is affected: a signature, a MAC, a
password hash, a key derivation, encryption, a secret drawn from a predictable
generator, or certificate verification switched off. It is `decision` when a weak
digest is only a checksum, cache key, or ETag — the organization decides whether that
is acceptable. It is `gap` when the purpose cannot be told from the code.

| `{{FIPS_CHECK_MODE}}` | What to do with the findings |
|---|---|
| `mandatory` | Put them at the top of the report. While a `blocker` is open, report the migration as **not complete**: it is fixed in a change of its own, or the user confirms it was accepted under organization.md §10.5 |
| `info` | List them under "Crypto check (for information)". They do not hold up the migration |
| `not used` | Skip the check, and say in the report that it is switched off |

This is a quick check of the service's own code. Dependencies that bring their own
cryptography, keystores, and protocol settings belong to the `chainguard-fips-review`
skill: run it, if it is installed, for any workload organization.md §10.1 puts in
FIPS scope.

## QC checks

- [ ] Original Dockerfile untouched; output written to `Dockerfile.chainguard`.
- [ ] All `FROM` lines pull from `{{ORG_REGISTRY}}/...`.
- [ ] NuGet resolves only via `{{NUGET_FEED_URL}}`.
- [ ] Multi-stage: `dotnet-sdk:<major>-dev` build stage + minimal runtime stage.
- [ ] Correct runtime image: `aspnet-runtime` (web) vs `dotnet-runtime`
      (console/worker).
- [ ] `USER root` in the build stage only where actually needed; final stage is
      `USER 65532` with no `RUN` steps.
- [ ] Ports handled per organization.md §7; `ASPNETCORE_HTTP_PORTS` default noted.
- [ ] Artifacts copied with `--chown=65532:65532`.
- [ ] Labels per organization.md §9; tags/digests per §8; certificates per §6.
- [ ] No credentials in any stage: authenticated fetches use BuildKit secret mounts
      per organization.md §3; build args carry no secrets.
- [ ] `HEALTHCHECK` removed; Kubernetes probes recommended instead.
- [ ] Fonts/`System.Drawing`/ICU needs identified and resolved or flagged.
- [ ] Writable paths limited to `/tmp` or an explicit volume.
- [ ] Every image and tag verified per organization.md §2 (internal catalog docs / mirror).
- [ ] Local developer loop per organization.md §12: image built, container started,
      app smoke-tested from the host — or each unrun step reported as skipped/delegated.
- [ ] Generated Dockerfile ends with the "verify locally" comment block.
- [ ] Missing images/repos reported as `MISSING: <name> needed for <reason>`.
- [ ] No egress: no `curl`, `wget`, `ADD <url>`, `git clone` or install from a URL in
      `Dockerfile.chainguard` reaches a host outside organization.md §1, §4 and §5;
      each such step found in the source is replaced or reported as `MISSING:`.
- [ ] Crypto check run in the mode organization.md §10.6 sets: findings reported as
      `FIPS:` lines, and in `mandatory` mode the migration not reported complete
      while a `blocker` is open — or the check reported as switched off.

## Report format

After writing the file, summarize:

1. **Base-image mappings** (original → Chainguard, with tags).
2. **Breaking changes** the team must act on: runtime shell-outs (`Process.Start` of OS
   utilities) that will fail without a shell, removed `HEALTHCHECK`, rewritten ports
   (update Service/ingress `targetPort`), fonts/ICU gaps, and anything needing a human
   decision.
3. **Follow-ups outside the Dockerfile:** references to the old image in
   `docker-compose*.yml`, CI pipelines, and Kubernetes manifests (flag them; don't edit
   unless asked).
4. **`MISSING:` lines** for the platform team (`{{PLATFORM_CONTACT}}`).
5. **Crypto check** (organization.md §10.6): the mode, the `FIPS:` lines
   found, and in `mandatory` mode whether an open `blocker` leaves the migration
   incomplete.
6. **Outside downloads:** each step in the source build that reached a host outside
   the organization, and for each one the internal source that replaced it or the
   `MISSING:` line raised.
