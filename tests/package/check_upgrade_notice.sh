#!/bin/sh
# Runs the installed postinst as an upgrade from 0.1 does, and checks that it lists
# the options 0.1 read in smb.conf, or in a file it includes, without changing that
# file, and says nothing without any or from 0.2.0 on. Run as root in a throwaway
# system with the package installed.
set -eu

fail() { echo "FAIL: $*" >&2; exit 1; }

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export SMB_CONF_PATH="$work/smb.conf"

# upgrade VERSION: smb.conf comes from standard input; the notice goes to $work/said.
upgrade() {
    cat > "$SMB_CONF_PATH"
    before=$(sha256sum "$SMB_CONF_PATH")
    DPKG_MAINTSCRIPT_NAME=postinst DPKG_MAINTSCRIPT_PACKAGE=samba-sysvol-pull \
        sh /var/lib/dpkg/info/samba-sysvol-pull.postinst configure "$1" 2> "$work/said" \
        || fail "postinst failed: $(cat "$work/said")"
    [ "$(sha256sum "$SMB_CONF_PATH")" = "$before" ] || fail "smb.conf changed"
}
said() { grep -q -- "$1" "$work/said"; }

printf '\tsysvol pull:exclude = DfsrPrivate, \\\nlocal\n' > "$work/included.conf"
printf '[global]\n\tSysvol Pull : ssh port = 2222\n\tinclude = %s\n' "$work/included.conf" \
    | upgrade 0.1.1
said 'no longer read' || fail "no notice"
said '     ssh port = 2222$' || fail "ssh port not listed"
said '     exclude = DfsrPrivate, local$' || fail "exclude not listed"

printf '[global]\n\t# sysvol pull:exclude = x\n\tidmap sync:ssh port = 22\n' | upgrade 0.1.1
if said 'no longer read'; then fail "notice with no option set"; fi

printf '[global]\n\tsysvol pull:exclude = local\n' | upgrade 0.2.0
if said 'no longer read'; then fail "notice on an upgrade from 0.2.0"; fi
echo "upgrade notice OK"
