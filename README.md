# hardensamba-modulekit

> The inter-module contract for the HardenSamba ecosystem, and the tool that enforces it.

## What this is

HardenSamba is not a monolith. It is a set of independent modules, each of which
must install and run on **any** Debian system with a Samba Active Directory
domain — not only on a HardenSamba ISO.

That freedom only works if every module agrees on how it declares itself and
where it is allowed to write. This repository holds that agreement
([CONTRACT.md](CONTRACT.md)) and the `modulekit` command that verifies a module
complies with it.

Think of it as `lintian` for this ecosystem.

## Why a contract rather than a shared library

A shared runtime library would create exactly the coupling the architecture
avoids: every module would then depend on HardenSamba. The contract is therefore
a **specification plus a build-time validator**. Nothing in it is required at
runtime.

## Usage

```bash
modulekit validate .            # check a module against the contract
modulekit manifest --explain    # describe every manifest field
modulekit ports                 # show the ecosystem port registry
```

A failing `modulekit validate` should fail the module's CI.

## The one rule that matters

> A module may depend on a running Samba AD domain. It may depend on another
> module, provided the dependency is declared. It must **never** depend on
> HardenSamba.

HardenSamba depends on modules. The reverse is forbidden, and `modulekit`
rejects it.

## Repository layout

| Path | Contents |
|---|---|
| `CONTRACT.md` | The normative contract |
| `schema/module.schema.json` | JSON Schema for `MODULE.yaml` |
| `MODULE.yaml.example` | Fully commented example manifest |
| `src/modulekit/` | The validator |
| `docs/` | Rationale and worked examples |
