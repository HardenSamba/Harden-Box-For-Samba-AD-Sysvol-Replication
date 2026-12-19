#!/bin/sh
#
# Publishes a built package into a signed archive with the release's own tool,
# and installs it from there through apt alone, in a debian:stable container, so
# what is proved is what a controller gets: a signature apt checks, a tampered
# index apt refuses, the archive under apt/ as the documented source line names
# it, and the dependencies (python3-samba, rsync, openssh-client,
# openssh-server), which apt resolves on its own. CI runs it on the package job's
# build:
#
#   sh tests/package/test_apt_archive.sh dist/samba-sysvol-pull_*_all.deb
#
# The key is a throwaway, made and destroyed here.

set -eu
export DEBIAN_FRONTEND=noninteractive

fail() {
    echo "test_apt_archive: $*" >&2
    exit 1
}

[ $# -eq 1 ] && [ -f "$1" ] || fail "usage: test_apt_archive.sh <samba-sysvol-pull .deb>"
DEB=$1

apt-get update
apt-get install -y --no-install-recommends apt-utils ca-certificates gnupg
. /etc/os-release

PAGES=$(mktemp -d)
ARCHIVE=$PAGES/apt
mkdir "$ARCHIVE"
chmod 0755 "$PAGES" "$ARCHIVE"
GNUPGHOME=$(mktemp -d)
export GNUPGHOME
chmod 700 "$GNUPGHOME"
gpg --batch --quiet --passphrase '' --quick-generate-key 'throwaway archive key' rsa3072 sign 1d
KEY=$(gpg --list-secret-keys --with-colons | awk -F: '/^fpr:/ { print $10; exit }')
# The key is written the documented way, under the strictest umask a hardened
# system uses, because apt reads it as the unprivileged user _apt.
(umask 077; gpg --export "$KEY" | install -m 0644 /dev/stdin "$ARCHIVE/key.gpg")

mkdir -p "$ARCHIVE/pool/main/s/samba-sysvol-pull"
cp "$DEB" "$ARCHIVE/pool/main/s/samba-sysvol-pull/"
sh tools/release/apt_publish.sh "$ARCHIVE" "$KEY"
chmod -R a+rX "$PAGES"
[ -f "$ARCHIVE/dists/$VERSION_CODENAME/InRelease" ] \
    || fail "the archive serves no $VERSION_CODENAME suite; add it to tools/release/apt_publish.sh"

SOURCE=/etc/apt/sources.list.d/samba-sysvol-pull.list
echo "deb [signed-by=$ARCHIVE/key.gpg] file:$PAGES/apt $VERSION_CODENAME main" > "$SOURCE"

# A signature that does not verify must stop apt from reading the archive.
cp "$ARCHIVE/dists/$VERSION_CODENAME/InRelease" /tmp/InRelease.good
sed -i 's/^Origin: HardenSamba/Origin: Tampered/' "$ARCHIVE/dists/$VERSION_CODENAME/InRelease"
if apt-get update 2>&1 | tee /tmp/tampered.log | grep -q 'NO_PUBKEY\|BADSIG\|not signed\|is not valid'; then
    echo "tampered archive refused"
else
    cat /tmp/tampered.log
    fail "apt accepted a tampered InRelease"
fi
cp /tmp/InRelease.good "$ARCHIVE/dists/$VERSION_CODENAME/InRelease"

apt-get update
apt-get install -y --no-install-recommends samba-sysvol-pull

for package in samba-sysvol-pull python3-samba rsync openssh-client openssh-server; do
    dpkg -s "$package" >/dev/null 2>&1 || fail "$package is not installed"
done
declared=$(sed -n 's/^version: *//p' MODULE.yaml)
[ "$(dpkg-query -W -f '${Version}' samba-sysvol-pull)" = "$declared" ] \
    || fail "the installed version is not $declared"
samba-sysvol-pull --help | grep -q relay || fail "samba-sysvol-pull does not run"

apt-get purge -y samba-sysvol-pull
rm -rf "$PAGES" "$GNUPGHOME" "$SOURCE"
echo "Installation from the signed archive passed."
