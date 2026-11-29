# Track switching for the stars project: a dropdown of mp3s from the "multy art" folder on the
# controls 'Track' page. Uses Demucs stems when they exist, otherwise plays the plain stereo file.
# 'Split' runs tools/split_track.sh in the background and switches to the stems when done.
import glob
import os
import subprocess
import unicodedata

ROOT = '/Users/polilya/Desktop/multy art'
AUDIO_EXT = ('.mp3', '.wav', '.aif', '.aiff', '.m4a', '.flac')

_split = {'proc': None, 'track': None}

def _p1():
	return op('/project1')

def _stems_path(track):
	return os.path.join(ROOT, 'stems', os.path.splitext(track)[0], 'stems4.wav')

def _status(text):
	op('/project1/controls').par.Status = text

def rescan():
	par = op('/project1/controls').par.Track
	current = par.eval()
	# macOS stores names decomposed (U + accent); normalize so typed names match the menu
	names = sorted(unicodedata.normalize('NFC', os.path.basename(f)) for f in glob.glob(ROOT + '/*') if f.lower().endswith(AUDIO_EXT))
	par.menuNames = names
	par.menuLabels = [n + ('   [stems]' if os.path.exists(_stems_path(n)) else '') for n in names]
	if current in names:
		par.val = current

def apply():
	p1 = _p1()
	c = p1.op('controls')
	track = c.par.Track.eval()
	if not track:
		return
	stems = _stems_path(track)
	use_stems = c.par.Usestems.eval() and os.path.exists(stems)

	p1.op('audio_in').par.file = stems if use_stems else os.path.join(ROOT, track)
	p1.op('piano_ch').par.channames = 'chan1 chan2'
	p1.op('rest_ch').par.channames = 'chan3 chan4' if use_stems else 'chan1 chan2'
	# stems play as piano + rest summed; a plain file goes straight to the speakers
	p1.op('speakers').inputConnectors[0].connect(p1.op('mixdown') if use_stems else p1.op('audio_in'))

	sim = p1.op('sim').module
	sim.sig['piano_pk'] = sim.sig['rest_pk'] = 1e-4
	_status(('stems: piano + rest' if use_stems else 'plain stereo (press Split for stems)') + ' — ' + track)

def split():
	if _split['proc'] and _split['proc'].poll() is None:
		_status('already splitting ' + _split['track'])
		return
	track = op('/project1/controls').par.Track.eval()
	log = open(os.path.join(ROOT, 'stems', 'split.log'), 'w')
	_split['proc'] = subprocess.Popen(['/bin/bash', ROOT + '/tools/split_track.sh', os.path.join(ROOT, track)],
		stdout=log, stderr=subprocess.STDOUT)
	_split['track'] = track
	_status('splitting ' + track + ' (a few minutes)...')

_scan = {'t': 0.0}

def poll():
	# pick up tracks dropped into the folder: rescan every 3 s (a cheap directory listing)
	if absTime.seconds - _scan['t'] > 3:
		_scan['t'] = absTime.seconds
		rescan()
	proc = _split['proc']
	if proc is None or proc.poll() is None:
		return
	_split['proc'] = None
	if proc.returncode != 0:
		_status('split failed, see stems/split.log')
		return
	rescan()
	if op('/project1/controls').par.Track.eval() == _split['track']:
		apply()
	else:
		_status('stems ready for ' + _split['track'])

def install():
	"""Add the Track page to controls and the DAT that reacts to it. Safe to run again."""
	p1 = _p1()
	c = p1.op('controls')
	if 'Track' not in [pg.name for pg in c.customPages]:
		page = c.appendCustomPage('Track')
		page.appendMenu('Track', label='Track')
		page.appendToggle('Usestems', label='Use Stems If Split')[0].default = True
		c.par.Usestems = True
		page.appendPulse('Split', label='Split Into Stems')
		page.appendPulse('Rescan', label='Rescan Folder')
		page.appendStr('Status', label='Status')[0].readOnly = True

	watch = p1.op('track_exec') or p1.create(parameterexecuteDAT, 'track_exec')
	watch.nodeX, watch.nodeY = -750, 500
	watch.par.op = c.path
	watch.par.pars = 'Track Usestems Split Rescan'
	watch.par.valuechange = True
	watch.par.onpulse = True
	watch.text = (
		"def onValueChange(par, prev):\n"
		"\top('track').module.apply()\n"
		"\treturn\n\n"
		"def onPulse(par):\n"
		"\tm = op('track').module\n"
		"\tm.split() if par.name == 'Split' else m.rescan()\n"
		"\treturn\n"
	)

	rescan()
	current = os.path.basename(os.path.dirname(p1.op('audio_in').par.file.eval()))
	for name in c.par.Track.menuNames:
		if os.path.splitext(name)[0] == current or name == os.path.basename(p1.op('audio_in').par.file.eval()):
			c.par.Track = name
	apply()
