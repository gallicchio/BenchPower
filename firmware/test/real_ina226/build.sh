#!/bin/sh
# build.sh OUT [flags]: real_ina226 with $CC (cc if not set). -DFAKE: against a made-up chip.
set -e
here=$(cd "$(dirname "$0")" && pwd); out=$1; shift
${CC:-cc} -std=gnu11 -O2 -Wall -Wextra "$@" -I"$here/../../src" -o "$out" "$here/real_ina226.c" "$here/table.c" "$here/../../src/monitor.c" -lm
