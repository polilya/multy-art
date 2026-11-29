# multy art — stars

Music-reactive generative space visuals in TouchDesigner (macOS, Apple Silicon), built together with Claude.

Calm violin/piano music ignites stars (halos, coronas, trails, orbits, merges) over an AI nebula painted live by SD-Turbo. Stars distort the gas as they pass, the sky changes with musical phrases, and there is first-person flight through it.

![preview](projects/stars/preview.png)

## Files
- `projects/stars/stars_final.toe`, `stars_v8.*.toe` — the TouchDesigner project
- `projects/stars/sim.py` — star simulation (onsets → stars, gravity, swirl, merges, flight)
- `projects/stars/stars.frag`, `flow.frag` — sky shader and gas flow field
- `projects/stars/nebula.py` + `tools/nebula_gen.py` — AI nebula (SD-Turbo img2img, prompt morphing, infinite zoom)
- `projects/stars/track.py`, `tools/split_track.sh` — track picker and piano/rest stem split (Demucs)
- `projects/stars/presets/` — saved control settings
- `td_bridge/` — localhost bridge for driving TD from scripts

## Setup
1. TouchDesigner 2025.x.
2. Python tools: `python3 -m venv --system-site-packages tools/venv && tools/venv/bin/pip install demucs soundfile diffusers==0.32.2 huggingface_hub==0.27.1` (needs torch).
3. Model: download `stabilityai/sd-turbo` (fp16) into `tools/models/sd-turbo/`.
4. Put audio files in the repo root; `tools/split_track.sh <file>` splits piano / rest stems into `stems/`.
5. Bridge (optional): create `td_bridge/.token` with any secret string, then in the TD Textport run `exec(open('<path>/td_bridge/setup_bridge.py').read())`.

Not in the repo: music, stems, venv, model weights, the bridge token, generated images.
