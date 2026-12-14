#!/bin/sh
set -eu
umask 077
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
exec python3 -I -B "$(dirname "$0")/scripts/install.py" "$@"
