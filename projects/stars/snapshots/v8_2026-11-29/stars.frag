// Night sky: nebula + twinkling dust, then every simulated star as core, halo, corona ring and rays.
// Output 0: full image. Output 1: star cores only, used to draw motion trails.
// Output 2: the visible AI gas, read back by sim.py so stars can follow it.
// Input 0: star data from sim.py (row 0: x, y, radius, glow; row 1: hue, seed, alive).
// Inputs 1, 2: the two AI nebula slots; nebula.py crossfades them and zooms each while flying.
// Input 3: gas flow field from flow.frag (RG lingering wake, BA instant lens), in world units.
uniform vec4 uA;   // time, violin, energy, corona
uniform vec4 uB;   // nebula, exposure, stars, merge glow
uniform vec3 uC;   // AI mix, AI brightness, cloud flow
uniform vec4 uD;   // slot crossfade, slot A zoom, slot B zoom, how much stars light the gas
uniform vec4 uE;   // flight distance (log zoom travelled)
uniform vec4 uG;   // gas distortion, note pulse, flying detail
out vec4 fragColor[TD_NUM_COLOR_BUFFERS];

vec3 hue2rgb(float h)
{
	return clamp(abs(fract(h + vec3(0.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0) - 1.0, 0.0, 1.0);
}

float fbm(vec3 p)
{
	float a = 0.5, s = 0.0;
	for (int i = 0; i < 5; i++) {
		s += a * TDSimplexNoise(p);
		p *= 2.03;
		a *= 0.5;
	}
	return s;
}

float hash(vec2 p)
{
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

void main()
{
	vec2 res = uTDOutputInfo.res.zw;
	vec2 p = (vUV.st * 2.0 - 1.0) * vec2(res.x / res.y, 1.0);
	float t = uA.x, violin = uA.y, energy = uA.z, corona = uA.w;

	// nebula breathes with the violin and grows with overall energy
	vec4 flowP = texture(sTD2DInputs[3], vUV.st);
	vec2 pn = p + (flowP.rg + flowP.ba) * uG.x;
	float shape = fbm(vec3(pn * 0.7, t * 0.015));
	float tint = fbm(vec3(pn * 1.6 + 4.0, t * 0.025));
	vec3 nebCol = mix(vec3(0.10, 0.03, 0.20), vec3(0.05, 0.22, 0.40), tint * 0.5 + 0.5);
	vec3 col = vec3(0.003, 0.003, 0.010);
	float breath = 0.12 + 0.6 * energy + 0.5 * violin;
	col += nebCol * smoothstep(-0.05, 0.7, shape) * uB.x * breath * (1.0 - uC.x);

	// AI nebula: a still image brought to life by a slow zoom, a slight turn and noise-driven flow
	vec2 q = vUV.st - 0.5;
	float ang = 0.02 * sin(t * 0.011);
	q = mat2(cos(ang), -sin(ang), sin(ang), cos(ang)) * q / (1.04 + 0.03 * sin(t * 0.017));
	vec3 fp = vec3(p * 1.3, t * 0.02 * uC.z);
	q += 0.012 * uC.z * vec2(fbm(fp), fbm(fp + 11.0));
	// stars push, curl and lens the gas they pass through
	vec4 flow = texture(sTD2DInputs[3], vUV.st);
	vec2 bend = (flow.rg + flow.ba) / vec2(2.0 * res.x / res.y, 2.0) * uG.x;
	q += bend;
	// each note gives the sky a small forward punch
	float pulse = uG.y;
	q /= 1.0 + 0.025 * pulse;
	vec3 aiA = texture(sTD2DInputs[1], q / uD.y + 0.5).rgb;
	vec3 aiB = texture(sTD2DInputs[2], q / uD.z + 0.5).rgb;
	vec3 ai = mix(aiA, aiB, uD.x);
	ai *= ai;  // deepen blacks so the gas glows out of darkness
	// fine gas texture in two layers that zoom with the flight: fills the stretched sky with detail
	// between repaints, and streams toward us like the dust
	float detail = 0.0;
	for (int k = 0; k < 2; k++) {
		float ph = fract(uE.x / log(2.0) + float(k) * 0.5);
		detail += sin(3.14159 * ph) * fbm(vec3((p + bend * 2.0) / exp2(ph) * 5.0 + float(k) * 7.3, t * 0.04));
	}
	ai *= max(1.0 + uG.z * detail * 0.9, 0.0);
	// on a note the gas flares: brighter and more contrasty for a quarter second
	ai = pow(ai, vec3(1.0 - 0.35 * pulse)) * (1.0 + 0.9 * pulse);
	vec3 aiCol = ai * uC.x * uC.y * uB.x * (0.35 + 0.5 * energy + 0.4 * violin);
	col += aiCol;

	// distant dust: three layers that each zoom x4 and recycle, so flying forward streams it past us
	for (int k = 0; k < 3; k++) {
		float ph = fract(uE.x / log(4.0) + float(k) / 3.0);
		float layerW = sin(3.14159 * ph) * 0.6;
		vec2 dp = p / exp2(2.0 * ph) * 90.0;
		vec2 cell = floor(dp);
		float h = hash(cell + float(k) * 13.1);
		vec2 f = fract(dp) - 0.5 - (vec2(hash(cell + 7.1), hash(cell + 3.7)) - 0.5) * 0.6;
		float twinkle = 0.5 + 0.5 * sin(t * (1.0 + h * 3.0) + h * 40.0);
		col += vec3(0.8, 0.85, 1.0) * step(0.975 - 0.02 * energy, h) * exp(-dot(f, f) * 60.0) * twinkle * 0.5 * layerW;
	}

	vec3 trail = vec3(0.0);
	vec3 light = vec3(0.0);
	float field = 0.0;
	vec3 fieldCol = vec3(0.0);
	int count = 128;
	for (int i = 0; i < count; i++) {
		vec4 a = texelFetch(sTD2DInputs[0], ivec2(i, 0), 0);
		vec4 b = texelFetch(sTD2DInputs[0], ivec2(i, 1), 0);
		if (b.z < 0.5)
			continue;
		vec2 d = p - a.xy;
		float r = max(a.z, 1e-3);
		float dist = length(d);
		// b.x is pitch: low notes warm amber, high notes cold blue
		vec3 sc = mix(vec3(1.0, 0.5, 0.2), vec3(0.4, 0.65, 1.0), b.x);

		float core = exp(-dist * dist / (r * r * 0.03));
		float halo = r * 0.08 / (dist + r * 0.05) * exp(-dist / (r * 15.0));
		float ang = atan(d.y, d.x);
		float rays = pow(abs(cos(ang * 2.0 + b.y)), 80.0) + 0.5 * pow(abs(cos(ang * 2.0 + b.y + 0.785)), 160.0);
		rays *= exp(-dist / (r * 3.5)) * 0.7;
		float n = TDSimplexNoise(vec3(ang * 3.0 + b.y * 10.0, dist / r * 1.5 - t * 0.3, b.y + t * 0.1));
		float ring = exp(-pow((dist - r * 0.9) / (r * 0.45), 2.0)) * (0.5 + 0.5 * n) * (0.4 + violin);

		col += a.w * (vec3(1.0, 0.97, 0.9) * core * 2.0 + sc * (halo + (ring + rays) * corona));

		trail += a.w * (vec3(1.0, 0.97, 0.9) * core * 0.5 + sc * (core + halo) * 1.5);
		light += sc * a.w * exp(-dist / (0.12 + r * 5.0));

		float m = exp(-dist * dist / (r * r * 8.0));
		field += m;
		fieldCol += sc * m;
	}
	// where glows of several stars overlap, a liquid bridge of light appears
	col += fieldCol / max(field, 1e-4) * smoothstep(0.9, 1.8, field) * uB.w;
	// stars light up the gas around them in their own colour, every frame
	// saturates softly: a crowd of stars lights the gas fully, but never burns it to white
	col += aiCol * (1.0 - exp(-light)) * uD.w;

	col = 1.0 - exp(-col * uB.y);
	fragColor[0] = TDOutputSwizzle(vec4(col, 1.0));
	fragColor[1] = TDOutputSwizzle(vec4(1.0 - exp(-trail * uB.y), 1.0));
	fragColor[2] = TDOutputSwizzle(vec4(ai * uC.x, 1.0));
}
