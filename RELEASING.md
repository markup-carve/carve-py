# Releasing

Wheels and the sdist are published to PyPI as `carve-lang` by
`.github/workflows/release.yml`. Dispatch it with a version after preparing the
draft release. The workflow creates the `v*` tag after approval. The import name
stays `carve`; only the distribution name differs.

The publish job prefers a `PYPI_API_TOKEN` secret when one is set and otherwise
uploads through Trusted Publishing, which stores no credential at all.

## One-time setup

All of it happens outside this repository's files.

1. In the repository settings, create an environment named `pypi`. The publish
   job is bound to it, so restricting who may approve it also restricts who may
   release.
2. Give the first release a credential, either way round:
   - **Trusted Publishing, no secret.** On PyPI, add a *pending* publisher for
     the project name `carve-lang`: owner `markup-carve`, repository
     `carve-py`, workflow `release.yml`, environment `pypi`. PyPI supports
     pending publishers precisely so a name that does not exist yet can be
     claimed this way.
   - **API token.** Set `PYPI_API_TOKEN` as a repository secret. A token for a
     project that does not exist yet has to be account-scoped, because
     project-scoped tokens cannot be minted before the project does. Treat that
     as a bootstrap credential: after the first upload, add a trusted publisher
     on the now-existing PyPI project and `gh secret delete PYPI_API_TOKEN`, so
     the broad credential stops living in the repository.

## Per release

Prepare a draft release targeting the release commit from the version's
`CHANGELOG.md` section, excluding the version heading. Resolve relative links
to the tag and append
`**Full Changelog**: https://github.com/markup-carve/carve-py/compare/vPREVIOUS...vX.Y.Z`.
The publish job compares the stored body with that section and footer before
uploading packages, and rechecks it before publishing the draft. Rehearse that
gate with `gh workflow run rehearse-release-notes.yml -f tag=vX.Y.Z` before
dispatching the release.

1. Move the entries under a version heading in `CHANGELOG.md` and set its date.
2. Set the version in **both** manifests: `project.version` in `pyproject.toml`
   and `package.version` in `Cargo.toml`. They feed different readers - PyPI and
   `pip show` report the first, `carve.__version__` reports the second, because
   the module exposes `CARGO_PKG_VERSION`. Bumping only `pyproject.toml`
   publishes a wheel that names itself one version and reports another, which is
   how carve-js shipped an exported constant reading 0.1.0 across three releases
   (`markup-carve/carve-js#1074`).
3. Merge the release cut, then create or update the unpublished GitHub draft
   release for `vX.Y.Z` with that merge commit as its target and the checked
   release notes as its body.
4. Run `gh workflow run release.yml -f version=X.Y.Z`. Approve the `pypi`
   environment in that run. The workflow creates the tag, uploads the package,
   and publishes the draft release after the checks pass.

Steps 1 and 2 are checked rather than remembered: `tests/test_release_version.py`
compares the two manifests and the changelog against each other and against the
installed module on every CI run, and the release workflow's `guard` job refuses
a version that disagrees with either manifest. A hand-pushed tag triggers the
`tag-push-refused.yml` failure and is outside this release path.

## Which wheels a release builds

Seven, each built and gated on its own architecture:

| wheel | runner |
| --- | --- |
| manylinux x86_64 | `ubuntu-latest` |
| manylinux aarch64 | `ubuntu-24.04-arm` |
| musllinux x86_64 | `ubuntu-latest`, gated in an Alpine container on it |
| musllinux aarch64 | `ubuntu-24.04-arm`, gated in an Alpine container on it |
| macOS arm64 | `macos-26` |
| macOS x86_64 | `macos-15-intel` |
| Windows amd64 | `windows-latest` |

Every one of them is abi3, so a wheel covers Python 3.8 and later.

The arm64 wheel names `macos-26`, not `macos-latest`: on 2026-12-23 GitHub
repeatedly cancelled `macos-latest` jobs without assigning a runner. The cause
is arm64 runner capacity, so a `macos-26` job can queue for minutes as well. A
job cancelled with "not acquired by Runner" ran none of its steps.

Intel macOS is `macos-15-intel`, not `macos-13`: the latter queued for 26
minutes without ever starting while the rest of the run finished, and GitHub's
runner-images README no longer lists it. If the Intel label stops being served too,
the entry comes OUT rather than being cross-built - a wheel with no machine to
run it on is a wheel with no gate, and an Intel Mac falling back to the sdist is
the smaller loss.

A wheel is only installable where it was built for, and the corpus gate RUNS the
engine inside the wheel - so an artifact nobody can execute is an artifact
nobody can gate. That is why there is no cross-built wheel here: a target we
cannot gate is a target we do not ship. A musl wheel is the one case that needs
help, because the runner that builds it is glibc; it is gated in an Alpine
container on that same runner, entered with `docker run` rather than a
job-level `container:` - the runner injects a glibc-built Node into a container
to execute JavaScript actions, so `actions/checkout` would fail on Alpine before
any wheel was touched.

## Testing the release path without spending a tag

The path used to run for the first time on the tag that spent it. It now also
runs on `workflow_dispatch`, and on a pull request that touches the workflow,
the corpus gate action, either gate script, the manifests or the lockfile.

A dispatch without a version runs everything except the upload. A pull request
builds and gates the manylinux x86_64 and macOS arm64 wheels and builds the
sdist. There the macOS arm64 build job also runs the corpus through its wheel,
so the pull request needs one arm64 runner. A dispatch, with or without a
version, builds and gates every wheel in separate jobs. Both layouts run the
same steps, from `.github/actions/corpus-gate/action.yml`.

## What the wheel embeds

The engine is carve-rs, built from the exact `carve-lang` version recorded in
`Cargo.lock`. That version is what a release ships, so treat an engine bump as a
release-worthy change: the same Python code can render differently underneath.

The corpus gate holds the wheel to the Carve 0.2 conformance corpus of the spec
commit the pinned carve-rs names in `spec-data/SOURCE_COMMIT`. It runs every
verified render example (HTML and tree) and every source-only lint clause case
from `spec/0.2/conformance` through the built wheel, and refuses a spec checkout
whose `examples.json` or clause cases differ from the copy the engine
vendors in `spec-conformance/`. A 0.2 engine declares no corpus lag, so
`engine-behind.txt` stays empty; `python3 scripts/check-engine-behind.py
--engine <carve-rs checkout>` checks that after an engine bump.
