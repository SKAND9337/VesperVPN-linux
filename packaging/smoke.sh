#!/usr/bin/env bash
# Run inside Xvfb. Require the actual packaged executable to present a window.
set -euo pipefail
export GDK_BACKEND=x11 GSK_RENDERER=cairo GTK_A11Y=none
export https_proxy=http://127.0.0.1:9
"$@" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true' EXIT
for ((i=0; i<150; i++)); do
    kill -0 "$pid"
    if xdotool search --onlyvisible --name '^Vesper$' >/dev/null; then exit 0; fi
    sleep .2
done
echo 'Vesper did not present its window' >&2
exit 1
