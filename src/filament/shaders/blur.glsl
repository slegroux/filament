// One pass of a Gaussian blur along `dir` (one pixel of src, in uv): nine pixels from five reads.

uniform sampler2D src;
uniform vec2 dir;

vec4 shade(Material m) {
    vec2 uv = m.position / m.resolution;
    vec3 c = texture(src, uv).rgb * 0.2270270270;
    c += (texture(src, uv + dir * 1.3846153846).rgb + texture(src, uv - dir * 1.3846153846).rgb) * 0.3162162162;
    c += (texture(src, uv + dir * 3.2307692308).rgb + texture(src, uv - dir * 3.2307692308).rgb) * 0.0702702703;
    return vec4(c, 1.0);
}
