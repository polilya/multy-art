#!/bin/bash
# Split a track into piano / everything-else with Demucs and pack both stems
# into one 4-channel wav (1-2 piano, 3-4 rest) so TouchDesigner plays them in sync.
# Usage: tools/split_track.sh "song.mp3"
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
IN="$1"
NAME="$(basename "${IN%.*}")"
WORK="$ROOT/stems/$NAME"
mkdir -p "$WORK"

afconvert -f WAVE -d LEI16@44100 "$IN" "$WORK/original.wav"
"$ROOT/tools/venv/bin/python" -m demucs -n htdemucs_6s --two-stems piano -d cpu -o "$WORK/demucs" "$WORK/original.wav"

"$ROOT/tools/venv/bin/python" - "$WORK" <<'EOF'
import sys, numpy as np, soundfile as sf
work = sys.argv[1]
piano, sr = sf.read(f'{work}/demucs/htdemucs_6s/original/piano.wav')
rest, _ = sf.read(f'{work}/demucs/htdemucs_6s/original/no_piano.wav')
n = min(len(piano), len(rest))
sf.write(f'{work}/stems4.wav', np.hstack([piano[:n], rest[:n]]).astype('float32'), sr, subtype='FLOAT')
print('wrote', f'{work}/stems4.wav', n / sr, 'sec')
EOF
