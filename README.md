# hardensamba-modulekit

> The inter-module contract for the HardenSamba ecosystem, and the tool that enforces it.

HardenSamba is not a monolith. It is a set of independent modules, each of which
must install and run on any Debian system with a Samba Active Directory domain,
not only on a HardenSamba ISO. That freedom only survives if every module agrees
on how it declares itself and where it is allowed to write. Without such an
agreement, two modules eventually rewrite the same `smb.conf`, claim the same
TCP port, or quietly grow a dependency on the aggregator that was supposed to
depend on them. This repository holds the agreement ([CONTRACT.md](CONTRACT.md))
and the `modulekit` command that checks a module against it. Think of it as
`lintian` for this ecosystem.

## Status

Working, not a scaffold. The three subcommands run, the test suite passes, and
this repository validates itself. It is the one module in the ecosystem that had
to exist before the others, so it was built first. It does not yet satisfy every
rule of its own contract, and the gaps are listed below rather than left for a
reader to discover.

What exists and runs today:

- `CONTRACT.md`, version 1.0, normative, thirteen sections.
- `schema/module.schema.json`, a Draft 2020-12 schema for `MODULE.yaml`.
- `modulekit validate`, `modulekit lint` and `modulekit manifest`.
- A pytest suite of nine tests covering the schema and the non-schema checks.
- `.github/workflows/module-ci.yml`, the reusable workflow every module is
  meant to call, and `ci.yml`, this repository's own call of it.

What is not there yet, stated plainly:

| Missing | Consequence |
|---|---|
| `debian/` packaging | No `.deb`, so no APT install. Source only. |
| `install.sh` | Contract 13 lists one. There is none, so installation is manual. |
| Contract and lint checks in other repositories | `module-ci.yml` runs them and this repository calls it, but no other repository can reach it yet. See [docs/ci.md](docs/ci.md). |
| `docs/` beyond CI | Holds `ci.md` only. The packaging convention and the licence policy are still due there. |
| `LICENSE` | The licence is undecided. See [Licence](#licence). |
| `modulekit ports` | The port registry is planned, not implemented. |
| Built-package write checking | Contract 2.3 is checked against the manifest only. Nothing reads the source or the package. See [docs/writes.md](docs/writes.md). |

**Neither check runs in CI any more.** The `contract` job that ran `modulekit
validate` and `modulekit lint` has been removed from the workflow of every
repository in the organisation, so nothing on GitHub checks the contract or the
coding standard in any module. It was removed rather than repaired: this
repository is private, a workflow's `GITHUB_TOKEN` is scoped to the repository
it runs in, and the job fetched the validator with an anonymous `git clone`,
which failed on every run with `could not read Username for
'https://github.com'`. What is left is local: the `check-standard` skill in
`.claude/skills/` and the `code-style-auditor` agent in `.claude/agents/` of
each module, run by hand on a developer's machine. Nothing was gated on the job
even while it existed, either. The organisation is on the free plan, where a
private repository can have neither branch protection nor required status
checks, and the API refuses them with 403 `Upgrade to GitHub Pro or make this
repository public`. No check has ever blocked a merge here. The removal is
tracked in
[HardenSamba/hardensamba#5](https://github.com/HardenSamba/hardensamba/issues/5).

**This repository is now checked by the workflow it publishes.**
`.github/workflows/module-ci.yml` is the reusable workflow described in
[docs/ci.md](docs/ci.md): four jobs in a `debian:stable` container, running
`modulekit validate`, `modulekit lint`, `mypy --strict` and `pytest`, with no
construct that swallows a failure. `.github/workflows/ci.yml` is nine lines and
calls it, so the contract and the coding standard are enforced here on every
push and every pull request.

**No other repository can call it yet, and that is the whole of the remaining
problem.** A private repository's workflows are not callable by default —
`gh api repos/HardenSamba/hardensamba-modulekit/actions/permissions/access`
answers `{"access_level":"none"}` — and even once that is changed, a called
workflow runs with the *calling* repository's `GITHUB_TOKEN`, which cannot read
this one. The three routes out, and the reason making this repository public is
the cheapest, are set out in [docs/ci.md](docs/ci.md#the-access-problem-which-this-workflow-does-not-solve).

One of those rows describes the module failing its own contract, so it is
worth stating in full rather than leaving in a table.

**Rule 2.3 is enforced against the manifest and against nothing else.**
`modulekit validate` now checks that `config_dir` is the module's own
`/etc/hardensamba/<module-name>/`, that `smb_conf_fragment` carries the module's
own name, and that no `writes.paths` entry reaches into `/etc/samba/smb.conf` or
into another module's configuration directory. Those compare one manifest field
against another, which is all a schema could never do.

What none of them does is look at the module. Nothing reads the source, nothing
opens a built `.deb`, and nothing watches the module run, so a manifest can be
internally perfect and describe a module that writes somewhere else entirely.
The three real cases that passed validation while this was written, the choice
of remedy, and what a package file list will still not see, are in
[docs/writes.md](docs/writes.md).

## What it does

`modulekit validate <path>` runs the following checks over a module directory
and prints one line per violation:

1. **Manifest presence and shape.** `MODULE.yaml` must exist at the repository
   root and parse to a mapping.
2. **Schema conformance.** Validated against `schema/module.schema.json` with
   `additionalProperties: false`, so an unknown field is an error rather than
   something silently ignored. The hyphenated-lowercase module name pattern, the
   port range, the systemd unit suffixes and the permitted shapes of
   `/etc/hardensamba/<name>/` and `/etc/samba/conf.d/<name>.conf` are all
   enforced here.
3. **No dependency on the aggregator.** A `requires.modules` entry named
   `hardensamba` is refused outright.
4. **Repository layout.** `README.md`, `MODULE.yaml` and a `tests/` directory
   must be present.
5. **Name consistency.** The manifest `name` must equal the directory name, and
   where `debian/control` exists, its `Source:` field must equal it too.
6. **Provenance.** Every `.py`, `.md`, `.txt`, `.yaml`, `.yml`, `.toml`,
   `.cfg`, `.sh` and `.ps1` file is scanned for markers of a forbidden origin.
   A file that discusses the rule rather than breaks it carries the marker
   `modulekit: allow-provenance-marker` and is skipped.

`modulekit lint <paths>` is a separate AST checker for the coding standard in
contract section 8. It counts classes and functions per file, measures function
length excluding blank lines, comments and the docstring, computes block nesting
depth (treating `elif` as the same level rather than a new one), measures line
length, and verifies that a `#` comment block sits immediately above every `def`
and `class`, above any decorator.

`modulekit manifest` prints the JSON Schema, so a maintainer can read every
field and its constraints without opening the repository.

Nothing here runs at deployment time. The contract is a specification plus a
build-time validator, and a module that depends on `modulekit` at runtime has
misunderstood it.

## Why it exists

The alternative that projects usually reach for is a shared runtime library: one
`hardensamba-common` package that every module imports for its configuration
loading, its logging and its service conventions. That creates exactly the
coupling this architecture is trying to avoid. Every module would then depend on
HardenSamba, the aggregator could no longer be assembled from independently
useful parts, and nobody could adopt a single module on an existing Debian Samba
domain without pulling in the whole platform.

The other alternative is a written convention with no enforcement, which is what
most multi-repository projects have. It works for about six months. Then one
module writes to `/etc/samba/smb.conf` because it was quicker, another binds a
port a sibling already claimed, and a third grows a soft dependency on the ISO
that only shows up when somebody tries to install it on plain Debian. None of
those failures appears in a code review of a single repository, because each one
is locally reasonable. They appear at deployment, on somebody else's machine.

So the agreement is a machine-checked file rather than a paragraph in a wiki.
The rule that carries most of the weight:

> A module may depend on a running Samba AD domain. It may depend on another
> module, provided the dependency is declared. It must never depend on
> HardenSamba.

HardenSamba depends on modules. The reverse is forbidden, and `modulekit`
rejects it.

## Requirements

Taken from [`MODULE.yaml`](MODULE.yaml), which is authoritative, and from
[`pyproject.toml`](pyproject.toml).

| | |
|---|---|
| Operating system | Debian, or anything with a current Python. The checks are pure Python and read files. |
| Python | 3.11 or later (`requires-python = ">=3.11"`, contract 7.1). |
| Samba AD domain | Not required. `requires.samba_ad_domain: false`. |
| Module dependencies | None declared. This module sits at the root of the dependency graph. |
| Debian packages | `python3-yaml`, `python3-jsonschema`. |

`python3-yaml` parses `MODULE.yaml`; `python3-jsonschema` validates it against
the Draft 2020-12 schema. Both must come from Debian stable rather than `pip`,
per contract 7.2. There are no other runtime dependencies.

**Where it installs.** `installs_on: [domain-controller, member-server,
workstation]`. In practice it runs on a developer workstation. It is a
build-time tool, and no pipeline in the organisation runs it today, for the
reason given in [From CI, without installing](#from-ci-without-installing). It
is deliberately installable anywhere so that an operator can inspect a manifest
on the machine it describes.

## Installation

### From the package archive

Not live yet. There is no `debian/` directory in this repository, so no `.deb`
is built and nothing is published to the ecosystem APT repository. When that
lands, the command will be:

```bash
sudo apt install hardensamba-modulekit
```

Until then, use the source path below.

### From source, today

```bash
sudo apt install python3-yaml python3-jsonschema git
git clone https://github.com/HardenSamba/hardensamba-modulekit.git
cd hardensamba-modulekit
PYTHONPATH=src python3 -m modulekit.cli validate /path/to/your/module
```

The package lives under `src/`, not at the repository root, so `PYTHONPATH=src`
is required. Without it the command fails with
`No module named 'modulekit'`.

For the `modulekit` command name on `PATH`, install the checkout into a virtual
environment. Debian 12 and later refuse `pip install --user` against the system
interpreter (PEP 668, externally-managed-environment), and contract 7.2 forbids
`pip` at install time for a packaged module, so this is a development
convenience rather than the supported installation route:

```bash
sudo apt install python3-venv
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/modulekit validate /path/to/your/module
```

One caveat worth knowing before you choose. The validator resolves the schema
relative to the package directory, two levels up, which is the repository root
in a checkout:

```python
SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schema" / "module.schema.json"
```

`schema/` is not declared as package data in `pyproject.toml`, so a plain
non-editable wheel install will not find it. Use a checkout, an editable
install, or `PYTHONPATH`, and keep the tree intact.

### From CI, without installing

No module does this today. The `contract` job that ran these commands has been
removed from every workflow in the organisation, because the clone below is
anonymous and this repository is private: a workflow's `GITHUB_TOKEN` is scoped
to the repository it runs in, so the clone had no credentials, and the job died
on it with `could not read Username for 'https://github.com'` before it
validated or linted anything.

The commands themselves are still correct, and are kept here for whoever
restores the job with a credential that can read a private repository: a deploy
key, a fine-grained token, or a GitHub App installation token, given to the
clone rather than assumed. Clone into a temporary directory and point
`PYTHONPATH` at `src/`:

```bash
git clone --depth 1 https://github.com/HardenSamba/hardensamba-modulekit /tmp/mk
PYTHONPATH=/tmp/mk/src python3 -m modulekit.cli validate .
PYTHONPATH=/tmp/mk/src python3 -m modulekit.cli lint src tests
```

## Usage

Three subcommands: `validate`, `lint` and `manifest`. The first two exit
non-zero on failure, which is what makes them usable from a script. Nothing
acts on that exit status automatically today: no workflow in the organisation
runs either command, so a violation surfaces only when somebody, or a Claude
agent on somebody's machine, runs the check.

| Exit | Meaning |
|---|---|
| 0 | The checks ran and found nothing to report. |
| 1 | The checks ran and the subject broke a rule. |
| 2 | There was nothing to check: a path that is not there, or a tree carrying no `MODULE.yaml`. |

Status 2 exists so that a pass cannot be earned by inspecting nothing.
`modulekit lint src` in a repository with no `src/` used to print
`0 violation(s) across 0 file(s)` and exit 0, and four repositories in the
organisation held a gate obtained that way.

The examples below assume the `modulekit` command is on `PATH`. From a plain
checkout it is not; use `PYTHONPATH=src python3 -m modulekit.cli` in its place,
as in [From CI, without installing](#from-ci-without-installing).

### validate

Checks a module directory against the contract. The path argument is optional
and defaults to the current directory.

```bash
$ modulekit validate .
PASS  hardensamba-modulekit 1.0.0 complies with contract 1.0
```

A failing module gets one line per violation, and exit status 1:

```bash
$ modulekit validate ../samba-demo
FAIL  2 contract violation(s)
  - a module must never depend on hardensamba (contract 1.4)
  - missing required file: README.md
```

Schema violations are reported with the path into the manifest, so a bad
dependency strength reads as `requires.modules.0.strength: ...` and points at
the exact element rather than at the file.

A tree carrying no `MODULE.yaml` is not a module, which is a different answer
from a module that fails the contract, and carries exit status 2:

```bash
$ modulekit validate docs
NOT A MODULE  no MODULE.yaml at the root of docs, so nothing was validated

$ modulekit validate nowhere
NOT A MODULE  nowhere is not a directory, so nothing was validated
```

That distinction matters for the trees in this organisation that are not
modules and are not meant to be. A laboratory or an upstream import should not
produce a `FAIL` that every reviewer then explains away by hand.

### lint

Checks Python sources against the coding standard in contract section 8. The
path list is optional and defaults to `src`. Header comments are always required
when the checker is invoked through `modulekit lint`.

```bash
$ modulekit lint src

0 violation(s) across 12 file(s).
```

Violations carry the file, the line and the rule that was broken:

```bash
$ modulekit lint src tests
tests/test_cli.py:1: 7 functions (max 5)
tests/test_contract.py:1: 9 functions (max 5)

2 violation(s) across 14 file(s).
```

```bash
$ modulekit lint badsrc
badsrc/thing.py:1: load() nesting 3 (max 2)
badsrc/thing.py:1: missing '#' header block before def/class

2 violation(s) across 1 file(s).
```

A path that is not there fails the run rather than passing it, so a typo in a
CI invocation cannot be read as a clean result:

```bash
$ modulekit lint src            # run in a repository that has no src/
src: no such file or directory

NOT CHECKED: 1 of the given path(s) do not exist. Inspected 0 file(s), found 0 violation(s).
```

A directory that is there and holds no Python is a different situation, and
says so rather than printing a count that reads as a pass:

```bash
$ python3 -m modulekit.norms tests --require-headers --max-functions 50 --max-classes 5

NOT CHECKED: inspected 0 files, so nothing was checked.
```

Both forms print `NOT CHECKED` because the sentence a reviewer pastes into a
pull request is the thing that has to be unambiguous. The first exits 2, the
second exits 0: an empty directory is a plausible early state for a module,
while a path that is not there is a mistake in the invocation.

The checker is also reachable directly, which is the form to use when you need
the flags:

```bash
python3 -m modulekit.norms src tests --require-headers --exclude vendor/
```

| Flag | Default | Meaning |
|---|---|---|
| `--max-classes` | 1 | Classes per file (8.1) |
| `--max-functions` | 5 | Functions per file (8.1) |
| `--max-func-lines` | 20 | Body lines per function, blanks and comments excluded (8.2) |
| `--max-nesting` | 2 | Block nesting depth (8.3) |
| `--max-line` | 100 | Line length (8.4) |
| `--require-headers` | off here, always on via `modulekit lint` | Header comment above every `def` and `class` (8.6) |
| `--exclude` | none | Path fragment to skip, repeatable. For vendored code (8.9) |

Vendored third-party code is exempt from the standard, but contract 8.9 requires
it to be named in `--exclude` rather than silently skipped, so that the
exemption is visible in the command line.

### manifest

Prints the JSON Schema for `MODULE.yaml` to standard output. That schema is the
authoritative description of every field.

```bash
$ modulekit manifest
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://github.com/HardenSamba/hardensamba-modulekit/schema/module.schema.json",
  "title": "HardenSamba module manifest",
  ...
```

Pipe it through `jq` to answer a specific question:

```bash
modulekit manifest | jq -r '.required[]'
modulekit manifest | jq '.properties.writes.properties | keys'
```

[`MODULE.yaml.example`](MODULE.yaml.example) carries the same information as a
fully commented worked example, and is usually the faster starting point when
writing a new manifest.

### Planned

Not implemented. Listed so that nobody plans around it:

```bash
modulekit ports         # planned: list every claimed port and its owning module
```

The port registry is a roadmap item. Its purpose is to make a second module
claiming an already-registered port fail validation, rather than fail at
deployment.

## Configuration

`modulekit` has no configuration file. Its `MODULE.yaml` declares `writes: {}`,
meaning it writes nothing outside its own package directory, which is
deliberate for a tool whose whole job is to police what other modules write.
Behaviour comes from the command line: the paths you pass and the limit flags
listed above.

What this module does configure is where *other* modules are allowed to put
their configuration. The schema constrains two paths, and those two patterns are
enforced rather than advisory. The example below is another module's `writes`
block, not this one's:

```yaml
writes:
  # Contract 3.3: the module owns this directory and writes nowhere else.
  # Schema pattern: ^/etc/hardensamba/[a-z0-9-]+/?$
  config_dir: /etc/hardensamba/samba-adws/

  # Contract 3.2: Samba settings go in a fragment, never in smb.conf itself,
  # which samba-dc-role owns.
  # Schema pattern: ^/etc/samba/conf[.]d/[a-z0-9-]+[.]conf$
  smb_conf_fragment: /etc/samba/conf.d/samba-adws.conf

  # Everything else touched outside the package directory. Anything not
  # declared here must not be written (contract 2.3).
  paths: []
  firewall_rules:
    - allow tcp/9389 from domain clients
  dns_records: []
  service_accounts: []
  directory_objects: []
```

Only `config_dir` and `smb_conf_fragment` carry a pattern. The remaining keys
are lists of free-form strings: the schema records what a module declares, and
rejects a key it does not recognise, but it cannot tell whether the strings are
sane. Reviewing them is still a human job.

Configuration files a module ships must be marked as Debian conffiles, so that
administrator edits survive an upgrade (contract 3.4).

## How it fits the ecosystem

This module sits at the root of the dependency graph. It declares no module
dependencies, and it must not acquire any, because everything else validates
itself against it.

**What depends on it.** `hardensamba-roles` declares it explicitly
(`strength: depends`, reason: it reads the module manifest format). Every other
module depends on it at build time rather than in its manifest, and that
dependency is now an entirely local one. The workflow of each repository used to
clone this one and run `modulekit validate .` before anything else; that job has
been removed, and nothing replaced it. What still invokes `modulekit validate`
and `modulekit lint` is the `check-standard` skill and the Claude agents shipped
into each module, which call the tool rather than restating the rules, so that
the rules cannot drift between repositories.

**What it depends on.** Nothing in the ecosystem. Two Debian Python packages,
and that is all.

**What stays out of scope, because another module owns it.**

| Concern | Owner |
|---|---|
| `/etc/samba/smb.conf` and the fragment directory mechanism | `samba-dc-role` |
| Installing, enabling and diagnosing roles on a machine | `hardensamba-roles` |
| Publishing packages to the ecosystem APT repository | `hardensamba-apt` |
| Building the ISO image | `hardensamba` |
| Cross-module behaviour once several are installed together | `interop-test-suite` |
| Security hardening baselines | `hardening-profiles` |

The service modules validated by this contract include `samba-dc-role`,
`samba-adcs`, `samba-gpo-engine`, `samba-sysvol-replication`,
`samba-domain-health`, `samba-domain-backup`, `samba-powershell` and
`ad-migration-toolkit`; the client-side ones include `linux-domain-join` and
`gpo-agent-linux`. `modulekit` knows nothing about any of them beyond their
manifests, and that is the design.

## Development

```bash
git clone https://github.com/HardenSamba/hardensamba-modulekit.git
cd hardensamba-modulekit
sudo apt install python3-yaml python3-jsonschema python3-pytest mypy
```

`pytest` and `mypy` are not declared as a `pyproject.toml` extra. Every command
below needs `PYTHONPATH=src`, because the package is under `src/` and is not
installed; the `.venv` route in [Installation](#from-source-today) removes that
prefix if you prefer.

Run the tests and the checks:

```bash
PYTHONPATH=src python3 -m pytest tests -q                 # 9 passed
PYTHONPATH=src python3 -m modulekit.cli validate .        # PASS
PYTHONPATH=src python3 -m modulekit.cli lint src          # 0 violations
PYTHONPATH=src python3 -m modulekit.cli lint src tests    # 1 violation, see below
mypy --strict src                                         # clean
```

One of those does not come out clean today, and it is left visible rather than
suppressed.

`modulekit lint src tests` reports one violation on its own test file:
`tests/test_contract.py` holds nine test functions against a limit of five.
Contract 8.10 exempts test files from the per-file class and function counts of
8.1, so the violation is a gap in the checker and not in the file: nothing in
`modulekit.norms` recognises a test file, and the exemption is applied by hand
today by passing `--max-functions 50 --max-classes 5` when the checker is
pointed at `tests/`. Teaching it 8.10 is open work.

`mypy --strict src` passes, against contract 7.4 and 8.5:

```text
Success: no issues found in 12 source files
```

It reported five errors until commit 90672e1, all from reading `lineno`, `body`
and `end_lineno` off a bare `ast.AST`, which typeshed does not declare them on.
`types-PyYAML` and `types-jsonschema` are still not installed, and are still not
needed: `pyproject.toml` marks `yaml` and `jsonschema` `ignore_missing_imports`,
so mypy neither checks those two imports nor complains about them.

### Layout

| Path | Contents |
|---|---|
| `CONTRACT.md` | The normative contract. The reason this repository exists. |
| `schema/` | `module.schema.json`, the machine-readable manifest definition. |
| `src/modulekit/` | The CLI, the manifest loader and the non-schema contract checks. |
| `src/modulekit/norms/` | The AST coding-standard checker, one rule family per file. |
| `src/modulekit/writes.py` | Contract 3.1 to 3.3: the ground a module may declare. See [docs/writes.md](docs/writes.md). |
| `tests/` | Pytest suite. Runs on plain Debian, needs no domain. |
| `.github/workflows/` | `module-ci.yml`, the reusable workflow modules call; `ci.yml`, this repository's call of it. |
| `docs/` | English documentation. `ci.md` today. |
| `MODULE.yaml` | This module's own manifest. It validates itself. |
| `MODULE.yaml.example` | Fully commented example manifest to copy. |

Contract 13 also lists `debian/` and `install.sh`. Neither is in this
repository. The packaging convention and the licensing policy are due in
`docs/`, which now exists and holds `ci.md`.

`src/modulekit/norms/` is split by rule family rather than by convenience:
`sizing.py` counts and measures, `nesting.py` computes depth, `headers.py`
checks the comment block, `kinds.py` holds the AST node tuples, `report.py`
assembles the violations for one file, and `cli.py` handles arguments. The split
is itself a consequence of the five-function limit, which is a fair
demonstration of what the rule does to a codebase.

### Claude agents

This repository does not currently carry a `.claude/` directory. The agents live
in the modules being validated, and all four artefacts point back here rather
than restating the rules:

| Agent | Purpose |
|---|---|
| `code-style-auditor` | Audits a diff against contract section 8. Runs `modulekit lint`, then looks for what the checker cannot see: `Any` used to silence `mypy`, header comments that only restate the signature, inline comments inside a body, mutable global state, naming. Read-only. |
| `test-runner` | Runs the test ladder (`modulekit validate`, then types and unit tests, then the package build, then live checks only on request) and reports regressions against the last known good run. |
| `doc-sync-auditor` | Decides which changes in a diff are behavioural, and whether the matching documentation and `MODULE.yaml` were updated in the same change. Read-only. |
| `check-standard` (skill) | Runs both checks, with the `PYTHONPATH` fallback for when `modulekit` is not installed. |

Adding the same set to this repository is open work.

## Contributing

The coding standard is [section 8 of the contract](CONTRACT.md#8-coding-standard)
at <https://github.com/HardenSamba/hardensamba-modulekit>. It is checked by
`modulekit lint`, which reports a violation and exits non-zero rather than
filing a comment. No workflow runs it, here or in any other module, so that
check happens on your machine before the pull request rather than on it. The
standard is not a style preference, and it is not renegotiated per pull request.

Three rules surprise people, so they are worth stating up front:

- **A comment block above every function and every class** (8.6), one to three
  lines, immediately above the `def` or `class` and above any decorator, saying
  what it does rather than how. And no other inline comment inside the body: the
  names and the types are expected to carry the detail.
- **Twenty lines per function** (8.2), blank lines, comments and the docstring
  excluded, with two levels of nesting at most (8.3).
- **Five functions and one class per file** (8.1). A file that needs a sixth
  function is doing more than one thing, and the moment the sixth is added is
  the cheapest moment to say what the file is for.

Complete typing, with `mypy --strict` passing (8.5). This repository does not
meet that rule yet, with five open errors listed in
[Development](#development); a change must not add to them. No `import *`, no
bare `except:`, no mutable default argument (8.8). Vendored code is exempt but
must be named in `--exclude` (8.9).

Everything is in English: code, identifiers, comments, documentation, commit
messages and issues (contract section 9). Contributions must be grounded in
published specifications, and must not derive from obscure sources (contract
section 10). The provenance check in `modulekit validate` enforces the visible
part of that rule.

Before opening a pull request:

```bash
PYTHONPATH=src python3 -m pytest tests -q \
  && PYTHONPATH=src python3 -m modulekit.cli validate . \
  && PYTHONPATH=src python3 -m modulekit.cli lint src
mypy --strict src
```

The first three must pass. `mypy --strict src` is run separately because it does
not pass today; compare its output against the five errors listed in
[Development](#development) and make sure your change adds none.

A change to `CONTRACT.md` that alters what modules must do is a major version
change under contract 11.1, because it is a change to the interface between
modules. Say so in the pull request.

## Licence

Not settled. There is no `LICENSE` file in this repository, and `MODULE.yaml`
carries no `upstream` block, because this is a greenfield module rather than a
fork of anything.

Deciding the policy is a tracked item: which licence a new module takes by
default, how a copyleft module such as `gpo-agent-linux` (GPL-3.0, inherited
from its upstream) is kept from contaminating modules that are not, and what the
ISO must publish when it is distributed. The answer is due in
`docs/licensing.md`. Until it lands, treat the licensing of this repository as
undetermined rather than assuming a permissive default.

<!-- modulekit: allow-provenance-marker -->
