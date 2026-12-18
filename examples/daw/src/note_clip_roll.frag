// The piano roll of a Note Clip. The input has one pixel per note, after a first pixel for the view.
// KEYS and ROWS are the same as in note_clip_ext.py
layout(location = 0) out vec4 fragColor;

const float KEYS = 0.06;
const float ROWS = 36.0;
const int MOST = 1024;

void main()
{
	vec4 view = texelFetch(sTD2DInputs[0], ivec2(0, 0), 0);
	int count = min(int(uTD2DInfos[0].res.z), MOST);
	vec2 size = uTDOutputInfo.res.zw;
	float pitch = view.y + vUV.t * ROWS;
	int note = int(floor(pitch));
	int key = note % 12;
	bool black = key == 1 || key == 3 || key == 6 || key == 8 || key == 10;
	float rowPixels = size.y / ROWS;
	float inRow = fract(pitch) * rowPixels;
	vec3 color;
	if (vUV.s < KEYS)
	{
		color = black ? vec3(0.07, 0.075, 0.085) : vec3(0.62, 0.65, 0.68);
		color = key == 0 ? vec3(0.35, 0.80, 0.95) : color;
		color *= inRow < 1.0 ? 0.6 : 1.0;
		color *= vUV.s > KEYS - 1.5 / size.x ? 0.0 : 1.0;
	}
	else
	{
		float beats = max(view.x, 1.0);
		float beat = (vUV.s - KEYS) / (1.0 - KEYS) * beats;
		float pixel = beats / (size.x * (1.0 - KEYS));
		color = black ? vec3(0.055, 0.06, 0.07) : vec3(0.085, 0.092, 0.105);
		color += key == 0 && inRow < 1.0 ? 0.10 : 0.0;
		if (view.w > 0.0 && view.w > 5.0 * pixel)
			color += mod(beat, view.w) < pixel ? 0.035 : 0.0;
		color += mod(beat, 1.0) < pixel ? 0.07 : 0.0;
		color += mod(beat, 4.0) < pixel ? 0.12 : 0.0;
		for (int i = 1; i < count; i++)
		{
			vec4 n = texelFetch(sTD2DInputs[0], ivec2(i, 0), 0);
			if (int(n.z + 0.5) != note)
				continue;
			// A note that runs over the end continues at the start, as it sounds
			float from = mod(beat - n.x, beats);
			if (from < n.y && inRow > 1.0)
			{
				bool edge = from < pixel || n.y - from < 3.0 * pixel;
				color = mix(vec3(0.12, 0.30, 0.36), vec3(0.35, 0.80, 0.95), n.w) * (edge ? 1.35 : 1.0);
			}
		}
		if (view.z >= 0.0 && abs(beat - view.z) < 1.5 * pixel)
			color = vec3(0.95, 0.75, 0.25);
	}
	fragColor = TDOutputSwizzle(vec4(color, 1.0));
}
