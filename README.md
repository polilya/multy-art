# ✦ stars — music that lights up the sky

Real-time, music-reactive space visuals in **TouchDesigner**, with an **AI nebula** painted live by SD-Turbo on a MacBook (Apple Silicon).
Calm violin and piano music becomes a sky: every note ignites a star, phrases reshape the gas, and the louder the music, the more the stars gather into galaxies.

![hero](docs/hero.jpg)

---

## What it does

| | |
|---|---|
| ![stars](docs/stars.jpg) | **Notes become stars.** The track is split into piano and the rest of the band (Demucs). Each piano attack ignites a star with a halo, a corona and diffraction rays. The pitch sets its height and color, and loudness sets its size. |
| ![orbits](docs/orbits.jpg) | **Stars move by physics.** Gravity and a galactic swirl grow with the music's energy. Stars are born with orbital speed, so they mostly fly past or circle each other. Only slow, close encounters merge. In quiet passages they drift apart and the sky empties. |
| ![nebula](docs/nebula.jpg) | **The AI nebula listens too.** SD-Turbo repaints the sky image-to-image from its previous frame. The prompt is built from the music (tempo, mood, pitch, density of notes), and new prompts morph in smoothly through text-embedding blending. Strong accents make it repaint harder. |
| ![storm](docs/storm.jpg) | **Stars and gas are coupled.** Passing stars drag and curl the gas like smoke (a flow-field feedback shader) and lens it while they're near. Their glow is stamped into the next AI frame, so clouds grow where stars have been. Stars are born in bright gas and slide along its filaments. |
| ![flight](docs/flight.jpg) | **First-person flight.** The field expands from the center while the AI keeps zooming into its own image, repainting fresh detail as you fly in. |

## How it works

```
audio ──► Demucs stems ──► onsets · pitch · energy ──► star simulation (numpy, 128 bodies)
                                   │                          │
                                   ▼                          ▼
                       music-driven prompt          star texture ──► flow field (GLSL)
                                   │                          │              │
                                   ▼                          ▼              ▼
             SD-Turbo img2img (separate process) ──► sky shader: stars + AI nebula + dust ──► bloom ──► out
                                   ▲                          │
                                   └──── star glow stamped ◄──┘
```

## Files

| Path | What it is |
|---|---|
| `projects/stars/stars_final.toe`, `stars_v8.*.toe` | The TouchDesigner project |
| `projects/stars/build_stars.py` | Rebuilds the whole network from scratch |
| `projects/stars/sim.py` | Star simulation: onsets → stars, gravity, swirl, merges, flight |
| `projects/stars/stars.frag` | Sky shader: stars, halos, rays, trails, nebula, dust |
| `projects/stars/flow.frag` | Gas flow field: wakes, vortices and the lens from passing stars |
| `projects/stars/nebula.py` · `tools/nebula_gen.py` | AI nebula: prompt from music, morphing, zoom, star stamping |
| `projects/stars/track.py` · `tools/split_track.sh` | Track picker (auto-scans the folder) and piano/rest stem split |
| `projects/stars/presets/` | Saved control settings (`default.json` = original values) |
| `td_bridge/` | Localhost bridge for driving TouchDesigner from scripts |

## Setup

1. Install **TouchDesigner 2025.x** (the free Non-Commercial license works).
2. Python tools (needs PyTorch):
   ```bash
   python3 -m venv --system-site-packages tools/venv
   tools/venv/bin/pip install demucs soundfile diffusers==0.32.2 huggingface_hub==0.27.1
   ```
3. Download [`stabilityai/sd-turbo`](https://huggingface.co/stabilityai/sd-turbo) (fp16) into `tools/models/sd-turbo/`.
4. Put audio files into the repo root and open `projects/stars/stars_final.toe`. Pick a track on the **Track** page of `controls`, and press **Split Into Stems** to drive the stars from the piano.
5. Optional bridge: put any secret string in `td_bridge/.token`, then run this in the TouchDesigner Textport:
   `exec(open('<path>/td_bridge/setup_bridge.py').read())`

All knobs live on the `controls` component: star size, launch speed, gravity, swirl, merging, flight, gas coupling, AI pulse, prompt morph time, extra prompt and more.

Music, stems, model weights and generated images are not included.

---

Built step by step with [Claude Code](https://claude.com/claude-code).
