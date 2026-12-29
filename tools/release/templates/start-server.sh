#!/bin/sh
set -eu
cd "$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)"
if [ ! -x ./hybrid ]; then
    echo "Missing executable hybrid. Re-extract the Linux archive and preserve its modes." >&2
    exit 1
fi
exec ./hybrid "$@"
