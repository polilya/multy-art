# Save / load slider presets of /project1/controls as JSON files in this folder.
# In TouchDesigner's Textport:
#   exec(open('/Users/polilya/Desktop/multy art/projects/stars/presets/presets.py').read())
#   save('calm')      load('default')
import json
import os

PRESET_DIR = '/Users/polilya/Desktop/multy art/projects/stars/presets'

def save(name):
	values = {p.name: p.eval() for p in op('/project1/controls').customPars}
	json.dump(values, open(os.path.join(PRESET_DIR, name + '.json'), 'w'), indent=2)
	print('saved preset', name)

def load(name):
	values = json.load(open(os.path.join(PRESET_DIR, name + '.json')))
	c = op('/project1/controls')
	for k, v in values.items():
		if hasattr(c.par, k):
			getattr(c.par, k).val = v
	print('loaded preset', name)
