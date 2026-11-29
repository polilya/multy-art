// Gas flow field: how far the nebula is pushed at each point, in world units.
// RG: lingering wake. Each frame it fades, drifts along itself a little, and passing stars add to it:
//     gas is dragged behind a star's motion and curled into a vortex pair on either side.
// BA: instant lens. Gas is pulled in toward each star while it is there, and springs back when it leaves.
// Input 0: star data (row 0: x, y, radius, glow; row 1: hue, seed, alive; row 2: vx, vy).
// Input 1: this TOP's previous frame (Feedback TOP).
uniform vec4 uF;   // wake strength, wake persistence per frame, lens strength, dt
out vec4 fragColor;

void main()
{
	vec2 res = uTDOutputInfo.res.zw;
	float aspect = res.x / res.y;
	vec2 p = (vUV.st * 2.0 - 1.0) * vec2(aspect, 1.0);

	// self-advect: the old wake drifts a little along its own direction, so it swirls like smoke
	vec2 prevWake = texture(sTD2DInputs[1], vUV.st).rg;
	vec2 back = vUV.st - prevWake / vec2(2.0 * aspect, 2.0) * 0.02;
	vec2 wake = texture(sTD2DInputs[1], back).rg * uF.y;

	vec2 lens = vec2(0.0);
	for (int i = 0; i < 128; i++) {
		vec4 b = texelFetch(sTD2DInputs[0], ivec2(i, 1), 0);
		if (b.z < 0.5)
			continue;
		vec4 a = texelFetch(sTD2DInputs[0], ivec2(i, 0), 0);
		vec2 v = texelFetch(sTD2DInputs[0], ivec2(i, 2), 0).xy;
		vec2 d = p - a.xy;
		float R = 0.06 + a.z * 6.0;
		float f = exp(-dot(d, d) / (R * R)) * a.w;

		// drag: gas near the star is pushed the way it moves
		vec2 push = v * f;
		// curl: perpendicular stir, opposite on each side of the path, makes a vortex pair
		vec2 side = vec2(-v.y, v.x);
		float which = sign(dot(d, side) + 1e-6);
		vec2 curl = vec2(-d.y, d.x) * which * length(v) / R * f * 0.8;
		wake += (push + curl) * uF.x * uF.w;

		lens -= d * f * 0.35;
	}
	// cap how far gas can be shoved, so it bends instead of tearing
	float len = length(wake);
	wake *= min(1.0, 0.18 / max(len, 1e-5));
	fragColor = TDOutputSwizzle(vec4(wake, lens * uF.z));
}
