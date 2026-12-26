#!/bin/sh
set -eu
otool -tvV "$1" | awk '
/^_cs_draw:$/ { found=1; active=1; next }
/^[^[:space:]]+:$/ { active=0 }
active && /call.*chkstk_darwin/ { probe=1 }
END {
    if (!found) exit 2
    if (probe) { print "RED — перевірка стека в cs_draw"; exit 1 }
    print "GREEN — cs_draw не резервує великий буфер на кожен пакет"
}'
