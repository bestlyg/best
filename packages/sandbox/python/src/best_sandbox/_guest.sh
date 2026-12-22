# Trusted bootstrap. No command or path is accepted from the guest.
set -eu
umask 077
fail() { echo "error:$1"; exit 0; }
[ "$(uname -s)" = Linux ] || fail linux
command -v bwrap >/dev/null || fail bubblewrap
[ -x /bin/bash ] || fail bash
case "$2" in
    py) python3 -IB -c 'import sys; sys.exit(sys.version_info < (3,11))' || fail python ;;
    mjs) node -e 'const [major, minor] = process.versions.node.split(".").map(Number); process.exit(major < 22 || (major === 22 && minor < 19) ? 1 : 0)' || fail node ;;
    *) fail sdk ;;
esac
case "$HOME" in /*) ;; *) fail home ;; esac
dir="$HOME/.best-sandbox-exec"
if [ ! -d "$dir" ]; then
    mkdir -m 700 "$dir" 2>/dev/null || [ -d "$dir" ] || fail home
fi
[ ! -L "$dir" ] && [ "$(stat -c %u:%a "$dir")" = "$(id -u):700" ] || fail home
cd "$dir"
command -v sha256sum >/dev/null || fail sha256sum
digest=$3
file="$digest.$2"
valid() {
    [ -f "$1" ] && [ ! -L "$1" ] && [ "$(sha256sum < "$1")" = "$digest  -" ]
}
if [ "$1" = probe ]; then
    if valid "$file"; then echo cached; else echo upload; fi
    exit 0
fi
[ "$1" = install ] || fail command
tmp=$(mktemp .part.XXXXXXXXXX) || fail home
trap 'rm -f -- "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
head -c "$4" | base64 -d > "$tmp" || fail transfer
valid "$tmp" || fail checksum
chmod 600 "$tmp"
mv -fT -- "$tmp" "$file" || fail publish
echo installed
