# Builds the "stars" network in /project1: stems -> analysis -> star simulation -> GLSL sky -> trails + bloom.
# Re-running wipes /project1 and rebuilds it from scratch.
import glob
import os

ROOT = '/Users/polilya/Desktop/multy art'
HERE = ROOT + '/projects/stars'
W, H = 1280, 720
TRACK = TRACK if 'TRACK' in globals() else (sorted(glob.glob(ROOT + '/stems/*/stems4.wav')) or [ROOT + '/humano el.mp3'])[0]

p1 = op('/project1')
for c in list(p1.children):
	if c.valid:
		c.destroy()

def make(ty, name, x, y, **pars):
	n = p1.create(ty, name)
	n.nodeX, n.nodeY = x, y
	for k, v in pars.items():
		setattr(n.par, k, v)
	return n

def wire(*nodes):
	for a, b in zip(nodes, nodes[1:]):
		b.inputConnectors[len(b.inputs)].connect(a)

# --- controls ---
ctrl = make(baseCOMP, 'controls', -900, 500)
ctrl.color = (0.6, 0.3, 0.1)
page = ctrl.appendCustomPage('Controls')
def knob(name, label, val, lo, hi):
	p = page.appendFloat(name, label=label)[0]
	p.default = p.val = val
	p.normMin, p.normMax = lo, hi
knob('Sensitivity', 'Onset Threshold', 0.12, 0.02, 0.6)
knob('Starsize', 'Star Size', 0.035, 0.005, 0.12)
knob('Fade', 'Star Fade', 0.06, 0, 0.5)
knob('Gravity', 'Gravity', 0.6, 0, 3)
knob('Swirl', 'Galaxy Swirl', 0.5, 0, 3)
knob('Drift', 'Quiet Drift', 0.05, 0, 0.5)
knob('Corona', 'Corona', 1.0, 0, 3)
knob('Nebula', 'Nebula', 1.0, 0, 3)
knob('Merge', 'Merge Glow', 0.25, 0, 1)
knob('Exposure', 'Exposure', 1.6, 0.2, 5)
knob('Trails', 'Trail Length', 0.96, 0, 0.995)
knob('Trailglow', 'Trail Brightness', 0.7, 0, 2)
knob('Bloom', 'Bloom', 0.6, 0, 2)
knob('Launch', 'Launch Speed', 0.15, 0, 0.6)
knob('Scatter', 'Pull Scatter (rad)', 0.3, 0, 1.2)
knob('Mergerange', 'Merge Range', 0.18, 0, 0.6)
knob('Fadein', 'Fade In (sec)', 1.2, 0.05, 5)

# --- audio: 4-channel stems file (1-2 piano, 3-4 rest) or a plain stereo track ---
src = make(audiofileinCHOP, 'audio_in', -900, 0, file=TRACK, playmode='sequential', repeat='on')
src.cook(force=True)
stems = src.numChans >= 4
sel_p = make(selectCHOP, 'piano_ch', -750, 100, channames='chan1 chan2')
sel_r = make(selectCHOP, 'rest_ch', -750, -100, channames='chan3 chan4' if stems else 'chan1 chan2')
wire(src, sel_p)
src.outputConnectors[0].connect(sel_r)
speakers = make(audiodeviceoutCHOP, 'speakers', -450, 250)
if stems:
	mix = make(mathCHOP, 'mixdown', -600, 250, chopop='add')
	wire(sel_p, mix)
	sel_r.outputConnectors[0].connect(mix)
	wire(mix, speakers)
else:
	src.outputConnectors[0].connect(speakers)

piano = make(mathCHOP, 'piano', -600, 100, chanop='avg')
rest = make(mathCHOP, 'rest', -600, -100, chanop='avg')
wire(sel_p, piano)
wire(sel_r, rest)
wire(piano, make(analyzeCHOP, 'piano_rms', -450, 100, function='rmspower'), make(nullCHOP, 'piano_lvl', -300, 100))
wire(rest, make(analyzeCHOP, 'rest_rms', -450, -100, function='rmspower'), make(nullCHOP, 'rest_lvl', -300, -100))
spec = make(audiospectrumCHOP, 'piano_fft', -450, 0, fftsize='2048', frequencylog=True, highfreqboost=0)
piano.outputConnectors[0].connect(spec)
wire(spec, make(nullCHOP, 'piano_spec', -300, 0))
rspec = make(audiospectrumCHOP, 'rest_fft', -450, -200, fftsize='2048', frequencylog=True, highfreqboost=0)
rest.outputConnectors[0].connect(rspec)
wire(rspec, make(nullCHOP, 'rest_spec', -300, -200))

# --- simulation: python module synced to sim.py, stepped every frame ---
sim = make(textDAT, 'sim', -100, 300, file=HERE + '/sim.py', syncfile=True)
frame = make(executeDAT, 'frame', -100, 150, framestart=True, active=True)
frame.text = (
	"def onFrameStart(frame):\n"
	"\top('sim').module.step()\n"
	"\top('star_data').cook(force=True)\n"
	"\top('track').module.poll()\n"
	"\top('nebula').module.poll()\n"
	"\treturn\n"
)
data_cb = make(textDAT, 'star_data_cb', 50, 300)
data_cb.text = (
	"def onSetupParameters(scriptOp):\n"
	"\treturn\n\n"
	"def onCook(scriptOp):\n"
	"\tscriptOp.copyNumpyArray(op('sim').module.texture())\n"
	"\treturn\n"
)
data = make(scriptTOP, 'star_data', 50, 150, callbacks=data_cb.name, format='rgba32float')

# --- render ---
frag = make(textDAT, 'stars_frag', 200, 300, file=HERE + '/stars.frag', syncfile=True)
sky = make(glslTOP, 'sky', 200, 150, pixeldat=frag.name, outputresolution='custom', resolutionw=W, resolutionh=H, format='rgba16float')
wire(data, sky)
C = "op('controls').par.%s"
sky.par.vec0name = 'uA'
sky.par.vec0valuex.expr = 'absTime.seconds'
sky.par.vec0valuey.expr = "op('sim').module.uniforms()[0]"
sky.par.vec0valuez.expr = "op('sim').module.uniforms()[1]"
sky.par.vec0valuew.expr = C % 'Corona'
sky.par.vec1name = 'uB'
sky.par.vec1valuex.expr = C % 'Nebula'
sky.par.vec1valuey.expr = C % 'Exposure'
sky.par.vec1valuez.expr = "op('sim').module.uniforms()[2]"
sky.par.vec1valuew.expr = C % 'Merge'

sky.par.numcolorbufs = 2

# trails: only the star cores (shader output 1) are accumulated, so rays and nebula don't smear
cores = make(renderselectTOP, 'star_cores', 200, -50, top=sky.name, bufferindex=1)
trail_acc = make(compositeTOP, 'trail_acc', 400, -50, operand='maximum')
fb = make(feedbackTOP, 'feedback', 400, -200)
fade = make(levelTOP, 'trail_fade', 550, -200)
fade.par.opacity.expr = C % 'Trails'
wire(cores, trail_acc)
wire(cores, fb)
wire(fb, fade, trail_acc)
fb.par.top = trail_acc.name
trail_lvl = make(levelTOP, 'trail_amount', 550, -50)
trail_lvl.par.opacity.expr = C % 'Trailglow'
# a light blur joins the dots left by fast stars into a continuous line
trail_soft = make(blurTOP, 'trail_soft', 550, 50, size=4)
wire(trail_acc, trail_soft, trail_lvl)

mix_tr = make(compositeTOP, 'trails', 700, 150, operand='add')
wire(sky, mix_tr)
wire(trail_lvl, mix_tr)

glow = make(blurTOP, 'bloom_blur', 850, 150, size=40, preshrink=2)
glow_lvl = make(levelTOP, 'bloom_amount', 1000, 150)
glow_lvl.par.opacity.expr = C % 'Bloom'
wire(mix_tr, glow, glow_lvl)
final = make(compositeTOP, 'bloom', 1150, 300, operand='add')
wire(mix_tr, final)
wire(glow_lvl, final)
out = make(nullTOP, 'out', 1300, 300)
wire(final, out)
out.color = (0.5, 0.3, 0.8)
out.viewer = True
out.display = True

# track dropdown, stems switching and background splitting (see track.py)
track = make(textDAT, 'track', -600, 500, file=HERE + '/track.py', syncfile=True)
track.module.install()

# AI nebula: generator process, prompt per phrase, crossfade into the sky shader (see nebula.py)
nebula = make(textDAT, 'nebula', -300, 500, file=HERE + '/nebula.py', syncfile=True)
nebula.module.install()

print('built', len(p1.children), 'nodes; stems' if stems else 'nodes; plain stereo', os.path.basename(os.path.dirname(TRACK)) or TRACK)
