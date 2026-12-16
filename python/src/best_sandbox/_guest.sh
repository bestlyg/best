# Shared by both SDKs. Arguments and stdin come only from the host installer.
set -eu
umask 077
fail() { echo "error:$1"; exit 0; }
matches() {
    [ "$("$1" --version 2>/dev/null)" = "best-sandbox-runner $version" ]
}
version=$2
if [ "$1" = probe ]; then
    [ "$(uname -s)" = Linux ] || fail linux
    command -v bwrap >/dev/null || fail bubblewrap
    [ -x /bin/bash ] || fail bash
    if command -v best-sandbox-runner >/dev/null && matches best-sandbox-runner; then
        echo preinstalled
        exit 0
    fi
    case "$(uname -m)" in
        x86_64|amd64) echo linux-x64 ;;
        aarch64|arm64) echo linux-arm64 ;;
        *) fail architecture ;;
    esac
    exit 0
fi

# Do not write into the system PATH, a shared temp directory or the workspace.
case "$HOME" in /*) ;; *) fail home ;; esac
dir="$HOME/.best-sandbox-runners"
if [ ! -d "$dir" ]; then
    mkdir -m 700 "$dir" 2>/dev/null || [ -d "$dir" ] || fail home
fi
[ ! -L "$dir" ] && [ "$(stat -c %u:%a "$dir")" = "$(id -u):700" ] || fail home
cd "$dir"
digest=$3
command -v sha256sum >/dev/null || fail sha256sum
valid() {
    [ -f "$1" ] && [ ! -L "$1" ] && [ "$(sha256sum < "$1")" = "$digest  -" ]
}
if [ "$1" = check ]; then
    if valid "$digest" && [ -x "$digest" ] && matches "./$digest"; then
        echo cached
    else
        echo upload
    fi
    exit 0
fi

[ "$1" = install ] || fail command
tmp=$(mktemp .part.XXXXXXXXXX) || fail home
trap 'rm -f -- "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
# A cloud command has an open stdin for its lifetime. Read only the declared frame.
head -c "$4" | base64 -d > "$tmp" || fail transfer
valid "$tmp" || fail checksum
chmod 700 "$tmp"
matches "./$tmp" || fail executable
mv -fT -- "$tmp" "$digest" || fail publish
echo installed
