#!/bin/sh
set -eu
symbols=$(nm -gU "$1")
for symbol in macdrv_dxmt_create_view macdrv_dxmt_release_view; do
    if ! printf '%s\n' "$symbols" | grep -Eq " T _${symbol}$"; then
        echo "Драйвер не експортує $symbol" >&2
        exit 1
    fi
done
