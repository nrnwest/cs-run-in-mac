#!/bin/sh
set -eu
otool -tvV "$1" | awk '
/^_cs_draw:$/ { found=1; active=1; next }
/^[^[:space:]]+:$/ { active=0 }
active && /call.*_memcpy/ { copy++ }
END {
    if (!found) exit 2
    # two copies of the saved state for each batch, none for each vertex
    if (copy > 2) { print "memcpy calls in cs_draw: " copy; exit 1 }
    print "cs_draw has no memcpy call for each vertex"
}'
