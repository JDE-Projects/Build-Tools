# Build-Tools

Shared build and release machinery for JDE-Projects "Simple X Tools":

- the GitHub Actions release recipe, described below
- [`screenshot/`](screenshot/), a pair of scripts that regenerate a repo's
  README screenshot by command instead of by hand

## Release recipe

A shared GitHub Actions workflow.

It builds a Windows exe on a clean GitHub runner, packages it as both a
portable zip and a Windows installer, publishes SHA-256 checksums, attaches
a GitHub-signed [build provenance attestation] over both files, and waits
for maintainer approval before publishing the release. This lets anyone
confirm a downloaded binary was built from public source, with no need to
trust the maintainer's laptop.

Both downloads include the generated `README.txt`, rather than the app's
GitHub `README.md`. The text combines the shared template with the app's
optional `installer/usage.txt`. An app may also provide `installer/privacy.txt`
for its privacy section; when absent, the shared default wording is used.

Server apps can opt in to a generated `README.txt` in their release tarball
with `readme_txt: true`. This requires `display_name` and non-blank
`installer/usage.txt` and `installer/privacy.txt` files.

## How an app uses it

Add `.github/workflows/release.yml` to the app repo:

```yaml
name: Release
on:
  push:
    tags: ['v*']
jobs:
  release:
    uses: JDE-Projects/Build-Tools/.github/workflows/release.yml@v1
    permissions:
      id-token: write
      attestations: write
      contents: write
    with:
      app_name: YourAppName
```

Then: push a `v*` tag &rarr; it builds &rarr; approve the release in GitHub &rarr; published &rarr; replace the auto-generated notes with a concise `## What's Changed` (`gh release edit`).

### Inputs

| Input | Required | Default | Notes |
|---|---|---|---|
| `app_name` | yes | (none) | Used for the zip name and default dist folder |
| `python_version` | no | `3.14.11` | Exact Python patch version, pinned so Python changes only in a reviewed commit. Keep equal to the default in `ci-windows.yml`. The app's `THIRD-PARTY-LICENSES.txt` must name the versions this Python bundles |
| `dist_subfolder` | no | `app_name` | PyInstaller `--onedir` output folder under `dist\` |
| `build_command` | no | `Build.bat` | The app's build script (runs in `cmd`) |
| `build_installer` | no | `true` | Also build a Windows installer (`<app_name>-<tag>-setup.exe`) via Inno Setup |
| `app_id` | when `build_installer` | (none) | Stable GUID used as the installer's AppId (generate one per app, never change it) |
| `entry_script` | no | (none) | Tool's main `.py` filename (e.g. `simple_ssh_tool.py`); when set, CI imports the module before building to catch syntax/import/dependency breakage |
| `verify_runtime_lock` | no | `false` | The repo keeps a hash-locked `requirements.txt` compiled from `requirements.in` for Windows and `python_version`. When set, the workflow installs it with `--require-hashes` (plus `build-constraints.txt` if present) and fails if the lock no longer matches `requirements.in` |

The release is uploaded as a draft and then published, so it works with
GitHub's immutable releases setting (no file can be added to a published
release). `release-tarball.yml` does the same.

A test tag (any tag containing `-`, such as `v1.2.0-rc1`) is built and
uploaded but left as a hidden draft, marked as a pre-release. A published
release locks its tag for good; a draft can be deleted and its tag pushed
again. Publish it by hand only if it should be public.

Before the build step, the workflow also runs three CI sanity checks, in order:
it lints the whole repo with `ruff` using an explicit rule set
(`--select E4,E7,E9,F,B`, not ruff's defaults), it imports `entry_script`
(if set), and if the repo has a `tests/` folder, it runs that folder with
`pytest`. The select flags are defined in this repo's
`.github/workflows/release.yml` (and `release-tarball.yml`). The ruff and pytest
versions come from `templates/dev/requirements.txt`, which the workflows install
and which Dependabot keeps current; tool repos copy it as `requirements-dev.txt`
so local checks match CI.

The workflow also runs `scripts/checks/verify_notices.py` on the repo's
`THIRD-PARTY-LICENSES.txt` (skipped when the file is absent). It reads the
versions of CPython, OpenSSL, SQLite, expat and mpdecimal from the Python the
build runs on, and fails if any line starting with one of those names and a
version number names a different version, or if a component has no such line.
All mismatches are reported in one run. After the build, the same script runs
with `--dist` on the built app folder: every `.dll` or `.pyd` that also exists
in the interpreter's `DLLs` folder, plus the interpreter's `python3*.dll`, must
be byte-identical (SHA-256) to the interpreter's copy, and the `python3*.dll`
must be present. `ci-windows.yml` runs the notices check without `--dist`.

### Server tarball README.txt inputs

Server apps use `release-tarball.yml`. The required `app_name` is the slug
used in the tarball filename and its top-level folder.

| Input | Required | Default | Notes |
|---|---|---|---|
| `readme_txt` | no | `false` | Set to `true` to include a generated `README.txt`. Requires non-blank `installer/usage.txt` and `installer/privacy.txt` in the app repo. |
| `display_name` | when `readme_txt` is true | `''` | Human-readable app name shown in `README.txt`, such as Simple Network Dashboard. |

## Verifying a download

The build is signed by the **reusable workflow in this repo**, so the verify
command must name `--signer-repo JDE-Projects/Build-Tools`. Without it, the
check fails with a misleading `issuer "sigstore.dev"` error.

```
gh attestation verify YourAppName-v1.0.0.zip --repo JDE-Projects/YourAppName --signer-repo JDE-Projects/Build-Tools
```

The same command works for the installer, just substitute the `-setup.exe`:

```
gh attestation verify YourAppName-v1.0.0-setup.exe --repo JDE-Projects/YourAppName --signer-repo JDE-Projects/Build-Tools
```

A `Verification succeeded!` line means the file was built by this pipeline from
the named public source, nothing else.

[build provenance attestation]: https://docs.github.com/actions/security-guides/using-artifact-attestations-to-establish-provenance-for-builds
