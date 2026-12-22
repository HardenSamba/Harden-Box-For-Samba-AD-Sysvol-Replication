#!/bin/sh
# Installs samba-sysvol-pull on this Samba domain controller without the Debian
# package, for a system that cannot use it. Run as root from the repository.
# The package (debian/, docs/deployment.md) is the reference method; do not mix
# the two on one controller. Leaves the units disabled.
set -eu

[ "$(id -u)" -eq 0 ] || { echo "run as root" >&2; exit 1; }
if dpkg-query -W -f='${Status}' samba-sysvol-pull 2>/dev/null | grep -q 'ok installed'; then
    echo "the samba-sysvol-pull package is installed; upgrade it instead" >&2; exit 1
fi
here=$(cd "$(dirname "$0")" && pwd)
conf=/etc/hardensamba/samba-sysvol-pull
for tool in /usr/bin/rsync /usr/bin/ssh /usr/bin/ssh-keygen; do
    [ -x "$tool" ] || { echo "missing $tool (apt install rsync openssh-client)" >&2; exit 1; }
done
python3 -c 'import samba.ntacls, samba.samba3.libsmb_samba_internal' \
    || { echo "missing Samba's Python bindings (apt install python3-samba)" >&2; exit 1; }
idmap=$(dpkg-query -W -f='${Version}' samba-idmap-sync 2>/dev/null || true)
if [ -z "$idmap" ] || dpkg --compare-versions "$idmap" lt 0.3; then
    echo "warning: samba-idmap-sync 0.3 or later is not installed: every pass will" \
         "read SYSVOL over SMB from the PDC emulator holder, never with rsync" >&2
fi

# The default purelib: /usr/local/lib/python3.X/dist-packages on Debian.
site=$(python3 -I -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
install -d "$site"
rm -rf "$site/samba_sysvol_pull"
cp -r "$here/src/samba_sysvol_pull" "$site/"
find "$site/samba_sysvol_pull" -name __pycache__ -prune -exec rm -rf {} +
install -m 0755 "$here/bin/samba-sysvol-pull" /usr/sbin/samba-sysvol-pull
(cd / && python3 -I -c 'import samba_sysvol_pull') \
    || { echo "python3 cannot import samba_sysvol_pull from $site" >&2; exit 1; }
install -d -m 0755 "$conf"
for file in rsyncd.conf samba-sysvol-pull.conf; do
    [ -e "$conf/$file" ] || install -m 0644 "$here/conf/$file" "$conf/$file"
done
install -d -m 0755 /etc/systemd/system /etc/sysusers.d /etc/tmpfiles.d
install -m 0644 "$here"/systemd/* /etc/systemd/system/
install -m 0644 "$here/debian/samba-sysvol-pull.sysusers" /etc/sysusers.d/samba-sysvol-pull.conf
install -m 0644 "$here/debian/samba-sysvol-pull.tmpfiles" /etc/tmpfiles.d/samba-sysvol-pull.conf
systemd-sysusers /etc/sysusers.d/samba-sysvol-pull.conf
systemd-tmpfiles --create /etc/tmpfiles.d/samba-sysvol-pull.conf
[ -e "$conf/id_ed25519" ] || ssh-keygen -q -t ed25519 -N '' \
    -C "samba-sysvol-pull@$(hostname -f 2>/dev/null || hostname)" -f "$conf/id_ed25519"
[ -e "$conf/known_hosts" ] || install -m 0644 /dev/null "$conf/known_hosts"
if [ -d /run/systemd/system ]; then systemctl daemon-reload; fi
old=$(cd / && python3 -I -X utf8 -m samba_sysvol_pull.former_options 2>/dev/null) || true
if [ -n "$old" ]; then
    echo "warning: the sysvol pull: options of smb.conf are no longer read; set the values to" \
         "keep in $conf/samba-sysvol-pull.conf, then delete the old lines. They set:" >&2
    printf '%s\n' "$old" | sed 's/^/    /' >&2
fi

echo "Installed. Public key of this controller:"
cat "$conf/id_ed25519.pub"
echo "Next: docs/deployment.md, from 'Trust between controllers'."
