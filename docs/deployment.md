# Deploying samba-sysvol-pull with the Debian package

This is the reference way to put samba-sysvol-pull into service on a domain:
one package, `samba-sysvol-pull_<version>_all.deb`, on every Samba domain
controller, and nothing on Windows controllers. The package changes nothing on
its own: every unit is installed disabled, and SYSVOL is only touched once you
run a pass or enable the timer.

The examples use version 0.1.0, the domain `example.lan`, and three Samba
controllers `dc1`, `dc2` and `dc3`. With a Windows PDC emulator holder, `dc1` is
the Samba controller named as idmap reference.

## 1. Prerequisites

On every Samba domain controller:

- [ ] Debian 13, Samba 4.22 or later, provisioned or joined as an AD DC.
- [ ] samba-idmap-sync 0.3 or later, installed, its trust set up and its service
      running: `samba-idmap-sync status` succeeds. Without it, the module still
      works, but every controller reads the holder over SMB.
- [ ] With a Windows PDC emulator holder: the same `idmap sync:reference` on
      every controller, naming a Samba controller, and
      `samba-idmap-sync role` printing it.
- [ ] sshd reachable from the other Samba controllers, on the port
      samba-idmap-sync uses.
- [ ] The controllers' DNS names resolve, and their clocks agree (Kerberos).
- [ ] A copy of SYSVOL, with its extended attributes and ACLs:

      ```sh
      tar --xattrs --xattrs-include='*' --acls -czf /root/sysvol-before.tgz -C /var/lib/samba sysvol
      ```

## 2. Get the package

### From the release

The release attaches the package and its checksum:

```sh
gh release download v0.1.0 --repo HardenSamba/Harden-Box-For-Samba-AD-Sysvol-Replication \
    --pattern 'samba-sysvol-pull_*_all.deb' --pattern SHA256SUMS
sha256sum -c SHA256SUMS
```

`sha256sum -c` must print `OK`; compare the sum with the one in the release
notes too. Then copy the package to every Samba controller:

```sh
for dc in dc1 dc2 dc3; do scp samba-sysvol-pull_0.1.0_all.deb root@$dc.example.lan:/root/; done
```

### From the source

On Debian 13, or in a `debian:stable` container, from a checkout of the
repository at the release tag:

```sh
apt install build-essential debhelper dh-python pybuild-plugin-pyproject python3-all python3-setuptools
dpkg-buildpackage -us -uc -b
```

The package is written to the parent folder. CI builds it the same way on every
change and checks it with `lintian`.

## 3. The order

| Phase | Where | What |
|---|---|---|
| 1 | every Samba DC | install the package |
| 2 | every Samba DC | exchange the SSH keys |
| 3 | every Samba DC | enable the serve socket |
| 4 | the source first | first pass by hand, checked |
| 5 | the other Samba DCs, one at a time | first pass by hand, checked |
| 6 | every Samba DC | enable the timer |

The source of phase 4 is the holder itself when it runs Samba (it has nothing to
pull: check its SYSVOL is the one you want copied), and the idmap reference when
the holder runs Windows. The other controllers refuse to copy a source that
holds no policy, so the reference must have pulled from the Windows holder
before they can follow it.

## 4. Install (phase 1)

On each Samba controller, as root:

```sh
apt install ./samba-sysvol-pull_0.1.0_all.deb
```

apt pulls in `python3-samba`, `rsync`, `openssh-client` and `openssh-server`.
The package:

- installs `/usr/sbin/samba-sysvol-pull`, its Python package, the man page
  (`man samba-sysvol-pull`) and four units, all disabled;
- creates the system account `samba-sysvol-pull`, whose home
  `/var/lib/samba-sysvol-pull-ssh` belongs to root;
- installs `/etc/hardensamba/samba-sysvol-pull/rsyncd.conf`, a conffile: edit
  `path` there if SYSVOL is not in `/var/lib/samba/sysvol`;
- creates this controller's key, `/etc/hardensamba/samba-sysvol-pull/id_ed25519`,
  and an empty `known_hosts`.

Check:

```sh
samba-sysvol-pull role
```

It prints the PDC emulator holder, the idmap reference and the method this
controller will use, for example on `dc2` with a Windows holder:

```text
PDC emulator holder: win1.example.lan (windows, Windows Server 2022 Standard)
idmap reference: dc1.example.lan (idmap sync:reference)
method: rsync from dc1.example.lan, from the idmap reference, which brings SYSVOL from the holder
local SYSVOL: /var/lib/samba/sysvol/example.lan
```

## 5. Trust between controllers (phase 2)

This only serves the rsync method, between Samba controllers. Any Samba
controller can become the holder or the reference, so every one trusts every
other.

1. **Collect the public keys.** On each controller:

   ```sh
   cat /etc/hardensamba/samba-sysvol-pull/id_ed25519.pub
   ```

2. **Authorise them.** On each controller, add every other controller's key to
   `/var/lib/samba-sysvol-pull-ssh/.ssh/authorized_keys`, one line each, with
   the forced command and `restrict`:

   ```text
   restrict,command="/usr/sbin/samba-sysvol-pull relay" ssh-ed25519 AAAA... samba-sysvol-pull@dc2.example.lan
   restrict,command="/usr/sbin/samba-sysvol-pull relay" ssh-ed25519 AAAA... samba-sysvol-pull@dc3.example.lan
   ```

   The file stays owned by root, mode 0644.

3. **Trust the host keys.** They are the same hosts, under the same names, as
   for samba-idmap-sync, whose fingerprints you already checked:

   ```sh
   install -m 0644 /etc/hardensamba/samba-idmap-sync/known_hosts /etc/hardensamba/samba-sysvol-pull/known_hosts
   ```

4. **sshd.** If it filters accounts (`AllowUsers`, `AllowGroups`), add
   `samba-sysvol-pull`, then `systemctl reload ssh`.

## 6. Serve socket (phase 3)

On every Samba controller:

```sh
systemctl enable --now samba-sysvol-pull-serve.socket
```

Test the whole chain from one controller to another, here from `dc2` to `dc1`:

```sh
ssh -F /dev/null -o BatchMode=yes -o IdentitiesOnly=yes \
    -o IdentityFile=/etc/hardensamba/samba-sysvol-pull/id_ed25519 \
    -o UserKnownHostsFile=/etc/hardensamba/samba-sysvol-pull/known_hosts \
    samba-sysvol-pull@dc1.example.lan </dev/null | head -1
```

It must print the rsync daemon's greeting, `@RSYNCD: ...`. `Permission denied`
points at `authorized_keys` or sshd; `Host key verification failed` at
`known_hosts`; `cannot reach /run/samba-sysvol-pull/serve.sock` at the socket on
`dc1`.

## 7. First passes (phases 4 and 5)

On the source first, then on each other controller, one at a time:

1. `samba-sysvol-pull role`: the method and source are the ones expected.
2. `samba-sysvol-pull run --dry-run`: what would change, changing nothing. Read
   the deletions with care.
3. `samba-sysvol-pull run`: the pass. Its log ends with a summary, or with the
   reason it failed; the exit status is 0 or 2.
4. `samba-sysvol-pull run` again. With the SMB method, the second pass must
   report `0 files copied, 0 folders created, 0 ACLs updated`. ACLs rewritten at
   every pass mean the stored descriptor differs slightly from the holder's:
   note the entries the log names.
5. Compare the descriptor of a policy folder:
   - here: `samba-tool ntacl get --as-sddl /var/lib/samba/sysvol/example.lan/Policies/{GUID}`
   - on a Windows holder: `(Get-Acl C:\Windows\SYSVOL\domain\Policies\{GUID}).Sddl`
6. `samba-tool ntacl sysvolcheck` succeeds.

## 8. Timer (phase 6)

On every Samba controller:

```sh
systemctl enable --now samba-sysvol-pull.timer
```

A pass starts 3 minutes after boot, then 5 minutes after each pass ends. On the
holder it does nothing.

## 9. Day to day

| Question | Command |
|---|---|
| When is the next pass? | `systemctl list-timers samba-sysvol-pull.timer` |
| Did the last pass succeed? | `systemctl status samba-sysvol-pull.service` |
| What did it do? | `journalctl -u samba-sysvol-pull.service --since today` |
| Where does this controller read? | `samba-sysvol-pull role` |
| Are the descriptors consistent? | `samba-tool ntacl sysvolcheck` |

To stop copying at once on one controller, without removing anything:

```sh
systemctl disable --now samba-sysvol-pull.timer
```

## 10. Changes in the domain

- **The PDC emulator role moves**: nothing to do. The next pass on every
  controller follows the new holder.
- **The idmap reference changes**: change `idmap sync:reference` as the
  samba-idmap-sync documentation says; the next pass follows.
- **A Samba controller is added**: install the package on it, add its key to
  every other controller's `authorized_keys` and every other key to its own,
  update every `known_hosts`, then follow phases 3 to 6 on it.
- **A Samba controller is removed**: purge the package on it, and remove its key
  from every other controller's `authorized_keys`.

## 11. Upgrade

One controller at a time, the source last:

```sh
apt install ./samba-sysvol-pull_0.1.1_all.deb
```

Before unpacking, the package stops the timer, the serve socket and a pass in
progress, and starts again the units that were running. An edited
`rsyncd.conf` is kept (dpkg asks when the new version changes it too), as are
the key, `known_hosts` and `authorized_keys`. Then `samba-sysvol-pull role` and
`journalctl -u samba-sysvol-pull.service` after the next pass.

## 12. Rollback

Install the previous package over the new one:

```sh
apt install --allow-downgrades ./samba-sysvol-pull_0.1.0_all.deb
```

SYSVOL itself is not changed by a downgrade. To go back to the SYSVOL saved in
the prerequisites, stop the timer first, then
`tar --xattrs --xattrs-include='*' --acls -xzf /root/sysvol-before.tgz -C /var/lib/samba`
and `samba-tool ntacl sysvolcheck`.

## 13. Removal

```sh
apt remove samba-sysvol-pull
```

stops and removes the command and the units, and keeps the key and the trust.

```sh
apt purge samba-sysvol-pull
```

also removes the key, `known_hosts`, `rsyncd.conf` and the SSH account's home.
The account itself is kept, as Debian keeps system accounts. SYSVOL is left as
it is.

## 14. Releasing a version (maintainers)

1. Set the version in `pyproject.toml`, `MODULE.yaml` and the header of
   `debian/samba-sysvol-pull.8`, add a `debian/changelog` entry, and write the
   release notes in `docs/releases/<version>.md`. They must state the minimum
   Samba version and the functional level (contract 11.2).
2. Merge to `main`. CI checks the contract, the types and the tests, builds the
   package, runs `lintian`, then installs, reinstalls and purges the package.
3. Tag the merge commit and push the tag:

   ```sh
   git tag -a v0.1.0 -m "samba-sysvol-pull 0.1.0" && git push origin v0.1.0
   ```

   CI runs every check again on the tag. When they pass, its `release` job:
   - checks that the tag names the version in `debian/changelog`;
   - creates the GitHub release with the package it built and tested, and with
     `SHA256SUMS`, the checksum also appearing in the notes.

No one builds the released bytes by hand.

Publishing to a signed APT archive (contract 11.3), as samba-idmap-sync does
from its `release` workflow, is not set up yet for this module.
