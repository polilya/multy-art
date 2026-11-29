# AI nebula for the stars project. Talks to tools/nebula_gen.py through files in ./nebula:
# every musical "phrase" (Phrase seconds, or sooner when the energy shifts a lot) we ask for a new sky
# whose prompt follows the music; the finished image crossfades in over Crossfade seconds.
# Stars feed back into the sky: their glow and trails are stamped onto the previous image before it is
# repainted, so gas lights up where stars live, and crowding or merges change the prompt.
# Flying: each slot zooms in from the moment it appears, and every new image is painted from the
# zoomed-in centre of the previous one, so the camera seems to travel forward without end.
import json
import math
import os
import subprocess
import time

ROOT = '/Users/polilya/Desktop/multy art'
DIR = ROOT + '/projects/stars/nebula'
PY = ROOT + '/tools/venv/bin/python'

st = {'extra_from': None, 'extra_to': None, 'morph_start': -1e9, 'loud_hist': [], 'req_rate': 0.0, 'count': 0, 'fade_len': 6.0, 'pending_fade': 6.0, 'flight_a': 0.0, 'flight_b': 0.0, 'req_merges': 0, 'proc': None, 'started': -1e9, 'req_id': 0, 'req_time': -1e9, 'req_energy': 0.0, 'req_mood': None,
	'loaded_id': 0, 'slot': 'b', 'fade_from': 0.0, 'fade_start': -1e9, 'fresh': True}

def _p1():
	return op('/project1')

def _c():
	return op('/project1/controls')

def _status(text):
	_c().par.Aistatus = text

def _read(name):
	try:
		return json.load(open(os.path.join(DIR, name)))
	except (OSError, ValueError):
		return None

def _alive(pid):
	try:
		os.kill(pid, 0)
		return True
	except (OSError, TypeError):
		return False

def start():
	os.makedirs(DIR, exist_ok=True)
	s = _read('status.json')
	if st['proc'] and st['proc'].poll() is None or (s and _alive(s.get('pid'))):
		return
	# don't hammer a generator that keeps crashing: retry at most every 30 s
	if time.time() - st['started'] < 30:
		return
	st['started'] = time.time()
	log = open(os.path.join(DIR, 'generator.log'), 'w')
	st['proc'] = subprocess.Popen([PY, ROOT + '/tools/nebula_gen.py', DIR], stdout=log, stderr=subprocess.STDOUT)
	st['fresh'] = True
	_status('starting generator...')

def stop():
	s = _read('status.json')
	if st['proc'] and st['proc'].poll() is None:
		st['proc'].terminate()
	elif s and _alive(s.get('pid')):
		os.kill(s['pid'], 15)
	st['proc'] = None
	st['started'] = -1e9  # a manual off/on restarts immediately
	try:
		os.remove(os.path.join(DIR, 'status.json'))
	except OSError:
		pass
	_status('generator off')

def _flight():
	return _p1().op('sim').module.sig['flight']

def zoom(slot):
	# capped: if the generator lags, the sky pauses at 2.5x instead of turning to mush
	return min(math.exp(max(_flight() - st['flight_' + slot], 0.0)), 2.5)

def _mood(energy):
	return 'empty' if energy < 0.25 else 'calm' if energy < 0.55 else 'galaxy'

def prompt(energy, violin, pitch, stars=0, merges=0, rate=0.0, extra=''):
	mood = _mood(energy)
	# how busy the notes are decides the texture: this goes first, where the model listens most
	texture = ('billowing turbulent gas clouds, fine detail' if rate > 3 else
		'rippling layered gas, fine detail' if rate > 1 else 'still calm sparse gas, quiet')
	scene = {
		'empty': 'almost empty dark deep space, very faint thin wisps of gas, vast emptiness',
		'calm': 'delicate nebula clouds, flowing filaments of glowing gas, dark dust lanes',
		'galaxy': 'luminous galaxy core, swirling spiral arms, dense glowing gas clouds, star forming region',
	}[mood]
	palette = ('warm amber, gold and crimson' if pitch < 0.35 else
		'violet, magenta and soft rose' if pitch < 0.65 else 'cold teal, cyan and deep blue')
	parts = ([extra] if extra else []) + [texture, scene, palette + ' colors']
	if violin > 0.5:
		parts.append('long silky flowing streams')
	if rate > 2:
		parts.append('scattered tiny bright stars')
	if stars > 25:
		parts.append('dense young star cluster, gas lit by many bright stars')
	if merges >= 2:
		parts.append('supernova remnant, glowing expanding shockwave shells')
	parts.append('astrophotography, black background, fine detail')
	return ', '.join(parts), mood

def request(force_fresh=False, accent=False):
	sim = _p1().op('sim').module
	energy, violin = sim.sig['energy'], sim.sig['violin']
	lit = sim.alive & (sim.age > 0.5)
	pitch = float(sim.hue[lit].mean()) if lit.any() else 0.5
	merges = sim.sig.get('merges', 0)
	rate = sim.onset_rate()
	now = absTime.seconds
	# a new Extra Prompt seeps in: the generator blends old and new prompt over Prompt Morph seconds
	extra = _c().par.Promptextra.eval().strip()
	if st['extra_to'] is None:
		st['extra_from'] = st['extra_to'] = extra
	if extra != st['extra_to']:
		st['extra_from'], st['extra_to'], st['morph_start'] = st['extra_to'], extra, now
	mix = min(max((now - st['morph_start']) / max(_c().par.Promptmorph.eval(), 0.1), 0.0), 1.0)
	args = (energy, violin, pitch, int(sim.alive.sum()), merges - st['req_merges'], rate)
	text, mood = prompt(*args, extra=st['extra_to'])
	text_from = prompt(*args, extra=st['extra_from'])[0] if mix < 1 else None
	st['req_merges'] = merges
	# ids from the clock stay unique even after this module reloads and the generator keeps running
	st['req_id'] = max(st['req_id'] + 1, int(time.time() * 10))
	fresh = st['fresh'] or force_fresh
	# a musical accent or a change of mood repaints more of the sky; otherwise it drifts.
	# every 5th repaint is a little stronger too, so detail is rebuilt before it smooths out
	st['count'] += 1
	strength = _c().par.Change.eval()
	if accent:
		strength = strength * 1.5 + 0.1
	if mood != st['req_mood']:
		strength = max(strength, 0.8)
	if st['count'] % 5 == 0:
		strength += 0.15
	# flying: the more the current sky has been stretched, the more boldly detail is reinvented
	z = zoom(st['slot'])
	fly = _c().par.Fly.eval()
	strength += 0.4 * math.log(max(z, 1.0))
	if text_from:
		strength = min(strength, 0.45)  # while a prompt morphs, rebuild gently instead of jumping
	cross = _c().par.Crossfade.eval()
	st['pending_fade'] = max(0.8, cross * 0.25) if accent else cross
	if fly > 0:
		# repaints come about every ln(1.25)/fly s; finish the fade well before the next one
		st['pending_fade'] = min(st['pending_fade'], max(0.8, 0.5 * (0.22 / fly + 1.3)))
	req = {'id': st['req_id'], 'prompt': text, 'seed': st['req_id'] * 7919, 'strength': min(strength, 0.85), 'fresh': fresh}
	if text_from:
		req.update(prompt_from=text_from, mix=mix)
	weight = _c().par.Starinfluence.eval()
	if weight > 0:
		# star glow + trails as the painter's hint of where the light is
		stars_png = os.path.join(DIR, 'stars_%d.png' % st['req_id'])
		_p1().op('trail_acc').save(stars_png)
		req.update(stars=stars_png, star_weight=weight)
	# paint from the centre of the current sky, zoomed as far as it will be when the new one appears
	req['zoom'] = z * math.exp(fly * 1.5)
	tmp = os.path.join(DIR, 'request.json.tmp')
	json.dump(req, open(tmp, 'w'))
	os.replace(tmp, os.path.join(DIR, 'request.json'))
	st.update(req_time=absTime.seconds, req_energy=energy, req_mood=mood, req_rate=rate, fresh=False)
	morph = ' [morph %d%%]' % (mix * 100) if text_from else ''
	_status(('ACCENT ' if accent else '') + 'painting #%d%s: %s' % (st['req_id'], morph, text[:60]))

def poll():
	c = _c()
	now = absTime.seconds
	_fade(now)
	if not c.par.Aion.eval():
		return
	s = _read('status.json')
	if not s or s.get('state') != 'ready' or not _alive(s.get('pid')):
		if st['proc'] and st['proc'].poll() is not None:
			_status('generator stopped, see nebula/generator.log')
		start()
		return

	ready = _read('ready.json')
	if ready and ready['id'] > st['loaded_id'] and os.path.exists(ready['file']):
		st['loaded_id'] = ready['id']
		st['slot'] = 'a' if st['slot'] == 'b' else 'b'
		_p1().op('neb_' + st['slot']).par.file = ready['file']
		st['flight_' + st['slot']] = _flight()
		st['fade_from'] = _p1().op('neb_mix').par.cross.eval()
		st['fade_start'] = now
		st['fade_len'] = st['pending_fade']
		_status('showing #%d (%.1fs to paint)' % (ready['id'], ready['secs']))

	sim = _p1().op('sim').module
	loud = max(sim.sig['slow'], sim.sig['violin'])
	st['loud_hist'] = [(t, v) for t, v in st['loud_hist'] if now - t < 2.0] + [(now, loud)]
	# accent: loudness rose fast in the last 2 s, or the notes suddenly got busier
	rise = loud - min(v for _, v in st['loud_hist'])
	accent = c.par.Reactive.eval() * (rise * 2 + max(sim.onset_rate() - st['req_rate'], 0) * 0.3)

	busy = st['req_id'] > st['loaded_id']
	waited = now - st['req_time']
	if busy:
		return
	if waited > 2.0 and accent > 0.6:
		request(accent=True)
	elif c.par.Fly.eval() > 0 and waited > 1.0 and zoom(st['slot']) > 1.25:
		# flying: repaint as soon as the sky has stretched by a quarter, before it blurs
		request()
	elif waited > c.par.Phrase.eval() or (waited > 4 and abs(sim.sig['energy'] - st['req_energy']) > 0.25):
		request()

def _fade(now):
	# cross 0 shows neb_a, 1 shows neb_b
	target = 1.0 if st['slot'] == 'b' else 0.0
	k = min((now - st['fade_start']) / max(st['fade_len'], 0.1), 1.0)
	k = k * k * (3 - 2 * k)
	_p1().op('neb_mix').par.cross = st['fade_from'] + (target - st['fade_from']) * k

def _knob(page, name, label, val, lo, hi):
	c = _c()
	if hasattr(c.par, name):
		return
	p = page.appendFloat(name, label=label)[0]
	p.default = p.val = val
	p.normMin, p.normMax = lo, hi

def _page(name):
	c = _c()
	names = [pg.name for pg in c.customPages]
	return c.customPages[names.index(name)] if name in names else c.appendCustomPage(name)

def install_flow():
	"""Gas flow field: stars drag, curl and lens the nebula as they pass (see flow.frag)."""
	p1 = _p1()
	links = _page('Flight & Links')
	_knob(links, 'Distort', 'Gas Distortion', 1.0, 0, 4)
	_knob(links, 'Wakepush', 'Wake Strength', 0.5, 0, 4)
	_knob(links, 'Wakekeep', 'Wake Persistence', 0.97, 0.8, 0.995)
	_knob(links, 'Lens', 'Star Lensing', 0.6, 0, 3)
	ai = _page('Nebula AI')
	_knob(ai, 'Aipulse', 'Pulse On Notes', 1.0, 0, 3)
	_knob(ai, 'Reactive', 'Repaint On Music', 1.0, 0, 3)
	_knob(ai, 'Promptmorph', 'Prompt Morph (sec)', 30, 1, 120)
	_knob(links, 'Detail', 'Flying Gas Detail', 0.6, 0, 2)

	W, H = 640, 360
	seed = p1.op('flow_seed') or p1.create(constantTOP, 'flow_seed')
	seed.nodeX, seed.nodeY = 50, -550
	seed.par.colorr = seed.par.colorg = seed.par.colorb = 0
	seed.par.outputresolution = 'custom'
	seed.par.resolutionw, seed.par.resolutionh = W, H
	seed.par.format = 'rgba16float'
	fb = p1.op('flow_fb') or p1.create(feedbackTOP, 'flow_fb')
	fb.nodeX, fb.nodeY = 200, -550
	fb.inputConnectors[0].connect(seed)
	# a little diffusion each frame keeps the wake smooth like smoke instead of grainy
	soften = p1.op('flow_blur') or p1.create(blurTOP, 'flow_blur')
	soften.nodeX, soften.nodeY = 275, -650
	soften.par.size = 3
	soften.inputConnectors[0].connect(fb)
	frag = p1.op('flow_frag') or p1.create(textDAT, 'flow_frag')
	frag.nodeX, frag.nodeY = 350, -400
	frag.par.file = DIR.replace('/nebula', '') + '/flow.frag'
	frag.par.syncfile = True
	flow = p1.op('gas_flow') or p1.create(glslTOP, 'gas_flow')
	flow.nodeX, flow.nodeY = 350, -550
	flow.par.pixeldat = frag.name
	flow.par.outputresolution = 'custom'
	flow.par.resolutionw, flow.par.resolutionh = W, H
	flow.par.format = 'rgba16float'
	flow.inputConnectors[0].connect(p1.op('star_data'))
	flow.inputConnectors[1].connect(soften)
	fb.par.top = flow.name
	flow.par.vec0name = 'uF'
	flow.par.vec0valuex.expr = "op('controls').par.Wakepush"
	flow.par.vec0valuey.expr = "op('controls').par.Wakekeep"
	flow.par.vec0valuez.expr = "op('controls').par.Lens"
	flow.par.vec0valuew.expr = "1.0 / me.time.rate"

	sky = p1.op('sky')
	# the GLSL TOP has no free wire input left, so the flow field joins through 'tops' (sTD2DInputs[3])
	sky.par.tops = flow.name
	# gas pushed past the image edge mirrors back instead of tearing to black
	sky.par.inputextenduv = 'mirror'
	sky.seq.vec.numBlocks = max(sky.seq.vec.numBlocks, 6)
	sky.par.vec5name = 'uG'
	sky.par.vec5valuex.expr = "op('controls').par.Distort"
	sky.par.vec5valuey.expr = "op('sim').module.sig['pulse'] * op('controls').par.Aipulse"
	sky.par.vec5valuez.expr = "op('controls').par.Detail"

def install():
	"""Add the 'Nebula AI' page and the image nodes. Safe to run again."""
	p1 = _p1()
	c = _c()
	if 'Nebula AI' not in [pg.name for pg in c.customPages]:
		page = c.appendCustomPage('Nebula AI')
		page.appendToggle('Aion', label='AI Nebula On')
		def knob(name, label, val, lo, hi):
			p = page.appendFloat(name, label=label)[0]
			p.default = p.val = val
			p.normMin, p.normMax = lo, hi
		knob('Aimix', 'AI vs Procedural', 0.85, 0, 1)
		knob('Aibright', 'AI Brightness', 0.8, 0, 3)
		knob('Phrase', 'Phrase Length (sec)', 16, 4, 60)
		knob('Crossfade', 'Crossfade (sec)', 6, 0.5, 20)
		knob('Change', 'Change Per Phrase', 0.45, 0.2, 0.9)
		knob('Flow', 'Cloud Flow', 1.0, 0, 4)
		knob('Starinfluence', 'Star Influence', 0.7, 0, 2)
		page.appendStr('Promptextra', label='Extra Prompt')
		page.appendPulse('Newsky', label='New Sky Now')
		page.appendStr('Aistatus', label='Status')[0].readOnly = True

	if not hasattr(c.par, 'Starinfluence'):
		p = c.customPages[[pg.name for pg in c.customPages].index('Nebula AI')].appendFloat('Starinfluence', label='Star Influence')[0]
		p.default = p.val = 0.7
		p.normMin, p.normMax = 0, 2

	for name, x in (('neb_a', 0), ('neb_b', 0)):
		n = p1.op(name) or p1.create(moviefileinTOP, name)
		n.nodeX, n.nodeY = x, 450 if name == 'neb_a' else 380
	mix = p1.op('neb_mix') or p1.create(crossTOP, 'neb_mix')
	mix.nodeX, mix.nodeY = 150, 420
	if not mix.inputs:
		mix.inputConnectors[0].connect(p1.op('neb_a'))
		mix.inputConnectors[1].connect(p1.op('neb_b'))
	sky = p1.op('sky')
	# shader input 1 = slot A, input 2 = slot B; neb_mix only keeps the crossfade value
	sky.inputConnectors[1].connect(p1.op('neb_a'))
	if len(sky.inputs) < 3:
		sky.inputConnectors[2].connect(p1.op('neb_b'))
	else:
		sky.inputConnectors[2].connect(p1.op('neb_b'))
	sky.seq.vec.numBlocks = max(sky.seq.vec.numBlocks, 5)
	sky.par.vec3name = 'uD'
	sky.par.vec3valuex.expr = "op('neb_mix').par.cross"
	sky.par.vec3valuey.expr = "op('nebula').module.zoom('a')"
	sky.par.vec3valuez.expr = "op('nebula').module.zoom('b')"
	sky.par.vec3valuew.expr = "op('controls').par.Gaslight"
	sky.par.vec4name = 'uE'
	sky.par.vec4valuex.expr = "op('sim').module.sig['flight']"

	# the visible AI gas, shrunk to 64x36 for sim.py to read stars' pull and birthplaces from
	sky.par.numcolorbufs = 3
	gas_view = p1.op('gas_view') or p1.create(renderselectTOP, 'gas_view')
	gas_view.nodeX, gas_view.nodeY = 200, -350
	gas_view.par.top = sky.name
	gas_view.par.bufferindex = 2
	small = p1.op('gas_small') or p1.create(levelTOP, 'gas_small')
	small.nodeX, small.nodeY = 350, -350
	small.par.outputresolution = 'custom'
	small.par.resolutionw, small.par.resolutionh = 64, 36
	small.inputConnectors[0].connect(gas_view)
	sky.par.vec2name = 'uC'
	sky.par.vec2valuex.expr = "op('controls').par.Aimix * op('controls').par.Aion"
	sky.par.vec2valuey.expr = "op('controls').par.Aibright"
	sky.par.vec2valuez.expr = "op('controls').par.Flow"

	watch = p1.op('nebula_exec') or p1.create(parameterexecuteDAT, 'nebula_exec')
	watch.nodeX, watch.nodeY = -450, 500
	watch.par.op = c.path
	watch.par.pars = 'Aion Newsky'
	watch.par.valuechange = True
	watch.par.onpulse = True
	watch.text = (
		"def onValueChange(par, prev):\n"
		"\tm = op('nebula').module\n"
		"\tm.start() if par.eval() else m.stop()\n"
		"\treturn\n\n"
		"def onPulse(par):\n"
		"\top('nebula').module.request(force_fresh=True)\n"
		"\treturn\n"
	)
