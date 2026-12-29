# Java FIPS — Chainguard FIPS image rules

Use this recipe when the workload requires FIPS 140-3 validated cryptography: the source
image is already FIPS-based, the workload matches the FIPS policy in the organization
configuration (organization.md §10 — located via the lookup order in SKILL.md), or the
user asks for FIPS. All rules from the main SKILL.md still apply (registry, artifact
repositories, multi-stage, non-root, labels); this file adds the FIPS-specific ones.

If the `chainguard-fips-review` skill is installed, run it over the application code
after the migration: this file covers the image and the Java build, that skill covers
what the code and its dependencies do with cryptography.

## Images

| Purpose | Image (relative to `{{ORG_REGISTRY}}/`) |
|---|---|
| Build stage | `jdk-fips:openjdk-<major>-dev` |
| Runtime stage | `jre-fips:openjdk-<major>` |

Verify both per organization.md §2 (internal catalog docs / mirror). Only `-fips` images
are valid for FIPS workloads. Do not "add FIPS" to a standard image by installing crypto
packages, and never build a FIPS workload on plain `jdk`/`jre` — the validated module
and its JVM configuration only exist in the `-fips` images.

**Build tool:** `jdk-fips` carries the JDK, not Maven or Gradle. Use the project's
wrapper (`./mvnw` / `./gradlew`, with `distributionUrl` pointing at the organization's
repository — SKILL.md "Build-tool fallback", option 1), or a FIPS build-tool image such
as `gradle-fips` when the catalog carries one (verify per §2 — do not assume). Never
drop back to a non-FIPS `maven`/`gradle` image to get the tool: tests and keystore
handling would then run outside the FIPS configuration.

## What the FIPS base gives you

The Chainguard JDK/JRE FIPS images ship the **Bouncy Castle FIPS Java API (BC-FJA)**,
validated under FIPS 140-3, wired in as the JVM's security provider (BCFIPS), with
BCJSSE handling TLS and the JVM restricted to approved algorithms. The application does
not configure any of this — it inherits it from the base image. The certificate numbers
in force are listed in Chainguard's FIPS commitment and recorded in each image's SBOM
as `NIST-CMVP-<number>` packages; quote them from there, not from memory.

Since August 2025 the Java FIPS images carry their own validated entropy source, so
they do not need a host kernel in FIPS mode.

## FIPS guardrails — always apply

1. **Never override the crypto configuration.** Do not replace or edit `java.security`,
   and do not pass `-Djava.security.properties=`, `-Djava.security.provider.*`, or call
   `Security.insertProviderAt(...)` / `Security.addProvider(...)` with non-FIPS
   providers in code.
2. **Never replace `JAVA_TOOL_OPTIONS` or `JDK_JAVA_OPTIONS`.** The Java 17 and 21 FIPS
   images set both, and they carry the FIPS wiring (module path, exports, truststore
   type); replacing either one breaks the image. Append instead — in a Dockerfile
   `ENV JDK_JAVA_OPTIONS="${JDK_JAVA_OPTIONS} -Xmx512m"` — and check Kubernetes
   manifests, Helm values, and CI variables for the same two names, because an `env:`
   entry there replaces the image's value outright. Report every place that sets them.
3. **No non-FIPS Bouncy Castle jars on the classpath.** `bcprov-jdk18on`,
   `bcpkix-jdk18on`, `bctls-jdk18on`, `bcutil-jdk18on` (and the older `-jdk15on`
   variants) shadow the validated provider. The `-fips` artifacts (`bc-fips`,
   `bcpkix-fips`, `bctls-fips`) are the validated ones and are expected. Check in the
   build stage and fail the build on a hit (see the template).
4. **Keystores are BCFKS.** JKS and PKCS12 are not available in FIPS mode. Convert in
   the `jdk-fips` build stage with `keytool -importkeystore ... -deststoretype BCFKS`,
   naming the BCFIPS provider explicitly as the image's public documentation shows, and
   ship the converted keystore. Never convert at runtime (no shell in the final image).
5. **Expect non-approved algorithms to throw.** MD5, DES, RC4, and raw RSA/ECB paths
   fail at runtime with provider exceptions. Search the codebase for
   `MessageDigest.getInstance("MD5")` and similar before migrating, and report each
   hit — these are application changes the team must make, not Dockerfile fixes.
6. **Do not tunnel around FIPS.** No bundling of alternative TLS stacks
   (netty-tcnative with a non-FIPS BoringSSL, conscrypt, etc.). If the app depends on
   one, flag it: `MISSING: FIPS-compatible path for <library>`.
7. **SecureRandom** comes from the validated provider; do not configure
   `securerandom.source` overrides or seed your own generator.

## Verifying FIPS

Chainguard documents one check for the Java FIPS images: Bouncy Castle's `DumpInfo`
must report `FIPS Ready Status: READY`. Run it twice.

In the **build stage**, so a non-FIPS base fails the build:

```dockerfile
RUN java org.bouncycastle.util.DumpInfo | grep -q 'FIPS Ready Status: READY' \
    || (echo "BC-FJA is not ready - not a FIPS image" >&2; exit 1)
```

Against the **finished image**, from the host (the runtime stage has no shell, so
override the entrypoint rather than exec into it):

```bash
docker run --rm --entrypoint java <app>:cg-verify org.bouncycastle.util.DumpInfo
```

Also assert `Security.getProvider("BCFIPS") != null` in a startup or smoke test, so the
check runs wherever the service runs and not only at image-build time.

## Target template (Java FIPS service, Maven wrapper)

```dockerfile
ARG APP_VERSION=1.0.0

# --- Build stage: FIPS JDK -dev image + the project's Maven wrapper ---
FROM {{ORG_REGISTRY}}/jdk-fips:openjdk-21-dev AS build
WORKDIR /src
RUN java org.bouncycastle.util.DumpInfo | grep -q 'FIPS Ready Status: READY' \
    || (echo "BC-FJA is not ready - not a FIPS image" >&2; exit 1)
# maven-wrapper.properties distributionUrl must point at {{MAVEN_DISTRIBUTION_URL}}
COPY .mvn/ .mvn/
COPY mvnw settings.xml pom.xml ./
RUN ./mvnw -s settings.xml dependency:go-offline
COPY src ./src
# Fail the build if a non-FIPS Bouncy Castle jar is in the dependency tree.
# The -fips artifacts (bc-fips, bctls-fips, bcpkix-fips) do not match and are expected.
RUN if ./mvnw -s settings.xml -o dependency:tree \
         | grep -E 'org\.bouncycastle:bc[a-z-]+-jdk[0-9]'; then \
      echo "non-FIPS Bouncy Castle jar on the classpath - exclude it" >&2; exit 1; \
    fi
RUN ./mvnw -s settings.xml package -DskipTests -o

# --- Runtime stage: minimal FIPS JRE, no shell, non-root ---
FROM {{ORG_REGISTRY}}/jre-fips:openjdk-21
ARG APP_VERSION
# LABEL block per organization.md §9
WORKDIR /app
USER nonroot
COPY --chown=nonroot:nonroot --from=build /src/target/app.jar /app/app.jar
COPY --chown=nonroot:nonroot certs/app.bcfks /app/app.bcfks
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]

# --- Verify locally (organization.md §12) ---
# docker build -f Dockerfile.chainguard -t <app>:cg-verify .
# docker run --rm --entrypoint java <app>:cg-verify org.bouncycastle.util.DumpInfo   # expect FIPS Ready Status: READY
# docker run --rm -d --name cg-verify -p 8080:8080 <app>:cg-verify
# curl -fsS http://localhost:8080/<health-path> && docker logs cg-verify   # no shell inside; test from the host
```
