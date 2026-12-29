---
name: chainguard-cpp-migration
description: 'Migrate a C or C++ project or Dockerfile (gcc/g++, clang, Make, CMake, Meson, Conan, vcpkg) to Chainguard Containers: multi-stage, static or glibc-dynamic minimal runtime, non-root, pulled from the organization''s Chainguard registry, with libraries and sources resolved through the organization''s repositories. Use when a user asks to migrate/convert/harden a C or C++ project or Dockerfile to Chainguard, move off gcc/ubuntu/debian/alpine/scratch/distroless base images, make a native binary''s container distroless or non-root, choose between static, glibc-dynamic and glibc-openssl runtime bases, or says "migrate this project to Chainguard" in a C/C++ repository. Also creates a Dockerfile.chainguard for C/C++ projects that have no Dockerfile yet. Always writes a new Dockerfile.chainguard and never edits the original.'
argument-hint: 'path to the Dockerfile or project to migrate (optional)'
---

# Chainguard C/C++ Migration

Convert a C or C++ project or Dockerfile that uses public base images (`gcc`,
`ubuntu`, `debian`, `alpine`, `scratch`, `gcr.io/distroless/*`, etc.) into a
**Chainguard Containers** build: **multi-stage**, **minimal runtime** (`static`,
`glibc-dynamic`, or `glibc-openssl`), **non-root**, pulling every image from the
organization's Chainguard registry and resolving every library, package, and source
archive through the organization's repositories.

## Organization configuration — read first

Locate the organization configuration file **before generating anything** — check, in
order:

1. `.chainguard/organization.md` at the root of the repository/workspace you are
   working in (recommended: one shared copy per repo, read by every installed skill),
2. `~/.chainguard/organization.md` (personal/user-level installs),
3. `references/organization.md` inside this skill's directory (self-contained bundle).

Use the first file found. It defines every `{{TOKEN}}` used below (registry, apk
repository, Conan remote, catalog location) and the organization's policies for
authentication, network, certificates, ports, tags/digests, labels, FIPS, and
escalation. If no file is found, or any value this skill needs (organization.md lists
the sections each skill reads) is still marked `EXAMPLE — REPLACE`, stop and tell the
user the skill is not yet configured for their organization — never generate from
example values.

## When to use

- "Migrate / convert / harden this project (or Dockerfile) to Chainguard."
- "Move this image off gcc / ubuntu / alpine / distroless to our Chainguard registry."
- "Make this C / C++ service's container distroless / non-root / near-zero-CVE."
- "Should this binary run on `static`, `glibc-dynamic`, or `glibc-openssl`?"
- "Create a Chainguard Dockerfile for this C++ service."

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
4. **Nothing is fetched from the public internet during the build.** OS packages come
   from the organization's apk repository (`{{APK_REPO_URL}}`), C/C++ packages from the
   organization's Conan remote or vcpkg asset cache, and source archives from the
   repository or an internal mirror (organization.md §4). `git clone`, `curl`/`wget` of
   release tarballs, CMake `FetchContent`, and git submodules pointing at public hosts
   all count as public fetches.
5. **Always multi-stage:** the `gcc-glibc:<tag>-dev` image for the build stage (has the
   compiler, `make`, a shell, and `apk`), a minimal runtime image for the final stage
   (no shell, no package manager, no compiler).
6. **The `gcc-glibc` build image runs as root by default** — unlike most `-dev`
   images, which run as UID 65532. A build stage may run as root: `apk add` works
   without a `USER` line, so do not add one. Still install to a staging prefix
   (`DESTDIR`, or `cmake --install --prefix /src/out`) rather than into system paths,
   so exactly what was installed is what crosses stages. Nothing from the build stage's
   user carries over; the final stage sets its own (rule 7).
7. **Never `USER root` in the final stage.** The runtime runs as UID/GID 65532: write
   `USER 65532`, never a user name. The account behind that UID is named differently
   from image to image (`nonroot`, `node`, `java`), and a name the image does not have
   still builds, then fails when the container starts (`unable to find user`).
8. **No `RUN`, package installs, `chmod`, `curl`, or shell steps in the final stage.**
   All fetch/compile/install work happens in the build stage.
9. **Ports follow organization.md §7.** Default: privileged ports (< 1024) are rewritten
   to 8080 with the original recorded in a comment above `EXPOSE`; remind the user to
   update Service/ingress `targetPort` and the port the binary binds (flag, env var, or
   config file — `EXPOSE` alone changes nothing). Non-privileged ports are preserved.
10. **Copy artifacts with ownership:** `COPY --chown=65532:65532 --from=build ...`.
11. **`HEALTHCHECK` never survives migration.** The runtime image has no shell or curl;
    remove the instruction and recommend Kubernetes liveness/readiness probes.
12. **Apply the organization's label, tag/digest, certificate, and network policies**
    (organization.md §5, §6, §8, §9).
13. **FIPS:** if the workload matches the FIPS policy in organization.md §10, the
    binary must link **dynamically** against the system OpenSSL and run on
    `glibc-openssl-fips` (verify per organization.md §2). Statically linked or vendored
    cryptography — a static `libcrypto.a`, BoringSSL, mbedTLS, wolfSSL, libsodium —
    sits outside the validated module: report it and stop, do not work around it. Emit
    a `MISSING:` line if the FIPS images are absent.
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
   project has **no Dockerfile**, determine the build system and the produced binary
   (`Makefile`, `CMakeLists.txt`, `meson.build`, `conanfile.*`, `vcpkg.json`) and
   create `Dockerfile.chainguard` from scratch using the template below.
2. **Read and analyze.** Identify: language standard and compiler (gcc/clang and any
   pinned major version), build system, every base image and tag, OS package installs
   (split into build-time `-dev` headers vs. runtime shared libraries), package manager
   (Conan, vcpkg), every network fetch in the build (rule 4), link mode (`-static`,
   `-static-libstdc++`, shared), use of OpenSSL or other crypto libraries, `USER`,
   `EXPOSE` ports, `HEALTHCHECK`, `ENTRYPOINT`/`CMD`, privilege handling in the code
   (`setuid`, `setgid`, `chroot`, binding low ports), and runtime needs: config and
   data paths, PID files, locales, and shell-outs (`system`, `popen`, `exec*`).
3. **Decide the runtime base** — this is the key C/C++ decision (table below).
4. **Map the base images**, applying any catalog name overrides.
5. **Wire dependency resolution** to the organization's repositories (snippets below).
6. **Generate `Dockerfile.chainguard`:** configure + build + staged install in the
   `-dev` stage, only the installed binary and its declared runtime files crossing into
   the minimal runtime stage, `USER 65532`, ports per rule 9, `COPY --chown`, labels
   per organization.md §9.
7. **Verify.** Confirm every image and tag exists per organization.md §2 (internal
   catalog docs, or `docker manifest inspect` against the mirror). Then run the local
   developer loop per organization.md §12 when the environment permits: **build** the
   image, **run** the container, and **smoke-test** the application from the host.
   Report each step's outcome; if a step cannot run locally, report it as skipped or
   delegated (e.g. to CI) per §12 — never silently.
8. **Crypto check** (section below), in the mode organization.md §10.6 sets.
9. **Report** (format below).

## Choosing the runtime base

List what the built binary needs with `readelf -d <binary> | grep NEEDED` in the build
stage (binutils ships with the compiler image; `ldd <binary>` works too where it is
installed), then pick the smallest base that provides all of it:

| The binary needs | Runtime base | What that base provides |
|---|---|---|
| Nothing — fully static | `static:latest` | CA certificates and a non-root account; no libc, no locale files |
| glibc, and for C++ `libstdc++` / `libgcc` | `glibc-dynamic:latest` | glibc, `libgcc`, `libstdc++`, the `C.utf8` locale, CA certificates |
| glibc + OpenSSL (`libssl`, `libcrypto`) | `glibc-openssl:latest` | glibc, OpenSSL, CA certificates — documented for **C** applications |
| glibc + OpenSSL, FIPS workload | `glibc-openssl-fips:latest` | as above with the validated OpenSSL FIPS provider |
| Other shared libraries (libcurl, zlib, libpq, ICU, …) | a platform-built image | see "Runtime libraries" below |

Notes on the choices:

- **Static is not the default it is with Go.** A fully static glibc binary cannot use
  name-service functions (`getaddrinfo`, `getpwnam`) or `dlopen` reliably — the linker
  warns about exactly this. Projects that built `-static` against musl on an `-alpine`
  image usually belong on `glibc-dynamic` after migration. Use `static` only when the
  binary is self-contained and does no DNS, user lookup, or plugin loading.
- **C++ with OpenSSL:** `glibc-openssl` does not list `libstdc++` or `libgcc`. Either
  link the C++ runtime into the binary (`-static-libstdc++ -static-libgcc`) or ask the
  platform team for an image that carries both (`MISSING:`).
- `cc-dynamic` is deprecated; `gcr.io/distroless/cc` and `gcr.io/distroless/base` map
  to `glibc-dynamic`.
- No Chainguard image is musl-based. Anything compiled on `alpine` must be **rebuilt**
  in the build stage; never copy a binary or `.so` across from a musl image.

## Image selection

Default Chainguard image names. Availability is defined by the organization's internal
catalog docs and mirror — verify per organization.md §2 (internal docs at `{{CATALOG}}`
first, then `docker manifest inspect` against the registry) and apply any §2 name
overrides. Per-image usage documentation is public at <https://images.chainguard.dev/> —
useful for how an image behaves, never proof the organization mirrors it. All names are
relative to `{{ORG_REGISTRY}}/`.

| Original (public) | Build stage (`-dev`) | Runtime stage |
|---|---|---|
| `gcc:<v>` (build) | `gcc-glibc:latest-dev` | per "Choosing the runtime base" |
| `ubuntu`/`debian` + `build-essential` | `gcc-glibc:latest-dev` | per "Choosing the runtime base" |
| `alpine` + `build-base` (musl) | `gcc-glibc:latest-dev` (rebuild for glibc) | usually `glibc-dynamic:latest` |
| `scratch` / `gcr.io/distroless/static` | `gcc-glibc:latest-dev` | `static:latest` |
| `gcr.io/distroless/cc` / `gcr.io/distroless/base` | `gcc-glibc:latest-dev` | `glibc-dynamic:latest` |
| FIPS-required workload | the FIPS build image the catalog carries (verify — do not assume a name) | `glibc-openssl-fips:latest` |

These images publish rolling tags. If the source pinned a compiler major
(`gcc:13`), check whether the catalog publishes a matching version tag before taking
`latest`: a newer compiler can turn warnings into errors under `-Werror` and change
generated code. **Verify what your catalog actually publishes** and follow the
tag/digest policy in organization.md §8 — digest pinning matters especially for rolling
tags.

`gcc-glibc` carries gcc/g++, binutils, and `make`. **CMake, Ninja, Meson, clang, Conan,
and vcpkg are not in it**: each must come from the organization's apk repository
(`apk add`, build stage only), or a toolchain image the catalog carries. If neither
provides a tool the build needs, emit `MISSING: <tool> needed to build <project>` —
never download a release binary.

## Dependency resolution

**OS packages (build stage only).** Debian/Ubuntu package names do not carry over
(`libssl-dev` → `openssl-dev`, `zlib1g-dev` → `zlib-dev`): map each one using
Chainguard's public Debian/Fedora-to-Wolfi package mappings, and confirm it exists in
the organization's apk repository. organization.md §4 states how `apk add` works in
build stages here: a plain `apk add` when the mirrored images already point at the
organization's repository; the explicit form below when they do not, so `apk` never
tries a public one; or not at all, in which case every tool must come from a catalog
image (`MISSING:` if none carries it).

```dockerfile
RUN apk add --no-cache --repositories-file /dev/null \
      --repository {{APK_REPO_URL}} cmake ninja openssl-dev
```

**Conan.** Remove the public remote and add only the organization's:

```dockerfile
RUN conan remote remove conancenter \
    && conan remote add org {{CONAN_REMOTE_URL}}
```

**vcpkg.** vcpkg downloads sources from their upstream hosts unless told otherwise.
Point it at the organization's asset cache and block the origin:

```dockerfile
ENV X_VCPKG_ASSET_SOURCES="clear;x-azurl,{{VCPKG_ASSET_CACHE_URL}};x-block-origin"
```

**Source fetches in the build system.** Report every one and resolve it without the
public internet: vendor the source into the repository, point the URL at an internal
mirror, or replace it with a package from the apk repository or Conan remote. For CMake
`FetchContent`, build with `-DFETCHCONTENT_FULLY_DISCONNECTED=ON` and supply each
dependency with `-DFETCHCONTENT_SOURCE_DIR_<NAME>=<path>`, so a missed dependency fails
the build instead of reaching out.

Authentication follows organization.md §3: credentials for the apk repository or Conan
remote enter the build via a BuildKit secret mount (§3.2), never `COPY`, a URL, or a
build arg. Never disable TLS verification (organization.md §6).

## Runtime libraries

A dynamically linked binary needs every `NEEDED` library present in the final image.
For anything the chosen base does not provide, in order of preference:

1. **Link it statically** into the binary, when the library's licence and the
   organization's policy allow — never for cryptography in a FIPS workload (rule 13).
2. **A platform-built runtime image** that adds the packages (Custom Assembly,
   organization.md §2). Emit
   `MISSING: runtime image with <packages> needed for <binary>`.
3. **Copy the specific `.so` files** from the build stage — last resort. A copied
   library has no package record in the final image, so scanners cannot attribute CVEs
   to it and base-image updates do not patch it. If used, list every copied file in the
   report and mark it in the Dockerfile:
   `# TEMP(lib): copied from build stage — replace with a platform-built runtime image`.

## Rules specific to C/C++

- Install to a staging prefix inside `WORKDIR` and copy only that across — not the
  build tree, object files, headers, or static archives.
- **Code that expects root fails.** Daemons that bind a low port and then drop
  privileges (`setuid`/`setgid`), `chroot`, or write PID files under `/var/run` will
  not start as UID 65532. Report each occurrence and the configuration switch that
  disables it, if one exists; do not answer it with `USER root`.
- Any `system()`, `popen()`, or `exec*()` of a shell or OS utility breaks in the
  minimal runtime — replace it with a library call or flag it in the report.
- Keep the project's hardening and optimisation flags as they are; do not strip
  `-fstack-protector*`, `-D_FORTIFY_SOURCE`, `-fPIE`/`-pie`, or RELRO options to make a
  build pass.
- Debug information: build with split debug info (or keep an unstripped copy as a
  build artifact) rather than shipping a debugger. There is no `gdb`, `strace`, or
  shell in the runtime image; debugging uses an ephemeral debug container at the
  platform's discretion (organization.md §12).
- Neither `static` nor `glibc-dynamic` ships zoneinfo, and the only locale available
  is `C.utf8` (on `glibc-dynamic`). Code that calls `setlocale` for another locale or
  converts time zones (`localtime` with `TZ` set, `std::chrono::zoned_time`) needs
  those files provided by a platform-built image — report it.
- Writable paths are limited to `/tmp` or an explicit volume so the image stays
  compatible with a read-only root filesystem.

## Target template (C++ / CMake, dynamically linked)

```dockerfile
ARG APP_VERSION=1.0.0

# --- Build stage: gcc-glibc-dev has the compiler, make, a shell, and apk ---
FROM {{ORG_REGISTRY}}/gcc-glibc:latest-dev AS build
# cmake and ninja are not in the image; they come from the organization's apk repository.
RUN apk add --no-cache --repositories-file /dev/null \
      --repository {{APK_REPO_URL}} cmake ninja
WORKDIR /src
COPY . .
ARG APP_VERSION
RUN cmake -S . -B build -G Ninja \
      -DCMAKE_BUILD_TYPE=Release \
      -DFETCHCONTENT_FULLY_DISCONNECTED=ON \
      -DAPP_VERSION=${APP_VERSION} \
    && cmake --build build \
    && cmake --install build --prefix /src/out
# Record what the binary links against; the runtime base must provide all of it.
RUN readelf -d /src/out/bin/app | grep NEEDED

# --- Runtime stage: glibc + libstdc++, no shell, non-root ---
FROM {{ORG_REGISTRY}}/glibc-dynamic:latest
ARG APP_VERSION
# LABEL block per organization.md §9
USER 65532
COPY --chown=65532:65532 --from=build /src/out/bin/app /usr/local/bin/app
# Original image used port 80; a non-root process cannot bind ports <1024 on Kubernetes.
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/app"]

# --- Verify locally (organization.md §12) ---
# docker build -f Dockerfile.chainguard -t <app>:cg-verify .
# docker run --rm -d --name cg-verify -p 8080:8080 <app>:cg-verify
# curl -fsS http://localhost:8080/<health-path> && docker logs cg-verify   # no shell inside; test from the host
```

Adjust the build system, binary name, and port to match the project. For a plain
`Makefile` project no `apk add` is needed: `RUN make && make install DESTDIR=/src/out`.
For a fully static binary, add the project's static link flags and swap the runtime
`FROM` to `static:latest` — after reading the notes under "Choosing the runtime base".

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
| `ALG-C-01` | `EVP_(md4\|md5\|sha1)\(\)`; `EVP_get_digestbyname\("(md4\|md5\|sha1)"` | Weak digests. Broken for signatures, MACs, and passwords; a plain checksum or cache key is a `decision` |
| `MOD-C-04` | `\b(MD4\|MD5\|SHA1)_(Init\|Update\|Final)\b`; `\b(DES\|RC4\|BF\|CAST)_` | OpenSSL's deprecated low-level calls for weak digests and broken ciphers |
| `ALG-C-02` | `EVP_(des\|rc2\|rc4\|bf\|cast5\|idea)`; `EVP_BytesToKey` | Broken ciphers, and a legacy MD5-based key derivation |
| `RNG-C-01` | `\b(rand\|srand\|random\|drand48)\(`; `std::(rand\|mt19937\|minstd_rand\|default_random_engine)` | A predictable generator. A finding only when it produces a key, IV, nonce, or token — use `RAND_bytes` |
| `TLS-C-01` | `SSL_CTX_set_min_proto_version\([^)]*(SSL3\|TLS1\|TLS1_1)_VERSION`; `SECLEVEL=0`; `SSL_VERIFY_NONE` | TLS below 1.2, the security level dropped to zero, or certificate verification switched off |
| `TLS-ANY-03` | `curl (.* )?-[a-zA-Z]*k\b`; `curl .*--insecure\b` | Certificate verification switched off in a Dockerfile, script, or CI step |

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
- [ ] No public fetch anywhere in the build: apk via `{{APK_REPO_URL}}`, Conan/vcpkg
      via the organization's remote/cache, every `git clone`/`curl`/`FetchContent`/
      submodule accounted for.
- [ ] Multi-stage: `gcc-glibc:<tag>-dev` build stage + minimal runtime stage.
- [ ] Runtime base chosen deliberately (`static` / `glibc-dynamic` / `glibc-openssl`)
      and confirmed against the binary's `NEEDED` list in the build stage.
- [ ] Every `NEEDED` library is provided by the runtime base, linked statically, or
      reported as `MISSING:`; any copied `.so` is marked `TEMP(lib)` and listed.
- [ ] Musl/alpine-built artifacts rebuilt against glibc, never copied across.
- [ ] Build tools the image lacks (CMake, Ninja, Meson, clang, Conan, vcpkg) come from
      the organization's apk repository or a catalog image — never a downloaded binary.
- [ ] No `USER` line in the build stage (the `gcc-glibc` image already runs as root);
      final stage is `USER 65532` with no `RUN` steps.
- [ ] Ports handled per organization.md §7 (privileged ports rewritten, original in a
      comment; binary's own bind config flagged).
- [ ] Only the staged install crosses stages, copied with `--chown=65532:65532`.
- [ ] Labels per organization.md §9; tags/digests per §8 (pin rolling tags by digest);
      certificates per §6.
- [ ] No credentials in any stage: authenticated fetches use BuildKit secret mounts
      per organization.md §3; build args carry no secrets.
- [ ] `HEALTHCHECK` removed; Kubernetes probes recommended instead.
- [ ] Privilege-dropping code, shell-outs, PID/lock files, and locale/tz needs
      identified and reported.
- [ ] FIPS workloads link the system OpenSSL dynamically and run on
      `glibc-openssl-fips`; no static or vendored cryptography.
- [ ] Every image and tag verified per organization.md §2 (internal catalog docs / mirror).
- [ ] Local developer loop per organization.md §12: image built, container started,
      app smoke-tested from the host — or each unrun step reported as skipped/delegated.
- [ ] Generated Dockerfile ends with the "verify locally" comment block.
- [ ] Missing images/repos/tools reported as `MISSING: <name> needed for <reason>`.
- [ ] No egress: no `curl`, `wget`, `ADD <url>`, `git clone` or install from a URL in
      `Dockerfile.chainguard` reaches a host outside organization.md §1, §4 and §5;
      each such step found in the source is replaced or reported as `MISSING:`.
- [ ] Crypto check run in the mode organization.md §10.6 sets: findings reported as
      `FIPS:` lines, and in `mandatory` mode the migration not reported complete
      while a `blocker` is open — or the check reported as switched off.

## Report format

After writing the file, summarize:

1. **Base-image mappings** (original → Chainguard, with tags) and the runtime-base
   decision (static / glibc-dynamic / glibc-openssl) with the binary's `NEEDED` list as
   the reason.
2. **Breaking changes** the team must act on: code that assumes root, shell-outs that
   will fail without a shell, removed `HEALTHCHECK`, rewritten ports (update
   Service/ingress `targetPort` and the binary's bind config), a compiler version
   change, musl-to-glibc behaviour differences, and anything needing a human decision.
3. **Public fetches found in the build** and how each was resolved or why it is still
   open.
4. **Follow-ups outside the Dockerfile:** references to the old image in
   `docker-compose*.yml`, CI pipelines, and Kubernetes manifests (flag them; don't edit
   unless asked).
5. **`MISSING:` lines** for the platform team (`{{PLATFORM_CONTACT}}`).
6. **Crypto check** (organization.md §10.6): the mode, the `FIPS:` lines
   found, and in `mandatory` mode whether an open `blocker` leaves the migration
   incomplete.
