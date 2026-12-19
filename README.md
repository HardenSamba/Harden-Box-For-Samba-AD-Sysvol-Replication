# samba-sysvol-pull

> Copies SYSVOL to every Samba domain controller with its NT and POSIX
> permissions, from the PDC emulator holder, whether it runs Samba or Windows
> Server.

**Requires: a running Samba Active Directory domain controller, Samba 4.22 or
later, on Debian 13. Recommends samba-idmap-sync 0.3 or later on every Samba
domain controller.**

Samba has no DFS-R: the Group Policy files and logon scripts in
`/var/lib/samba/sysvol` are not replicated between domain controllers. This
module copies them one way, from the holder of the PDC emulator role, where GPMC
edits policies, to every other Samba domain controller. It keeps the NT security
descriptor of every file and folder, and the POSIX side Samba derives from it.

## How it works

Every Samba controller runs the same pass every 5 minutes. It reads the PDC
emulator holder from its local directory, asks `samba-idmap-sync role` which
Samba controller is the idmap reference, and chooses where to read SYSVOL:

| PDC emulator holder | This controller | Method | Source |
|---|---|---|---|
| this controller | — | none | it is the source |
| Samba, idmap reference (the default) | any other Samba DC | `rsync` | the holder |
| Windows | the idmap reference (`idmap sync:reference`) | `smb` | the holder |
| Windows | any other Samba DC | `rsync` | the idmap reference |
| any, with no idmap reference known | any other Samba DC | `smb` | the holder |

`rsync` copies POSIX identifiers as they are, so it is only ever used from the
idmap reference, whose identifiers every controller follows. `smb` reads the
NT descriptors and writes them through Samba's VFS layer, so it needs no
agreement on identifiers. [docs/design.md](docs/design.md) explains every case
and the guards that keep a broken source from emptying SYSVOL.

## Installation

From the Debian package, on every Samba domain controller:

```sh
apt install ./samba-sysvol-pull_0.1.0_all.deb
```

The units are installed disabled. [docs/deployment.md](docs/deployment.md) is
the full deployment method: prerequisites, order, trust between controllers,
first pass, enabling, upgrades, rollback and removal.

Without the package, `install.sh` installs the same files by hand.

## Status

Version 0.1.0. Tested offline: the source selection, the SMB mirror against an
in-memory holder, the reading of `samba-idmap-sync role`, the rsync command
lines, the relay, and the package's installation, reinstallation and purge in
CI. **Not yet run against a live domain**: SMB and Kerberos against a Windows
holder, `setntacl` on real files, and the rsync daemon behind the SSH relay
remain to be checked in a lab.

## Development

```sh
python3 -m pytest
mypy src
```

The module follows the HardenSamba module contract: `MODULE.yaml` declares
everything it writes, and CI checks the contract and the coding standard with
modulekit.

## History

Until commit 38518f4, this repository held hardensamba-modulekit, the module
contract and its validator. They remain in the history at that commit, and this
module's CI runs the validator from there.

## Licence

Not chosen yet. Until a licence is published, all rights are reserved
(`debian/copyright`). The module imports Samba's Python bindings, which are
licensed GPL-3.0-or-later.
