# Checks and CI

Every pull request, and every push to `main`, runs four jobs. Together they answer one
question: is this change safe to hand to every engineer who installs these skills?

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 400}}}%%
flowchart LR
    pr(["🔀 Pull request<br/>or push to main"])

    subgraph jobs["Four jobs · each one starts with Harden-Runner"]
        direction TB
        skills["📘 Skills<br/>lint.py, chainctl skills validate"]
        wf["🛡️ Workflow security<br/>actionlint, zizmor"]
        md["📝 Markdown<br/>markdownlint"]
        sec["🔑 Secret scan<br/>TruffleHog"]
    end

    ok(["✅ Safe to merge"])

    pr --> skills --> ok
    pr --> wf --> ok
    pr --> md --> ok
    pr --> sec --> ok

    classDef edge fill:#E8F0FE,stroke:#4C6EF5,color:#1B2559
    classDef job fill:#F3F0FF,stroke:#7950F2,color:#2B1B66
    classDef done fill:#E6FCF5,stroke:#12B886,color:#0B4F3C
    class pr edge
    class skills,wf,md,sec job
    class ok done
    style jobs fill:none,stroke:#7950F2,stroke-dasharray:4 4
```

The workflow is [`.github/workflows/ci.yml`](../.github/workflows/ci.yml).

## What each job checks

| Job | Fails when |
|---|---|
| **Skills** | A skill breaks one of the repository's own rules (below), or does not pass `chainctl skills validate --strict` |
| **Workflow security** | A workflow has a syntax or expression error (actionlint), or a known risky pattern such as an unpinned action, too-broad permissions or script injection (zizmor) |
| **Markdown** | A Markdown file breaks a lint rule, for example a code block with no language |
| **Secret scan** | A commit in the change contains a credential (TruffleHog) |

### The repository's own rules: `scripts/lint.py`

`scripts/lint.py` is plain Python with no packages to install. It checks that:

1. Every skill has front matter, its `name` matches its directory, and its
   description is short enough to be loaded.
2. Every `{{TOKEN}}` a skill uses is defined in `organization.md`. An undefined token
   would leave the agent with nothing to read.
3. Every skill is listed in the "Sections it reads" table of `organization.md` and
   named in the README.
4. Every relative link between Markdown files points at a file that exists.
5. Every weak-crypto pattern in a migration skill has a rule ID that exists in the
   FIPS reference, **matches** its line of weak code in `tests/crypto-check/`, and
   **does not match** the safe equivalent beside it.
6. Every migration skill still carries its "No egress" rule, and no test sample shows
   a download from anything but a made-up internal host.

Check 5 is what stops a typing mistake in a regular expression from switching a
crypto check off without anyone noticing.

## Run the checks yourself

```bash
python3 scripts/lint.py                                            # needs Python 3 and grep
chainctl skills validate --strict skills/chainguard-python-migration   # one skill at a time
actionlint                                                         # workflow syntax
zizmor .github                                                     # workflow security
markdownlint-cli2 "**/*.md"                                        # Markdown
```

`chainctl skills validate` reads local files only. It works without signing in to
Chainguard.

## Which actions the workflow uses, and why

The workflow follows three rules:

1. **Chainguard Actions first.** Where the
   [Chainguard Actions catalog](https://github.com/chainguard-actions) has a hardened
   copy of an action, the workflow uses it.
2. **Everything is pinned to a full commit SHA**, with the release in a comment.
   A tag can be moved to point at different code; a commit SHA cannot.
3. **Least privilege.** The workflow grants no permissions by default, each job asks
   only for `contents: read`, and checkouts do not keep the token on disk.

| Step | Action in the workflow | Upstream action it stands in for |
|---|---|---|
| Check out the code | `chainguard-actions/actions-checkout` | `actions/checkout` |
| actionlint | `chainguard-actions/raven-actions-actionlint` | `raven-actions/actionlint` |
| zizmor | `chainguard-actions/zizmorcore-zizmor-action` | `zizmorcore/zizmor-action` |
| markdownlint | `chainguard-actions/DavidAnson-markdownlint-cli2-action` | `DavidAnson/markdownlint-cli2-action` |
| TruffleHog | `chainguard-actions/trufflesecurity-trufflehog` | `trufflesecurity/trufflehog` |
| Harden the runner | `step-security/harden-runner` | Used from upstream: it is not in the Chainguard Actions catalog |
| Install `chainctl` | `chainguard-dev/setup-chainctl` | Chainguard's own action |

## What your GitHub organization needs

**The Chainguard Actions entitlement.** Chainguard Actions is a Chainguard product.
An owner of your Chainguard organization switches it on once:

```bash
chainctl actions entitlements create
chainctl actions entitlements list
```

**The actions on your allowed list.** If your GitHub organization restricts which
actions may run (**Settings > Actions > General > Allow select actions**), add
`chainguard-actions/*`, `step-security/harden-runner` and
`chainguard-dev/setup-chainctl`. Without them the workflow fails with a policy error
on its first run.

**No Chainguard Actions?** Change each `chainguard-actions/…` line to the upstream
action in the table above, pinned to a commit SHA in the same way. Nothing else in
the workflow changes.

To look up the commit SHA behind a release:

```bash
gh api repos/chainguard-actions/actions-checkout/commits/<release tag> --jq '.sha'
```

## Harden-Runner: from watching to blocking

[StepSecurity Harden-Runner](https://github.com/step-security/harden-runner) is the
first step of every job. It watches what the job does on the runner, above all which
network addresses it connects to.

The workflow starts it in **audit** mode: it records and reports, and blocks nothing.
That is deliberate. A block list written by guesswork breaks builds.

To move to blocking:

1. Let the workflow run a few times.
2. Open the Harden-Runner link in a job summary. It lists every address the job
   reached.
3. Copy that list into the workflow and change the mode:

   ```yaml
   - name: Harden the runner
     uses: step-security/harden-runner@<commit SHA> # <release>
     with:
       egress-policy: block
       allowed-endpoints: >
         github.com:443
         api.github.com:443
   ```

From then on, a step that tries to reach anywhere else fails. That is the behavior you
want when a dependency has been tampered with.

Harden-Runner reports what it sees to StepSecurity's service. Check StepSecurity's
plans before using it on private repositories.

## What the actions send out

- **Chainguard Actions** record a usage event with Chainguard each time one runs. This
  workflow does not grant `id-token: write`, so the event holds the repository name, a
  timestamp and an "unverified" flag, and nothing more. The call has a two-second
  timeout and cannot fail the build. Chainguard documents this under
  [telemetry and privacy](https://edu.chainguard.dev/chainguard/actions/telemetry/).
- **Harden-Runner** sends its observations of the job to StepSecurity.

## Keeping the pins up to date

[`.github/dependabot.yml`](../.github/dependabot.yml) checks the actions once a week
and opens **one** pull request for all of them. It waits seven days after a release
before proposing it, so that a release which turns out to be bad has time to be
withdrawn first.

## Restricted networks and GitHub Enterprise Server

- **GitHub Enterprise Server** can use actions from github.com only when GitHub
  Connect is switched on. Otherwise the actions have to be copied into your server
  first; GitHub provides the `actions-sync` tool for that.
- **Several steps download their tool when they run**: `chainctl`, actionlint, zizmor
  and TruffleHog. On a network that blocks those downloads the steps fail. Running
  Harden-Runner in audit mode once, somewhere with access, gives you the full list of
  addresses to allow or mirror.
- **No GitHub Actions at all?** `python3 scripts/lint.py` needs only Python 3 and
  `grep`. Run it from Jenkins, GitLab CI or anything else, and add
  `chainctl skills validate --strict` where `chainctl` is available.
