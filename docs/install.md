# Installing the skills

There are three ways to install. Pick by who should get the skills.

| You want… | Use | Updates arrive by |
|---|---|---|
| The skills for yourself, in every repository you open | [Personal install](#personal-install) | `git pull`, then copy again |
| The skills for everyone who works on one repository | [Git submodule](#git-submodule) | One `git submodule update` |
| The same, without submodules (or on Windows without symlinks) | [Vendored copy](#vendored-copy) | Copying again |

In every case you install from **your organization's internal copy** of this
repository, not from the public template: the internal copy is the one with
`organization.md` filled in. The commands below use
`git@git.example.com:platform/chainguard-skills.git` as a stand-in for it.

## Where the files go

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 400}}}%%
flowchart LR
    repo["🏢 Your internal<br/>skills repository"]

    subgraph project["📁 One repository · shared with the team"]
        direction TB
        pc[".claude/skills/<br/>skills for Claude Code"]
        pg[".github/skills/<br/>skills for GitHub Copilot"]
        po[".chainguard/organization.md<br/>your organization's rules"]
    end

    subgraph home["💻 Your home directory · just for you"]
        direction TB
        hc["~/.claude/skills/<br/>skills for Claude Code"]
        hg["~/.copilot/skills/<br/>skills for GitHub Copilot"]
        ho["~/.chainguard/organization.md<br/>your organization's rules"]
    end

    repo -- "submodule or copy" --> project
    repo -- "personal install" --> home

    classDef own fill:#F3F0FF,stroke:#7950F2,color:#2B1B66
    classDef place fill:#E8F0FE,stroke:#4C6EF5,color:#1B2559
    classDef rules fill:#FFF4E5,stroke:#F59F00,color:#5C3D00
    class repo own
    class pc,pg,hc,hg place
    class po,ho rules
    style project fill:none,stroke:#4C6EF5,stroke-dasharray:4 4
    style home fill:none,stroke:#4C6EF5,stroke-dasharray:4 4
```

Each skill is one folder inside `skills/`, for example
`.claude/skills/chainguard-python-migration/`.

Two things must stay as they are, or the agent will not find the skill:

- The directory name is the skill name. `skills/chainguard-python-migration/` must be
  copied as `chainguard-python-migration/`.
- A skill's `references/` directory stays next to its `SKILL.md`.

## Personal install

Nothing changes in any project repository. The skills follow you everywhere.

```bash
git clone git@git.example.com:platform/chainguard-skills.git ~/src/chainguard-skills
mkdir -p ~/.chainguard ~/.claude/skills ~/.copilot/skills
cp ~/src/chainguard-skills/organization.md ~/.chainguard/organization.md
cp -r ~/src/chainguard-skills/skills/* ~/.claude/skills/
cp -r ~/src/chainguard-skills/skills/* ~/.copilot/skills/
```

To update, run `git -C ~/src/chainguard-skills pull` and repeat the three `cp` lines.

## Git submodule

Recommended for a shared repository: the skills stay owned by the platform team's
repository, and one command brings in their changes.

```bash
git submodule add git@git.example.com:platform/chainguard-skills.git third_party/chainguard-skills

# Link the organization file and the skills this repository needs.
mkdir -p .chainguard .claude/skills .github/skills
ln -s ../third_party/chainguard-skills/organization.md .chainguard/organization.md
ln -s ../../third_party/chainguard-skills/skills/chainguard-java-migration .claude/skills/chainguard-java-migration
ln -s ../../third_party/chainguard-skills/skills/chainguard-java-migration .github/skills/chainguard-java-migration
# ...repeat the two skill lines for each skill the repository needs

git add .gitmodules third_party .chainguard .claude .github
git commit -m "Add Chainguard skills"
```

To pick up changes from the platform team:

```bash
git submodule update --remote third_party/chainguard-skills
git commit -am "Update Chainguard skills"
```

## Vendored copy

Copy what you need straight into the repository. Use this where submodules are not
welcome, or where the team checks out on Windows without symlink support.

```bash
git clone git@git.example.com:platform/chainguard-skills.git /tmp/chainguard-skills
mkdir -p .chainguard .claude/skills .github/skills
cp /tmp/chainguard-skills/organization.md .chainguard/organization.md
cp -r /tmp/chainguard-skills/skills/chainguard-python-migration .claude/skills/
cp -r /tmp/chainguard-skills/skills/chainguard-python-migration .github/skills/
```

To update, copy again.

## How a skill finds `organization.md`

Every skill looks for the organization file before it does anything, in this order,
and uses the first one it finds:

1. `.chainguard/organization.md` at the root of the repository being worked on
2. `~/.chainguard/organization.md`
3. `references/organization.md` inside the skill's own directory

A repository's own copy therefore wins over your personal one. If no file is found,
or a value the skill needs is still a placeholder, the skill stops and says what is
missing.

**Does the repository also use Chainguard Checks?** Keep its checks in a
`.chainguard/ci/` directory. With a single `.chainguard/ci.yaml` file, Chainguard
Checks refuses the configuration as soon as `.chainguard/organization.md` sits beside
it.

## Install only what you need

Each skill stands alone. A team that only writes Python can install
`chainguard-python-migration` and nothing else. Where one skill mentions another, it
is always "if it is installed".

## Check that it worked

Open a project in your agent and ask:

> migrate this project to Chainguard

The agent should name the skill it is using and read `organization.md` before it
writes anything. If it does neither, check the directory names against "Where the
files go" above.
