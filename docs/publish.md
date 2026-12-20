# HomeBudget wrapper publishing guide

This guide sets out the steps to publish a new release of the wrapper: the checks, the version bump, the package, the git tag and the docs site.

## Table of contents

- [Overview](#overview)
- [Prerequisites](#prerequisites)
- [Pre publish checklist](#pre-publish-checklist)
- [Validate](#validate)
- [Bump the version](#bump-the-version)
- [Package and check](#package-and-check)
- [Commit, tag and publish](#commit-tag-and-publish)
- [Deploy the docs](#deploy-the-docs)
- [Update the local install](#update-the-local-install)

## Overview

A release is a version number in `VERSION`, a release notes page, a git tag `vM.N.O`, and the docs site. Pushing the tag starts the GitHub Action in `.github/workflows/release.yml`, which builds the wheel and sdist and attaches them to a GitHub Release. The docs site is deployed separately with `mkdocs gh-deploy`.

## Prerequisites

01. **virtual environment.** Create `.venv` in the repo root, as in [Validate](#validate). Use `.venv`, not `env`, since `.gitignore` covers `.venv` and `/site` but not `env`.
02. **GitHub access.** The account that pushes must have push rights to `yayfalafels/homebudget`. Check with `gh api repos/yayfalafels/homebudget --jq .permissions.push`, which should print `true`. Git must use the `gh` credential helper, which `gh auth setup-git` configures, so a password prompt never appears.
03. **Windows install.** The integration tests need the gitignored fixture databases and the HomeBudget app, so they run from the Windows venv.

## Pre publish checklist

Before publishing a new release, ensure that

01. the issue or issues are registered and documented as GitHub issues and in [issues](issues.md)
02. the version is advanced in [VERSION](../VERSION), to M.N.O+1 for a fix, or M.N+1.0 for a feature. A release can bundle one or more issues.
03. the fix is identified, documented and validated with a unit test
04. the documentation is updated, including the release notes page for the new version

## Validate

01. set up the virtual environment if it is not already set up
02. run the unit tests, which check backwards compatibility
03. run the integration tests from the Windows venv
04. check the wheel contents
05. build the docs with `--strict`

```bash
# from repo root
python3 -m venv .venv
source .venv/bin/activate              # the prompt shows (.venv) from here on
python --version                       # the project needs Python 3.10 or newer
pip install --upgrade pip
pip install -e ".[dev]"                # the package, pytest, pytest-cov, mkdocs, mkdocs-material
pip install build

python -m pytest tests/unit -q --no-cov
mkdocs build --strict -d /tmp/homebudget-site
```

Every unit test must pass before the version is bumped.

## Bump the version

Change the version in these four places, and keep them the same.

01. **[VERSION](../VERSION)**, the single source the package reads.
02. **mkdocs.yml**: `extra.version`, the `copyright` line, and a new entry under `nav` → `Releases`, above the previous release.
03. **README.md**: the release block, with a link to the release notes.
04. **docs/releases/MNO/** : a new notes page, `MNO-short-title.md`, in the same layout as the previous release. It lists each change with its locations affected, and the tests that cover it.

## Package and check

```bash
rm -rf dist
python -m build --wheel
python -m build --sdist
python -m zipfile -l dist/*.whl | grep sync-config     # sync-config.json must ship in the wheel
```

`dist/` is gitignored, so it can stay. Confirm the wheel name shows the new version.

## Commit, tag and publish

01. review the changes and stage them:

    ```bash
    git status
    git add -A
    git status                         # check every file before committing
    ```

02. commit with the project's message convention:

    ```bash
    git commit -m "dev: [vMNO] short summary of the release"
    ```

03. push the branch, then tag the release and push the tag:

    ```bash
    git push origin main
    git tag vM.N.O
    git push origin vM.N.O
    ```

04. check the GitHub Action on the Actions tab of the repo. When it finishes, the GitHub Release lists the wheel and sdist.

`publish-release.ps1` runs the tag and push steps of 03 for you from PowerShell. Do not run it after a manual tag, since the tag already exists.

## Deploy the docs

```bash
mkdocs build --strict                  # catches broken links and nav entries first
mkdocs gh-deploy --force               # publishes the site to the gh-pages branch
```

The site appears at https://yayfalafels.github.io/homebudget/ within a minute or two. `deploy-docs.ps1` runs the last command.

## Update the local install

The Windows venv keeps a copy of the wrapper, so reinstall it after each release:

```powershell
C:\Users\Admin\venvs\homebudget\Scripts\python.exe -m pip install --force-reinstall --no-cache-dir <path to the new wheel or the repo>
```

Then confirm the installed `sync-config.json` matches the repo copy.
