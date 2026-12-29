# Chainguard FIPS modules — snapshot and verification

> **This file is a dated snapshot, not an authority.**
> Taken **2026-12-29** from the Chainguard FIPS commitment page (page last updated
> 2026-09-17) and the Chainguard FIPS documentation.
>
> The authorities are, in order: (1) the `NIST-` indicator packages inside the image
> under review, (2) <https://www.chainguard.dev/legal/fips-commitment>, (3) the NIST
> CMVP certificate and its security policy. Certificates are added, updated, and moved
> to historical status; if this file and the image disagree, the image is right —
> report the difference and refresh this file.
>
> 🔧 **Maintainers:** re-check this file whenever organization.md §10.2 is reviewed,
> and update the date above.

## Modules

FIPS 140-3 modules Chainguard lists as in use:

| Module | CMVP certificates | Where it appears |
|---|---|---|
| Chainguard FIPS Provider for OpenSSL | #5523, #5132, #5102 | Almost every `-fips` image: Python, Node.js, .NET, PHP, C/C++, OpenSSL-backed Go, databases, web servers |
| Bouncy Castle FIPS Java API (BC-FJA) | #4943, #4743 | `jdk-fips`, `jre-fips`, and Java application images |
| BoringCrypto | #5104 | Images whose upstream is built on BoringSSL (for example `envoy-fips`) |
| AWS-LC | #4953, #5296, #4759, #4816, #5298, #5314 | Images whose upstream is built on AWS-LC |
| Libgcrypt | #4971 | Images whose upstream uses Libgcrypt |
| Go Cryptographic Module | #5247 | Go-native FIPS toolchain images |

Entropy sources (Entropy Source Validation certificates):

| Entropy source | ESV certificate |
|---|---|
| Chainguard CPU Time Jitter RNG | #E191 |
| Chainguard Kernel CPU Jitter | #E340 |
| Jentropy Engine | #E266 |
| BoringCrypto Jitter Entropy | #E321 |
| Go Entropy Source | #E318 |

Historical FIPS 140-2 modules — expect these only in old image digests, and check
organization.md §10.2 before accepting one: OpenSSL 3.0 FIPS provider #4856,
BoringCrypto #4407, BC-FJA #4616.

## Indicators inside the image

Each FIPS image carries marker packages that name the certificates behind it. They
appear in the image's apk package database and in its SBOM:

| Indicator | Meaning |
|---|---|
| `NIST-CMVP-<number>` | A validated cryptographic module with that CMVP certificate |
| `NIST-ESV-<number>` | A validated entropy source with that ESV certificate |
| `NIST-CMVP-<number>-optin` | A newer validated module is present but not the default; it is selected at deploy time (below) |
| `NIST-MIP-<name>` | A module still **in process** at NIST — not validated. Found only in `fips-mip` images; accept only if §10.2 says so |

### Opt-in to a newer OpenSSL FIPS provider

An image can carry a newer validated provider next to its default one. It is selected
with one variable, and only when the matching `-optin` indicator is present:

| Indicator in the image | Setting | Provider version |
|---|---|---|
| `NIST-CMVP-5523-optin` | `OPENSSL_CONF_INCLUDE=/etc/ssl-3.6.0` | 3.6.0 |
| `NIST-CMVP-5132-optin` | `OPENSSL_CONF_INCLUDE=/etc/ssl-3.4.0` | 3.4.0 |

Review consequences:

- `OPENSSL_CONF_INCLUDE` set **without** the matching indicator in the image is a
  `blocker` (`CFG-ANY-02`): the path does not exist and the configuration is not the
  one that was validated.
- Opting in changes what is approved. **SHA-1 is approved in provider versions 3.0.9,
  3.1.2, and 3.4.0, and non-approved from 3.6.0.** A service that opts in to 3.6.0
  must have its SHA-1 findings re-assessed.
- Whether teams may opt in at all is the organization's decision (§10.2).

## Verifying an image

All commands pull from the organization's registry. FIPS runtime images have no shell,
so each check either overrides the entrypoint or reads the image's filesystem from
outside.

**1. Which certificates the image claims** — read the apk package database without
running the image:

```bash
cid=$(docker create {{ORG_REGISTRY}}/<image>:<tag>)
docker export "$cid" | tar -xOf - usr/lib/apk/db/installed \
  | grep -A1 -E '^P:(NIST-|libcrypto3|openssl-config|bouncycastle)'
docker rm "$cid"
```

Each `P:` line is a package name and the `V:` line under it is the version. Record the
`NIST-` lines as evidence. No `NIST-` line means the image is not a FIPS image,
whatever its name says.

**2. OpenSSL-based images** — every Chainguard FIPS image ships `openssl-fips-test`,
which prints the module version and runs its self-tests:

```bash
docker run --rm --entrypoint openssl-fips-test {{ORG_REGISTRY}}/<image>:<tag>
```

**3. Java images** — Bouncy Castle FIPS reports its own state. The image's entrypoint
is `java`:

```bash
docker run --rm --entrypoint java {{ORG_REGISTRY}}/<image>:<tag> org.bouncycastle.util.DumpInfo
```

Expect `FIPS Ready Status: READY`. Run it against the **application** image, not only
the base, so the application's own JVM options are in effect.

**4. Go binaries** — the Go-native FIPS toolchain image includes `go-fips-test`, which
checks that a produced binary uses the validated module. Run it in the build stage
against the binary you ship.

**5. BoringSSL-based images** — for example
`docker run --rm --entrypoint /usr/bin/bssl-test_fips {{ORG_REGISTRY}}/envoy-fips:<tag>`.

**6. TLS endpoints** — handshake at Chainguard's documented minimum from a host that
has `openssl`:

```bash
openssl s_client -cipher @SECLEVEL=2:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384 \
  -ciphersuites TLS_AES_256_GCM_SHA384 -groups P-256 -connect HOST:PORT
```

For a TLS 1.2 result, the output must contain `Extended master secret: yes`.

## Kernel-independent operation

Chainguard FIPS images draw entropy from a validated userspace source, so the host
kernel does not need to be in FIPS mode. The conditions:

- OpenSSL-based images built on or after 2024-11-07, whose package list contains
  `libcrypto3 >= 3.4.0-r2` and `openssl-config-fipshardened >= 3.4.0-r3` (check 1
  above shows both).
- Java FIPS images since August 2025.
- **Not covered:** packages named `bouncycastle-fips` or `bouncycastle-fips-1.0`, and
  any package with `-cni-` in its name.
- **Still need a FIPS-mode kernel:** some Kubernetes CNI plugins, LUKS2 disk
  encryption, and StrongSwan.

## TLS floor

Peers of a Chainguard FIPS image must support, at minimum:

- TLS 1.3 with `TLS_AES_256_GCM_SHA384`, **or**
- TLS 1.2 with `ECDHE-ECDSA-AES256-GCM-SHA384` **and** the Extended Master Secret
  extension (RFC 7627), and
- signatures using P-256 with SHA-256, or RSA 2048-bit with SHA-256.

Systems known not to meet it in their default configuration include Amazon Linux 2
and Amazon MQ for RabbitMQ; Amazon RDS for PostgreSQL meets it from 16.11-R1. A peer
that cannot meet the floor is a `breaks` finding (`TLS-ANY-04`), resolved by upgrading
the peer — never by lowering the floor.

## What Chainguard FIPS images do not offer

Report these early; no configuration fixes them:

- **Switching FIPS off inside a FIPS image.** Not supported. Non-approved operation
  means a non-FIPS image, which is an exception under §10.5.
- **NSS.** Software that can only use Mozilla NSS has no Chainguard FIPS variant.
- **WireGuard**, including Tailscale and Shadowsocks: the protocol requires
  non-approved algorithms. OpenVPN or StrongSwan configured for approved algorithms
  are the alternatives.
- **Upstream `GOEXPERIMENT=boringcrypto` Go binaries** are not covered by Chainguard's
  FIPS commitment. Use the Go FIPS toolchain named in §10.2.
- **Blocking an individual approved algorithm** (for example, SHA-1 on a module where
  it is still approved) is not something OpenSSL configuration can do beyond TLS
  cipher and curve selection.

## Non-approved digests for non-security use

Chainguard FIPS images route every security function — encryption, signatures, random
numbers, MACs, key derivation, key exchange — through approved services only. The one
carve-out is a **digest computed on its own**: MD4, MD5, and SHA-1 remain reachable
for non-security purposes (file formats, object-store integrity checks, content
addressing), through a separate legacy provider on OpenSSL-based images and through
the native implementation on Go FIPS images. They stay blocked inside MACs,
signatures, and TLS.

For a review this means:

- An MD5 or SHA-1 digest may **work** on a FIPS image and still need a `decision`
  finding — working is not the same as permitted by §10.3.
- The carve-out can be switched off at runtime with an environment variable. Its name
  is documented on Chainguard's "FIPS and non-approved algorithms" page; look it up
  there rather than guessing, and record in the report whether it is set.
- Where a non-security digest is being chosen fresh, a purpose-built
  non-cryptographic hash (XXH3) avoids the question entirely.
