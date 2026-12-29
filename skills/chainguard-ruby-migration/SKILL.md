---
name: chainguard-ruby-migration
description: 'Migrate a Ruby project or Dockerfile (Bundler, Rails, Sinatra, Rack/Puma, Sidekiq, plain scripts) to Chainguard Containers: multi-stage, minimal distroless runtime, non-root, pulled from the organization''s Chainguard registry, with gems resolved through the organization''s RubyGems repository. Use when a user asks to migrate/convert/harden a Ruby or Rails project or Dockerfile to Chainguard, move off ruby/ruby-slim/ruby-alpine/ubuntu/debian base images, make a Ruby container distroless or non-root, or says "migrate this project to Chainguard" in a Ruby repository. Also creates a Dockerfile.chainguard for Ruby projects that have no Dockerfile yet. Always writes a new Dockerfile.chainguard and never edits the original.'
argument-hint: 'path to the Dockerfile or project to migrate (optional)'
---

# Chainguard Ruby Migration

Convert a Ruby project or Dockerfile that uses public base images (`ruby`,
`ruby:*-slim`, `ruby:*-alpine`, `ubuntu`, `debian`, etc.) into a **Chainguard
Containers** build: **multi-stage**, **minimal distroless runtime**, **non-root**,
pulling every image from the organization's Chainguard registry and resolving every gem
through the organization's RubyGems repository.

## Organization configuration — read first

Locate the organization configuration file **before generating anything** — check, in
order:

1. `.chainguard/organization.md` at the root of the repository/workspace you are
   working in (recommended: one shared copy per repo, read by every installed skill),
2. `~/.chainguard/organization.md` (personal/user-level installs),
3. `references/organization.md` inside this skill's directory (self-contained bundle).

Use the first file found. It defines every `{{TOKEN}}` used below (registry, RubyGems
repository, catalog location) and the organization's policies for authentication,
network, certificates, ports, tags/digests, labels, FIPS, and escalation. If no file is
found, or any value this skill needs (organization.md lists the sections each skill
reads) is still marked `EXAMPLE — REPLACE`, stop and tell the user the skill is not yet
configured for their organization — never generate from example values.

## When to use

- "Migrate / convert / harden this project (or Dockerfile) to Chainguard."
- "Move this image off Docker Hub / ruby-slim / ruby-alpine to our Chainguard registry."
- "Make this Ruby / Rails container distroless / non-root / near-zero-CVE."
- "Create a Chainguard Dockerfile for this Ruby service."

Not for JRuby: a JRuby application runs on the JVM and needs a Java runtime image. Emit
`MISSING: JRuby runtime path needed for <service>` and stop.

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
4. **Gems resolve through the organization's RubyGems repository**
   (`{{RUBYGEMS_URL}}`; see organization.md §4). No direct calls to rubygems.org or
   GitHub during the build — that includes `git:`/`github:` gems in the Gemfile and
   Bundler fetching its own version.
5. **Always multi-stage:** the `ruby:<tag>-dev` image for the build stage (has
   Bundler, a compiler, and a shell), the minimal `ruby:<tag>` image for the runtime
   stage (no Bundler, no compiler, no shell, no package manager).
6. **The `-dev` build image runs as non-root (UID 65532) by default.** Install gems
   **under `WORKDIR`** (`GEM_HOME=/app/vendor`) so no root access is needed. Add
   `USER root` at the top of the **build stage only** if it must install OS packages
   (`apk add`, for native-extension headers) or write outside `WORKDIR`. Nothing from
   the build stage's user carries over. `COPY` always writes files as root, so
   build-stage `COPY` lines carry `--chown=65532:65532`: asset precompilation and
   Bootsnap write into the copied source tree.
7. **Never `USER root` in the final stage.** The runtime runs as UID/GID 65532: write
   `USER 65532`, never a user name. The account behind that UID is named differently
   from image to image (`nonroot`, `node`, `java`), and a name the image does not have
   still builds, then fails when the container starts (`unable to find user`).
8. **No `RUN`, package installs, `chmod`, `curl`, or shell steps in the final stage.**
   All install/compile/precompile work happens in the build stage.
9. **Ports follow organization.md §7.** Default: privileged ports (< 1024) are rewritten
   to 8080 with the original recorded in a comment above `EXPOSE`; remind the user to
   update Service/ingress `targetPort` and the port the app server binds (Puma/Rails
   `-p` flag, `PORT`, or `config/puma.rb`). Non-privileged ports are preserved.
10. **Copy artifacts with ownership:** `COPY --chown=65532:65532 --from=build ...`.
11. **`HEALTHCHECK` never survives migration.** The runtime image has no shell or curl;
    remove the instruction and recommend Kubernetes liveness/readiness HTTP probes.
12. **Apply the organization's label, tag/digest, certificate, and network policies**
    (organization.md §5, §6, §8, §9).
13. **FIPS:** Chainguard's documented FIPS language runtimes do not list Ruby, so do
    not assume a `ruby-fips` image exists. If the workload matches the FIPS policy in
    organization.md §10, use a FIPS Ruby image only if the catalog carries one (verify
    per organization.md §2); otherwise emit `MISSING: FIPS Ruby runtime needed for
    <service>` and stop. Never run a FIPS workload on the standard `ruby` image.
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
   project has **no Dockerfile**, determine the entry point and app type from the
   project (`Gemfile`, `config.ru`, `bin/rails`, `config/puma.rb`, `Procfile`) and
   create `Dockerfile.chainguard` from scratch using the template below.
2. **Read and analyze.** Identify: Ruby version (`.ruby-version`, the `ruby` line in
   the Gemfile, `FROM` tag), Bundler version (`BUNDLED WITH` in `Gemfile.lock`),
   `PLATFORMS` in `Gemfile.lock`, gems with native extensions (nokogiri, pg, mysql2,
   ffi, bcrypt, sassc), `git:`/`github:`/`path:` gems, a `vendor/cache` directory,
   every base image and tag, OS package installs (`apt`/`apk` — split into build-time
   headers vs. runtime shared libraries), `USER`, `EXPOSE` ports, `HEALTHCHECK`,
   `ENTRYPOINT`/`CMD`, the app server (Puma, Unicorn, Passenger, Sidekiq, plain
   script), asset compilation and whether it needs Node.js, and any runtime shell-outs
   (backticks, `system`, `Open3`).
3. **Map the base images** using the table below, applying any catalog name overrides.
4. **Wire gem resolution** to `{{RUBYGEMS_URL}}` (snippets below).
5. **Generate `Dockerfile.chainguard`:** gems installed under `WORKDIR` in the `-dev`
   stage, the whole application directory copied into the minimal runtime stage,
   `USER 65532`, ports per rule 9, `COPY --chown`, labels per organization.md §9.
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
| `ruby:<v>` / `ruby:<v>-slim` / `ruby:<v>-alpine` | `ruby:<minor>-dev` | `ruby:<minor>` |
| `ubuntu`/`debian` + `apt install ruby` | `ruby:<minor>-dev` | `ruby:<minor>` |
| `rails` / framework images built on `ruby` | `ruby:<minor>-dev` | `ruby:<minor>` |
| FIPS-required workload | see guardrail 13 | see guardrail 13 |

`<minor>` is the Ruby version from the original image at major.minor precision (e.g.
`ruby:3.4-slim` → `ruby:3.4`). **Verify what your catalog actually publishes** and
follow the tag/digest policy in organization.md §8.

## Gem resolution

Point RubyGems and Bundler at the organization's repository in the build stage. A
Bundler mirror reroutes every `source "https://rubygems.org"` in the Gemfile without
editing the Gemfile or `Gemfile.lock`:

```dockerfile
RUN bundle config set --local mirror.https://rubygems.org {{RUBYGEMS_URL}}
RUN gem install bundler --clear-sources --source {{RUBYGEMS_URL}}
```

The mirror is a project-level setting (`--local`, written to `/app/.bundle/config`): it
holds no credential, and it stays in force when a credential file is mounted over the
user-level config.

If the repository requires authentication or a custom CA, follow organization.md §3 and
§6. Bundler and RubyGems read credentials from different places, so an authenticated
repository needs one BuildKit secret mount (§3.2) for each:

- **`bundle install`** — a Bundler config file holding the host credential, named by
  `BUNDLE_USER_CONFIG`.
- **`gem install bundler`** — a `.gemrc` whose `:sources:` entry carries the
  credential, named by `GEMRC`. Drop `--clear-sources --source` from the command so
  the mounted file supplies the source.

Never put a credential in the mirror URL, a `COPY`, or a build arg, and never set
`BUNDLE_SSL_VERIFY_MODE=0` or `:ssl_verify_mode: 0` to bypass TLS.

Three things reach past the mirror and must be dealt with explicitly:

- **`git:` / `github:` gems** clone from a git host during `bundle install`. Report
  each one: it must come from an internal git mirror, be published to
  `{{RUBYGEMS_URL}}`, or be vendored. Never leave a GitHub fetch in the build.
- **Bundler's version switch.** When `Gemfile.lock` names a Bundler version that is
  not installed, Bundler fetches it for itself. Install the locked version up front
  through the organization's repository so it has nothing to fetch (see the template).
- **`vendor/cache`.** If the repository vendors its gems (`bundle cache`), prefer
  `bundle install --local`: the build then needs no gem repository at all.

## Rules specific to Ruby

- Do all `bundle install` / `gem install` in the `-dev` build stage; the runtime image
  has **no Bundler, no compiler, and no shell**.
- Move dependencies by installing them **under `WORKDIR`**: set `GEM_HOME=/app/vendor`
  in **both** stages, install in the build stage, and copy the directory across.
  Install Bundler into the same `GEM_HOME` so it travels with the application.
- **Do not set `GEM_PATH`.** It replaces RubyGems' default search path instead of
  adding to it, which hides the gems that ship with Ruby — Bundler included — and
  `bundle` then fails with `can't find gem bundler`. `GEM_HOME` alone adds the
  application directory and keeps the defaults. Remove a `GEM_PATH` (or `BUNDLE_PATH`)
  carried over from the source Dockerfile, and report a committed `.bundle/config`
  that sets a different install path.
- **Start everything through the interpreter.** The runtime image has no shell and no
  `env`, so a script that relies on its `#!/usr/bin/env ruby` line will not start. The
  image's entrypoint is `ruby`; pass the script by path:
  `ENTRYPOINT ["ruby", "/app/vendor/bin/bundle", "exec", "puma", "-p", "8080"]`, or
  `ENTRYPOINT ["ruby", "bin/rails", "server", "-b", "0.0.0.0", "-p", "8080"]` for
  Rails. Never `sh -c`, never a wrapper shell script.
- **Lockfile platforms.** Chainguard images are glibc-based. A `Gemfile.lock` whose
  `PLATFORMS` lists only musl (`x86_64-linux-musl`, from an `-alpine` image) or only a
  developer's macOS platform will fail a frozen install. Report it as a required
  change — `bundle lock --add-platform x86_64-linux aarch64-linux`, committed by the
  team — rather than unfreezing the install to get past it.
- **Native extensions** compile in the `-dev` stage. Their build-time headers come
  from `apk add` in the build stage, which needs `USER root` there and the apk
  repository named in organization.md §4. Their **runtime** shared libraries (libpq,
  libxml2, libyaml, and so on) are a separate question: check each compiled extension
  with `ldd` in the build stage. A library the runtime image lacks must come from a
  platform-built image (Custom Assembly, organization.md §2) — emit `MISSING:` for it.
  Never `apk add` in the final stage, and never copy gems compiled against musl.
- **Assets and Node.js.** Precompile assets in the build stage
  (`bundle exec rails assets:precompile`). If that needs Node.js, do it in a separate
  `node:<major>-dev` stage following the organization's npm registry rules
  (organization.md §4), and copy only `public/assets` (or the build output) across.
- **Logs to stdout.** Ruby buffers standard output when it is not a terminal. Report
  if the application does not set `$stdout.sync = true` early in boot (or log through
  a logger that does): without it, logs arrive late in `kubectl logs`, the only place
  you can read them without a shell. Rails needs `RAILS_LOG_TO_STDOUT=1` on versions
  before 7.1.
- **Writable paths.** Rails and Puma write PID files, caches, and sockets under
  `tmp/`. Keep writes to `/tmp` or an explicit volume mounted at `/app/tmp` so the
  image stays compatible with a read-only root filesystem.
- **Time zones.** If the application uses TZInfo (Rails and ActiveSupport do) and the
  runtime image carries no zoneinfo files, add the `tzinfo-data` gem for all platforms
  rather than copying zoneinfo across.
- Set `RACK_ENV=production` (and `RAILS_ENV=production` for Rails) in the runtime
  stage, and keep `BUNDLE_WITHOUT=development:test` identical in both stages —
  Bundler refuses to boot if the runtime expects groups the build did not install.

## Target template (Rack / Puma web service)

```dockerfile
# --- Build stage: ruby-dev has gem + bundler + shell ---
FROM {{ORG_REGISTRY}}/ruby:3.4-dev AS build
# USER root  # uncomment only if this stage runs `apk add` or writes outside WORKDIR
WORKDIR /app
ENV GEM_HOME=/app/vendor
ENV BUNDLE_FROZEN=1 \
    BUNDLE_WITHOUT=development:test
COPY --chown=65532:65532 Gemfile Gemfile.lock ./
RUN bundle config set --local mirror.https://rubygems.org {{RUBYGEMS_URL}}
# Install the Bundler version the lockfile names, through the organization's repository,
# so Bundler has no reason to fetch a different version of itself.
RUN gem install bundler --clear-sources --source {{RUBYGEMS_URL}} \
      -v "$(grep -A1 'BUNDLED WITH' Gemfile.lock | tail -n1 | tr -d ' ')" \
    && bundle install
COPY --chown=65532:65532 . .

# --- Runtime stage: minimal ruby, non-root, no Bundler of its own, no shell ---
FROM {{ORG_REGISTRY}}/ruby:3.4
# LABEL block per organization.md §9
WORKDIR /app
USER 65532
ENV GEM_HOME=/app/vendor
ENV BUNDLE_GEMFILE=/app/Gemfile \
    BUNDLE_FROZEN=1 \
    BUNDLE_WITHOUT=development:test \
    RACK_ENV=production
COPY --chown=65532:65532 --from=build /app /app
# Original image used port 80; a non-root process cannot bind ports <1024 on Kubernetes.
EXPOSE 8080
# Started through the interpreter: no shell and no `env` in this image.
ENTRYPOINT ["ruby", "/app/vendor/bin/bundle", "exec", "puma", "-p", "8080"]

# --- Verify locally (organization.md §12) ---
# docker build -f Dockerfile.chainguard -t <app>:cg-verify .
# docker run --rm -d --name cg-verify -p 8080:8080 <app>:cg-verify
# curl -fsS http://localhost:8080/<health-path> && docker logs cg-verify   # no shell inside; test from the host
```

Adjust the Ruby version, the port, and the entrypoint to match the project. For a plain
script, the entrypoint is `["ruby", "main.rb"]` and there is no port. For Rails, add
`RAILS_ENV=production`, precompile assets in the build stage, and start with
`["ruby", "bin/rails", "server", "-b", "0.0.0.0", "-p", "8080"]`.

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
| `MOD-RB-01` | `(^\|[^:])Digest::(MD5\|SHA1)` | Weak digests through Ruby's own `Digest` classes. Broken for signatures, MACs, and passwords; a plain checksum or cache key is a `decision` |
| `ALG-RB-01` | `OpenSSL::Digest(::\|\.new\(["'])(MD4\|MD5\|SHA1)`; `OpenSSL::HMAC.*(md5\|MD5)` | Weak digests through OpenSSL, and a MAC over MD5 |
| `ALG-RB-02` | `OpenSSL::Cipher\.new\(["'](des\|rc4\|bf\|cast)`; `OpenSSL::PKey::(DSA\|RSA)\.(new\|generate)\((512\|1024)` | Broken ciphers, or keys shorter than 2048 bits |
| `RNG-RB-01` | `\brand\(`; `Random\.(new\|rand)` | A predictable generator. A finding only when it produces a secret — use `SecureRandom` |
| `TLS-RB-01` | `VERIFY_NONE`; `ssl_version: *:?(SSLv3\|TLSv1\|TLSv1_1)\b` | Certificate verification switched off, or TLS below 1.2 |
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
- [ ] Gems resolve only via `{{RUBYGEMS_URL}}` (or `vendor/cache` with `--local`);
      every `git:`/`github:` gem reported.
- [ ] Bundler version from `Gemfile.lock` installed up front; `BUNDLE_FROZEN=1`.
- [ ] Multi-stage: `-dev` build stage + minimal runtime stage.
- [ ] Gems installed under `WORKDIR` (`GEM_HOME=/app/vendor`) and copied whole;
      `GEM_HOME` and `BUNDLE_WITHOUT` identical in both stages; `GEM_PATH` not set.
- [ ] `USER root` in the build stage only where actually needed; final stage is
      `USER 65532` with no `RUN` steps.
- [ ] Entrypoint starts through `ruby` with a script path — no shell, no bare
      executable that depends on a shebang.
- [ ] Ports handled per organization.md §7 (privileged ports rewritten, original in a
      comment).
- [ ] Artifacts copied with `--chown=65532:65532`.
- [ ] Labels per organization.md §9; tags/digests per §8; certificates per §6.
- [ ] No credentials in any stage: authenticated fetches use BuildKit secret mounts
      per organization.md §3; build args carry no secrets.
- [ ] `HEALTHCHECK` removed; Kubernetes probes recommended instead.
- [ ] Lockfile `PLATFORMS` include a glibc Linux platform, or the gap is reported.
- [ ] Native extensions checked with `ldd`; missing runtime libraries reported as
      `MISSING:`, none installed in the final stage, none copied from an alpine image.
- [ ] Stdout sync and writable paths (`/tmp` or an explicit volume) addressed.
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
2. **Breaking changes** the team must act on: runtime shell-outs (backticks, `system`,
   `Open3`) that will fail without a shell, scripts started by shebang, lockfile
   platforms to add, runtime shared libraries the minimal image lacks, removed
   `HEALTHCHECK`, rewritten ports (update Service/ingress `targetPort` and the app
   server bind), stdout buffering, and anything needing a human decision.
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
