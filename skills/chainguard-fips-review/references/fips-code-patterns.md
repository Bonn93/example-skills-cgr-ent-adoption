# FIPS code-review patterns

What to look for, by rule ID. Each rule gives a search pattern, why it matters, and a
default severity (`blocker`, `breaks`, `decision`, `gap` — defined in `SKILL.md`). The
default is a starting point: purpose decides (a digest used as a cache key is not a
digest used in a signature), and organization.md §10.3 decides the `decision` cases.

**Using the patterns.** They are extended regular expressions for `grep -rnE` or `rg`.
Inside the tables an alternation bar is written `\|` because of the table syntax —
type it as a plain `|` when you run the pattern. Search source, build files,
lockfiles, Dockerfiles, compose files, Helm charts, Kubernetes manifests, and CI
definitions. Exclude vendored documentation; keep test code in scope but mark findings
there as test-only. A pattern match is a lead, not a finding — read the code before
reporting it.

🔧 **Maintainers:** add your organization's own rules at the end of the relevant
section, with IDs in a private range (`ORG-…`) so upstream updates merge cleanly.

## Orientation: approved and not approved

A guide for reading matches. The authority for any single algorithm is the security
policy of the module in the image (see `fips-modules.md`).

| | Generally approved in FIPS 140-3 modules | Not approved |
|---|---|---|
| Digests | SHA-224/256/384/512, SHA-512/224, SHA-512/256, SHA-3, SHAKE | MD2, MD4, MD5, RIPEMD, Whirlpool, BLAKE2, BLAKE3, SM3; SHA-1 for signature generation, and all SHA-1 on newer modules |
| Symmetric | AES-128/192/256 in GCM, CCM, CBC, CTR, KW/KWP; XTS for storage only | DES, 3DES (encryption), RC2, RC4, Blowfish, Twofish, CAST, IDEA, Camellia, ARIA, SEED, SM4, ChaCha20, Salsa20 |
| MAC | HMAC with SHA-1 or SHA-2/3 and a key of at least 112 bits; CMAC, GMAC, KMAC | HMAC-MD5, Poly1305, any MAC over a non-approved digest |
| Signatures | RSA ≥ 2048 (PKCS#1 v1.5, PSS); ECDSA on P-224/256/384/521; EdDSA where the module lists it | RSA < 2048; DSA signing; secp256k1; Brainpool curves; SHA-1 or MD5 signatures |
| Key establishment | ECDH on NIST P-curves; DH on safe-prime groups ≥ 2048; RSA-OAEP; ML-KEM where the module lists it | X25519, X448; RSA PKCS#1 v1.5 **encryption**; static RSA key exchange in TLS |
| Key derivation | HKDF, PBKDF2, the TLS 1.2 (with Extended Master Secret) and TLS 1.3 KDFs, SSH KDF, KBKDF | bcrypt, scrypt, Argon2, PBKDF1, OpenSSL's legacy `EVP_BytesToKey` |
| Random numbers | The module's DRBG | Language-level PRNGs (`rand`, `Math.random`, `java.util.Random`, `math/rand`) |

## Any language

### Images and build — `IMG`

| ID | Look for | Why | Default |
|---|---|---|---|
| `IMG-ANY-01` | A runtime `FROM` line whose image name does not end in `-fips` | The module is not in the image | `blocker` |
| `IMG-ANY-02` | A build stage on a non-FIPS toolchain where the build selects the cryptography (Go; C/C++ linking; native extensions) | The binary is bound to non-validated cryptography at build time | `blocker` |
| `IMG-ANY-03` | `apk add .*(openssl\|libssl\|libcrypto\|gnutls\|nss\|libsodium)`; `COPY .*lib(ssl\|crypto)[^ ]*\.so` | Adds or overwrites cryptographic libraries next to the validated ones | `blocker` |
| `IMG-ANY-04` | No `NIST-` package in the image's package database (`fips-modules.md`, check 1) | The image is not a FIPS image, whatever its name | `blocker` |
| `IMG-ANY-05` | A `NIST-MIP-` package in the image | Module in process, not validated | per §10.2 |

### Configuration that switches or weakens the module — `CFG`

Search Dockerfiles **and** every deploy-time source: compose, Helm values, Kubernetes
manifests, CI variables.

| ID | Look for | Why | Default |
|---|---|---|---|
| `CFG-ANY-01` | `OPENSSL_CONF=`, `OPENSSL_MODULES=`, `OPENSSL_ENGINES=` | Replaces the configuration that activates the FIPS provider | `blocker` |
| `CFG-ANY-02` | `OPENSSL_CONF_INCLUDE=` | Legitimate only as the documented opt-in, with the matching `-optin` indicator in the image and §10.2 allowing it | `blocker` unless both hold |
| `CFG-ANY-03` | `LD_PRELOAD=`, `LD_LIBRARY_PATH=` | Can put another `libcrypto` in front of the system one | `blocker` if it reaches a crypto library |
| `CFG-ANY-04` | An `openssl.cnf` in the repository; `activate *= *1` under `legacy` or `default`; `fips *= *no`; `default_properties` without `fips=yes` | Loads non-FIPS providers | `blocker` |
| `CFG-ANY-05` | The environment variable that disables the non-security digest carve-out (name in Chainguard's docs) | Not a weakening, but changes which `decision` findings will throw | record |

### TLS and connections — `TLS`

| ID | Look for | Why | Default |
|---|---|---|---|
| `TLS-ANY-01` | `SSLv[23]\|TLSv1(\.[01])?(["' ;,)]\|$)\|TLS1_[01]\b\|tls1\.[01]\b` in protocol settings | Below the TLS 1.2 floor | `breaks` |
| `TLS-ANY-02` | Cipher or curve lists naming `RC4\|3DES\|DES-\|MD5\|NULL\|EXPORT\|aNULL\|eNULL\|CHACHA20\|CAMELLIA\|ARIA\|SEED\|IDEA\|X25519\|X448\|brainpool\|secp256k1` | Non-approved suites or groups: ignored or refused in approved mode, and a sign the peer set was never checked | `breaks` |
| `TLS-ANY-03` | Verification switched off: `InsecureSkipVerify\|verify=False\|rejectUnauthorized: *false\|NODE_TLS_REJECT_UNAUTHORIZED\|VERIFY_NONE\|SSL_VERIFY_NONE\|TrustServerCertificate=true\|DangerousAcceptAnyServerCertificateValidator\|--insecure\|curl -k` | The channel is not authenticated, so nothing protects the data in transit | `blocker` |
| `TLS-ANY-04` | A peer (database, broker, identity provider, legacy system) that cannot do TLS 1.3 or TLS 1.2 with Extended Master Secret | The connection fails after migration | `breaks` — or `gap` if the peer is unknown |
| `TLS-ANY-05` | Plaintext to a service carrying in-scope data: `sslmode=disable\|useSSL=false\|encrypt=false\|security\.protocol=PLAINTEXT\|redis://\|amqp://\|http://` | No cryptographic protection at all | `blocker` for in-scope data |
| `TLS-ANY-06` | Server or proxy configuration: `ssl_protocols`, `ssl_ciphers`, `ssl_ecdh_curve`, `ssl-min-ver`, `tls_minimum_protocol_version`, ingress annotations | Same checks as 01 and 02, at the edge | as 01 / 02 |

### Keys, certificates, keystores — `KEY`

Report path and type only. Never print contents.

| ID | Look for | Why | Default |
|---|---|---|---|
| `KEY-ANY-01` | RSA, DSA, or DH below 2048 bits; EC curves other than P-256, P-384, P-521 | Below the approved security strength | `blocker` |
| `KEY-ANY-02` | Certificates signed with SHA-1 or MD5 | Signature cannot be verified in approved mode | `breaks` |
| `KEY-ANY-03` | PEM files containing `Proc-Type: 4,ENCRYPTED` or `DEK-Info: DES`; PKCS#12 files written with RC2, 3DES, or SHA-1 MAC | Legacy key encryption that approved mode cannot read | `breaks` |
| `KEY-ANY-04` | Files named `*.jks`, `*.jceks`, `*.p12`, `*.pfx`, `*.keystore`, `*.pem`, `*.key` committed to the repository | Format problems (see language sections), and key material in source control | `breaks` / report |

### Algorithms in protocols and services — `ALG`

| ID | Look for | Why | Default |
|---|---|---|---|
| `ALG-ANY-01` | Authentication built on MD5, MD4, SHA-1, or RC4: PostgreSQL `md5` auth and `password_encryption *= *md5`; MySQL `mysql_native_password`; MongoDB and Kafka `SCRAM-SHA-1`; `DIGEST-MD5`, `CRAM-MD5`; NTLM; Kerberos `rc4-hmac`, `arcfour`, `des-cbc`; SNMPv3 with MD5 or DES; RADIUS without TLS; `$apr1$` password files | The client side fails on a FIPS image, and the mechanism is not approved | `breaks` |
| `ALG-ANY-02` | JOSE/JWT algorithms `none\|EdDSA\|ES256K\|RSA1_5\|PBES2\|A128KW` with short keys; HMAC signing keys shorter than 112 bits | Non-approved or module-dependent | `blocker` (`none`, `RSA1_5`, `ES256K`); `decision` (`EdDSA`) |
| `ALG-ANY-03` | XML signatures and SAML: `xmldsig#rsa-sha1\|xmldsig#sha1\|xmldsig#dsa-sha1` | SHA-1 signatures | `blocker` to generate; `breaks` to verify |
| `ALG-ANY-04` | SSH settings: `chacha20-poly1305\|curve25519\|ssh-ed25519\|ssh-rsa\b\|hmac-md5\|arcfour\|3des-cbc\|diffie-hellman-group1\|diffie-hellman-group14-sha1` | Non-approved ciphers, key exchange, or SHA-1 signatures | `breaks` |
| `ALG-ANY-05` | Protocols with no approved mode: WireGuard, Tailscale, Shadowsocks, `age`, NaCl/libsodium `box` and `secretbox`, Noise | Built on ChaCha20, Poly1305, and X25519 by design; cannot be configured otherwise | `blocker` |
| `ALG-ANY-06` | Password storage with bcrypt, scrypt, or Argon2 | PBKDF2 is the approved password-based derivation; the others run outside the module | `decision` |
| `ALG-ANY-07` | Stand-alone digests for non-security use: `Content-MD5`, ETags, cache and deduplication keys, name-based UUIDs (v3 MD5, v5 SHA-1), object-store checksums, git object IDs, archive and file-format checksums | Not a security function; may or may not be permitted | `decision` |

### Random numbers — `RNG`

| ID | Look for | Why | Default |
|---|---|---|---|
| `RNG-ANY-01` | A language-level PRNG producing a key, IV, nonce, salt, token, password, or session ID | Predictable, and outside the module | `blocker` |
| `RNG-ANY-02` | Key material drawn directly from the operating system (`/dev/urandom`, `getrandom`) rather than through the cryptographic library | The module's validated DRBG is bypassed; whether that is acceptable is policy | `decision` |

## Java — module: Bouncy Castle FIPS (BC-FJA) in approved-only mode

Confirm what is on the classpath, including inside fat and shaded JARs:

```bash
./mvnw -o dependency:tree | grep -E 'org\.bouncycastle:bc[a-z-]+-jdk[0-9]|conscrypt|tcnative|corretto-crypto|tink'
jar tf target/app.jar | grep -i -E 'bcprov|bcpkix|bctls-jdk|conscrypt|tcnative|org/bouncycastle/jce'
```

| ID | Look for | Why | Default |
|---|---|---|---|
| `MOD-JAVA-01` | `org\.bouncycastle:bc(prov\|pkix\|tls\|util\|pg\|mail)[a-z-]*-jdk[0-9]` in build files; `bcprov-.*\.jar` | The non-FIPS Bouncy Castle: same package names as BC-FJA, different, unvalidated code. Usually transitive | `blocker` |
| `MOD-JAVA-02` | `Security\.(addProvider\|insertProviderAt\|removeProvider)`; `new BouncyCastleProvider\(`; `getInstance\([^)]*"(BC\|SunJCE\|SunEC\|SunRsaSign\|Conscrypt\|AmazonCorrettoCryptoProvider)"` | Registers or requests a provider other than the validated one | `blocker` |
| `MOD-JAVA-03` | `org\.conscrypt`; `netty-tcnative-boringssl-static`; `software\.amazon\.cryptools`; `com\.google\.crypto\.tink` | Bring their own cryptography (BoringSSL, AWS-LC, or pure Java) | `blocker` if used for TLS or data protection |
| `MOD-JAVA-04` | `jbcrypt\|spring-security-crypto.*BCrypt\|argon2-jvm\|scrypt\|jasypt` | Password hashing or encryption implemented outside the module; Jasypt defaults to MD5 with DES | `decision` (hashing) / `blocker` (Jasypt defaults) |
| `ALG-JAVA-01` | `MessageDigest\.getInstance\("(MD2\|MD5\|SHA-?1)"` | Classify by purpose | `decision` / `blocker` |
| `ALG-JAVA-02` | `Cipher\.getInstance\("(DES\|DESede\|TripleDES\|RC2\|RC4\|ARCFOUR\|Blowfish\|ChaCha20)` ; `Cipher\.getInstance\("AES"\)` | Non-approved ciphers; bare `"AES"` silently means ECB | `blocker`; ECB is a quality finding |
| `ALG-JAVA-03` | `"RSA/ECB/PKCS1Padding"` used to encrypt; `"(MD5\|SHA1)with(RSA\|ECDSA\|DSA)"`; `"Hmac(MD5)"`; `KeyPairGenerator\.getInstance\("DSA"\)` | Non-approved padding for encryption, signature digests, MAC | `blocker` |
| `ALG-JAVA-04` | `PBEWith(MD5\|SHA1)And`; `SecretKeyFactory\.getInstance\("PBKDF2WithHmacSHA1"\)` | Legacy password-based encryption; PBKDF2-SHA1 is approved but check iteration count and salt length | `blocker` / `decision` |
| `ALG-JAVA-05` | `initialize\((512\|768\|1024)\b`; `ECGenParameterSpec\("(secp256k1\|brainpool\|X25519\|X448)` | Key size and curve | `blocker` |
| `KEY-JAVA-01` | `KeyStore\.getInstance\("(JKS\|JCEKS\|PKCS12)"\)`; `(key\|trust)-?[sS]tore-?[tT]ype *[=:] *(JKS\|PKCS12)`; `-storetype (JKS\|PKCS12)` | Approved-only mode needs BCFKS; other formats fail to load | `breaks` |
| `KEY-JAVA-02` | `keytool` commands without `-storetype BCFKS` and the BC FIPS provider arguments | Produces a keystore the runtime cannot read | `breaks` |
| `RNG-JAVA-01` | `new Random\(`; `Math\.random\(`; `ThreadLocalRandom`; `SecureRandom\.getInstance\("SHA1PRNG"\)` near keys or tokens | Use `new SecureRandom()`, which resolves to the module's DRBG | `blocker` |
| `TLS-JAVA-01` | `SSLContext\.getInstance\("(SSL\|TLSv1\|TLSv1\.1)"\)`; `jdk\.tls\.(client\|server)\.protocols`; an `X509TrustManager` whose `checkServerTrusted` is empty | Protocol floor; disabled verification | `breaks` / `blocker` |
| `CFG-JAVA-01` | `JAVA_TOOL_OPTIONS=` or `JDK_JAVA_OPTIONS=` assigned without `${…}` of itself on the right-hand side | Java 17 and 21 FIPS images configure the module through these variables; replacing them removes the configuration. Append instead | `blocker` |
| `CFG-JAVA-02` | `approved_only=false`; `-Djava\.security\.properties=`; `security\.provider\.[0-9]+=`; `trustStoreType=(JKS\|PKCS12)` | Turns approved-only mode off or reorders providers | `blocker` |

## Go — module depends on the toolchain named in organization.md §10.2

OpenSSL-backed toolchains load the system OpenSSL provider at run time; the Go-native
toolchain compiles the Go Cryptographic Module in. Either way the proof is in the
binary:

```bash
go version -m ./app | grep -E 'GOEXPERIMENT|CGO_ENABLED|GOFIPS140|-tags'
go list -deps ./... | grep -E '^(golang\.org/x/crypto|github\.com/cloudflare/circl|filippo\.io)/'
```

| ID | Look for | Why | Default |
|---|---|---|---|
| `IMG-GO-01` | Build stage on `golang:` or a non-FIPS `go:` image | Upstream toolchain: standard-library cryptography is not the validated module | `blocker` |
| `IMG-GO-02` | `CGO_ENABLED=0` with an OpenSSL-backed FIPS toolchain | Those toolchains reach OpenSSL through cgo; without it the build fails or falls back to non-validated Go code | `blocker` |
| `IMG-GO-03` | `GOEXPERIMENT=boringcrypto`; `crypto/tls/fipsonly`; `crypto/boring` | Upstream BoringCrypto mode is not covered by Chainguard's FIPS commitment | `blocker` |
| `CFG-GO-01` | `GODEBUG=.*fips140`, `GOFIPS140=`, `GOFIPS=`, `GOLANG_FIPS=`, `GOEXPERIMENT=` set anywhere | Each switches the toolchain's FIPS behaviour; the meaning depends on the toolchain. Report the value and where it is set, and check it against that toolchain's documentation | `blocker` if it disables; else record |
| `MOD-GO-01` | Imports of `golang\.org/x/crypto/(chacha20\|chacha20poly1305\|curve25519\|nacl\|salsa20\|blake2[bs]\|argon2\|bcrypt\|scrypt\|md4\|ripemd160\|twofish\|blowfish\|cast5\|tea\|xtea\|poly1305\|openpgp)` | Pure-Go implementations compiled into the binary, outside any module, and mostly non-approved algorithms | `blocker` (`bcrypt`, `scrypt`, `argon2`: `decision`) |
| `MOD-GO-02` | `golang\.org/x/crypto/(sha3\|hkdf\|pbkdf2)` | Implemented outside the module. Prefer the standard-library packages of the FIPS toolchain | `decision` |
| `MOD-GO-03` | `golang\.org/x/crypto/ssh`; `github\.com/pkg/sftp` | Negotiates ChaCha20-Poly1305, Curve25519, and Ed25519 by default. Restrict `Ciphers`, `KeyExchanges`, `MACs`, and host key algorithms explicitly | `breaks` |
| `MOD-GO-04` | `github\.com/cloudflare/circl`; `filippo\.io/(age\|edwards25519\|nistec)`; `github\.com/minio/(sha256-simd\|blake2b-simd)`; `github\.com/zeebo/blake3`; `lukechampine\.com/blake3`; `github\.com/btcsuite/btcd/btcec`; `github\.com/decred/dcrd/dcrec/secp256k1`; `github\.com/ProtonMail/go-crypto`; `golang\.zx2c4\.com/wireguard`; `tailscale\.com` | Third-party cryptography compiled in | `blocker` when it protects data |
| `ALG-GO-01` | `"crypto/(md5\|sha1)"` | Classify by purpose | `decision` / `blocker` |
| `ALG-GO-02` | `"crypto/(des\|rc4\|dsa)"`; `rsa\.(Encrypt\|Decrypt)PKCS1v15\b`; `rsa\.GenerateKey\([^,]+, *(512\|768\|1024)\)` | Non-approved algorithm, padding, or size | `blocker` |
| `ALG-GO-03` | `jwt\.SigningMethod(EdDSA\|None)`; `jose\.(ED25519\|RSA1_5\|ECDH_ES)` with X25519 keys | See `ALG-ANY-02` | as `ALG-ANY-02` |
| `RNG-GO-01` | `"math/rand"` (and `math/rand/v2`) producing keys, tokens, nonces, or IDs | Use `crypto/rand` | `blocker` |
| `TLS-GO-01` | `MinVersion: *tls\.VersionTLS1[01]`; `tls\.VersionSSL30`; `CipherSuites:` listing `CHACHA20` or `TLS_RSA_WITH_`; `CurvePreferences:` listing `tls\.X25519`; `InsecureSkipVerify: *true` | Protocol floor, non-approved suites and groups, disabled verification | `breaks` / `blocker` |

## Python — module: OpenSSL FIPS provider, reached through `ssl` and `hashlib`

The standard library uses the system OpenSSL. Compiled packages often do not — a wheel
from a public index can carry its own statically linked OpenSSL or BoringSSL, and it
keeps working, unvalidated, on a FIPS image. Check in the build stage:

```bash
python -c "import ssl; print(ssl.OPENSSL_VERSION)"
python -c "from cryptography.hazmat.backends.openssl import backend; print(backend.openssl_version_text())"
find /app/venv -name '*.so*' | xargs grep -l -E 'OpenSSL [0-9]+\.[0-9]+\.[0-9]+|BoringSSL|libsodium'
```

The first two lines must report the same OpenSSL. Every file the third command lists
embeds a cryptographic library of its own.

| ID | Look for | Why | Default |
|---|---|---|---|
| `MOD-PY-01` | `cryptography`, `grpcio`, `pyOpenSSL` installed from a package index or built from source | Chainguard documents that these vendor a statically linked cryptographic library and do not operate in FIPS mode. Install them as OS packages through a platform-built image (Custom Assembly) so they link the system OpenSSL | `blocker` |
| `MOD-PY-02` | `pycryptodome\|pycryptodomex\|pycrypto`; `from (Crypto\|Cryptodome)\.` | Self-contained C implementations | `blocker` |
| `MOD-PY-03` | `pynacl\|^nacl\b\|libnacl\|ed25519\|ecdsa\b\|^rsa\b\|tink` in requirements; `import (nacl\|ecdsa\|rsa)\b` | libsodium, or pure-Python cryptography | `blocker` |
| `MOD-PY-04` | `bcrypt\|argon2-cffi\|argon2\b\|scrypt\|passlib`; Django `PASSWORD_HASHERS` naming `BCrypt\|Argon2\|Scrypt\|MD5\|SHA1` | Password hashing outside the module. Django's default PBKDF2 hasher is the approved choice | `decision`; MD5 and SHA-1 hashers `blocker` |
| `MOD-PY-05` | Binary drivers and clients that bundle TLS: `psycopg2-binary`, `pycurl`, `curl_cffi`, `confluent-kafka`, `pyarrow`, and any wheel flagged by the `find` check above | TLS to the database or broker runs on a bundled library. Build against system libraries, or use a driver that goes through the standard `ssl` module | `blocker` for in-scope connections |
| `MOD-PY-06` | `hashlib\.blake2[bs]\(`; `hashlib\.scrypt\(` | BLAKE2 always uses CPython's built-in implementation, not OpenSSL, and neither is approved | `blocker` for security use |
| `ALG-PY-01` | `hashlib\.(md5\|sha1)\(`; `hashlib\.new\(["'](md4\|md5\|sha1\|ripemd160\|whirlpool)` | Classify by purpose. For a non-security use the call must say so: `hashlib.md5(data, usedforsecurity=False)` | `decision` / `blocker` |
| `ALG-PY-02` | `hmac\.new\([^)]*(md5\|sha1)`; `hashlib\.pbkdf2_hmac\(["'](md5\|sha1)` | MAC or KDF over a weak digest | `blocker` (MD5); `decision` (SHA-1) |
| `ALG-PY-03` | `algorithms\.(ARC4\|TripleDES\|Blowfish\|CAST5\|IDEA\|SEED\|Camellia\|ChaCha20\|SM4)`; `hashes\.(MD5\|SHA1)\(`; `padding\.PKCS1v15\(\)` passed to `encrypt`; `(x25519\|x448\|ed448)\.`; `ChaCha20Poly1305` | Non-approved primitives through `cryptography` | `blocker` |
| `ALG-PY-04` | `jwt\.(encode\|decode)\([^)]*algorithm.*(none\|EdDSA\|ES256K)` | See `ALG-ANY-02` | as `ALG-ANY-02` |
| `RNG-PY-01` | `random\.(random\|randint\|choice\|choices\|getrandbits\|randbytes)\(` producing secrets | Use `secrets` | `blocker` |
| `RNG-PY-02` | `os\.urandom\(`, `secrets\.` used to mint **keys** | Operating-system randomness, not the module's DRBG | `decision` |
| `TLS-PY-01` | `ssl\.PROTOCOL_(SSLv2\|SSLv3\|TLSv1\|TLSv1_1)\b`; `TLSVersion\.(SSLv3\|TLSv1\|TLSv1_1)\b`; `_create_unverified_context`; `verify *= *False`; `check_hostname *= *False`; `set_ciphers\(` | Protocol floor, disabled verification, explicit cipher lists | `breaks` / `blocker` |
| `TLS-PY-02` | `paramiko` | SSH client that negotiates non-approved algorithms by default; see `ALG-ANY-04` | `breaks` |

## Node.js — module: OpenSSL FIPS provider, reached through `node:crypto` and `node:tls`

```bash
node -p "process.versions.openssl + ' fips=' + require('crypto').getFips()"
npm ls --all 2>/dev/null | grep -E 'crypto-js|node-forge|jsrsasign|elliptic|tweetnacl|libsodium|sodium-native|@noble/|bcrypt|argon2|scrypt|sjcl'
find node_modules -name '*.node' | xargs grep -l -E 'OpenSSL [0-9]+\.[0-9]+\.[0-9]+|BoringSSL|libsodium'
```

| ID | Look for | Why | Default |
|---|---|---|---|
| `CFG-NODE-01` | `--openssl-legacy-provider` in `NODE_OPTIONS`, `package.json` scripts, or Dockerfiles | Loads the legacy provider process-wide. Usually added to keep webpack 4 (MD4) building; fix the build instead — upgrade, or set `output.hashFunction` | `blocker` |
| `CFG-NODE-02` | `--openssl-config`; `--openssl-shared-config`; `crypto\.setFips\((false\|0)\)`; `--tls-min-v1\.[01]`; `--tls-cipher-list` | Replaces the module configuration or lowers the TLS floor | `blocker` / `breaks` |
| `MOD-NODE-01` | `crypto-js\|node-forge\|jsrsasign\|elliptic\|tweetnacl\|libsodium-wrappers\|sodium-native\|@noble/(hashes\|curves\|ciphers)\|sjcl\|js-sha[0-9]+\|\bmd5\b\|\bsha1\b` as dependencies | JavaScript or WebAssembly cryptography that never reaches OpenSSL | `blocker` when it protects data |
| `MOD-NODE-02` | `bcrypt\b\|bcryptjs\|argon2\|scrypt-js` | Password hashing outside the module; `crypto.pbkdf2` is the approved route | `decision` |
| `MOD-NODE-03` | Native addons that bundle TLS: the legacy `grpc` package, `uWebSockets.js`, `node-rdkafka`, `ssh2`, anything the `find` check lists; and alternative runtimes (Bun, Deno) | Their TLS is not the image's OpenSSL. `@grpc/grpc-js` uses `node:tls` and is fine | `blocker` for in-scope connections |
| `ALG-NODE-01` | `createHash\(["'](md4\|md5\|sha1\|ripemd160)` | Classify by purpose | `decision` / `blocker` |
| `ALG-NODE-02` | `createHmac\(["']md5`; `createCipher\(`; `createCipheriv\(["'](des\|des-ede\|rc4\|bf\|cast\|chacha20)`; `scrypt(Sync)?\(` | Non-approved MAC, cipher, or KDF. `createCipher` also derives its key with MD5 | `blocker` |
| `ALG-NODE-03` | `generateKeyPair(Sync)?\(["'](dsa\|ed25519\|ed448\|x25519\|x448)`; `modulusLength: *(512\|1024)`; `namedCurve: *["'](secp256k1\|brainpool)`; `RSA_PKCS1_PADDING` with `publicEncrypt` | Key type, size, curve, padding | `blocker` (`ed25519`: `decision`) |
| `RNG-NODE-01` | `Math\.random\(` producing tokens, IDs, or keys | Use `crypto.randomBytes` or `crypto.randomUUID` | `blocker` |
| `TLS-NODE-01` | `secureProtocol: *["'](SSLv\|TLSv1_method\|TLSv1_1)`; `minVersion: *["']TLSv1(\.1)?["']`; `rejectUnauthorized: *false`; `ciphers:`; `ecdhCurve: *["']X25519` | Protocol floor, disabled verification, explicit lists | `breaks` / `blocker` |

## .NET — module: OpenSSL FIPS provider, reached through `System.Security.Cryptography`

On Linux, .NET's cryptography classes call the system OpenSSL, so framework code is
inside the module by default. Managed libraries that implement algorithms themselves
are not.

```bash
dotnet list package --include-transitive | grep -i -E 'BouncyCastle|Sodium|NSec|BCrypt|Argon2|Scrypt|SSH\.NET|MimeKit|Inferno'
```

| ID | Look for | Why | Default |
|---|---|---|---|
| `MOD-NET-01` | `BouncyCastle\.Cryptography\|Portable\.BouncyCastle\|BouncyCastle\.NetCore`; `using Org\.BouncyCastle` | Fully managed cryptography. Often transitive (mail, PDF, and SSH libraries) | `blocker` when it protects data |
| `MOD-NET-02` | `NSec\.Cryptography\|Sodium\.Core\|libsodium\|SSH\.NET` | libsodium, or managed cipher implementations | `blocker` |
| `MOD-NET-03` | `BCrypt\.Net\|Konscious\.Security\.Cryptography\|Isopoh\.Cryptography\|Scrypt\.NET` | Password hashing outside the module. ASP.NET Core Identity's default hasher (PBKDF2) is the approved route | `decision` |
| `CFG-NET-01` | `CLR_OPENSSL_VERSION_OVERRIDE\|DOTNET_OPENSSL_VERSION_OVERRIDE` | Points the runtime at a different OpenSSL | `blocker` |
| `ALG-NET-01` | `\b(MD5\|SHA1)\.(Create\|HashData)\(`; `new (MD5\|SHA1)(CryptoServiceProvider\|Managed)` | Classify by purpose | `decision` / `blocker` |
| `ALG-NET-02` | `\b(DES\|TripleDES\|RC2\|DSA)\.Create\(`; `HMACMD5`; `ChaCha20Poly1305`; `PasswordDeriveBytes` | Non-approved algorithms | `blocker` |
| `ALG-NET-03` | `RSA\.Create\((512\|1024)\)`; `RSAEncryptionPadding\.Pkcs1` with `Encrypt`; `ECCurve\.NamedCurves\.brainpool`; `secp256k1` | Size, padding, curve | `blocker` |
| `ALG-NET-04` | `new Rfc2898DeriveBytes\(` without a `HashAlgorithmName` argument | Defaults to SHA-1 and a low iteration count | `decision` |
| `KEY-NET-01` | `new X509Certificate2\(` or `X509CertificateLoader` loading `.pfx`/`.p12` files | PKCS#12 files written with legacy encryption fail to load; re-export with AES and SHA-256 | `breaks` |
| `RNG-NET-01` | `new Random\(`; `Random\.Shared` producing secrets | Use `RandomNumberGenerator` | `blocker` |
| `TLS-NET-01` | `SslProtocols\.(Ssl2\|Ssl3\|Tls\b\|Tls11)`; `SecurityProtocolType\.(Ssl3\|Tls\b\|Tls11)`; `ServerCertificateCustomValidationCallback`; `CipherSuitesPolicy` | Protocol floor, disabled verification, explicit suites | `breaks` / `blocker` |

## Ruby — module: OpenSSL FIPS provider, reached through the `openssl` library

Check first that the catalog carries a FIPS Ruby runtime at all (organization.md §2):
Chainguard's documentation does not list Ruby among its FIPS language runtimes, so
this may be a `MISSING:` line before it is a code review.

```bash
ruby -ropenssl -e 'puts OpenSSL::OPENSSL_LIBRARY_VERSION, OpenSSL.fips_mode'
bundle list | grep -E 'bcrypt|rbnacl|ed25519|x25519|scrypt|argon2|digest-|rotp|net-ssh'
```

| ID | Look for | Why | Default |
|---|---|---|---|
| `MOD-RB-01` | `(^\|[^:])Digest::(MD5\|SHA1\|SHA2\|SHA256\|SHA384\|SHA512\|RMD160)` — the prefix keeps `OpenSSL::Digest::…` out of the results | Ruby's `Digest` classes do not go through the OpenSSL provider. For a security function use `OpenSSL::Digest` | `blocker` (security use) / `decision` |
| `MOD-RB-02` | Gems `rbnacl\|ed25519\|x25519\|rbsodium` | libsodium | `blocker` |
| `MOD-RB-03` | Gems `bcrypt\|scrypt\|argon2`; `has_secure_password`; Devise with its default encryptor | bcrypt password hashing, outside the module | `decision` |
| `ALG-RB-01` | `OpenSSL::Digest(::\|\.new\(["'])(MD4\|MD5\|SHA1)`; `OpenSSL::HMAC.*(md5\|MD5)` | Classify by purpose | `decision` / `blocker` |
| `ALG-RB-02` | `OpenSSL::Cipher\.new\(["'](des\|rc4\|bf\|cast\|chacha20)`; `OpenSSL::PKey::(DSA\|RSA)\.(new\|generate)\((512\|1024)`; `OpenSSL::PKey::DSA` | Non-approved cipher, size, or algorithm | `blocker` |
| `ALG-RB-03` | Rails settings: `hash_digest_class`, `use_sha1_digests`, `key_generator_hash_digest_class`, `active_storage` checksums | Older Rails defaults use MD5 or SHA-1 for digests, signed messages, and key derivation; Active Storage checksums blobs with MD5 | `decision`; verify on the image |
| `CFG-RB-01` | `OpenSSL\.fips_mode *= *false` | Switches FIPS mode off in the process | `blocker` |
| `RNG-RB-01` | `\brand\(`; `Random\.(new\|rand)`; `Array#sample`/`shuffle` producing secrets | Use `SecureRandom` | `blocker` |
| `RNG-RB-02` | `SecureRandom\.` used to mint **keys** | Draws from the operating system, not the module's DRBG; `OpenSSL::Random.random_bytes` uses the module | `decision` |
| `TLS-RB-01` | `VERIFY_NONE`; `ssl_version: *:?(SSLv3\|TLSv1\|TLSv1_1)\b`; `min_version.*TLS1(_1)?_VERSION`; `ciphers *[:=]` | Disabled verification, protocol floor, explicit lists | `blocker` / `breaks` |

## C and C++ — module: OpenSSL FIPS provider, reached through the EVP API

Two things decide whether a native binary uses the module: how it is **linked**, and
which **API level** it calls.

```bash
readelf -d ./app | grep NEEDED                          # expect libssl.so.3 / libcrypto.so.3
strings -a ./app | grep -E 'OpenSSL [0-9]+\.[0-9]+\.[0-9]+|BoringSSL|mbed TLS|wolfSSL|libsodium'
```

Any version string printed by the second command is a cryptographic library compiled
into the binary.

| ID | Look for | Why | Default |
|---|---|---|---|
| `MOD-C-01` | `libcrypto\.a\|libssl\.a\|-l:libcrypto\.a\|OPENSSL_USE_STATIC_LIBS\|-static\b` in build files | A static copy of OpenSSL is not the validated provider | `blocker` |
| `MOD-C-02` | Vendored or linked libraries: `boringssl\|mbedtls\|wolfssl\|libsodium\|libtomcrypt\|nettle\|gnutls\|botan\|cryptopp\|crypto\+\+\|tiny-?aes\|picosha2\|nss3` ; in-tree `(md5\|sha1\|sha256\|aes)\.(c\|h)` | Cryptography outside the module. (Libgcrypt counts only if the image carries its `NIST-` indicator.) | `blocker` when it protects data |
| `MOD-C-03` | Dependencies built against their own TLS: gRPC with `gRPC_SSL_PROVIDER=module`; libcurl `--with-(mbedtls\|wolfssl\|gnutls\|rustls)`; `librdkafka` with bundled dependencies; `aws-sdk-cpp` without `USE_OPENSSL`; SQLCipher with a non-OpenSSL provider | The dependency's TLS or encryption bypasses the module | `blocker` |
| `MOD-C-04` | Low-level OpenSSL calls: `\b(MD4\|MD5\|SHA1\|SHA224\|SHA256\|SHA384\|SHA512)_(Init\|Update\|Final)\b`; `\bAES_(set_(en\|de)crypt_key\|(en\|de)crypt\|cbc_encrypt)\b`; `\b(DES\|RC4\|BF\|CAST)_`; `\bRSA_(public\|private)_(en\|de)crypt\b`; `\bHMAC_(Init\|Update\|Final)` | OpenSSL's deprecated low-level functions are implemented in `libcrypto` itself and do not use the FIPS provider. Use `EVP_*` | `blocker` |
| `MOD-C-05` | `ENGINE_`; `(EVP_MD\|EVP_CIPHER\|EVP_PKEY)_meth_new`; `RSA_meth_new`; `EC_KEY_METHOD_new`; `RAND_set_rand_method` | Engines and custom methods route operations around the provider | `blocker` |
| `CFG-C-01` | `OSSL_PROVIDER_load\([^)]*"(legacy\|default)"`; `EVP_default_properties_enable_fips\([^)]*0\)`; `EVP_set_default_properties\([^)]*"(fips=no\|-fips)`; `OPENSSL_INIT_NO_LOAD_CONFIG`; `FIPS_mode_set\(0\)` | Loads non-FIPS providers, drops the FIPS property query, or skips the configuration file that activates the provider | `blocker` |
| `ALG-C-01` | `EVP_(md4\|md5\|sha1)\(\)`; `EVP_get_digestbyname\("(md4\|md5\|sha1)"`; `EVP_MD_fetch\([^)]*"(MD4\|MD5\|SHA1)"` | Classify by purpose | `decision` / `blocker` |
| `ALG-C-02` | `EVP_(des\|rc2\|rc4\|bf\|cast5\|idea\|camellia\|chacha20)`; `EVP_BytesToKey`; `EVP_PKEY_(X25519\|X448\|DSA)` | Non-approved cipher, KDF, or key type | `blocker` |
| `RNG-C-01` | `\b(rand\|srand\|random\|drand48)\(`; `std::(rand\|mt19937\|minstd_rand\|default_random_engine)` producing keys, IVs, nonces, or tokens | Use `RAND_bytes` | `blocker` |
| `RNG-C-02` | `/dev/u?random`, `getrandom\(`, `getentropy\(`, `std::random_device` used to mint keys | Operating-system randomness, not the module's DRBG | `decision` |
| `TLS-C-01` | `SSL_CTX_set_min_proto_version\([^)]*(SSL3\|TLS1\|TLS1_1)_VERSION`; `SSL_CTX_set_cipher_list`; `SSL_CTX_set_ciphersuites`; `SSL_CTX_set1_(groups\|curves)_list`; `SECLEVEL=0`; `SSL_VERIFY_NONE`; `SSL_OP_NO_EXTENDED_MASTER_SECRET` | Protocol floor, explicit suites and groups, disabled verification, Extended Master Secret switched off | `breaks` / `blocker` |

## When the reference has no rule

A language, framework, or service not covered here is reported as a `gap`, with the
three questions that settle it: which library performs the cryptography, how that
library reaches (or fails to reach) the validated module in the image, and which
algorithms it is configured to use.
