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
| Windows | the idmap reference (samba-idmap-sync's `reference`) | `smb` | the holder |
| Windows | any other Samba DC | `rsync` | the idmap reference |
| any, with no idmap reference known | any other Samba DC | `smb` | the holder |

`rsync` copies POSIX identifiers as they are, so it is only ever used from the
idmap reference, whose identifiers every controller follows. `smb` reads the
NT descriptors and writes them through Samba's VFS layer, so it needs no
agreement on identifiers. [docs/design.md](docs/design.md) explains every case
and the guards that keep a broken source from emptying SYSVOL.

This module's settings, `method`, `ssh port` and `exclude`, are in its own
configuration file, `/etc/hardensamba/samba-sysvol-pull/samba-sysvol-pull.conf`,
which every pass reads; Samba never reads it
([docs/design.md](docs/design.md), section 7). Up to 0.1.1 they were options of
`smb.conf`, as `sysvol pull:method` and so on, which are no longer read
([docs/deployment.md](docs/deployment.md), section 11).

samba-idmap-sync's settings, `reference`, `reference priority` and `ssh port`,
are in its own configuration file,
`/etc/hardensamba/samba-idmap-sync/samba-idmap-sync.conf`; samba-idmap-sync 0.3
still read them from `smb.conf`, as `idmap sync:reference` and so on. This
module never reads them itself: `samba-idmap-sync role` gives it the reference
and the port. rsync reaches the other controllers' sshd on this module's
`ssh port`, else on samba-idmap-sync's, since both modules reach the same sshd.

## Installation

**From the APT archive.** Every release is published in a signed APT archive,
served from the `apt/` folder of the `gh-pages` branch through GitHub Pages, for
Debian 13 (`trixie`), from version 0.1.0. The key that signs the archive has
this fingerprint, and expires on 18 December 2031:

```text
891FBB474EB13BDC7A70FEE631A7864558F010CC
```

apt checks the signature's date against the controller's clock: on a controller
whose clock runs behind, `apt update` refuses a release signed in the last
minutes ("created after the --not-after date") until the clock is right. A
domain controller's clock must be right for Kerberos anyway.

On every Samba domain controller, as root, fetch the key and print its
fingerprint:

```sh
apt install ca-certificates curl gpg
curl -fsSLo /tmp/hardensamba-samba-sysvol-pull.gpg https://hardensamba.github.io/Harden-Box-For-Samba-AD-Sysvol-Replication/apt/hardensamba-samba-sysvol-pull.gpg
gpg --show-keys --with-colons /tmp/hardensamba-samba-sysvol-pull.gpg | awk -F: '/^fpr:/ { print $10; exit }'
```

Go on only if it prints the fingerprint above; otherwise delete the file and
install nothing from the archive. Then install the key, declare the archive in a
file of `/etc/apt/sources.list.d`, and install the package:

```sh
install -m 0644 /tmp/hardensamba-samba-sysvol-pull.gpg /usr/share/keyrings/hardensamba-samba-sysvol-pull.gpg
echo "deb [signed-by=/usr/share/keyrings/hardensamba-samba-sysvol-pull.gpg] https://hardensamba.github.io/Harden-Box-For-Samba-AD-Sysvol-Replication/apt trixie main" \
  > /etc/apt/sources.list.d/samba-sysvol-pull.list
apt update
apt install samba-sysvol-pull
```

From then on, `apt update && apt upgrade` brings each new release. The archive
of samba-idmap-sync, which this module recommends, is declared the same way
(its [README](https://github.com/HardenSamba/Harden-Box-For-Samba-AD-idmap-sync#installation)).

**From a release's `.deb`**, on every Samba domain controller:

```sh
apt install ./samba-sysvol-pull_0.2.0_all.deb
```

The units are installed disabled. [docs/deployment.md](docs/deployment.md) is
the full deployment method: prerequisites, order, trust between controllers,
first pass, enabling, upgrades, rollback and removal.

Without the package, `install.sh` installs the same files by hand.

## Status

Version 0.2.0. It moves the settings to the module's own file, and changes what
the SMB method deletes. The rsync method copies SYSVOL as in 0.1.1, which the
maintainer tested on a lab domain whose PDC emulator holder runs Samba: on
another controller, each pass aligned `idmap.ldb` with samba-idmap-sync 0.4,
then copied SYSVOL from the holder with rsync over the SSH relay, a new policy
included. CI tests the configuration file, the source selection, the SMB mirror
against an in-memory holder, the reading of `samba-idmap-sync role`, the port
selection, the rsync command lines, the relay, and the package's installation,
reinstallation and purge, its upgrade notice, and its installation from a signed
APT archive.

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
