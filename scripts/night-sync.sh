#!/bin/bash
# Sync between the day host (run this here) and the night host. Plain ssh + git bundles, no GitHub.
# The night host's ssh name comes from NIGHT_HOST (environment, .env, or the skylink-station checkout next to this one).
#
#   scripts/night-sync.sh setup    first time only: create the checkout on the night host and install this repo's packages with uv
#   scripts/night-sync.sh status   night host HEAD, running jobs, end of runs/night-log.tsv, free disk
#   scripts/night-sync.sh push     fast-forward the night host's checkout to this main; refuses while a job runs there
#   scripts/night-sync.sh run      start the runner there, detached (wpc.night keeps the window, budget and Skylink rules)
#   scripts/night-sync.sh pull     the night host's runs/ -> runs/night/ here
set -eu
cd "$(dirname "$0")/.."
[ -n "${NIGHT_HOST:-}" ] || NIGHT_HOST=$(sed -n 's/^NIGHT_HOST=//p' .env ../skylink-station/.env 2>/dev/null | tail -1)
HOST=${NIGHT_HOST:?set NIGHT_HOST (environment or .env) to the ssh name of the night host}
DIR=${NIGHT_DIR:-Code/water-plant-co}   # relative to the night host user's home
JOBS='[s]cripts/nightly.sh|[a]gent_proposals.py|[a]gent_eval.py|[s]kylink-sim run|[w]pc[.]'   # brackets: see wpc/night.py
on_night() { ssh -o ConnectTimeout=10 "$HOST" "export PATH=/opt/homebrew/bin:\$PATH; cd $DIR && $1"; }
send_bundle() { # <rev-range...>: ships a bundle of main and fast-forwards the checkout to it
  b=$(mktemp -t wpc).bundle
  git bundle create -q "$b" "$@"
  scp -q "$b" "$HOST:/tmp/wpc.bundle"; rm -f "$b"
  on_night 'git fetch -q /tmp/wpc.bundle main && git merge -q --ff-only FETCH_HEAD && rm /tmp/wpc.bundle && git log -1 --format="night host now at %h: %s"'
}

case "${1:-status}" in
setup)
  ssh -o ConnectTimeout=10 "$HOST" "test ! -e $DIR" || { echo "the checkout already exists on the night host" >&2; exit 1; }
  ssh -o ConnectTimeout=10 "$HOST" "git init -q -b main $DIR"
  send_bundle main
  on_night 'nice -n 15 uv sync -q --frozen --no-dev && .venv/bin/python -c "import numpy, scipy, wpc.night; print(\"packages ok\", numpy.__version__, scipy.__version__)"'
  ;;
status)
  on_night "git log -1 --format='HEAD %h %cr: %s'
           pgrep -fl '$JOBS' | cut -c1-120 || true
           echo '-- runs/night-log.tsv'; tail -5 runs/night-log.tsv 2>/dev/null || echo '(none yet)'
           df -g . | awk 'NR==2 {print \"free disk: \" \$4 \" GB\"}'"
  ;;
push)
  if on_night "pgrep -f '$JOBS' >/dev/null"; then echo "a job is running on the night host; push later" >&2; exit 1; fi
  [ -z "$(on_night 'git status --porcelain --untracked-files=no')" ] || { echo "the night host has uncommitted changes to tracked files" >&2; exit 1; }
  head=$(on_night 'git rev-parse HEAD')
  git cat-file -e "$head" 2>/dev/null && git merge-base --is-ancestor "$head" main \
    || { echo "the night host has commits missing here; look before pushing" >&2; exit 1; }
  [ "$head" = "$(git rev-parse main)" ] && { echo "the night host is up to date"; exit 0; }
  send_bundle main "^$head"
  ;;
run)
  on_night 'mkdir -p runs && nohup .venv/bin/python -m wpc.night >> runs/night-runner.log 2>&1 < /dev/null &'
  echo "started on the night host; read runs/night-log.tsv after a pull"
  ;;
pull)
  mkdir -p runs/night
  rsync -a --exclude .night.lock "$HOST:$DIR/runs/" runs/night/
  echo "pulled runs/ to runs/night/"
  ;;
*) echo "usage: $0 setup|status|push|run|pull" >&2; exit 2;;
esac
