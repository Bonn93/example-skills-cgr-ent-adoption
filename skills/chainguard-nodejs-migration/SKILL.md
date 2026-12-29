---
name: chainguard-nodejs-migration
description: 'Migrate a Node.js project or Dockerfile (npm, yarn, pnpm, Express, Next.js, NestJS) to Chainguard Containers: multi-stage, minimal distroless runtime, non-root, pulled from the organization''s Chainguard registry, with packages resolved through the organization''s npm registry. Use when a user asks to migrate/convert/harden a Node.js project or Dockerfile to Chainguard, move off node/node-alpine/node-slim/ubuntu/debian base images, make a Node container distroless or non-root, or says "migrate this project to Chainguard" in a Node.js repository. Also creates a Dockerfile.chainguard for Node projects that have no Dockerfile yet. Always writes a new Dockerfile.chainguard and never edits the original.'
argument-hint: 'path to the Dockerfile or project to migrate (optional)'
---

# Chainguard Node.js Migration

Convert a Node.js project or Dockerfile that uses public base images (`node`,
`node:*-alpine`, `node:*-slim`, `ubuntu`, `debian`, etc.) into a **Chainguard
Containers** build: **multi-stage**, **minimal distroless runtime**, **non-root**,
pulling every image from the organization's Chainguard registry and resolving every
package through the organization's npm registry.

## Organization configuration — read first

Locate the organization configuration file **before generating anything** — check, in
order:

1. `.chainguard/organization.md` at the root of the repository/workspace you are
   working in (recommended: one shared copy per repo, read by every installed skill),
2. `~/.chainguard/organization.md` (personal/user-level installs),
3. `references/organization.md` inside this skill's directory (self-contained bundle).

Use the first file found. It defines every `{{TOKEN}}` used below (registry, npm registry, catalog
location) and the organization's policies for authentication, network, certificates,
ports, tags/digests, labels, FIPS, and escalation. If no file is found, or any value this skill
needs (organization.md lists the sections each skill reads) is still marked
`EXAMPLE — REPLACE`, stop and tell the user the skill is not yet configured for
their organization — never generate from example values.

## When to use

- "Migrate / convert / harden this project (or Dockerfile) to Chainguard."
- "Move this image off Docker Hub / node-alpine to our Chainguard registry."
- "Make this Node container distroless / non-root / near-zero-CVE."
- "Create a Chainguard Dockerfile for this Node.js service."

## Guardrails — always apply

1. **Never modify the original Dockerfile.** Write the result to a **new file named
   `Dockerfile.chainguard`** next to the source Dockerfile (or at the project root when
   creating from scratch). If that file already exists, append a numeric suffix
   (`Dockerfile.chainguard.2`).
2. **Registry is fixed.** Every `FROM` line pulls from `{{ORG_REGISTRY}}/...` per
   organization.md §1. Never pull from Docker Hub, `cgr.dev` (in any form), or any other
   registry.
3. **Never invent an image name or tag.** Use only images verified against the
   organization's internal catalog docs or mirror per organization.md §2, including any
   name overrides recorded there. Anything missing → `MISSING:` line per organization.md §11.
4. **Packages resolve through the organization's npm registry**
   (`{{NPM_REGISTRY_URL}}`; see organization.md §4). No direct calls to
   registry.npmjs.org or GitHub during the build.
5. **Always multi-stage:** the `node:<tag>-dev` image for the build stage (has npm and
   a shell), the minimal `node:<tag>` image for the runtime stage (no npm, no yarn, no
   shell).
6. **The `-dev` build image runs as non-root (UID 65532) by default.** Installs under
   `WORKDIR` usually just work; add `USER root` at the top of the **build stage only**
   if it installs global packages, runs `apk add`, or postinstall scripts write outside
   `WORKDIR`. Nothing from the build stage's user carries over. `COPY` always writes
   files as root, so build-stage `COPY` lines carry `--chown=65532:65532`: `npm prune`
   rewrites `package-lock.json`, and build tools write into the copied source tree.
7. **Never `USER root` in the final stage.** The runtime runs as UID/GID 65532: write
   `USER 65532`, never a user name. The account behind that UID is named differently
   from image to image (`nonroot`, `node`, `java`), and a name the image does not have
   still builds, then fails when the container starts (`unable to find user`).
8. **No `RUN`, package installs, `chmod`, `curl`, or shell steps in the final stage.**
   All install/build/prune work happens in the build stage.
9. **Ports follow organization.md §7.** Default: privileged ports (< 1024) are rewritten
   to 8080 with the original recorded in a comment above `EXPOSE`; remind the user to
   update Service/ingress `targetPort` and the app's `PORT` handling. Non-privileged
   ports are preserved.
10. **Copy artifacts with ownership:** `COPY --chown=65532:65532 --from=build ...`.
11. **`HEALTHCHECK` never survives migration.** The runtime image has no shell or curl;
    remove the instruction and recommend Kubernetes liveness/readiness HTTP probes.
12. **Apply the organization's label, tag/digest, certificate, and network policies**
    (organization.md §5, §6, §8, §9).
13. **FIPS:** if the workload matches the FIPS policy in organization.md §10, use the
    `node-fips` image from the mirror (verify per
    organization.md §2), or emit a `MISSING:` line if absent.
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
   project has **no Dockerfile**, determine the package manager, build script, and entry
   file from `package.json` (and lockfile) and create `Dockerfile.chainguard` from
   scratch using the template below.
2. **Read and analyze.** Identify: Node version (`FROM` tag, `engines`, `.nvmrc`),
   package manager (npm/yarn/pnpm from the lockfile), build step (`npm run build`,
   framework-specific output like `dist/` or `.next/`), every base image and tag, OS
   package installs, `USER`, `EXPOSE` ports, `HEALTHCHECK`, `ENTRYPOINT`/`CMD`, native
   modules (`node-gyp`, sharp, bcrypt), and any runtime shell-outs to OS utilities.
3. **Map the base images** using the table below, applying any catalog name overrides.
4. **Wire package resolution** to `{{NPM_REGISTRY_URL}}` (snippet below).
5. **Generate `Dockerfile.chainguard`:** install + build + prune in the `-dev` stage,
   only `node_modules`, the build output, and `package.json` crossing into the minimal
   runtime stage, `USER 65532`, ports per rule 9, `COPY --chown`, labels per
   organization.md §9.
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
| `node:<v>` / `node:<v>-alpine` / `node:<v>-slim` | `node:<major>-dev` | `node:<major>` |
| `ubuntu`/`debian` + `apt install nodejs` | `node:<major>-dev` | `node:<major>` |
| FIPS-required workload | `node-fips:<major>-dev` | `node-fips:<major>` |

`<major>` is the Node major version from the original image (e.g. `node:20-alpine` →
`node:20`). **Verify what your catalog actually publishes** and follow the tag/digest
policy in organization.md §8.

## Package resolution

Point the package manager at the organization's registry in the build stage:

```dockerfile
RUN npm config set registry {{NPM_REGISTRY_URL}}
```

(or ship a project `.npmrc` with `registry={{NPM_REGISTRY_URL}}`; for yarn/pnpm set the
equivalent `npmRegistryServer`/`registry` config). Scoped/private packages and registry
auth follow organization.md §3 and §4: an `.npmrc` that carries an auth token enters
the build via a BuildKit secret mount named by `NPM_CONFIG_USERCONFIG` (§3.2) — a
token-free `.npmrc` may be copied, a token-bearing one never. Do not mount it into a
home directory: the build user's home differs by image (`/home/node` here). No tokens in the Dockerfile or build args, and never
`NODE_TLS_REJECT_UNAUTHORIZED=0` or `strict-ssl=false` to bypass TLS (see
organization.md §6).

## Rules specific to Node.js

- Run `npm ci`, the build, and `npm prune --omit=dev` in the `-dev` build stage. There
  is **no npm or yarn at runtime** — nothing can be installed in the final image.
- Native modules (`node-gyp`, sharp, bcrypt) compile in the `-dev` stage. Chainguard
  images are glibc-based: modules built against musl (an `-alpine` source image) must be
  rebuilt via `npm ci` in the `-dev` stage, never copied across.
- The minimal `node` image's **entrypoint is already `node`** — pass only the script
  path/args in `CMD` (e.g. `CMD ["dist/server.js"]`). If in doubt, use an explicit
  `ENTRYPOINT ["node", "dist/server.js"]`.
- Never ship dev tooling (`nodemon`, `ts-node`, test frameworks) in the runtime image;
  compile TypeScript in the build stage and run the JS output.
- Set `NODE_ENV=production` in the runtime stage.
- Copy `node_modules`, the build output, and `package.json` from the build stage — not
  the whole source tree, unless the app genuinely runs from source.

## Target template

```dockerfile
# --- Build stage: node-dev has npm + shell ---
FROM {{ORG_REGISTRY}}/node:20-dev AS build
# USER root  # uncomment only if this stage runs `apk add` or installs global packages
WORKDIR /app
RUN npm config set registry {{NPM_REGISTRY_URL}}
COPY --chown=65532:65532 package*.json ./
RUN npm ci
COPY --chown=65532:65532 . .
RUN npm run build && npm prune --omit=dev

# --- Runtime stage: minimal node, non-root, no npm/shell ---
FROM {{ORG_REGISTRY}}/node:20
# LABEL block per organization.md §9
WORKDIR /app
USER 65532
COPY --chown=65532:65532 --from=build /app/node_modules ./node_modules
COPY --chown=65532:65532 --from=build /app/dist ./dist
COPY --chown=65532:65532 --from=build /app/package.json ./package.json
ENV NODE_ENV=production
ENV PORT=8080
# Original image used port 80; a non-root process cannot bind ports <1024 on Kubernetes.
EXPOSE 8080
CMD ["dist/server.js"]

# --- Verify locally (organization.md §12) ---
# docker build -f Dockerfile.chainguard -t <app>:cg-verify .
# docker run --rm -d --name cg-verify -p 8080:8080 <app>:cg-verify
# curl -fsS http://localhost:8080/<health-path> && docker logs cg-verify   # no shell inside; test from the host
```

Adjust the Node major version, build command, output directory (`dist`, `.next`,
`build`), entry file, and port to match the project. If the app has no build step
(plain JS), skip `npm run build` and copy the source files directly. For pnpm/yarn,
swap the install/prune commands for their equivalents (`pnpm install --frozen-lockfile`
/ `pnpm prune --prod`, etc.).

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
| `ALG-NODE-01` | `createHash\(["'](md4\|md5\|sha1\|ripemd160)` | Weak digests. Broken for signatures, MACs, and passwords; a plain checksum or cache key is a `decision` |
| `ALG-NODE-02` | `createHmac\(["']md5`; `createCipher\(`; `createCipheriv\(["'](des\|des-ede\|rc4\|bf)` | A MAC over MD5, or a broken cipher. `createCipher` also derives its key with MD5 |
| `ALG-NODE-03` | `modulusLength: *(512\|1024)\b` | RSA keys shorter than 2048 bits |
| `RNG-NODE-01` | `Math\.random\(` | A predictable generator. A finding only when it produces a token, ID, or key — use `crypto.randomBytes` or `crypto.randomUUID` |
| `TLS-NODE-01` | `rejectUnauthorized: *false`; `minVersion: *["']TLSv1(\.1)?["']`; `secureProtocol: *["'](SSLv\|TLSv1_method\|TLSv1_1)` | Certificate verification switched off, or TLS below 1.2 |
| `TLS-ANY-03` | `NODE_TLS_REJECT_UNAUTHORIZED`; `curl (.* )?-[a-zA-Z]*k\b`; `curl .*--insecure\b` | Certificate verification switched off for the whole process, or in a Dockerfile, script, or CI step |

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
- [ ] npm/yarn/pnpm resolve only via `{{NPM_REGISTRY_URL}}`.
- [ ] Multi-stage: `-dev` build stage + minimal runtime stage.
- [ ] `USER root` in the build stage only where actually needed; final stage is
      `USER 65532` with no `RUN` steps.
- [ ] Ports handled per organization.md §7 (privileged ports rewritten, original in a
      comment).
- [ ] Artifacts copied with `--chown=65532:65532`; no dev dependencies or dev
      tooling in the runtime image.
- [ ] Labels per organization.md §9; tags/digests per §8; certificates per §6.
- [ ] No credentials in any stage: authenticated fetches use BuildKit secret mounts
      per organization.md §3; build args carry no secrets.
- [ ] `HEALTHCHECK` removed; Kubernetes probes recommended instead.
- [ ] `NODE_ENV=production` set; writable paths limited to `/tmp` or an explicit volume.
- [ ] Native modules rebuilt against glibc, never copied from an alpine image.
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
2. **Breaking changes** the team must act on: runtime shell-outs or OS utilities that
   will fail without a shell (child_process calls to `curl`/`bash`/`git`), removed
   `HEALTHCHECK`, rewritten ports (update Service/ingress `targetPort` and the app's
   `PORT`), and anything needing a human decision.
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
