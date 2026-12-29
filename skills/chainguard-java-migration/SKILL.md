---
name: chainguard-java-migration
description: 'Migrate a Java project or Dockerfile (Maven, Gradle, Spring Boot, Quarkus, plain JAR) to Chainguard Containers: multi-stage, minimal distroless runtime, non-root, pulled from the organization''s Chainguard registry, with dependencies resolved through the organization''s artifact repositories. Use when a user asks to migrate/convert/harden a Java project or Dockerfile to Chainguard, move off openjdk/eclipse-temurin/amazoncorretto/maven/gradle/alpine/ubuntu base images, make a Java container distroless or non-root, or says "migrate this project to Chainguard" in a Java repository. Also creates a Dockerfile.chainguard for Java projects that have no Dockerfile yet. Always writes a new Dockerfile.chainguard and never edits the original.'
argument-hint: 'path to the Dockerfile or project to migrate (optional)'
---

# Chainguard Java Migration

Convert a Java project or Dockerfile that uses public base images (`openjdk`,
`eclipse-temurin`, `amazoncorretto`, `maven`, `gradle`, `ubuntu`, `alpine`, etc.) into a
**Chainguard Containers** build: **multi-stage**, **minimal distroless runtime**,
**non-root**, pulling every image from the organization's Chainguard registry and
resolving every dependency through the organization's artifact repositories.

## Organization configuration — read first

Locate the organization configuration file **before generating anything** — check, in
order:

1. `.chainguard/organization.md` at the root of the repository/workspace you are
   working in (recommended: one shared copy per repo, read by every installed skill),
2. `~/.chainguard/organization.md` (personal/user-level installs),
3. `references/organization.md` inside this skill's directory (self-contained bundle).

Use the first file found. It defines every `{{TOKEN}}` used below (registry, artifact repositories,
catalog location) and the organization's policies for authentication, network,
certificates, ports, tags/digests, labels, FIPS, and escalation. If no file is found, or any value this skill
needs (organization.md lists the sections each skill reads) is still marked
`EXAMPLE — REPLACE`, stop and tell the user the skill is not yet configured for
their organization — never generate from example values.

## When to use

- "Migrate / convert / harden this project (or Dockerfile) to Chainguard."
- "Move this image off Docker Hub / openjdk / temurin to our Chainguard registry."
- "Make this Java container distroless / non-root / near-zero-CVE."
- "Create a Chainguard Dockerfile for this Java service."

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
4. **Dependencies resolve through the organization's artifact repositories** (Maven and
   Gradle via `{{MAVEN_REPO_URL}}`; see organization.md §4). No direct calls to Maven
   Central, the Gradle Plugin Portal, or GitHub releases during the build.
5. **Always multi-stage:** a JDK/Maven/Gradle `-dev` image for the build stage (has a
   shell and package manager), a minimal **JRE** image for the runtime stage (no shell,
   no package manager, no compiler).
6. **The `-dev` build image runs as non-root (UID 65532) by default.** If the build
   stage installs packages (`apk add`) or writes outside `WORKDIR`, add `USER root` at
   the top of the **build stage only**. Nothing from the build stage's user carries over.
   `COPY` always writes files as root, so give a build-stage `COPY`
   `--chown=65532:65532` when the build must modify what it copied.
7. **Never `USER root` in the final stage.** The runtime runs as UID/GID 65532: write
   `USER 65532`, never a user name. The account behind that UID is named differently
   from image to image (`nonroot`, `node`, `java`), and a name the image does not have
   still builds, then fails when the container starts (`unable to find user`).
8. **No `RUN`, package installs, `chmod`, `curl`, or shell steps in the final stage.**
   All compile/package/prepare work happens in the build stage.
9. **Ports follow organization.md §7.** Default: privileged ports (< 1024) are rewritten
   to 8080 with the original recorded in a comment above `EXPOSE`; remind the user to
   update Service/ingress `targetPort` and any port the app binds in its own config
   (`server.port` / `SERVER_PORT` for Spring Boot). Non-privileged ports are preserved.
10. **Copy artifacts with ownership:** `COPY --chown=65532:65532 --from=build ...`.
11. **`HEALTHCHECK` never survives migration.** The runtime image has no shell or curl;
    remove the instruction and recommend Kubernetes liveness/readiness HTTP probes.
12. **Apply the organization's label, tag/digest, certificate, and network policies**
    (organization.md §5, §6, §8, §9).
13. **FIPS:** if the source image is FIPS-based or the workload matches the FIPS policy
    in organization.md §10, load [references/java-fips.md](./references/java-fips.md)
    and use the `-fips` images and rules there.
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
   project has **no Dockerfile**, confirm the entrypoint and build tool from the project
   itself (`pom.xml`, `build.gradle(.kts)`, `settings.gradle`) and create
   `Dockerfile.chainguard` from scratch using the template below.
2. **Read and analyze.** Identify: build tool (Maven wrapper, Maven, Gradle wrapper,
   Gradle, pre-built JAR), Java version, every base image and tag, build vs. runtime
   steps, `RUN` package installs, `USER`, `EXPOSE` ports, `HEALTHCHECK`,
   `ENTRYPOINT`/`CMD`, and any runtime shell-outs to OS utilities.
3. **Decide FIPS or not** (rule 13).
4. **Map the base images** using the table below, applying any catalog name overrides.
5. **Wire dependency resolution** to the organization's repositories (snippets below) so
   the build never touches public upstreams. Note that the Maven/Gradle **wrappers
   download their own distribution** — point `distributionUrl`
   (`gradle/wrapper/gradle-wrapper.properties`) at `{{GRADLE_DISTRIBUTION_URL}}`, or
   build with the `maven`/`gradle` images so no wrapper download is needed. If those
   images are not mirrored, pick the build stage per "Build-tool fallback" below.
6. **Generate `Dockerfile.chainguard`:** build stage on the `-dev` image, runtime stage
   on the JRE image, `USER 65532`, ports per rule 9, `COPY --chown`, labels per
   organization.md §9, and only the finished JAR/dist crossing stages.
7. **Verify.** Confirm every image and tag exists per organization.md §2 (internal
   catalog docs, or `docker manifest inspect` against the mirror). Then run the local
   developer loop per organization.md §12 when the environment permits: **build** the
   image, **run** the container, and **smoke-test** the application from the host on
   its port. Report each step's outcome; if a step cannot run locally, report it as
   skipped or delegated (e.g. to CI) per §12 — never silently.
8. **Crypto check** (section below), in the mode organization.md §10.6 sets.
9. **Report** (format below).

## Image selection

Default Chainguard image names. Availability is defined by the organization's internal
catalog docs and mirror — verify per organization.md §2 (internal docs at `{{CATALOG}}`
first, then `docker manifest inspect` against the registry) and apply any §2 name
overrides. Per-image usage documentation is public at <https://images.chainguard.dev/> —
useful for how an image behaves, never proof the organization mirrors it. All names are
relative to `{{ORG_REGISTRY}}/`.

| Original (public) | Build stage (`-dev`) | Runtime stage |
|---|---|---|
| `openjdk:<v>` / `eclipse-temurin:<v>` / `amazoncorretto:<v>` | `jdk:openjdk-<major>-dev` | `jre:openjdk-<major>` |
| `maven:<v>-jdk-<major>` (build stage) | `maven:openjdk-<major>-dev` | `jre:openjdk-<major>` |
| `gradle:<v>-jdk<major>` (build stage) | `gradle:openjdk-<major>-dev` | `jre:openjdk-<major>` |
| `ubuntu`/`alpine`/`debian` running `java -jar` | `jdk:openjdk-<major>-dev` | `jre:openjdk-<major>` |
| FIPS-required workload | `jdk-fips:openjdk-<major>-dev` | `jre-fips:openjdk-<major>` (see references/java-fips.md) |

`<major>` is the Java major version from the original image (e.g.
`eclipse-temurin:21-jdk` → `jre:openjdk-21`). Tag forms shown are the Chainguard
convention — **verify what your catalog actually publishes** and follow the tag/digest
policy in organization.md §8.

If the mirror does not carry `maven`/`gradle` images, fall back to building on
`jdk:openjdk-<major>-dev` and sourcing the build tool from the organization's
repositories — see "Build-tool fallback" below. Never substitute a Docker Hub `maven`
or `gradle` image.

## Build-tool fallback — when `maven`/`gradle` images are not mirrored

The preferred build stage is the mirrored `maven`/`gradle` image. When the mirror only
carries `jdk`, get the build tool onto `jdk:openjdk-<major>-dev` in this preference
order — every option sources exclusively from the organization's repositories
(organization.md §4), **never** from Docker Hub, `apache.org`, `services.gradle.org`,
or GitHub releases:

1. **The project's wrapper (`./mvnw` / `./gradlew`)** — no install step, and the tool
   version is pinned by the project. Point the wrapper's `distributionUrl`
   (`.mvn/wrapper/maven-wrapper.properties` / `gradle/wrapper/gradle-wrapper.properties`)
   at `{{MAVEN_DISTRIBUTION_URL}}` / `{{GRADLE_DISTRIBUTION_URL}}` so the wrapper
   downloads through the organization, then verify the wrapper's recorded checksum
   (`distributionSha256Sum`) is present.
2. **`apk add maven` / `apk add gradle` in the build stage** (requires `USER root` in
   that stage) — only if the organization mirrors the apk packages (organization.md §4
   names the apk repository; if it doesn't, this option is unavailable — do not point
   apk at a public repository).
3. **Distribution archive from the organization's repository** — fetch the official
   tarball/zip that the platform team has proxied into `{{MAVEN_DISTRIBUTION_URL}}` /
   `{{GRADLE_DISTRIBUTION_URL}}`, verify its checksum, and unpack it in the build stage.

If none of these paths exist in the organization, emit
`MISSING: maven/gradle build image or trusted build-tool source for Java builds` and
stop.

Fallback build stage using the Maven wrapper (option 1):

```dockerfile
# --- Build stage: jdk-dev + project wrapper (maven image not mirrored) ---
FROM {{ORG_REGISTRY}}/jdk:openjdk-21-dev AS build
WORKDIR /src
# maven-wrapper.properties distributionUrl must point at {{MAVEN_DISTRIBUTION_URL}}
COPY .mvn/ .mvn/
COPY mvnw settings.xml pom.xml ./
RUN ./mvnw -s settings.xml dependency:go-offline
COPY src ./src
RUN ./mvnw -s settings.xml package -DskipTests
```

The Gradle equivalent copies `gradle/`, `gradlew`, and the build files, with
`gradle-wrapper.properties` pointing at `{{GRADLE_DISTRIBUTION_URL}}`, and runs
`./gradlew build -x test --no-daemon`. The runtime stage is identical to the main
template either way — the fallback changes only how the build stage gets its tooling.

## Dependency resolution

Maven — copy a `settings.xml` into the build stage and use it explicitly:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>org-artifacts</id>
      <mirrorOf>*</mirrorOf>
      <url>{{MAVEN_REPO_URL}}</url>
    </mirror>
  </mirrors>
</settings>
```

Gradle — force all repositories to the organization's repository in
`settings.gradle(.kts)`:

```groovy
dependencyResolutionManagement {
  repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
  repositories {
    maven { url = uri("{{MAVEN_REPO_URL}}") }
  }
}
pluginManagement {
  repositories {
    maven { url = uri("{{MAVEN_REPO_URL}}") }
  }
}
```

If the repository requires authentication or a custom CA, follow organization.md §3 and
§6: a `settings.xml` carrying `<server>` credentials enters the build via a BuildKit
secret mount (§3.2), never `COPY`; build args carry only non-secret values. Never embed
credentials in the Dockerfile or disable TLS verification.

## Rules specific to Java

- Run the full build (`mvn package` / `gradle build`) in the `-dev` build stage; only
  the resulting JAR (or unpacked layers) crosses into the runtime stage.
- The JVM writes temp files: keep writable paths limited to `/tmp` (e.g.
  `-Djava.io.tmpdir=/tmp`) or an explicit volume so the image stays compatible with a
  read-only root filesystem.
- For Spring Boot, prefer layered-jar extraction in the build stage for better layer
  caching; the runtime `ENTRYPOINT` stays `java -jar` (or `java org.springframework.boot.loader.launch.JarLauncher` for extracted layouts).
- Application keystores/truststores are prepared in the build stage or mounted at
  deploy time per organization.md §6 — never generated at runtime (no shell).

## Target template (Maven)

```dockerfile
ARG APP_VERSION=1.0.0

# --- Build stage: -dev image has shell + JDK/Maven tooling ---
FROM {{ORG_REGISTRY}}/maven:openjdk-21-dev AS build
# USER root  # uncomment only if this stage runs `apk add` or writes outside WORKDIR
WORKDIR /src
COPY settings.xml pom.xml ./
RUN mvn -s settings.xml dependency:go-offline
COPY src ./src
RUN mvn -s settings.xml package -DskipTests -o

# --- Runtime stage: minimal JRE, no shell, non-root ---
FROM {{ORG_REGISTRY}}/jre:openjdk-21
ARG APP_VERSION
# LABEL block per organization.md §9
WORKDIR /app
USER 65532
COPY --chown=65532:65532 --from=build /src/target/app.jar /app/app.jar
# Original image used port 80; a non-root process cannot bind ports <1024 on Kubernetes.
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]

# --- Verify locally (organization.md §12) ---
# docker build -f Dockerfile.chainguard -t <app>:cg-verify .
# docker run --rm -d --name cg-verify -p 8080:8080 <app>:cg-verify
# curl -fsS http://localhost:8080/<health-path> && docker logs cg-verify   # no shell inside; test from the host
```

For Gradle, swap the build stage to `gradle:openjdk-21-dev`, run
`gradle build -x test --no-daemon`, and copy from `build/libs/`. Adjust the JAR name,
Java major version, and port to match the project.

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
| `ALG-JAVA-01` | `MessageDigest\.getInstance\("(MD2\|MD5\|SHA-?1)"` | Weak digests. Broken for signatures, MACs, and passwords; a plain checksum or cache key is a `decision` |
| `ALG-JAVA-02` | `Cipher\.getInstance\("(DES\|DESede\|TripleDES\|RC2\|RC4\|ARCFOUR\|Blowfish)`; `Cipher\.getInstance\("AES"\)` | Broken ciphers. A bare `"AES"` silently means ECB mode |
| `ALG-JAVA-03` | `"(MD5\|SHA1)with(RSA\|ECDSA\|DSA)"`; `"HmacMD5"` | Signatures and MACs over MD5 or SHA-1 |
| `ALG-JAVA-05` | `initialize\((512\|768\|1024)\b` | Keys shorter than 2048 bits |
| `RNG-JAVA-01` | `new Random\(`; `Math\.random\(` | A predictable generator. A finding only when it produces a key or token — use `new SecureRandom()` |
| `TLS-JAVA-01` | `SSLContext\.getInstance\("(SSL\|TLSv1\|TLSv1\.1)"\)` | TLS below 1.2. Also look for a trust manager whose `checkServerTrusted` is empty |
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
- [ ] Maven/Gradle resolve only via `{{MAVEN_REPO_URL}}`; wrapper distributions per
      organization.md §4.
- [ ] Multi-stage: `-dev` build stage + minimal JRE runtime stage.
- [ ] Build tool sourced per the preference order: mirrored `maven`/`gradle` image,
      else `jdk:*-dev` + wrapper/apk/archive from the organization's repositories —
      never a public image or download.
- [ ] `USER root` in the build stage only where actually needed; final stage is
      `USER 65532` with no `RUN` steps.
- [ ] Ports handled per organization.md §7 (privileged ports rewritten, original in a
      comment).
- [ ] Artifacts copied with `--chown=65532:65532`.
- [ ] Labels per organization.md §9; tags/digests per §8; certificates per §6.
- [ ] No credentials in any stage: authenticated fetches use BuildKit secret mounts
      per organization.md §3; build args carry no secrets.
- [ ] `HEALTHCHECK` removed; Kubernetes probes recommended instead.
- [ ] JVM writable paths limited to `/tmp` or an explicit volume.
- [ ] FIPS workloads follow references/java-fips.md.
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
   will fail without a shell, removed `HEALTHCHECK`, rewritten ports (update
   Service/ingress `targetPort` and app config), and anything needing a human decision.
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
