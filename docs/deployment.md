# Deploying samba-sysvol-pull with the Debian package

This is the reference way to put samba-sysvol-pull into service on a domain:
one package, `samba-sysvol-pull_<version>_all.deb`, on every Samba domain
controller, and nothing on Windows controllers. The package changes nothing on
its own: every unit is installed disabled, and SYSVOL is only touched once you
run a pass or enable the timer.

The examples use version 0.2.0, the domain `example.lan`, and three Samba
controllers `dc1`, `dc2` and `dc3`. With a Windows PDC emulator holder, `dc1` is
the Samba controller named as idmap reference.

## 1. Prerequisites

On every Samba domain controller:

- [ ] Debian 13, Samba 4.22 or later, provisioned or joined as an AD DC.
- [ ] samba-idmap-sync 0.3 or later, installed, its trust set up and its service
      running: `samba-idmap-sync status` succeeds. Without it, the module still
      works, but every controller reads the holder over SMB.
- [ ] With a Windows PDC emulator holder: the same `reference` on every
      controller, naming a Samba controller, in samba-idmap-sync's
      configuration file, `/etc/hardensamba/samba-idmap-sync/samba-idmap-sync.conf`
      (samba-idmap-sync 0.3: `idmap sync:reference` in `smb.conf`), and
      `samba-idmap-sync role` printing it.
- [ ] sshd reachable from the other Samba controllers, on the port
      samba-idmap-sync uses (its `ssh port`, else the port sshd listens on), or
      on the one this module's own `ssh port` names (section 4).
- [ ] The controllers' DNS names resolve, and their clocks agree (Kerberos).
- [ ] A copy of SYSVOL, with its extended attributes and ACLs:

      ```sh
      tar --xattrs --xattrs-include='*' --acls -czf /root/sysvol-before.tgz -C /var/lib/samba sysvol
      ```

## 2. Get the package

### From the APT archive

The simplest way, and the one that brings upgrades with `apt upgrade`: every
release is published in a signed APT archive for Debian 13 (`trixie`), at
`https://hardensamba.github.io/Harden-Box-For-Samba-AD-Sysvol-Replication/apt`.
The README, "Installation", gives the fingerprint of the key that signs it and
the date it expires.

On every Samba controller, as root, fetch the key and print its fingerprint:

```sh
apt install ca-certificates curl gpg
curl -fsSLo /tmp/hardensamba-samba-sysvol-pull.gpg https://hardensamba.github.io/Harden-Box-For-Samba-AD-Sysvol-Replication/apt/hardensamba-samba-sysvol-pull.gpg
gpg --show-keys --with-colons /tmp/hardensamba-samba-sysvol-pull.gpg | awk -F: '/^fpr:/ { print $10; exit }'
```

Go on only if it prints the README's fingerprint; otherwise delete the file and
use the release's `.deb` instead. Install the key where apt reads it, and
declare the archive in its own file of `/etc/apt/sources.list.d`, so that
`/etc/apt/sources.list` and Debian's own sources are left as they are:

```sh
install -m 0644 /tmp/hardensamba-samba-sysvol-pull.gpg /usr/share/keyrings/hardensamba-samba-sysvol-pull.gpg
echo "deb [signed-by=/usr/share/keyrings/hardensamba-samba-sysvol-pull.gpg] https://hardensamba.github.io/Harden-Box-For-Samba-AD-Sysvol-Replication/apt trixie main" \
  > /etc/apt/sources.list.d/samba-sysvol-pull.list
apt update
apt policy samba-sysvol-pull
```

The file holds one line:

| Field | Value | Meaning |
|---|---|---|
| type | `deb` | binary packages |
| option | `signed-by=/usr/share/keyrings/hardensamba-samba-sysvol-pull.gpg` | this key, and no other, may sign the archive |
| address | `https://hardensamba.github.io/Harden-Box-For-Samba-AD-Sysvol-Replication/apt` | the archive's root |
| suite | `trixie` | Debian 13, the only one served |
| component | `main` | the only one |

`apt policy` must show a candidate version from that address. The package is
then installed in phase 1 (section 4) with `apt install samba-sysvol-pull`, and
nothing has to be copied between controllers.

When the key is replaced, at the latest before it expires, the README gives the
new fingerprint and `apt update` fails on this archive with a signature error
until every controller has the new key: fetch it and check its fingerprint as
above, then install it over the old one with the same `install -m 0644` command
and run `apt update`. The source line does not change.

samba-idmap-sync, which this module recommends, has an archive of its own,
declared the same way with its own key (its README, "Installation"). With both
declared, `apt install samba-sysvol-pull` also installs samba-idmap-sync if it
is missing.

### From the release

The release attaches the package and its checksum:

```sh
gh release download v0.2.0 --repo HardenSamba/Harden-Box-For-Samba-AD-Sysvol-Replication \
    --pattern 'samba-sysvol-pull_*_all.deb' --pattern SHA256SUMS
sha256sum -c SHA256SUMS
```

`sha256sum -c` must print `OK`; compare the sum with the one in the release
notes too. Then copy the package to every Samba controller:

```sh
for dc in dc1 dc2 dc3; do scp samba-sysvol-pull_0.2.0_all.deb root@$dc.example.lan:/root/; done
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

On each Samba controller, as root, from the APT archive:

```sh
apt install samba-sysvol-pull
```

or from the release's package copied there:

```sh
apt install ./samba-sysvol-pull_0.2.0_all.deb
```

apt pulls in `python3-samba`, `rsync`, `openssh-client` and `openssh-server`.
The package:

- installs `/usr/sbin/samba-sysvol-pull`, its Python package, the man page
  (`man samba-sysvol-pull`) and four units, all disabled;
- creates the system account `samba-sysvol-pull`, whose home
  `/var/lib/samba-sysvol-pull-ssh` belongs to root;
- installs `/etc/hardensamba/samba-sysvol-pull/rsyncd.conf`, a conffile: edit
  `path` there if SYSVOL is not in `/var/lib/samba/sysvol`;
- installs the module's configuration file,
  `/etc/hardensamba/samba-sysvol-pull/samba-sysvol-pull.conf`, also a conffile,
  with every default;
- creates this controller's key, `/etc/hardensamba/samba-sysvol-pull/id_ed25519`,
  and an empty `known_hosts`.

The defaults suit most domains. The configuration file sets, one `option = value`
per line:

| Option | Default | Set it when |
|---|---|---|
| `method` | `auto` | `smb`: this controller must always read the PDC emulator holder over SMB |
| `ssh port` | samba-idmap-sync's port, else the local sshd's | rsync must use another port than samba-idmap-sync. When the other controllers' sshd is not on 22, set samba-idmap-sync's own `ssh port`, which every rsync pass needs first: this module follows it |
| `exclude` | `DfsrPrivate, NtFrs_PreExisting___See_EventLog` | other names must be neither copied nor deleted; keep these two in the list |

A change applies to the next pass. Save the file in UTF-8: a pass is refused when
`exclude` holds a byte that is not. `smb.conf` holds no setting of this module.

Check:

```sh
samba-sysvol-pull role
```

It prints a warning for each mistake in the configuration file, then the PDC
emulator holder, the idmap reference, the method this controller will use and,
for rsync, the sshd port and where it comes from, for example on `dc2` with a
Windows holder:

```text
PDC emulator holder: win1.example.lan (windows, Windows Server 2022 Standard)
idmap reference: dc1.example.lan (samba-idmap-sync's reference option)
method: rsync from dc1.example.lan, from the idmap reference, which brings SYSVOL from the holder
ssh port: 22 (samba-idmap-sync's ssh port)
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
- **The idmap reference changes**: change samba-idmap-sync's `reference` as
  its documentation says; the next pass follows.
- **A Samba controller is added**: install the package on it, add its key to
  every other controller's `authorized_keys` and every other key to its own,
  update every `known_hosts`, then follow phases 3 to 6 on it.
- **A Samba controller is removed**: purge the package on it, and remove its key
  from every other controller's `authorized_keys`.

## 11. Upgrade

One controller at a time, the source last. From the APT archive:

```sh
apt update
apt install --only-upgrade samba-sysvol-pull
```

`apt upgrade` does the same, together with every other package. GitHub Pages
caches each file of the archive for ten minutes: an `apt update` in the minutes
after a release is published can fail with a size or Hash Sum mismatch on this
archive, which clears once the cache expires; run it again later. From a
release's package:

```sh
apt install ./samba-sysvol-pull_0.2.0_all.deb
```

Before unpacking, the package stops the timer, the serve socket and a pass in
progress, and starts again the units that were running. An edited
`samba-sysvol-pull.conf` or `rsyncd.conf` is kept (dpkg asks when the new version
changes it too), as are the key, `known_hosts` and `authorized_keys`. Then `samba-sysvol-pull role` and
`journalctl -u samba-sysvol-pull.service` after the next pass.

**From 0.1.** 0.1.0 and 0.1.1 read their settings in `smb.conf`, as
`sysvol pull:method`, `sysvol pull:ssh port` and `sysvol pull:exclude`. Later
versions read only `/etc/hardensamba/samba-sysvol-pull/samba-sysvol-pull.conf`,
and carry nothing over. See first whether a controller sets any of them, in
`smb.conf` or in a file it includes:

```sh
testparm -s 2>/dev/null | grep -iE 'sysvol[[:space:]]*pull'
```

If it prints nothing, there is nothing to do. Otherwise the upgrade lists the
same options, as the new file takes them, and leaves `smb.conf` as it is. If
`method` or `ssh port` is among them, stop `samba-sysvol-pull.timer` before the
upgrade and start it again after step 2: a running timer starts again with the
upgrade, and a pass could run with the defaults before the file is edited. After
the upgrade, on that controller:

1. set the values to keep in the new file;
2. check the method and the port with `samba-sysvol-pull role`, and with an
   `exclude` list, the deletions with `samba-sysvol-pull run --dry-run`;
3. delete the old lines, once a rollback to 0.1 is ruled out.

Until the new `exclude` has every name of an old `sysvol pull:exclude`, or that
line is deleted, every pass that would copy is refused, since it would delete the
local entries only the old list kept: `samba-sysvol-pull.service` fails and the
journal names what is missing. The other options do not stop a pass: it runs with
their new values.

**From 0.1.0.** 0.1.0 also took its default sshd port from `idmap sync:ssh port` in
`smb.conf`. Later versions read no option of samba-idmap-sync's from `smb.conf`:
they take the port samba-idmap-sync uses from `samba-idmap-sync role` (design,
section 4). With samba-idmap-sync 0.3, that is still `idmap sync:ssh port`, so
nothing changes. With samba-idmap-sync 0.4 or later, it is the `ssh port` of its
own file, else the port sshd listens on. Check the `ssh port` line of
`samba-sysvol-pull role` on each controller that copies with rsync; the others
print none. Only samba-idmap-sync before 0.4 and samba-sysvol-pull 0.1.0 read
the `idmap sync:ssh port` line that samba-idmap-sync's upgrade notice asks to
keep in `smb.conf`: on a controller that runs neither, it can be removed.

## 12. Rollback

Install the previous package over the new one. The APT archive keeps every
version it published, so `apt list -a samba-sysvol-pull` lists them and one can
be named:

```sh
apt install --allow-downgrades samba-sysvol-pull=0.1.1
```

or from its release's package:

```sh
apt install --allow-downgrades ./samba-sysvol-pull_0.1.1_all.deb
```

Until the problem is fixed, `apt-mark hold samba-sysvol-pull` keeps
`apt upgrade` from bringing the new version back; `apt-mark unhold` ends it.

0.1.0 and 0.1.1 read their settings in `smb.conf` and ignore
`samba-sysvol-pull.conf`. Before going back to one of them, set there, in
`[global]`, the values that are not the defaults: `sysvol pull:method`,
`sysvol pull:ssh port`, and above all `sysvol pull:exclude`, without which the
first pass deletes the local entries only that list kept.

0.1.0 takes its default port from `idmap sync:ssh port`, else 22. Before going
back to it on a controller whose `smb.conf` no longer has that line, and whose
sshd does not listen on 22, set `sysvol pull:ssh port`; otherwise every rsync
pass stops at the `Policies` listing, before copying anything.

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

also removes the key, `known_hosts`, `samba-sysvol-pull.conf`, `rsyncd.conf` and
the SSH account's home.
The account itself is kept, as Debian keeps system accounts. SYSVOL is left as
it is.

A controller that installed from the APT archive also keeps the archive's
source and key. To stop using the archive:

```sh
rm /etc/apt/sources.list.d/samba-sysvol-pull.list /usr/share/keyrings/hardensamba-samba-sysvol-pull.gpg
apt update
```

## 14. Releasing a version (maintainers)

1. Set the version in `pyproject.toml`, `MODULE.yaml` and the header of
   `debian/samba-sysvol-pull.8`, add a `debian/changelog` entry, and write the
   release notes in `docs/releases/<version>.md`. They must state the minimum
   Samba version and the functional level (contract 11.2).
2. Merge to `main`. CI checks the contract, the types and the tests, builds the
   package, runs `lintian`, then installs, reinstalls and purges the package.
3. Tag the merge commit and push the tag:

   ```sh
   git tag -a v0.2.0 -m "samba-sysvol-pull 0.2.0" && git push origin v0.2.0
   ```

   CI runs every check again on the tag. When they pass, its `release` job:
   - checks that the tag names the version in `debian/changelog`;
   - creates the GitHub release with the package it built and tested, and with
     `SHA256SUMS`, the checksum also appearing in the notes.

   Then the `apt` job of the same run calls `.github/workflows/apt.yml`, which
   waits for the owner's approval in the `release` environment, then publishes
   that very package into the signed APT archive (contract 11.3). A publish
   that waits or fails shows on that job, not on `release`.

No one builds the released bytes by hand.
[release.md](release.md) describes the archive: how a release gets into it,
and how its signing key was set up.
