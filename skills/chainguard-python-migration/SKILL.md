---
name: chainguard-python-migration
description: 'Migrate a Python project or Dockerfile (pip, poetry, uv, Django, Flask, FastAPI) to Chainguard Containers: multi-stage, minimal distroless runtime, non-root, pulled from the organization''s Chainguard registry, with packages resolved through the organization''s Python package index. Use when a user asks to migrate/convert/harden a Python project or Dockerfile to Chainguard, move off python/python-slim/python-alpine/ubuntu/debian base images, make a Python container distroless or non-root, or says "migrate this project to Chainguard" in a Python repository. Also creates a Dockerfile.chainguard for Python projects that have no Dockerfile yet. Always writes a new Dockerfile.chainguard and never edits the original.'
argument-hint: 'path to the Dockerfile or project to migrate (optional)'
---

# Chainguard Python Migration

Convert a Python project or Dockerfile that uses public base images (`python`,
`python:*-slim`, `python:*-alpine`, `ubuntu`, `debian`, etc.) into a **Chainguard
Containers** build: **multi-stage**, **minimal distroless runtime**, **non-root**,
pulling every image from the organization's Chainguard registry and resolving every
package through the organization's package index.

## Organization configuration — read first

Locate the organization configuration file **before generating anything** — check, in
order:

1. `.chainguard/organization.md` at the root of the repository/workspace you are
   working in (recommended: one shared copy per repo, read by every installed skill),
2. `~/.chainguard/organization.md` (personal/user-level installs),
3. `references/organization.md` inside this skill's directory (self-contained bundle).

Use the first file found. It defines every `{{TOKEN}}` used below (registry, package index, catalog
location) and the organization's policies for authentication, network, certificates,
ports, tags/digests, labels, FIPS, and escalation. If no file is found, or any value this skill
needs (organization.md lists the sections each skill reads) is still marked
`EXAMPLE — REPLACE`, stop and tell the user the skill is not yet configured for
their organization — never generate from example values.

## When to use

- "Migrate / convert / harden this project (or Dockerfile) to Chainguard."
- "Move this image off Docker Hub / python-slim / alpine to our Chainguard registry."
- "Make this Python container distroless / non-root / near-zero-CVE."
- "Create a Chainguard Dockerfile for this Python service."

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
4. **Packages resolve through the organization's index** (`{{PYPI_INDEX_URL}}`; see
   organization.md §4). No direct calls to pypi.org or GitHub during the build.
5. **Always multi-stage:** the `python:<tag>-dev` image for the build stage (has pip, a
   shell, and build headers), the minimal `python:<tag>` image for the runtime stage
   (no pip, no shell, no package manager).
6. **The `-dev` build image runs as non-root (UID 65532) by default.** Create the
   virtualenv **under `WORKDIR`** (e.g. `/app/venv`) so no root access is needed. Add
   `USER root` at the top of the **build stage only** if it must install OS packages
   (`apk add`) or write outside `WORKDIR`. Nothing from the build stage's user carries
   over. `COPY` always writes files as root, so give a build-stage `COPY`
   `--chown=65532:65532` when the build must modify what it copied.
7. **Never `USER root` in the final stage.** The runtime runs as UID/GID 65532: write
   `USER 65532`, never a user name. The account behind that UID is named differently
   from image to image (`nonroot`, `node`, `java`), and a name the image does not have
   still builds, then fails when the container starts (`unable to find user`).
8. **No `RUN`, package installs, `chmod`, `curl`, or shell steps in the final stage.**
   All install/compile/prepare work happens in the build stage.
9. **Ports follow organization.md §7.** Default: privileged ports (< 1024) are rewritten
   to 8080 with the original recorded in a comment above `EXPOSE`; remind the user to
   update Service/ingress `targetPort` and the port the app server binds (gunicorn/
   uvicorn flags or app config). Non-privileged ports are preserved.
10. **Copy artifacts with ownership:** `COPY --chown=65532:65532 --from=build ...`.
11. **`HEALTHCHECK` never survives migration.** The runtime image has no shell or curl;
    remove the instruction and recommend Kubernetes liveness/readiness HTTP probes.
12. **Apply the organization's label, tag/digest, certificate, and network policies**
    (organization.md §5, §6, §8, §9).
13. **FIPS:** if the workload matches the FIPS policy in organization.md §10, use the
    `python-fips` image from the mirror (verify per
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
   project has **no Dockerfile**, determine the entry point and dependency format
   (`requirements.txt`, `pyproject.toml` with poetry/uv, `setup.py`) and create
   `Dockerfile.chainguard` from scratch using the template below.
2. **Read and analyze.** Identify: Python version, dependency tool, every base image and
   tag, build vs. runtime steps, OS package installs (`apt`/`apk` — split into
   build-time headers vs. runtime shared libraries), `USER`, `EXPOSE` ports,
   `HEALTHCHECK`, `ENTRYPOINT`/`CMD`, the app server (gunicorn/uvicorn/celery/plain
   script), and any runtime shell-outs to OS utilities.
3. **Map the base images** using the table below, applying any catalog name overrides.
4. **Wire package resolution** to `{{PYPI_INDEX_URL}}` (snippet below).
5. **Generate `Dockerfile.chainguard`:** venv built under `WORKDIR` in the `-dev` stage,
   copied whole into the minimal runtime stage, `USER 65532`, ports per rule 9,
   `COPY --chown`, labels per organization.md §9.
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
| `python:<v>` / `python:<v>-slim` / `python:<v>-alpine` | `python:<minor>-dev` | `python:<minor>` |
| `ubuntu`/`debian` + `apt install python3` | `python:<minor>-dev` | `python:<minor>` |
| FIPS-required workload | `python-fips:<minor>-dev` | `python-fips:<minor>` |

`<minor>` is the Python version from the original image at major.minor precision (e.g.
`python:3.12-slim` → `python:3.12`). **Verify what your catalog actually publishes** and
follow the tag/digest policy in organization.md §8.

## Package resolution

Point pip at the organization's index in the build stage:

```dockerfile
ENV PIP_INDEX_URL={{PYPI_INDEX_URL}}
```

For poetry/uv, configure the same index (`poetry source add --priority=primary org
{{PYPI_INDEX_URL}}`, or `UV_DEFAULT_INDEX={{PYPI_INDEX_URL}}`). If the index requires
authentication or a custom CA, follow organization.md §3 and §6: credentials enter the
build via a BuildKit secret mount — e.g. a `.netrc` mounted per §3.2 — never via a
credential in `PIP_INDEX_URL`, a `COPY`, or a build arg. Never use `PIP_TRUSTED_HOST`
to bypass TLS.

## Rules specific to Python

- Do all `pip install` in the `-dev` build stage; the runtime image has **no pip**.
- Move dependencies with a **virtualenv under `WORKDIR`**: create `/app/venv` in the
  build stage, install into it, copy the whole directory into the runtime stage, and
  prepend `/app/venv/bin` to `PATH` in both stages. (Do not create the venv at `/` —
  the non-root build user cannot write there.)
- Packages with C extensions compile in the `-dev` stage (it has the build headers);
  the compiled artifacts travel inside the venv. Wheels built against musl (an
  `-alpine` source image) must be reinstalled, never copied across — Chainguard images
  are glibc-based.
- Set `PYTHONUNBUFFERED=1` so logs stream to stdout immediately — essential for
  shell-less troubleshooting via `kubectl logs`.
- The minimal `python` image's entrypoint is `python`; pass only the script/args. App
  servers installed in the venv (gunicorn, uvicorn, celery) are invoked by absolute
  path as the `ENTRYPOINT`, e.g. `["/app/venv/bin/gunicorn", ...]`.

## Target template

```dockerfile
# --- Build stage: python-dev has pip + shell + build headers ---
FROM {{ORG_REGISTRY}}/python:3.12-dev AS build
# USER root  # uncomment only if this stage runs `apk add` or writes outside WORKDIR
WORKDIR /app
ENV PIP_INDEX_URL={{PYPI_INDEX_URL}}
RUN python -m venv /app/venv
ENV PATH="/app/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

# --- Runtime stage: minimal python, non-root, no pip/shell ---
FROM {{ORG_REGISTRY}}/python:3.12
# LABEL block per organization.md §9
WORKDIR /app
USER 65532
COPY --chown=65532:65532 --from=build /app /app
ENV PATH="/app/venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1
# Original image used port 80; a non-root process cannot bind ports <1024 on Kubernetes.
EXPOSE 8080
ENTRYPOINT ["python", "main.py"]

# --- Verify locally (organization.md §12) ---
# docker build -f Dockerfile.chainguard -t <app>:cg-verify .
# docker run --rm -d --name cg-verify -p 8080:8080 <app>:cg-verify
# curl -fsS http://localhost:8080/<health-path> && docker logs cg-verify   # no shell inside; test from the host
```

Adjust the dependency handling (`requirements.txt` vs `pyproject.toml`/poetry/uv), the
Python version, the port, and the entrypoint to match the project — e.g.
`ENTRYPOINT ["/app/venv/bin/gunicorn", "--bind", "0.0.0.0:8080", "app.wsgi"]` for a
gunicorn-served web app.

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
| `ALG-PY-01` | `hashlib\.(md5\|sha1)\(`; `hashlib\.new\(["'](md4\|md5\|sha1)` | MD4, MD5, and SHA-1 digests. Broken for signatures, MACs, and passwords; a plain checksum or cache key is a `decision` |
| `ALG-PY-02` | `hmac\.new\([^)]*(md5\|sha1)`; `pbkdf2_hmac\(["'](md5\|sha1)` | A MAC or key derivation built on a weak digest |
| `ALG-PY-03` | `algorithms\.(ARC4\|TripleDES\|Blowfish\|CAST5\|IDEA)`; `hashes\.(MD5\|SHA1)\(` | Broken or legacy ciphers and digests used through the `cryptography` package |
| `RNG-PY-01` | `random\.(random\|randint\|choice\|choices\|getrandbits\|randbytes)\(` | A predictable generator. A finding only when it produces a token, key, password, salt, or session ID — use `secrets` |
| `TLS-PY-01` | `ssl\.PROTOCOL_(SSLv2\|SSLv3\|TLSv1\|TLSv1_1)\b`; `_create_unverified_context`; `verify *= *False`; `check_hostname *= *False` | TLS below 1.2, or certificate verification switched off |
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
- [ ] pip/poetry/uv resolve only via `{{PYPI_INDEX_URL}}`.
- [ ] Multi-stage: `-dev` build stage + minimal runtime stage.
- [ ] Venv created under `WORKDIR` (`/app/venv`) and copied whole; `PATH` set in both
      stages.
- [ ] `USER root` in the build stage only where actually needed; final stage is
      `USER 65532` with no `RUN` steps.
- [ ] Ports handled per organization.md §7 (privileged ports rewritten, original in a
      comment).
- [ ] Artifacts copied with `--chown=65532:65532`.
- [ ] Labels per organization.md §9; tags/digests per §8; certificates per §6.
- [ ] No credentials in any stage: authenticated fetches use BuildKit secret mounts
      per organization.md §3; build args carry no secrets.
- [ ] `HEALTHCHECK` removed; Kubernetes probes recommended instead.
- [ ] `PYTHONUNBUFFERED=1` set; writable paths limited to `/tmp` or an explicit volume.
- [ ] Musl-built wheels reinstalled, never copied from an alpine image.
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
   will fail without a shell, OS packages the app imports at runtime (shared libraries
   that must be flagged or sourced per organization.md), removed `HEALTHCHECK`,
   rewritten ports (update Service/ingress `targetPort` and the app server bind), and
   anything needing a human decision.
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
