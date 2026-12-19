# The HardenSamba module contract

Version 1.0 — normative.

Every module in the HardenSamba organisation MUST comply. Compliance is
machine-checked by `modulekit validate`.

The key words MUST, MUST NOT, SHOULD and MAY are to be interpreted as described
in RFC 2119.

---

## 1. Autonomy
Autonomy

**1.1** A module MUST install and run on a plain Debian system. Its test suite
MUST pass in CI on plain Debian, never on a HardenSamba image. A module whose
tests only pass on the ISO is not autonomous and will be rejected.

**1.2** A module MAY require a running Samba Active Directory domain.

**1.3** A module MAY depend on another module, provided the dependency is
declared in `MODULE.yaml` and in Debian packaging metadata.

**1.4** A module MUST NOT depend on `hardensamba`, directly or transitively.
The ISO depends on modules; the reverse is forbidden.

**1.5** Each repository delivers exactly one identifiable tool. A repository
that cannot be described in a single sentence is mis-scoped, and so is one that
contains only glue.

---

## 2. The manifest
The manifest

**2.1** Every module MUST carry a `MODULE.yaml` at its repository root,
conforming to `schema/module.schema.json`.

**2.2** The manifest declares everything the module touches outside its own
package directory: ports, systemd units, `smb.conf` fragments, DNS records,
service accounts, firewall rules and directory objects.

**2.3** Anything not declared MUST NOT be written. A module that writes to an
undeclared location fails validation. This is the rule that stops two modules
silently destroying each other's configuration.

---

## 3. Configuration ownership
Configuration ownership

**3.1** `samba-dc-role` owns `/etc/samba/smb.conf`. No other module may edit it,
except as listed below. An exception is the owner's decision, names one module
and what it may write, and is checked by `modulekit validate`.

| Module | What it may write | Decided |
|---|---|---|
| `samba-idmap-sync` | Its own `idmap sync:*` parametric options, added to `[global]` when absent; it never changes or removes a value already set | 2026-12-19 |

**3.2** Modules needing Samba settings MUST ship a fragment in
`/etc/samba/conf.d/<module-name>.conf` and declare it in the manifest. The main
configuration includes that directory.

**3.3** A module owns `/etc/hardensamba/<module-name>/` for its own
configuration and MUST NOT write outside it, except through declared fragments.

**3.4** Configuration files MUST be marked as Debian conffiles so administrator
edits survive upgrades.

---

## 4. Services
Services

**4.1** systemd units MUST be named `<module-name>.service`, or
`<module-name>-<function>.service` when a module ships several.

**4.2** Units MUST NOT be enabled by default on install. Enablement is an
explicit administrator action, or the job of `hardensamba-roles`.

**4.3** Every long-running service MUST expose a health endpoint or a
`systemctl status` exit state that reflects real health, not merely
"process alive".

---

## 5. The process model
The process model

**5.1** `python3-samba` is **not thread-safe**. Any module holding Samba
directory handles MUST use a multi-process model, never threads.

**5.2** A `SamDB` handle MUST NOT be opened at module import time. It MUST be
opened lazily, inside the process that uses it.

**5.3** Modules MUST NOT assume shared in-memory state between requests. Where
state must persist across requests, it MUST be externalised, and the module MUST
document the consequence for load-balanced deployments.

---

## 6. Directory schema
Directory schema

**6.1** A module MUST NOT invent Active Directory attributes, classes or OIDs.
A Windows domain controller refuses to replicate with a partner whose schema
diverges, and schema damage is irreversible.

**6.2** Modules MUST reuse the standard AD schema and the containers Windows
already uses.

**6.3** Where a schema extension is genuinely unavoidable, it MUST use a
registered OID arc, be documented in the manifest, and be reviewed before merge.

---

## 7. Language and tooling
Language and tooling

**7.1** Python 3.11 or later. Modules SHOULD target the version in Debian
stable.

**7.2** Runtime dependencies MUST be available as Debian packages in stable.
`pip` MUST NOT be invoked at install or run time.

**7.3** Packaging uses `dh-python` with `pybuild`, producing one or more `.deb`.

**7.4** Type checking with `mypy --strict`. Tests with `pytest`.

**7.5** Where Python cannot be used, the exception MUST be recorded in the
manifest with a justification. Three exceptions are recognised today:
PowerShell cmdlet surfaces, browser front-ends, and Windows-side test scripts.

**7.6** Web front-ends use **Vue**. Web back-ends use **FastAPI**.

---

## 8. Coding standard
Coding standard

Enforced by `modulekit lint`, which fails a build rather than filing a comment.

**8.1** One class maximum and five functions maximum per file. A file that needs
more is doing more than one thing.

**8.2** A function is twenty lines or fewer, blank lines excluded.

**8.3** Nesting is two levels deep at most. A third level means the function
should be split.

**8.4** Lines are one hundred characters or fewer.

**8.5** Complete typing. Every parameter, every return value and every
non-trivial variable is annotated. `mypy --strict` passes.

**8.6** Every class and every function is preceded by a comment block of one to
three lines saying what it does, placed immediately above the `def` or `class`
and above any decorator. It describes the role, not the mechanism. No other
inline comment inside the body: the names and the types carry the detail. A
module docstring is one line, and optional.

**8.7** No mutable global state. Constants are UPPER_CASE. Names follow
snake_case, PascalCase and UPPER_CASE by kind.

**8.8** No `import *`, no bare `except:`, no mutable default argument.

**8.9** Vendored third-party code is exempt and must be listed in the exclusion
argument passed to the linter, never silently skipped.

**8.10** Test files are exempt from the per-file class and function counts of
8.1: a test file is a list of small independent functions, and capping them at
five would push tests into fewer, larger and less readable cases. Every other
rule, including the header comment, the twenty line limit, the nesting limit and
the line length, applies to tests unchanged.

### Why these limits

They are unusual, and deliberately so. A twenty-line function with two levels
of nesting can be held in the head at once. The five-function limit forces the
question "what is this file for" at the moment a sixth is added, which is the
cheapest moment to answer it. The header comment exists because the reader of
a directory service module is often not its author, and often reading it during
an incident.

---

## 9. Language of the source
Language of the source

**9.1** All code, identifiers, comments, documentation, commit messages and
issues MUST be in English.

---

## 10. Provenance
Provenance

**10.1** Protocol work MUST be grounded in published specifications: Microsoft
Open Specifications, RFCs and W3C recommendations.

**10.2** Where a specification is silent, observed client behaviour MAY be used,
and the resulting conclusion MUST be labelled as an observation rather than a
normative requirement.

**10.3** Contributions MUST NOT derive from disassembled or otherwise obscure
sources. Identifiers MUST NOT mirror the internal naming of any proprietary
implementation.

---

## 11. Versioning and release
Versioning and release

**11.1** Semantic versioning. The major version changes when the manifest
contract with other modules changes.

**11.2** Every release MUST state the minimum Samba version it supports and the
Active Directory functional level it targets.

**11.3** Packages are published to the ecosystem APT repository. A module MUST
remain installable from that repository without the ISO.

---

## 12. Naming
Naming

**12.1** Repository names are lowercase, words separated by hyphens:
`samba-dc-role`, `gpo-agent-linux`. No capitals, no camel case, no underscores.
The sole exception is `.github`, whose name is imposed by GitHub.

**12.2** The repository name is the module name, and the module name is the
Debian source package name. Choosing a repository name is therefore choosing a
package name.

**12.3** Modules that provide an Active Directory service are prefixed
`samba-`. Modules that belong to the platform itself are prefixed
`hardensamba-`. Modules that run on client machines carry no prefix.

---

## 13. Repository layout
Repository layout

```text
debian/                 packaging - the reference installation method
install.sh              manual installation on any Debian or Ubuntu
MODULE.yaml             the manifest
src/
tests/                  runnable without the rest of the ecosystem
docs/                   English
.github/workflows/      CI on plain Debian
README.md               states "Requires: a running Samba AD DC"
```

**13.1** The README MUST state dependencies in terms of what is required, never
in terms of HardenSamba.

<!-- modulekit: allow-provenance-marker -->
