#!/bin/sh
# Exact commands for the focused FIR-1/FIR-2 dynamic follow-up.
set -eu
cd "$(dirname "$0")"
export TMPDIR="$PWD/../big/tmp"
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$TMPDIR"
(
    cd project
    python3 firmware/build.py --host
) > followup_build.log 2>&1
python3 reproduce_followup.py fir1 fir2 > followup.log 2>&1
cat followup.log
