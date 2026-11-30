# Contributing

## Agent Skills, RFCs & Changelogs

This repository ships [ArtificialSpectrum (`artspec`)](https://github.com/Prism-Shadow/artspec) skills alongside `mmsp-dev` under [`.agents/skills/`](../.agents/skills/) (symlinked at `.claude/skills/`):

- **[`artspec-rfcs`](../.agents/skills/artspec-rfcs/SKILL.md)** — use when drafting, revising, or checking RFCs under `design/rfcs/` (`MMSP-RFC-NNNN-*.md`). Validate locally with `npx --prefix site artspec check-rfcs --base origin/dev`, add at most one new SemVer entry per PR under `## Changes`, avoid GitHub code permalinks, and check `- [x] I have written/updated this RFC in accordance with artspec-rfcs.` in the PR description.
- **[`artspec-changelog`](../.agents/skills/artspec-changelog/SKILL.md)** — use when authoring bilingual entries under `changelog/unreleased/` (see also [`changelog/README.md`](../changelog/README.md)).
- **[`mmsp-dev`](../.agents/skills/mmsp-dev/SKILL.md)** — end-to-end model support, protocol, and site workflow.

## Python Package

### Style guide

We follow the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html), check it for details.

### Create a Pull Request

1. Clone the repo to local disk

```bash
git clone https://github.com/Prism-Shadow/model-message-stream-protocol.git
cd model-message-stream-protocol
```

2. Create a new branch

```bash
git checkout -b your_name/dev
```

3. Set up a development environment

```bash
cd src_py
uv sync --dev
```

4. Check code before commit

```bash
make lint && make test
```

5. Submit changes

```bash
git add .
git commit -m "commit message"
git push origin your_name/dev
```

6. Create a merge request from your branch `your_name/dev`

7. Update your local repository

```bash
git checkout main && git pull
```

## TypeScript Package

### Style guide

We use ESLint for code quality and follow TypeScript strict mode conventions.

### Create a Pull Request

1. Clone the repo to local disk

```bash
git clone https://github.com/Prism-Shadow/model-message-stream-protocol.git
cd model-message-stream-protocol
```

2. Create a new branch

```bash
git checkout -b your_name/dev
```

3. Set up a development environment

```bash
cd src_ts
npm install
```

4. Check code before commit

```bash
make lint && make test
```

5. Submit changes

```bash
git add .
git commit -m "commit message"
git push origin your_name/dev
```

6. Create a merge request from your branch `your_name/dev`

7. Update your local repository

```bash
git checkout main && git pull
```
