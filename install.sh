#!/usr/bin/env bash
set -euo pipefail

if ! command -v blood >/dev/null 2>&1; then
    printf 'Error: install Blood 0.0.23 and put blood on PATH.\n' >&2
    exit 1
fi

bindir="${PREFIX:-$HOME/.local}/bin"
mkdir -p -- "$bindir"
bindir="$(cd -- "$bindir" && pwd)"
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
tmp="$(mktemp -d "$bindir/.promptcat.XXXXXXXX")"
trap 'rm -rf -- "$tmp"' EXIT
blood build --release -o "$tmp/promptcat"
mv -f -- "$tmp/promptcat" "$bindir/promptcat"
printf 'Installed %s/promptcat\n' "$bindir"
