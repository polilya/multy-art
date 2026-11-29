# Nebula generator for the stars project. Runs as its own process next to TouchDesigner.
# TD writes <dir>/request.json {"id", "prompt", "seed", "strength", "fresh"};
# we answer with <dir>/gen_<id>.png and <dir>/ready.json {"id", "file", "secs"}.
# Each image continues the previous one (img2img) unless "fresh", so the sky evolves instead of jumping.
# With "prompt_from" and "mix" the two prompts' text embeddings are blended, so a new prompt seeps in.
import glob
import json
import os
import sys
import time

import numpy as np
import torch
from PIL import Image, ImageChops, ImageFilter
from diffusers import AutoPipelineForImage2Image, AutoPipelineForText2Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'projects', 'stars', 'nebula')
W, H = 768, 432
KEEP = 20

def write_json(name, data):
	tmp = os.path.join(OUT, name + '.tmp')
	json.dump(data, open(tmp, 'w'))
	os.replace(tmp, os.path.join(OUT, name))

def model_path():
	return os.path.join(ROOT, 'tools', 'models', 'sd-turbo')

def stamp_stars(sky, stars_png, weight):
	# screen the star glow and trails onto the sky, so the repaint grows gas where the stars are:
	# a wide soft glow seeds clouds, a tighter one keeps the trails' paths as filaments
	src = Image.open(stars_png).convert('RGB').resize(sky.size)
	os.remove(stars_png)
	wide = src.filter(ImageFilter.GaussianBlur(14)).point(lambda v: min(255, int(v * weight * 1.4)))
	tight = src.filter(ImageFilter.GaussianBlur(3)).point(lambda v: min(255, int(v * weight)))
	return ImageChops.screen(ImageChops.screen(sky, wide), tight)

def refresh_detail(img, seed):
	# repainting a repaint slowly smooths everything out; sharpen and add fine grain first,
	# which the model turns back into small filaments and sparkles
	img = img.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=3))
	rng = np.random.default_rng(seed)
	arr = np.asarray(img, np.float32) + rng.normal(0, 2.5, (img.size[1], img.size[0], 1))
	return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

def zoom_in(img, factor):
	# crop the centre by 1/factor and scale back up: the next sky is painted closer in
	if factor <= 1.001:
		return img
	w, h = img.size
	cw, ch = w / factor, h / factor
	box = ((w - cw) / 2, (h - ch) / 2, (w + cw) / 2, (h + ch) / 2)
	return img.resize((w, h), Image.LANCZOS, box=box)

def embed(pipe, text, cache={}):
	if text not in cache:
		if len(cache) > 64:
			cache.clear()
		cache[text] = pipe.encode_prompt(text, pipe.device, 1, False)[0]
	return cache[text]

def main():
	os.makedirs(OUT, exist_ok=True)
	write_json('status.json', {'state': 'loading', 'pid': os.getpid()})
	device = 'mps' if torch.backends.mps.is_available() else 'cpu'
	dtype = torch.float16 if device == 'mps' else torch.float32
	t2i = AutoPipelineForText2Image.from_pretrained(model_path(), torch_dtype=dtype, variant='fp16').to(device)
	t2i.set_progress_bar_config(disable=True)
	i2i = AutoPipelineForImage2Image.from_pipe(t2i)
	write_json('status.json', {'state': 'ready', 'pid': os.getpid(), 'device': device})

	last_id, prev = -1, None
	parent = os.getppid()
	while True:
		# TouchDesigner quit: we were re-parented, so stop instead of holding memory forever
		if os.getppid() != parent:
			return
		try:
			req = json.load(open(os.path.join(OUT, 'request.json')))
		except (OSError, ValueError):
			time.sleep(0.2)
			continue
		if req['id'] == last_id:
			time.sleep(0.2)
			continue
		last_id = req['id']
		t0 = time.time()
		gen = torch.Generator('cpu').manual_seed(int(req.get('seed', 0)))
		emb = embed(t2i, req['prompt'])
		if req.get('prompt_from') and float(req.get('mix', 1.0)) < 1.0:
			emb = torch.lerp(embed(t2i, req['prompt_from']), emb, float(req['mix']))
		if prev is None or req.get('fresh'):
			img = t2i(prompt_embeds=emb, width=W, height=H, num_inference_steps=1, guidance_scale=0.0, generator=gen).images[0]
		else:
			prev = zoom_in(prev, float(req.get('zoom', 1.0)))
			if req.get('stars') and os.path.exists(req['stars']):
				prev = stamp_stars(prev, req['stars'], float(req.get('star_weight', 0.7)))
			prev = refresh_detail(prev, int(req.get('seed', 0)) % (2 ** 32))
			strength = float(req.get('strength', 0.55))
			steps = max(2, int(round(1 / max(strength, 0.1))) + 1)
			img = i2i(prompt_embeds=emb, image=prev, strength=strength, num_inference_steps=steps, guidance_scale=0.0, generator=gen).images[0]
		prev = img
		path = os.path.join(OUT, 'gen_%05d.png' % last_id)
		img.save(path + '.tmp.png')
		os.replace(path + '.tmp.png', path)
		write_json('ready.json', {'id': last_id, 'file': path, 'secs': round(time.time() - t0, 2)})
		for old in sorted(glob.glob(os.path.join(OUT, 'gen_*.png')))[:-KEEP] + glob.glob(os.path.join(OUT, 'stars_*.png')):
			os.remove(old)

if __name__ == '__main__':
	main()
