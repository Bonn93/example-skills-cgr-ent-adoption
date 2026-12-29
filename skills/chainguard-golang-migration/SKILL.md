---
name: chainguard-golang-migration
description: 'Migrate a Go project or Dockerfile to Chainguard Containers: multi-stage, static or glibc-dynamic minimal runtime, non-root, pulled from the organization''s Chainguard registry, with modules resolved through the organization''s Go module proxy. Use when a user asks to migrate/convert/harden a Go project or Dockerfile to Chainguard, move off golang/alpine/ubuntu/debian/scratch/distroless base images, make a Go container distroless or non-root, choose between static and glibc-dynamic runtime bases, or says "migrate this project to Chainguard" in a Go repository. Also creates a Dockerfile.chainguard for Go projects that have no Dockerfile yet. Always writes a new Dockerfile.chainguard and never edits the original.'
argument-hint: 'path to the Dockerfile or project to migrate (optional)'
---

# Chainguard Go Migration

Convert a Go project or Dockerfile that uses public base images (`golang`, `alpine`,
`ubuntu`, `debian`, `scratch`, `gcr.io/distroless/*`, etc.) into a **Chainguard
Containers** build: **multi-stage**, **minimal runtime** (`static` or `glibc-dynamic`),
**non-root**, pulling every image from the organization's Chainguard registry and
resolving every module through the organization's Go module proxy.

## Organization configuration — read first

Locate the organization configuration file **before generating anything** — check, in
order:

1. `.chainguard/organization.md` at the root of the repository/workspace you are
   working in (recommended: one shared copy per repo, read by every installed skill),
2. `~/.chainguard/organization.md` (personal/user-level installs),
3. `references/organization.md` inside this skill's directory (self-contained bundle).

Use the first file found. It defines every `{{TOKEN}}` used below (registry, Go module proxy, catalog
location) and the organization's policies for authentication, network, certificates,
ports, tags/digests, labels, FIPS, and escalation. If no file is found, or any value this skill
needs (organization.md lists the sections each skill reads) is still marked
`EXAMPLE — REPLACE`, stop and tell the user the skill is not yet configured for
their organization — never generate from example values.

## When to use

- "Migrate / convert / harden this project (or Dockerfile) to Chainguard."
- "Move this image off golang / alpine / distroless to our Chainguard registry."
- "Make this Go container distroless / non-root / near-zero-CVE."
- "Should this binary run on `static` or `glibc-dynamic`?"
- "Create a Chainguard Dockerfile for this Go service."

## Guardrails — always apply

1. **Never modify the original Dockerfile.** Write the result to a **new file named
   `Dockerfile.chainguard`** next to the source Dockerfile (or at the project root when
   creating from scratch). If that file already exists, append a numeric suffix
   (`Dockerfile.chainguard.2`).
2. **Registry is fixed.** Every `FROM` line pulls from `{{ORG_REGISTRY}}/...` per
   organization.md §1. Never pull from Docker Hub, `gcr.io`, `cgr.dev` (in any form), or
   any other registry.
3. **Never invent an image name or tag.** Use only images verified against the
   organization's internal catalog docs or mirror per organization.md §2, including any
   name overrides recorded there. Anything missing → `MISSING:` line per organization.md §11.
4. **Modules resolve through the organization's Go module proxy** (`{{GOPROXY_URL}}`;
   see organization.md §4 for GOSUMDB/GONOSUMDB behavior behind the proxy). No direct
   calls to proxy.golang.org or GitHub during the build.
5. **Always multi-stage:** the `go:<tag>-dev` image for the build stage (has a shell
   and the toolchain), a minimal runtime image (`static` or `glibc-dynamic`) for the
   final stage (no shell, no package manager, no toolchain).
6. **The Go build image runs as root by default** — unlike most `-dev` images, which
   run as UID 65532. A build stage may run as root: `apk add` and writes anywhere work
   without a `USER` line, so do not add one. Nothing from the build stage's user
   carries over; the final stage sets its own (rule 7).
7. **Never `USER root` in the final stage.** The runtime runs as UID/GID 65532: write
   `USER 65532`, never a user name. The account behind that UID is named differently
   from image to image (`nonroot`, `node`, `java`), and a name the image does not have
   still builds, then fails when the container starts (`unable to find user`).
8. **No `RUN`, package installs, `chmod`, `curl`, or shell steps in the final stage.**
   All fetch/compile/prepare work happens in the build stage.
9. **Ports follow organization.md §7.** Default: privileged ports (< 1024) are rewritten
   to 8080 with the original recorded in a comment above `EXPOSE`; remind the user to
   update Service/ingress `targetPort` and the port the binary binds (usually a flag,
   env var, or config file — `EXPOSE` alone changes nothing). Non-privileged ports are
   preserved.
10. **Copy artifacts with ownership:** `COPY --chown=65532:65532 --from=build ...`.
11. **`HEALTHCHECK` never survives migration.** The runtime image has no shell or curl;
    remove the instruction and recommend Kubernetes liveness/readiness HTTP probes.
12. **Apply the organization's label, tag/digest, certificate, and network policies**
    (organization.md §5, §6, §8, §9).
13. **FIPS:** if the workload matches the FIPS policy in organization.md §10, build with
    the Go FIPS toolchain image that section names (default `go-fips`; verify per
    organization.md §2) and run on **`glibc-openssl-fips`**. An OpenSSL-backed Go FIPS
    binary loads the validated OpenSSL provider at runtime, so `static` and
    `glibc-dynamic` are both wrong for it: neither carries the module. For the same
    reason do not set `CGO_ENABLED=0` with an OpenSSL-backed toolchain — it reaches
    OpenSSL through cgo. Emit a `MISSING:` line if either image is absent.

## Procedure

1. **Locate the source.** Use the path the user provided, or search the workspace for
   `Dockerfile*` (also check `docker-compose*.yml` and CI pipelines for Dockerfile
   paths). If multiple Dockerfiles exist, list them and confirm which to migrate. If the
   project has **no Dockerfile**, determine the main package (`go.mod`, `cmd/`
   layout) and create `Dockerfile.chainguard` from scratch using the template below.
2. **Read and analyze.** Identify: Go version (`go.mod`, `FROM` tag), main package
   path, `CGO_ENABLED` setting and any cgo dependencies (sqlite, confluent-kafka,
   plugins), build flags/ldflags, every base image and tag, OS package installs,
   `USER`, `EXPOSE` ports, `HEALTHCHECK`, `ENTRYPOINT`/`CMD`, and runtime needs:
   TLS calls (CA certificates), time zones (tzdata), and shell-outs via `os/exec`.
3. **Decide the runtime base** — this is the key Go decision:
   - **`static`** — the default. For pure-Go binaries built with `CGO_ENABLED=0`.
     Near-empty image: CA certificates and a non-root account, nothing else.
   - **`glibc-dynamic`** — for cgo binaries dynamically linked against glibc. Verify
     with `ldd` on the built binary in the build stage; copy any non-default shared
     libraries across.
   - **`chainguard-base`** — only when OS-managed runtime packages are unavoidable;
     install them in a build/prep stage, never in the final stage.
4. **Map the base images** using the table below, applying any catalog name overrides.
5. **Wire module resolution** to `{{GOPROXY_URL}}` (snippet below).
6. **Generate `Dockerfile.chainguard`:** download + build in the `-dev` stage, only the
   binary (plus any required shared libraries or assets) crossing into the minimal
   runtime stage, `USER 65532`, ports per rule 9, `COPY --chown`, labels per
   organization.md §9.
7. **Verify.** Confirm every image and tag exists per organization.md §2 (internal
   catalog docs, or `docker manifest inspect` against the mirror). Then run the local
   developer loop per organization.md §12 when the environment permits: **build** the
   image, **run** the container, and **smoke-test** the application from the host on
   its port. Report each step's outcome; if a step cannot run locally, report it as
   skipped or delegated (e.g. to CI) per §12 — never silently.
8. **Report** (format below).

## Image selection

Default Chainguard image names. Availability is defined by the organization's internal
catalog docs and mirror — verify per organization.md §2 (internal docs at `{{CATALOG}}`
first, then `docker manifest inspect` against the registry) and apply any §2 name
overrides. Per-image usage documentation is public at https://images.chainguard.dev/ —
useful for how an image behaves, never proof the organization mirrors it. All names are
relative to `{{ORG_REGISTRY}}/`.

| Original (public) | Build stage (`-dev`) | Runtime stage |
|---|---|---|
| `golang:<v>` / `golang:<v>-alpine` (build) | `go:<minor>-dev` | per linkage below |
| `scratch` / `gcr.io/distroless/static` | `go:<minor>-dev` | `static:latest` |
| `gcr.io/distroless/base` / glibc-linked binary | `go:<minor>-dev` | `glibc-dynamic:latest` |
| `alpine`/`ubuntu`/`debian` running a Go binary | `go:<minor>-dev` | `static` or `glibc-dynamic` per linkage |
| Heavy OS runtime deps unavoidable | `go:<minor>-dev` | `chainguard-base:latest` |
| FIPS-required workload | `go-fips:<minor>-dev` (or the toolchain organization.md §10 names) | `glibc-openssl-fips:latest` |

`<minor>` is the Go version at major.minor precision (e.g. `golang:1.23-alpine` →
`go:1.23`). `static` and `glibc-dynamic` publish rolling tags (`latest`). **Verify what
your catalog actually publishes** and follow the tag/digest policy in organization.md
§8 — digest pinning matters especially for rolling tags.

## Module resolution

Point the toolchain at the organization's module proxy in the build stage:

```dockerfile
ENV GOPROXY={{GOPROXY_URL}}
ENV GOFLAGS=-mod=readonly
```

Checksum database behavior behind the proxy (GOSUMDB/GONOSUMDB/GOPRIVATE for internal
modules) follows organization.md §4. Proxy authentication follows organization.md §3:
a `.netrc` for the proxy host enters the build via a BuildKit secret mount named by
the `NETRC` variable (§3.2), never `COPY` or embedded in `GOPROXY` URLs or build args. Never disable TLS
verification (see organization.md §6).

## Rules specific to Go

- Build with `CGO_ENABLED=0` and target `static` unless the project genuinely needs
  cgo. Alpine-built (musl) binaries must be **rebuilt** in the `-dev` stage — Chainguard
  images are glibc-based; never copy binaries or `.so` files across from an alpine
  image.
- The `static` image already includes CA certificates and a non-root account (UID
  65532) — no need to copy `ca-certificates.crt` from the build stage. Internal/private
  CAs follow organization.md §6.
- Time zones: neither `static` nor `glibc-dynamic` has tzdata. If the app loads locations
  (`time.LoadLocation`), import `time/tzdata` in the main package (or build with
  `-tags timetzdata`) rather than copying zoneinfo files.
- Bake version info with `-ldflags "-X main.version=${APP_VERSION}"` instead of
  runtime `git` calls — there is no git (or shell) in the runtime image.
- Any `os/exec` call to an OS utility (`curl`, `sh`, `git`) breaks in the minimal
  runtime — replace with Go libraries or flag it in the report.

## Target template (pure Go, static runtime)

```dockerfile
ARG APP_VERSION=1.0.0

# --- Build stage: go-dev has shell + toolchain ---
FROM {{ORG_REGISTRY}}/go:1.23-dev AS build
WORKDIR /src
ENV GOPROXY={{GOPROXY_URL}}
ENV GOFLAGS=-mod=readonly
COPY go.mod go.sum ./
RUN go mod download
COPY . .
ARG APP_VERSION
RUN CGO_ENABLED=0 go build -ldflags="-s -w -X main.version=${APP_VERSION}" \
      -o /src/app ./cmd/app

# --- Runtime stage: static, near-empty, non-root ---
FROM {{ORG_REGISTRY}}/static:latest
ARG APP_VERSION
# LABEL block per organization.md §9
USER 65532
COPY --chown=65532:65532 --from=build /src/app /app
# Original image used port 80; a non-root process cannot bind ports <1024 on Kubernetes.
EXPOSE 8080
ENTRYPOINT ["/app"]

# --- Verify locally (organization.md §12) ---
# docker build -f Dockerfile.chainguard -t <app>:cg-verify .
# docker run --rm -d --name cg-verify -p 8080:8080 <app>:cg-verify
# curl -fsS http://localhost:8080/<health-path> && docker logs cg-verify   # no shell inside; test from the host
```

Adjust the Go version, main package path (`./cmd/app`), ldflags, and port to match the
project. For **cgo** binaries: drop `CGO_ENABLED=0`, swap the runtime `FROM` to
`glibc-dynamic:latest`, run `ldd` on the binary in the build stage, and copy any
non-default shared libraries across with `--chown`.

## QC checks

- [ ] Original Dockerfile untouched; output written to `Dockerfile.chainguard`.
- [ ] All `FROM` lines pull from `{{ORG_REGISTRY}}/...`.
- [ ] Modules resolve only via `{{GOPROXY_URL}}`; GOSUMDB/GOPRIVATE per
      organization.md §4.
- [ ] Multi-stage: `go:<minor>-dev` build stage + minimal runtime stage.
- [ ] Runtime base chosen deliberately (`static` vs `glibc-dynamic` vs
      `chainguard-base`) and, for cgo, confirmed with `ldd` in the build stage.
- [ ] Musl/alpine-built artifacts rebuilt against glibc, never copied across.
- [ ] No `USER` line in the build stage (the Go image already runs as root); final
      stage is `USER 65532` with no `RUN` steps.
- [ ] Ports handled per organization.md §7 (privileged ports rewritten, original in a
      comment; binary's own bind config flagged).
- [ ] Artifacts copied with `--chown=65532:65532`.
- [ ] Labels per organization.md §9; tags/digests per §8 (pin rolling tags by digest);
      certificates per §6.
- [ ] No credentials in any stage: authenticated fetches use BuildKit secret mounts
      per organization.md §3; build args carry no secrets.
- [ ] `HEALTHCHECK` removed; Kubernetes probes recommended instead.
- [ ] tzdata handled via `time/tzdata` import if needed; writable paths limited to
      `/tmp` or an explicit volume.
- [ ] Every image and tag verified per organization.md §2 (internal catalog docs / mirror).
- [ ] Local developer loop per organization.md §12: image built, container started,
      app smoke-tested from the host — or each unrun step reported as skipped/delegated.
- [ ] Generated Dockerfile ends with the "verify locally" comment block.
- [ ] Missing images/repos reported as `MISSING: <name> needed for <reason>`.

## Report format

After writing the file, summarize:

1. **Base-image mappings** (original → Chainguard, with tags) and the runtime-base
   decision (static / glibc-dynamic / chainguard-base) with the reason.
2. **Breaking changes** the team must act on: `os/exec` shell-outs that will fail
   without a shell, removed `HEALTHCHECK`, rewritten ports (update Service/ingress
   `targetPort` and the binary's bind flag/config), tzdata or CA needs, and anything
   needing a human decision.
3. **Follow-ups outside the Dockerfile:** references to the old image in
   `docker-compose*.yml`, CI pipelines, and Kubernetes manifests (flag them; don't edit
   unless asked).
4. **`MISSING:` lines** for the platform team (`{{PLATFORM_CONTACT}}`).
