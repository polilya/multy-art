#!/bin/bash
# Send Python to the running TouchDesigner bridge.
# Usage: td.sh script.py   or   td.sh <<'EOF' ... EOF
DIR="$(cd "$(dirname "$0")" && pwd)"
{ echo "#token:$(cat "$DIR/.token")"; cat "${1:--}"; } |
	curl -s --max-time 20 -H 'Content-Type: text/plain' --data-binary @- http://127.0.0.1:9980/
echo
