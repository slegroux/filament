// A quarter-size copy of `src`, keeping only the light above `knee`: what a lens would flare.

uniform sampler2D src;
uniform vec2 texel;     // one pixel of src, in uv
uniform float knee;     // light under this is left out
uniform float cap;      // and light above this counts as this much, so one filament can't flood the frame

vec4 shade(Material m) {
    vec2 uv = m.position / m.resolution;
    vec3 sum = vec3(0.0);
    for (int j = 0; j < 2; j++) {
        for (int i = 0; i < 2; i++) {
            vec3 c = texture(src, uv + (vec2(float(i), float(j)) * 2.0 - 1.0) * texel).rgb;
            sum += min(max(c - knee, 0.0), vec3(cap));
        }
    }
    return vec4(0.25 * sum, 1.0);
}
