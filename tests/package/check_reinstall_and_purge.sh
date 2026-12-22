#!/bin/sh
# Checks that a reinstallation keeps this controller's key, the trusted keys and
# edited configuration files, and that a purge removes the key, the configuration
# and the SSH home and keeps the account. Run as root with the package installed; $1 is the .deb.
set -eu

fail() { echo "FAIL: $*" >&2; exit 1; }
conf=/etc/hardensamba/samba-sysvol-pull

before=$(sha256sum $conf/id_ed25519)
echo 'restrict,command="/usr/sbin/samba-sysvol-pull relay" ssh-ed25519 AAAA test' \
    > /var/lib/samba-sysvol-pull-ssh/.ssh/authorized_keys
sed -i 's|^\([[:space:]]*path =\).*|\1 /srv/sysvol|' $conf/rsyncd.conf
sed -i 's/^method = .*/method = smb/' $conf/samba-sysvol-pull.conf
apt-get install -y --reinstall "$1" >/dev/null
[ "$(sha256sum $conf/id_ed25519)" = "$before" ] || fail "key replaced"
grep -q 'AAAA test' /var/lib/samba-sysvol-pull-ssh/.ssh/authorized_keys || fail "trust lost"
grep -q 'path = /srv/sysvol' $conf/rsyncd.conf || fail "rsyncd.conf edit lost"
grep -q '^method = smb$' $conf/samba-sysvol-pull.conf || fail "samba-sysvol-pull.conf edit lost"

apt-get purge -y samba-sysvol-pull >/dev/null
[ ! -e $conf ] || fail "config dir kept"
[ ! -e /var/lib/samba-sysvol-pull-ssh ] || fail "SSH home kept"
[ ! -e /usr/sbin/samba-sysvol-pull ] || fail "command kept"
getent passwd samba-sysvol-pull >/dev/null || fail "account removed"
echo "reinstallation and purge OK"
