# Star simulation, stepped once per frame by the 'frame' Execute DAT.
# Piano onsets ignite stars, long-term energy sets gravity and swirl,
# stars launch with orbital speed so they mostly fly past or circle each other;
# only slow, close encounters merge. Stars are drawn to bright gas in the AI nebula and are born
# in it; when flying, the whole field scales outward like the nebula. texture() packs state for GLSL.
import math
import numpy as np

N = 128
rng = np.random.default_rng()

alive = np.zeros(N, bool)
pos = np.zeros((N, 2), np.float32)
vel = np.zeros((N, 2), np.float32)
mass = np.zeros(N, np.float32)
rad = np.zeros(N, np.float32)
glow = np.zeros(N, np.float32)
life = np.zeros(N, np.float32)
hue = np.zeros(N, np.float32)
seed = np.zeros(N, np.float32)
age = np.zeros(N, np.float32)

# audio follower state
sig = {'pulse': 0.0, 'onsets': [], 'flight': 0.0, 'piano_pk': 1e-4, 'rest_pk': 1e-4, 'slow': 0.0, 'energy': 0.0, 'violin': 0.0, 'since_onset': 1.0}

def ctrl(name):
	return getattr(op('controls').par, name).eval()

ASPECT = 16 / 9
gas = {'lum': None, 'frame': -1}

def _gas():
	# luminance of the visible AI nebula, 64x36, refreshed every few frames (GPU readback is not free)
	if absTime.frame - gas['frame'] >= 6:
		gas['frame'] = absTime.frame
		small = op('gas_small')
		arr = small.numpyArray() if small is not None else None
		gas['lum'] = None if arr is None else arr[..., :3].mean(-1)
	return gas['lum']

def _cell(lum, p):
	h, w = lum.shape
	ix = np.clip(((p[..., 0] / ASPECT + 1) * 0.5 * (w - 1)).astype(int), 0, w - 1)
	iy = np.clip(((p[..., 1] + 1) * 0.5 * (h - 1)).astype(int), 0, h - 1)
	return iy, ix

def _norm(value, key):
	# adaptive gain: divide by a slowly decaying running peak so any track lands in 0..1
	sig[key] = max(value, sig[key] * 0.9995, 2e-3)
	return min(value / sig[key], 1.0)

def _pitch(source):
	spec = op(source).numpyArray()[0]
	if spec.max() <= 0:
		return 0.5
	return float(np.argmax(spec)) / max(len(spec) - 1, 1)

def spawn(strength, pitch):
	free = np.flatnonzero(~alive)
	i = free[0] if len(free) else int(np.argmin(glow + life))
	alive[i] = True
	# height still follows pitch; across the row, prefer bright gas (stars are born in clouds)
	cand = np.stack([rng.uniform(-ASPECT * 0.85, ASPECT * 0.85, 16),
		np.clip(pitch * 1.6 - 0.8 + rng.normal(0, 0.12, 16), -0.9, 0.9)], 1)
	lum = _gas()
	bias = ctrl('Gasspawn')
	if lum is not None and bias > 0:
		w = (lum[_cell(lum, cand)] + 0.02) ** (bias * 3)
		pos[i] = cand[rng.choice(16, p=w / w.sum())]
	else:
		pos[i] = cand[0]
	# start moving sideways around the current centre of mass, plus a random kick
	others = alive.copy()
	others[i] = False
	com = pos[others].mean(0) if others.any() else np.zeros(2, np.float32)
	rel = pos[i] - com
	tangent = np.array([-rel[1], rel[0]]) / (np.linalg.norm(rel) + 1e-3)
	launch = ctrl('Launch')
	vel[i] = tangent * launch * rng.choice([-1, 1]) * rng.uniform(0.5, 1.2) + rng.normal(0, launch * 0.4, 2)
	rad[i] = ctrl('Starsize') * (0.6 + strength) * (1.3 - 0.6 * pitch)
	mass[i] = rad[i] ** 2
	glow[i] = 1.6
	life[i] = 1.0
	hue[i] = np.clip(pitch + rng.normal(0, 0.08), 0, 1)
	seed[i] = rng.uniform(0, 6.283)
	age[i] = 0.0

def _merge():
	idx = np.flatnonzero(alive)
	if len(idx) < 2:
		return
	p = pos[idx]
	d = np.linalg.norm(p[:, None] - p[None], axis=-1)
	dv = np.linalg.norm(vel[idx][:, None] - vel[idx][None], axis=-1)
	# merge only when nearly overlapping AND slow relative to each other; fast ones fly past
	touch = (d < ctrl('Mergerange') * (rad[idx][:, None] + rad[idx][None])) & (dv < 0.08)
	np.fill_diagonal(touch, False)
	for a, b in zip(*np.nonzero(np.triu(touch))):
		i, j = idx[a], idx[b]
		if not (alive[i] and alive[j]):
			continue
		m = mass[i] + mass[j]
		pos[i] = (pos[i] * mass[i] + pos[j] * mass[j]) / m
		vel[i] = (vel[i] * mass[i] + vel[j] * mass[j]) / m
		hue[i] = (hue[i] * mass[i] + hue[j] * mass[j]) / m
		mass[i] = m
		rad[i] = min(math.sqrt(m), ctrl('Starsize') * 2.5)
		glow[i] = min(max(glow[i], glow[j]) + 0.8, 2.5)
		life[i] = max(life[i], life[j])
		alive[j] = False
		sig['merges'] = sig.get('merges', 0) + 1

def step():
	dt = 1.0 / me.time.rate

	piano_raw = op('piano_lvl')[0].eval()
	rest_raw = op('rest_lvl')[0].eval()
	rest = _norm(rest_raw, 'rest_pk')
	piano = _norm(piano_raw, 'piano_pk')
	# no piano in this track (stem is near silent): ignite stars from the other instruments
	pitch_src = 'piano_spec'
	if sig['piano_pk'] < 0.1 * sig['rest_pk']:
		piano = rest
		pitch_src = 'rest_spec'
	sig['violin'] += (rest - sig['violin']) * min(dt * 3, 1)
	sig['energy'] += (max(piano, rest) - sig['energy']) * min(dt / 6, 1)

	# onset: fast level jumps above its own slow average
	jump = piano - sig['slow']
	sig['slow'] += (piano - sig['slow']) * min(dt * 4, 1)
	sig['since_onset'] += dt
	stars_on = ctrl('Starson')
	# every onset is logged and kicks the pulse, even with stars off: the sky still hears the notes
	sig['pulse'] *= math.exp(-dt / 0.25)
	now = absTime.seconds
	if jump > ctrl('Sensitivity') and sig['since_onset'] > 0.09:
		sig['since_onset'] = 0.0
		strength = min(jump * 2, 1.0)
		sig['pulse'] = max(sig['pulse'], strength)
		sig['onsets'].append(now)
		if stars_on:
			spawn(strength, _pitch(pitch_src))
	sig['onsets'] = [t for t in sig['onsets'] if now - t < 4.0]

	energy = sig['energy']
	sig['flight'] += ctrl('Fly') * dt
	pull = ctrl('Gravity') * np.clip((energy - 0.2) / 0.6, 0, 1)

	idx = np.flatnonzero(alive)
	if len(idx):
		p = pos[idx]
		acc = np.zeros_like(p)
		if len(idx) > 1 and pull > 0:
			diff = p[None] - p[:, None]
			d2 = (diff ** 2).sum(-1) + 0.04
			acc += pull * (diff * (mass[idx][None, :, None] / d2[..., None] ** 1.5)).sum(1) * 40
		# swirl around the centre of mass grows with energy: sky turns into a galaxy
		com = (p * mass[idx][:, None]).sum(0) / mass[idx].sum()
		rel = p - com
		acc += ctrl('Swirl') * energy * np.stack([-rel[:, 1], rel[:, 0]], 1) * 0.3
		# when the music is quiet stars drift apart and the sky empties
		acc += ctrl('Drift') * (1 - energy) * rel
		# each star feels the pull slightly turned, by its own slowly wandering angle
		turn = ctrl('Scatter') * np.sin(absTime.seconds * 0.4 + seed[idx] * 3)
		c, s_ = np.cos(turn), np.sin(turn)
		acc = np.stack([acc[:, 0] * c - acc[:, 1] * s_, acc[:, 0] * s_ + acc[:, 1] * c], 1)
		# drawn up the brightness slope of the AI gas: stars gather on and flow along filaments
		lum = _gas()
		if lum is not None and ctrl('Gasattract') > 0:
			gy, gx = np.gradient(lum)
			cell = 2 * ASPECT / lum.shape[1]
			iy, ix = _cell(lum, p)
			acc += ctrl('Gasattract') * np.stack([gx[iy, ix], gy[iy, ix]], 1) / cell * 0.15
		vel[idx] = (vel[idx] + acc * dt) * (1 - dt * 0.15)
		pos[idx] += vel[idx] * dt
		# flying forward: everything expands from the centre at the same rate as the nebula zoom
		grow = math.exp(ctrl('Fly') * dt)
		pos[idx] *= grow
		rad[idx] = np.minimum(rad[idx] * grow, ctrl('Starsize') * 4)
		age[idx] += dt

		glow[idx] += (life[idx] * 0.7 - glow[idx]) * min(dt * 0.8, 1)
		life[idx] -= dt * (ctrl('Fade') * (1.3 - energy) if stars_on else 0.8)
		gone = (life < 0.02) | (np.abs(pos[:, 0]) > 2.3) | (np.abs(pos[:, 1]) > 1.4)
		alive[gone & alive] = False
		_merge()

def texture():
	# new stars swell in over Fadein seconds instead of popping
	x = np.clip(age / max(ctrl('Fadein'), 1e-3), 0, 1)
	birth = x * x * (3 - 2 * x)
	tex = np.zeros((3, N, 4), np.float32)
	tex[0, :, 0:2] = pos
	tex[0, :, 2] = rad * (0.4 + 0.6 * birth)
	tex[0, :, 3] = glow * birth
	tex[1, :, 0] = hue
	tex[1, :, 1] = seed
	tex[1, :, 2] = alive
	tex[2, :, 0:2] = vel
	return tex

def onset_rate():
	# notes per second over the last 4 seconds
	return len(sig['onsets']) / 4.0

def uniforms():
	return sig['violin'], sig['energy'], int(alive.sum())
