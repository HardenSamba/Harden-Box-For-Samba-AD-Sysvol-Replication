# The write surface, and how much of it is checked

Contract 2.3 is the rule that stops two modules silently destroying each other's
configuration: anything a module does not declare, it must not write. Contract
3.1 to 3.3 say where a module's ground is. This document says which parts of
that are enforced by a command, which are enforced by a reviewer, and which are
enforced by nobody at all.

Read the last section before quoting a `PASS` as evidence about writes.

## What `modulekit validate` checks today

Three checks, in `src/modulekit/writes.py`, run as part of `modulekit validate`.
All three read `MODULE.yaml` and nothing else.

| Check | Rule | Refuses |
|---|---|---|
| `check_config_dir` | 3.3 | A `writes.config_dir` that is not `/etc/hardensamba/<module-name>/` |
| `check_smb_fragment` | 3.2 | A `writes.smb_conf_fragment` that is not `/etc/samba/conf.d/<module-name>.conf` |
| `check_declared_paths` | 3.1, 3.3 | A `writes.paths` entry naming `/etc/samba/smb.conf` from any module but `samba-dc-role` and the exceptions 3.1 lists, or reaching into another module's `/etc/hardensamba/` directory |

The schema could not express any of them. Its `config_dir` pattern is
`^/etc/hardensamba/[a-z0-9-]+/?$`, which accepts any module's directory rather
than this module's, and `writes.paths` entries are plain strings. A rule that
compares one manifest field against another is code, not schema.

### The module name is the whole of the name

`/etc/hardensamba/<module-name>/` means the manifest's `name`, with nothing
dropped. `hardensamba-apt` owns `/etc/hardensamba/hardensamba-apt/`, not
`/etc/hardensamba/apt/`.

That reads as a stutter, and the temptation to strip the `hardensamba-` prefix
is why three manifests had done it. The strict rule is kept for one reason: a
prefix-stripping rule maps two distinct module names onto the same directory.
A module named `apt` and a module named `hardensamba-apt` would both own
`/etc/hardensamba/apt/`, and two modules owning one directory is precisely the
collision 2.3 exists to prevent. A rule that can produce a collision cannot be
the rule that prevents collisions.

## What no command checks

**Everything the module actually writes.** The three checks above compare
manifest fields to each other. Nothing reads the source, nothing opens a built
package, and nothing watches the module run. A manifest can be internally
perfect and describe a module that writes somewhere else entirely.

Three real cases, all of which passed `modulekit validate` while this was
written:

- `samba-dc-role` declares no `systemd_units`, while its `services.py` runs
  `disable --now` and `mask` on `smbd`, `nmbd` and `winbind`, and declares no
  `/var/lib/samba` path while `samba-tool domain provision` writes the whole
  directory database there.
- `samba-powershell` declares a `Get-ADUser` command that its wheel does not
  ship.
- `samba-domain-health` declares `python3-samba` while fifteen of its
  seventeen checks invoke `samba-tool`, which is `samba-common-bin`.

Those are HardenSamba/hardensamba-modulekit#10 and the second half of #3. They
are not fixed here.

## The decision on runtime writes, recorded rather than left implied

There are three ways to reach the writes a manifest cannot be compared against,
and #3 asks for one to be chosen:

1. Leave them to review.
2. Read the module source and warn on absolute path literals and `systemctl`
   invocations that no manifest entry covers.
3. Require every module to route its writes through one documented helper.

**Chosen: 2, a source-level warning.** Reason: it is the only one of the three
that would have caught all three cases above, and the crudest possible version
of it catches them — a grep for `systemctl` and for string literals beginning
`/etc/`, `/var/` or `/usr/` finds the masked units and `/var/lib/samba` without
understanding any of the code. Option 1 is what is happening now, and it caught
all three only because three separate reviewers went looking in one week.
Option 3 cannot be enforced at all in the modules that are not Python:
`hardening-profiles` is a shell fork and `samba-powershell` is PowerShell, and
a helper they cannot call is not a rule.

The warning is noisy by construction, and that is accepted: it warns, it does
not fail. A path that the reviewer confirms is fine gets declared in the
manifest, which is the outcome 2.3 wants anyway.

**It is not implemented.** It belongs to #10. This document records the choice
so that the next person to open #10 does not re-run the argument.

## The package check, and why it is not here

#3 also asks for `modulekit check-package <deb>`, comparing a built package's
file list against the declared surface. That half is blocked, and not by
effort:

- There is no packaging convention yet — #1 — so there is no agreed layout to
  classify a path against. The implicit allow list depends on decisions #1 has
  not taken, including whether a module may ship more than one binary package.
- The rule that the installed Python directory is the module name with hyphens
  replaced by underscores has to be verified against real modules before
  anything relies on it, and no module in the organisation has yet built a
  `.deb`.

When #1 lands, the check reads `dpkg-deb --contents` and `dpkg-deb -I <deb>
conffiles`, with the parser kept separate from the subprocess call so the tests
can be driven by recorded listings and need neither `dpkg` nor root.

Note what it will still not see, and say so wherever its verdict is quoted: a
package file list is a static artefact. Anything a maintainer script writes at
`postinst` time, and anything the running service writes afterwards, is
invisible to it. A module can declare nothing, ship a clean package, and
rewrite `/etc/samba/smb.conf` from its `postinst` in breach of 3.1, and the
package check will pass it.
