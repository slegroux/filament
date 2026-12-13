// The camera: the room's linear light brought to the screen.
//
// The lens adds a tight flare and a wide veil around what is bright, the corners darken, the
// exposure rolls the highlights off toward white (so a filament reads white-hot and its halo
// orange), the blacks sit on a warm floor, and a fine grain hides the steps of a dark gradient.

uniform sampler2D scene;     // room.glsl's frame
uniform sampler2D flare;     // its bright part blurred, a quarter of the size
uniform sampler2D veil;      // and blurred wide, a sixteenth of the size
uniform float exposure;
uniform float flare_gain;
uniform float veil_gain;
uniform float vignette;
uniform float grain;
uniform vec3 lift;           // the black floor
uniform float clock;

float rand2(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

vec4 shade(Material m) {
    vec2 uv = m.position / m.resolution;
    vec3 c = texture(scene, uv).rgb + flare_gain * texture(flare, uv).rgb + veil_gain * texture(veil, uv).rgb;
    vec2 q = uv - 0.5;
    c *= 1.0 - vignette * 2.0 * dot(q, q);
    c = 1.0 - exp(-c * exposure);
    c = pow(c, vec3(1.0 / 2.2));
    c = lift + (1.0 - lift) * c;
    float t = fract(clock * 7.0);
    float noise = rand2(m.position + 61.0 * t) + rand2(m.position * 1.37 + 17.0 * t) - 1.0;
    return vec4(c + grain * noise, 1.0);
}
