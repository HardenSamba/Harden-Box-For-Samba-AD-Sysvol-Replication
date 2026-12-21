# Releases and the APT archive

A release is made by CI from a version tag (deployment.md, section 14): it
builds and tests the package, then creates the GitHub release with it. Once the
owner approves it, the same run puts that very package into a signed APT
archive, `https://hardensamba.github.io/Harden-Box-For-Samba-AD-Sysvol-Replication/apt`,
from which controllers install and upgrade with `apt` (README, "Installation";
deployment.md, section 2). The archive, its workflow and its tools are those of
samba-idmap-sync, with this module's names, and the archive's folder differs:
the root of the `gh-pages` branch holds the project page, so the archive lives
in its `apt/` folder.

GitHub Pages serves the archive under the repository's name and, unlike GitHub,
does not follow a rename: renaming the repository moves the archive, and every
controller must then change its APT source.

## 1. Publishing into the archive

The `release` job of [`.github/workflows/ci.yml`](../.github/workflows/ci.yml)
creates the release with the workflow's own token, and a release created that
way starts no other workflow. So the next job of the same run, `apt`, calls
[`.github/workflows/apt.yml`](../.github/workflows/apt.yml) with the tag, and
passes it the secrets (`secrets: inherit`): a called workflow gets an
environment's secret only from its caller. Its one job runs in the `release`
environment, so it waits for the owner's approval. Then it:

1. downloads the release's package with
   [`tools/release/fetch_release_deb.sh`](../tools/release/fetch_release_deb.sh),
   which refuses it unless the release is published and final (not a draft,
   not a prerelease), carries exactly one `.deb`, named
   `samba-sysvol-pull_X.Y.Z_all.deb` after the tag, whose control file says
   `samba-sysvol-pull`, `X.Y.Z` and `all`, and whose sha256 the notes give on a
   line of their own;
2. runs `lintian --fail-on error` on it;
3. adds it to `apt/pool/main/s/samba-sysvol-pull/` on the `gh-pages` branch. A
   version already published keeps its bytes: the same file again changes
   nothing, and another file under the same version stops the run, since a
   second binary under one version is a Hash Sum mismatch on every client that
   cached the first;
4. regenerates and signs the indexes of the `trixie` suite with
   [`tools/release/apt_publish.sh`](../tools/release/apt_publish.sh), publishes
   the public key beside them as `apt/hardensamba-samba-sysvol-pull.gpg`, and
   verifies every `InRelease` with that public key alone. `bookworm` is not
   served: the module needs Samba 4.22, and bookworm has 4.17;
5. commits `apt/` and `.nojekyll` only, so the project page is left as it is,
   pushes the branch, and asks GitHub Pages to serve it.

The archive therefore serves the bytes CI tested and attached to the release,
never a second build of the same version, and the checksum in the release notes
holds for what `apt` downloads. Pages caches each file for ten minutes, so a new
version can take that long to appear, and an `apt update` in those minutes can
fail with a size or Hash Sum mismatch, when it gets the new `InRelease` with a
cached index; it clears once the cache expires (deployment.md, section 11).

A release made before `apt.yml` existed, such as 0.1.0, is not put into the
archive by its own run. Publish such a release by hand (0.1.0 was, on
19 December 2026), from `main`, through
[`.github/workflows/apt-dispatch.yml`](../.github/workflows/apt-dispatch.yml),
which calls `apt.yml` the same way:

```bash
gh workflow run apt-dispatch.yml --repo HardenSamba/Harden-Box-For-Samba-AD-Sysvol-Replication --ref main -f tag=v<version>
```

`apt.yml` declares no permissions of its own and gets its caller's, `contents`
and `pages: write`: a called workflow that asks for more than its caller may
give fails the caller's whole file, which would stop CI on a pull request from a
fork.

Runs wait for approval one after the other, in the order they were started; a
run rejected or cancelled published nothing, and running it again by hand is
enough, since the indexes are rebuilt from the pool.

## 2. Setting the archive up

The repository must be **public**: on the HardenSamba organisation's plan,
GitHub Pages and environments with required reviewers are offered for public
repositories only. The script checks it first.

Once, after `apt.yml` reached `main`, the owner runs on a machine where `gh` is
logged in with the repository's admin rights:

```bash
sh tools/release/make_apt_signing_key.sh [v<version>]
```

It skips each step already done:

1. **The `release` environment.** Every job waits for the approval of whoever
   runs the script, and only version tags and `main` may deploy to it. Untick
   *Allow administrators to bypass configured protection rules* in the
   environment's settings once, by hand: the REST API documents no field for it.
2. **The `gh-pages` branch**: it already holds the project page, which is kept;
   on a repository without one, the branch is started with the archive's index
   page in `apt/`.
3. **GitHub Pages**, serving that branch: already set up for the project page.
4. **The signing key.** It is made in a temporary directory and stored only as
   the environment's secret `APT_SIGNING_KEY`, unless one is stored already:
   the script never makes a second key. It prints the fingerprint, which goes
   into the README, "Installation", with the date the key expires, so that a
   controller can check the key it fetched. The key in use was made on
   19 December 2026: `891FBB474EB13BDC7A70FEE631A7864558F010CC`, expiring on
   18 December 2031. The key is valid for five years and cannot be backed up:
   before it expires,
   delete the secret, run the script again, update the README, and have every
   controller install the new key (deployment.md, section 2).
5. **A run of `apt-dispatch.yml`** for the tag given, by default the latest
   final release, 0.1.0 at first, which waits for the owner's approval.

The script refuses to run while a repository-level `APT_SIGNING_KEY` exists,
which every writer could read, and stops when it cannot tell whether a secret
exists.

## 3. What CI checks

The `archive` job of `.github/workflows/ci.yml` takes the package the `package`
job built, on every change, in a `debian:stable` container.
[`tests/package/test_apt_archive.sh`](../tests/package/test_apt_archive.sh)
publishes it with `tools/release/apt_publish.sh` into an `apt/` folder signed by
a throwaway key, declares it with a line of the documented form, then checks
that `apt` refuses a tampered `InRelease`, installs the package from the archive
and resolves its dependencies, and that the installed version is the one
`MODULE.yaml` declares. A release is made only once this job passed.
[`tests/test_release_tooling.py`](../tests/test_release_tooling.py) checks that
the scripts parse and agree with the README and the deployment guide on the
address, the pool, the key and the suite.

The `apt` job runs only on a version tag, and waits for the owner's approval.
The project page at the root of `gh-pages` is not changed by any of this: it is
edited by hand.
