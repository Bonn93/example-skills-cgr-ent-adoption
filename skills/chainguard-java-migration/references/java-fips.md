# Java FIPS — Chainguard FIPS image rules

Use this recipe when the workload requires FIPS 140-3 validated cryptography: the source
image is already FIPS-based, the workload matches the FIPS policy in the organization
configuration (organization.md §10 — located via the lookup order in SKILL.md), or the
user asks for FIPS. All rules from the main SKILL.md still apply (registry, artifact
repositories, multi-stage, non-root, labels); this file adds the FIPS-specific ones.

## Images

| Purpose | Image (relative to `{{ORG_REGISTRY}}/`) |
|---|---|
| Build stage | `jdk-fips:openjdk-<major>-dev` |
| Runtime stage | `jre-fips:openjdk-<major>` |

Verify both per organization.md §2 (internal catalog docs / mirror). Only `-fips` images are valid for FIPS workloads. Do
not "add FIPS" to a standard image by installing crypto packages, and never build a FIPS
workload on plain `jdk`/`jre` — the validated module and its `java.security`
configuration only exist in the `-fips` images.

## What the FIPS base gives you

The Chainguard JDK/JRE FIPS images ship a **FIPS 140-3 validated Bouncy Castle FIPS
provider (BCFIPS)** wired into `java.security` as the highest-priority provider, with
BCJSSE handling TLS and the JVM restricted to approved algorithms. The application does
not configure any of this — it inherits it from the base image.

## FIPS guardrails — always apply

1. **Never override the crypto configuration.** Do not replace or edit `java.security`,
   and do not pass `-Djava.security.properties=`, `-Djava.security.provider.*`, or call
   `Security.insertProviderAt(...)` with non-FIPS providers in code.
2. **No non-FIPS Bouncy Castle jars on the classpath.** Exclude `bcprov-jdk18on`,
   `bcpkix-jdk18on`, `bctls-jdk18on` (and older `bcprov-*` variants) from the dependency
   tree — they shadow the validated provider. Check with
   `mvn dependency:tree | grep -i bcprov` (or the Gradle equivalent) during the build
   stage and fail the build if any appear.
3. **Keystores are BCFKS.** JKS and PKCS12 keystores created with non-approved
   algorithms will not load. Convert:
   `keytool -importkeystore -srckeystore app.jks -destkeystore app.bcfks -deststoretype BCFKS`.
   Ship the converted keystore; never convert at runtime (no shell in the final image).
4. **Expect non-approved algorithms to throw.** MD5, DES, RC4, and raw RSA/ECB paths
   fail at runtime with provider exceptions. Grep the codebase for
   `MessageDigest.getInstance("MD5")` and similar before migrating, and report each
   hit — these are application changes the team must make, not Dockerfile fixes.
5. **Do not tunnel around FIPS.** No bundling of alternative TLS stacks
   (netty-tcnative with a non-FIPS BoringSSL, conscrypt, etc.). If the app depends on
   one, flag it: `MISSING: FIPS-compatible path for <library>`.
6. **SecureRandom** comes from the validated provider; do not configure
   `securerandom.source` overrides.

## Verifying FIPS at build time

Add a check to the **build stage** (the runtime stage has no shell) that fails the build
if the validated provider is absent:

```dockerfile
RUN java -XshowSettings:security:providers -version 2>&1 | grep -q BCFIPS \
    || (echo "BCFIPS provider not active - not a FIPS image" && exit 1)
```

Equivalently, assert `Security.getProvider("BCFIPS") != null` in a startup/smoke test so
the check also runs in CI, not only at image-build time.

## Target template (Java FIPS service)

```dockerfile
ARG APP_VERSION=1.0.0

# --- Build stage: FIPS JDK -dev image ---
FROM {{ORG_REGISTRY}}/jdk-fips:openjdk-21-dev AS build
WORKDIR /src
COPY settings.xml pom.xml ./
RUN mvn -s settings.xml dependency:go-offline
COPY src ./src
# Fail the build if a non-FIPS Bouncy Castle jar sneaks into the dependency tree
RUN mvn -s settings.xml dependency:tree | grep -qi 'bcprov\|bctls' \
      && (echo "non-FIPS BouncyCastle jar on classpath" && exit 1) || true
RUN mvn -s settings.xml package -DskipTests -o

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
```
