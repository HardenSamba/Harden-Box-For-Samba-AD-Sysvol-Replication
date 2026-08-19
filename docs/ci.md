# Continuous integration for a module

Every module repository runs the same four checks. They live in one place,
`.github/workflows/module-ci.yml` in this repository, and a module calls it
rather than copying it. Before this existed, sixteen repositories carried a
byte-identical copy, which had drifted out of correctness in the same way
sixteen times over.

## What a module writes

This is the whole of a module's `.github/workflows/ci.yml`:

```yaml
name: ci

on:
  push:
    branches: [main]
  pull_request:

jobs:
  module:
    uses: HardenSamba/hardensamba-modulekit/.github/workflows/module-ci.yml@main
    secrets: inherit
```

Nine lines of body, no `apt-get`, no `git clone`, no inline shell. A module that
needs extra Debian packages, or that is ready to build its `.deb`, passes them
in:

```yaml
jobs:
  module:
    uses: HardenSamba/hardensamba-modulekit/.github/workflows/module-ci.yml@main
    secrets: inherit
    with:
      apt-packages: python3-samba samba-common-bin
      run-package: true
```

## The four jobs

All four run on an `ubuntu-latest` runner inside a `debian:stable` container,
because contract 1.1 requires a module to work on plain Debian and the Ubuntu
runner image would not prove that. Each job prints `/etc/os-release` as its
second step, so the log says which distribution produced the result.

| Job | Runs | Fails when |
|---|---|---|
| `validate` | `modulekit validate .`, `modulekit lint src`, and the norms checker over `tests/` | The manifest breaks the contract, or a source file breaks section 8 |
| `typecheck` | `mypy --strict src` | Contract 7.4 is not met |
| `test` | `PYTHONPATH=src python3 -m pytest tests -q` | A test fails, or there are no tests |
| `package` | `dpkg-buildpackage -us -uc -b` | The package does not build. Runs only when `run-package: true` |

Nothing is swallowed. There is no `|| true` after the clone and no
`|| echo "no tests yet"` after pytest, both of which the copied workflow
carried. **A module with no tests fails**, which is the intended reading of
contract 7.4: a module that cannot be tested is not finished.

That strictness is why the two aggregator repositories, `hardensamba` and
`hardensamba-apt`, do not call this workflow. Neither holds any Python yet, and
each keeps a guarded `test` job of its own that prints `NOT CHECKED` and passes.
They assemble modules rather than being modules, and they should start calling
this workflow on the day they have a `src/` to check.

## The inputs

| Input | Type | Default | Meaning |
|---|---|---|---|
| `apt-packages` | string | empty | Extra Debian packages, space separated. For dependencies that cannot come from PyPI, `python3-samba` above all |
| `run-package` | boolean | `false` | Build the `.deb`. Leave it false until `debian/` builds |
| `modulekit-ref` | string | `main` | The ref of this repository holding the contract to check against |

`apt-packages` is an input rather than a fixed list because `python3-samba` is
not installable from PyPI, and because a module that shells out to `samba-tool`
needs `samba-common-bin` at test time while most modules do not.

It restates what the module already declares in `MODULE.yaml` under
`requires.debian_packages`, and the two can drift. Reading the manifest and
installing from it would remove that, and is worth doing once something parses
the manifest inside the workflow; #3 will need to. Until then the caller states
it twice, and this repository is the first example: its own tests import `yaml`,
so its `ci.yml` passes `apt-packages: python3-yaml python3-jsonschema`.

`run-package` defaults to `false`, so a module with no `debian/` never opts in.
When a module sets it to `true` and has no `debian/`, the job fails rather than
skipping: the caller asked for a package build, and silently not doing one is
the failure mode this workflow exists to remove. The job is guarded rather than
absent because the packaging convention is not settled yet — that is issue #1,
and #3 plugs the declared-writes check into this same job.

### Why `modulekit-ref` defaults to `main`

There is no release tag in this repository to pin to. Defaulting to a tag that
does not exist would break every caller on its first run, so the default tracks
`main`.

The consequence is real and worth stating: **a change to the contract or to the
checker takes effect in every module at its next run, with no warning.** That is
deliberate while the contract is being frozen, which is the phase this
repository is in — a module that diverges should find out on its next push
rather than months later. The input exists so that a module needing a stable
target can pin one, and the default should become the first release tag on the
day one is cut.

### Tool versions

The workflow installs Debian stable's `python3`, `mypy` and `python3-pytest`,
and pins nothing. Contract 7.1 asks modules to target the Python in Debian
stable, and 7.2 forbids `pip` at install or run time; pinning a version from
PyPI would contradict both. The consequence is that a Debian point release can
change a checker's behaviour under a module that did not change. That is the
same exposure the module has in production, which is the point.

`modulekit` itself is not installed as a package. It is checked out and reached
through `PYTHONPATH`, so it never enters the module's own dependency path and
7.2 is not breached by the build tooling. When this repository ships a `.deb`
— issue #1 — that checkout can become an `apt-get install`.

## The access problem, which this workflow does not solve

**No calling repository can use this workflow today.** Two separate settings
stand in the way, and both are the owner's to change.

First, a private repository's workflows are not callable by default:

```console
$ gh api repos/HardenSamba/hardensamba-modulekit/actions/permissions/access
{"access_level":"none"}
```

That is Settings, Actions, General, Access. It has to read `organization`
before any other repository in HardenSamba can call `module-ci.yml` at all.

Second, and less obviously: **a called workflow runs with the calling
repository's `GITHUB_TOKEN`**, which is scoped to the calling repository. So
even once the workflow is callable, its `Check out the contract validator` step
still cannot read this private repository. That is the same failure that killed
the old `contract` job:

```text
fatal: could not read Username for 'https://github.com': No such device or address
```

Three routes out, cheapest first:

1. **Make this repository public.** The contract, the schema and the AST
   checker hold no secrets and no product code. Both settings above stop
   mattering at once: `git clone` needs no credential, and nothing has to be
   rotated. This is what HardenSamba/hardensamba#5 and #7 recommend, and it is
   the owner's decision, not an agent's.
2. **A token in each calling repository**, named `MODULEKIT_TOKEN`, which this
   workflow accepts as an optional secret and prefers over `github.token`.
   Organisation-level secrets would make that one edit rather than seventeen,
   but they do not reach private repositories on the free plan this
   organisation is on, so the route means seventeen secrets to create and to
   rotate.
3. **Publish `modulekit` as a `.deb` in the HardenSamba archive** and install it
   instead of checking it out. This needs issue #1, and hardensamba-apt#2 and
   #3, and the archive has to be reachable without a credential.

Until one of those is done, this repository's own `ci.yml` is the only caller
that works, because its `GITHUB_TOKEN` can read itself.

## Proving that the workflow refuses something

A gate nobody has watched refuse anything is not evidence. Four checks, each on
a scratch branch of a calling module:

- Add `requires.modules: [{name: hardensamba, strength: depends}]` to
  `MODULE.yaml`. The `validate` job must go red on contract 1.4.
- Delete `tests/`. The `test` job must go red, not print "no tests yet".
- Drop a parameter's annotation in `src/`. The `typecheck` job must go red.
- Put a sixth function in a non-test source file. The `validate` job must go
  red on contract 8.1.

None of these has been run against a calling module, because no module can call
this workflow until the access above is granted.
