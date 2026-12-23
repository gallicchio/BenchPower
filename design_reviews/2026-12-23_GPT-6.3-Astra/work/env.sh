# Source from the review root before using the clone.
export D="$PWD" TMPDIR="$PWD/work/big/tmp" OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1
export PATH=/usr/bin:$PATH XDG_CACHE_HOME="$D/work/big/cache" XDG_CONFIG_HOME="$D/work/big/config"
export PYTHONDONTWRITEBYTECODE=1
K=~/.local/kicad10/AppDir/AppRun
E=~/.local/micromamba/envs/em/bin/python
slow() {
    echo "$BASHPID ${1/#$HOME/\~} $2" >> "$D/work/pids.txt"
    nice -n 19 ionice -c 3 taskset -c 0-5 "$@"
}
ds() { python3 "$D/work/pages.py" "$@"; }
at() { python3 "$D/work/parts.py" "$@"; }
