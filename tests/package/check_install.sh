#!/bin/sh
# Checks what installing the package left on the system: the account, the SSH
# home owned by root, this controller's key, the configuration file and rsyncd.conf
# as conffiles, the command, the Python package, the man page, and units installed
# but not enabled.
# Run as root after apt-get install.
set -eu

fail() { echo "FAIL: $*" >&2; exit 1; }
mode() { stat -c '%U:%G %a' "$1"; }
conf=/etc/hardensamba/samba-sysvol-pull

getent passwd samba-sysvol-pull | grep -q ':/var/lib/samba-sysvol-pull-ssh:/bin/sh$' \
    || fail "account samba-sysvol-pull: $(getent passwd samba-sysvol-pull)"
getent group samba-sysvol-pull >/dev/null || fail "no group samba-sysvol-pull"
[ "$(mode /var/lib/samba-sysvol-pull-ssh)" = "root:root 755" ] || fail "home"
[ "$(mode /var/lib/samba-sysvol-pull-ssh/.ssh)" = "root:root 755" ] || fail ".ssh"
[ "$(mode /var/lib/samba-sysvol-pull-ssh/.ssh/authorized_keys)" = "root:root 644" ] \
    || fail "authorized_keys"
[ "$(mode $conf/id_ed25519)" = "root:root 600" ] || fail "key"
grep -q '^ssh-ed25519 ' $conf/id_ed25519.pub || fail "public key"
[ "$(mode $conf/known_hosts)" = "root:root 644" ] || fail "known_hosts"
for file in rsyncd.conf samba-sysvol-pull.conf; do
    [ "$(mode "$conf/$file")" = "root:root 644" ] || fail "$file: $(mode "$conf/$file")"
    dpkg-query -W -f='${Conffiles}\n' samba-sysvol-pull | grep -q " $conf/$file " \
        || fail "$file is not a conffile"
done
grep -q '^method = auto$' $conf/samba-sysvol-pull.conf || fail "configuration file content"
samba-sysvol-pull --help | grep -q 'relay' || fail "command"
(cd / && python3 -c 'import samba_sysvol_pull; print(samba_sysvol_pull.__file__)') \
    | grep -q '^/usr/lib/python3/dist-packages/samba_sysvol_pull/' || fail "python package"
said=$(su -s /bin/sh samba-sysvol-pull -c 'samba-sysvol-pull relay </dev/null' 2>&1) \
    && fail "relay without a serve socket succeeded"
printf '%s\n' "$said" | grep -q 'cannot reach' || fail "relay as the account: $said"
for unit in samba-sysvol-pull.service samba-sysvol-pull.timer \
        samba-sysvol-pull-serve.socket samba-sysvol-pull-serve@.service; do
    [ -f "/usr/lib/systemd/system/$unit" ] || fail "unit $unit missing"
done
if find /etc/systemd/system -name 'samba-sysvol-pull*' | grep -q .; then
    fail "a unit was enabled: $(find /etc/systemd/system -name 'samba-sysvol-pull*')"
fi
[ -f /usr/share/man/man8/samba-sysvol-pull.8.gz ] || fail "man page"
echo "installation OK"
