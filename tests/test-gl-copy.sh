#!/bin/sh
set -eu
otool -tvV "$1" | awk '
/^_cs_submit:$/ { found=1; active=1; next }
/^[^[:space:]]+:$/ { active=0 }
active && /call.*_memcpy/ { copy=1 }
END {
    if (!found) exit 2
    if (copy) { print "Виявлено виклик memcpy у cs_submit"; exit 1 }
    print "cs_submit без зовнішнього виклику memcpy"
}'
