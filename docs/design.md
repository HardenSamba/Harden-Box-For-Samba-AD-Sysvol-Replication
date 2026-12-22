# samba-sysvol-pull: design

## 1. The problem

Active Directory replication carries the directory, not the SYSVOL share. A
Windows domain controller replicates SYSVOL with DFS-R; Samba has none, so the
Group Policy files and logon scripts drift apart between controllers.

Copying the files is not enough. Samba stores the permissions of a SYSVOL file
twice:

- the NT security descriptor, in the `security.NTACL` extended attribute;
- a POSIX owner, group and ACL derived from it, whose numeric identifiers come
  from the controller's own `idmap.ldb`.

Each controller fills its own `idmap.ldb`, so the same group can be 3000017 on
one controller and 3000042 on another. A copy that carries POSIX identifiers as
they are must therefore come from a controller whose identifiers this one
follows. samba-idmap-sync provides exactly that: every Samba controller follows
one reference.

## 2. Goals and non-goals

Goals:

- every Samba controller holds the SYSVOL of the PDC emulator holder, the
  controller GPMC edits by default, with the same NT descriptors;
- the same behaviour whether the holder runs Samba or Windows Server;
- no root login over SSH, no sudo;
- a broken or empty source never empties SYSVOL here.

Non-goals:

- multi-master replication, conflict resolution: a change made anywhere but on
  the holder is overwritten;
- feeding Windows controllers that are not the holder: they replicate among
  themselves with DFS-R;
- SACLs (auditing): reading them needs `SeSecurityPrivilege` on the holder.

## 3. Where a pass reads SYSVOL

Files always originate on the PDC emulator holder. Each pass reads two facts,
then chooses (`plan.choose`):

1. the holder, from the `fSMORoleOwner` of the domain object in the local
   directory, its server object (`dNSHostName`) and its computer object
   (`operatingSystem`);
2. the idmap reference, from `samba-idmap-sync role`, whose JSON line carries
   `holder` and `holds`, `source` from version 0.3, and `settings`, whose
   `ssh_port` the rsync method uses (section 4).

| Holder | Reference | This controller | Method | Source |
|---|---|---|---|---|
| this controller | any | — | none | — |
| Samba | the holder (default) | other | rsync | holder |
| Windows | named (`reference`) | the reference | smb | holder |
| Windows | named | other | rsync | reference |
| Samba, `reference priority = reference` | named | the reference | smb | holder |
| Samba, `reference priority = reference` | named | other | rsync | reference |
| any | unknown | other | smb | holder |
| any, `method = smb` (section 7) | any | other | smb | holder |

With a Windows holder, the idmap reference is therefore a relay: it reads the
holder over SMB and computes the POSIX side from its own `idmap.ldb`, which is
the one every controller follows; the other Samba controllers copy it with
rsync.

### 3.1 Why rsync only from the reference

A controller that is not the reference allocates identifiers for SIDs the
reference has not mapped yet in a provisional range, 4000001 to 5000000, the
same on every follower. A POSIX ACL copied from a follower can carry such an
identifier, which means another principal, or none, on the receiving controller.
Copied from the reference, an identifier the receiver does not know yet falls in
the reference range, which a follower never allocates: it means nothing until
the next mappings pass, never someone else.

Before every rsync, `samba-idmap-sync sync` runs one mappings pass from the
reference: mappings first, files second. If it fails, no file is copied.

### 3.2 Reading the reference

The module runs `samba-idmap-sync role` rather than reading samba-idmap-sync's
configuration itself, so that both modules always agree on the reference and
share its checks: a name that is no Samba controller of the domain is refused
there. That configuration is samba-idmap-sync's own file,
`/etc/hardensamba/samba-idmap-sync/samba-idmap-sync.conf`, with the options
`reference`, `reference priority` and `ssh port`; samba-idmap-sync 0.3 read the
same options from `smb.conf`, as `idmap sync:reference` and so on. Either way,
the role line is the same.

A line without `source` comes from a version before 0.3, which does not know
about Windows holders, and is treated as no reference. When there is no
reference (the tool is missing, too old, or its reading fails, for example with a
Windows holder and no `reference`), the pass reads the holder over SMB and says
why in the journal.

### 3.3 Telling Windows from Samba

The rule is samba-idmap-sync's: an `operatingSystem` that starts with `Windows`
is Windows, anything else Samba. Samba writes `Samba-<version>` when it
provisions a domain, but `join` often leaves the attribute unset, while Windows
always sets it.

## 4. The rsync method

1. `samba-idmap-sync sync`.
2. `rsync --list-only` of the source's `<realm>/Policies/`: a source without a
   policy folder is refused. This stops a reference that never read the holder,
   or a broken SYSVOL, from being mirrored here, deletions included.
3. `rsync --archive --xattrs --acls --numeric-ids --delete-after --delay-updates`
   from `source::sysvol/<realm>/`.

The transport follows samba-idmap-sync's model, without a root login and without
sudo:

```
pulling controller                         source controller
rsync ─ ssh ─▶ account samba-sysvol-pull ─▶ forced command "samba-sysvol-pull relay"
                                              │ (unprivileged)
                                              ▼
                      /run/samba-sysvol-pull/serve.sock (group samba-sysvol-pull)
                                              │ samba-sysvol-pull-serve.socket, Accept=yes
                                              ▼
                      rsync --server --daemon (root), module [sysvol], read only
```

The relay copies each direction in its own process, so that neither waits on the
other: the rsync protocol sends both ways at once.

`ssh` runs with `-F /dev/null`, this module's key and `known_hosts` only, and
ed25519 host keys only. The account's home belongs to root, so the account
cannot rewrite its own `authorized_keys`.

Both modules reach the same sshd, so the port is samba-idmap-sync's unless this
module's own `ssh port` names another (`ssh_port.choose`):

1. `ssh port`, from this module's configuration file (section 7);
2. else samba-idmap-sync's `ssh port`, the `settings.ssh_port` of the role line
   the pass has already read for the reference. samba-idmap-sync 0.3 always
   gives a number there: its `idmap sync:ssh port`, else 22;
3. else, when that is `null` (not set in samba-idmap-sync's file), the port the
   local sshd listens on, read with `sshd -T`, which samba-idmap-sync then uses
   too;
4. else 22.

The module reads neither samba-idmap-sync's file nor any `idmap sync:` option:
once samba-idmap-sync has moved to its own file, an `idmap sync:ssh port` left in
`smb.conf` is read by neither module. `samba-sysvol-pull role` prints the port and where it
comes from, and a pass logs it.

## 5. The SMB method

- `\\<holder>\sysvol` is opened with this controller's machine account, with
  Kerberos and SMB signing required. *Enterprise Domain Controllers* can read
  every policy.
- For each entry the owner, group and DACL are read and compared, as SDDL, with
  the descriptor stored here. A descriptor is written only when it differs.
- A descriptor is written through Samba's VFS layer, `samba.ntacls.setntacl`,
  the call `samba-tool ntacl sysvolreset` makes, with the `samba_dsdb` passdb.
  The POSIX side is derived from the local `idmap.ldb`; a SID with no mapping
  yet gets one there, as it would through smbd.
- A file is downloaded again when its size or its time, to the second, differs.
  It is written under a temporary name beside its target, synced to disk, given
  its descriptor and time, then renamed over the old one: a client never sees a
  file without its permissions. The temporary names are excluded from the rsync
  of the other controllers, and one left by an interrupted pass is deleted by
  the next.
- Local entries the holder does not have are deleted.
- Excluded by default: `DfsrPrivate`, `NtFrs_PreExisting___See_EventLog`.

### 5.1 Guards

- The holder must have a `Policies` folder holding at least one policy, or the
  pass is refused before anything changes.
- A folder that cannot be listed on the holder keeps all its local entries.
- A file whose content or descriptor cannot be read keeps its local copy.
- Any error fails the pass (exit status 2) once the rest is done.

## 6. The service

- `samba-sysvol-pull.timer` starts `samba-sysvol-pull.service` 3 minutes after
  boot, then 5 minutes after each pass ends, with up to 30 seconds of random
  delay. One pass at a time: a lock in `/run/lock`.
- `samba-sysvol-pull-serve.socket` serves this controller's SYSVOL, read only,
  to the others when it is a source.
- Every unit is installed disabled (contract 4.2).

## 7. Configuration

The module has its own configuration file,
`/etc/hardensamba/samba-sysvol-pull/samba-sysvol-pull.conf`, in the directory
contract 3.3 gives it (owner's decision, 2026-12-22, as samba-idmap-sync does
since 0.4). The package ships it with every default, as a conffile (contract
3.4): an administrator's changes survive upgrades, and dpkg asks before replacing
a changed file. Samba never reads it. `run` and `role` read another file with
`--config`.

```ini
method = auto
ssh port =
exclude = DfsrPrivate, NtFrs_PreExisting___See_EventLog
```

| Option | Values | Default | Meaning |
|---|---|---|---|
| `method` | `auto`, `smb` | `auto` | `smb` always reads the holder over SMB, past the reference. |
| `ssh port` | 1 to 65535 | samba-idmap-sync's port (section 4) | The other controllers' sshd port. |
| `exclude` | names or patterns, separated by commas or spaces | `DfsrPrivate, NtFrs_PreExisting___See_EventLog` | Neither copied nor deleted. A list set here replaces the default one. |

The format is samba-idmap-sync's: one option per line, `option = value`. A line
that starts with `#` or `;` is a comment; a comment after a value is not one, and
becomes part of the value. Option names are read in any case and with any spacing
(`SSH  Port`); an empty value is the default. A line that is not
`option = value`, an unknown option (the old `sysvol pull:` names included) and
an option set twice are reported with their line number, and the last value set
is used. A `method` or an `ssh port` that is not one of the values above is
reported and the default is used. Without the package's file, the defaults are
used, and that is reported too. A byte that is not UTF-8 only spoils its own
line, and a byte order mark is ignored. These problems do not stop a pass: `run`
logs them as warnings in the journal, and `role` prints them.

A pass deletes what the source does not have, except what `exclude` names (and
see section 8 for a deleted folder). It is therefore refused, before anything
changes, when that list cannot be known: a file named with `--config` that does
not exist, a file that cannot be read (one in UTF-16, or a link to a missing file,
included), or an `exclude` value with a byte that is not UTF-8, whose names would
match nothing.
This is where the module is stricter than samba-idmap-sync, for which a default
deletes nothing. An `exclude` line that is misspelt is only reported, as any
unknown option.

The file is read at every pass, so a change applies to the next one, with no
restart.

The module still loads Samba's own `smb.conf`, through `LoadParm`, for what
belongs to Samba: the role of the server, the realm, its databases, the path of
the `[sysvol]` share, and the parameters of its SMB client and of its VFS layer.
`-s` names another `smb.conf`. It never writes that file, and reads no setting of
its own there.

**From 0.1.** 0.1.0 and 0.1.1 read parametric options `sysvol pull:method`,
`sysvol pull:ssh port` and `sysvol pull:exclude` in the `[global]` section of
`smb.conf`. Nothing is carried over, as for samba-idmap-sync 0.4: the new file
starts from the defaults, and the old lines are no longer read as settings. On an
upgrade from 0.1, `postinst` lists the options set there, as the new file takes
them, and asks the administrator to set the values to keep in that file, then to
delete the old lines. `install.sh` does the same as long as there are any. Both
read them through `LoadParm`, as 0.1 did (`samba_sysvol_pull.former_options`), so
the files `smb.conf` includes count; neither changes `smb.conf`. Until the values
are set:

- `method` is `auto` again: with a known reference, the controller copies it with
  rsync;
- `ssh port` is samba-idmap-sync's again, which every rsync pass needs anyway for
  `samba-idmap-sync sync` (section 4);
- `exclude` is the default list again. A pass would then delete the local entries
  only the old list kept, the one loss that setting the option again does not
  undo. So a pass that copies is refused, before anything changes, while
  `smb.conf` still sets `sysvol pull:exclude` with a name that `exclude` lacks
  (`commands.check_former_excludes`). `run --dry-run` and `role` only warn. Adding
  the names to `exclude`, or deleting the old line, ends it. This is the only use
  the module makes of a former option, and it never takes a value from it.

## 8. Limits

- With the relay, a change takes up to two passes, about 10 minutes, to reach
  the controllers that are not the reference.
- While the reference is down, the other controllers are not updated: their
  passes fail and say so. `method = smb` on them bridges the gap.
- In the SMB method, `exclude` protects a name as long as its folder exists on the
  holder: a folder the holder no longer has is deleted with everything in it,
  excluded names included. rsync keeps such a folder and the excluded names in it.
- In the SMB method, change detection rests on size and time to the second;
  `run --full` compares every file by content.
- `run --config` and `run -s <smb.conf>` do not apply to `samba-idmap-sync role`,
  which always reads the default `smb.conf` and its own default configuration
  file.
