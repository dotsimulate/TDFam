// Input: the `view` CHOP of one operator, one channel per row.
// Many channels are MIDI notes drawn as a keyboard, 1 or 2 channels are audio levels.
layout(location = 0) out vec4 fragColor;

const vec3 BACK = vec3(0.055, 0.06, 0.07);
const vec3 NOTE = vec3(0.35, 0.80, 0.95);
const int LOW = 24;
const int HIGH = 108;

float channel(int row)
{
	return texelFetch(sTD2DInputs[0], ivec2(0, row), 0).r;
}

void main()
{
	int rows = int(uTD2DInfos[0].res.w);
	vec2 uv = vUV.st;
	vec3 color = BACK;
	if (rows > 8)
	{
		float position = mix(float(LOW), float(HIGH), uv.x);
		int note = int(position);
		int key = note % 12;
		bool black = key == 1 || key == 3 || key == 6 || key == 8 || key == 10;
		color += black ? 0.0 : 0.035;
		color += key == 0 ? 0.04 : 0.0;
		float velocity = note < rows ? channel(note) : 0.0;
		color = mix(color, NOTE, step(0.001, velocity) * step(uv.y, 0.25 + 0.75 * velocity));
	}
	else
	{
		int row = uv.y > 0.5 ? 0 : rows - 1;
		float db = 20.0 * log(max(channel(row), 1e-5)) / log(10.0);
		float level = clamp((db + 48.0) / 48.0, 0.0, 1.0);
		vec3 lit = uv.x > 0.94 ? vec3(0.95, 0.25, 0.2) : uv.x > 0.8 ? vec3(0.95, 0.75, 0.25) : vec3(0.35, 0.85, 0.5);
		float segment = step(0.2, fract(uv.x * 32.0));
		float lane = step(0.12, abs(uv.y - 0.5)) * step(abs(uv.y - 0.5), 0.42);
		color = mix(color, uv.x < level ? lit : vec3(0.1, 0.11, 0.125), segment * lane);
	}
	fragColor = TDOutputSwizzle(vec4(color, 1.0));
}
