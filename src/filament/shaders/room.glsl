// Filament's room, traced per pixel: a dark glossy floor, a panelled wall behind, and 88
// bulbs on thin stands in a light haze.
//
// Lengths are metres: x across the room, y up, z away from the audience. The colour written
// is linear light, far brighter than 1 at a filament: grade.glsl brings it to the screen.

const int N = 88;
const float PI = 3.14159265;
const float BULB = 0.035;      // the glass's radius
const float ROD = 0.014;       // a stand's radius
const float WALL = 9.5;        // the back wall's z
const float HALO = 1.0;        // per metre: how fast a halo thins away from its bulb
const float GLOSS = 0.025;     // the floor's blur: metres per metre a reflection has travelled
const float STREAK = 7.0;      // how much longer than wide the floor draws a reflection

uniform vec4 bulbs[88];        // x, y, z of each bulb, the brightest first; w is unused
uniform vec3 core[88];         // each filament's light, linear r, g, b: what its glass shows
uniform vec3 glow[88];         // the light it throws on the room and the haze: none from a bulb at rest
uniform int lit;               // how many bulbs throw light: the first `lit` of the list
uniform vec3 room;             // the light the whole room bounces back, the same everywhere
uniform vec3 eye;
uniform vec3 look;             // the point the camera looks at
uniform float zoom;            // 1 / tan(half the vertical field of view)
uniform float haze;            // how much of a bulb's light a metre of air sends to the eye
uniform float clock;           // seconds, for the floor's glitter

float rand2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }

// The arc tangent to within 0.005 radians, at a fraction of the cost.
float arc(float x) {
    float a = abs(x);
    float r = a < 1.0 ? a / (1.0 + 0.28 * a * a) : 1.5707963 - a / (a * a + 0.28);
    return x < 0.0 ? -r : r;
}

// What a ray from `ro` along `rd` sees of the lit bulbs before it has gone `far` metres: each
// glass, and each bulb's light scattered by the haze along the way (the light falls off as
// 1/d^2 from the bulb, summed along the ray in closed form). `rough` blurs it by that many
// metres per metre travelled, and `stretch` draws it that much taller than wide, as a floor
// reflects. `fallen` gets the light falling on a surface at `ro` that faces `n`.
vec3 gather(vec3 ro, vec3 rd, float far, float rough, float stretch, vec3 n, out vec3 fallen) {
    vec3 across = normalize(cross(rd, vec3(0.0, 1.0, 0.0)) + vec3(1e-5, 0.0, 0.0));
    vec3 seen = vec3(0.0);
    fallen = vec3(0.0);
    for (int i = 0; i < lit; i++) {
        vec3 d = bulbs[i].xyz - ro;
        float d2 = dot(d, d);
        float b = dot(d, rd);
        vec3 e = d - b * rd;
        float ex = dot(e, across);
        float h2 = ex * ex + (dot(e, e) - ex * ex) / (stretch * stretch);
        float r = BULB + rough * max(b, 0.0);
        float r2 = r * r;
        float h = sqrt(h2 + r2);
        float air = (arc((far - b) / h) + arc(b / h)) / h * exp(-HALO * h);
        float q = h2 / r2;
        float glass = (b > 0.0 && b < far) ? exp(-q * q) / (2.784 * r2 * stretch) : 0.0;
        seen += glow[i] * haze * air + core[i] * glass;
        fallen += glow[i] * max(dot(d, n), 0.0) / (d2 * sqrt(d2) + 1e-4);
    }
    return seen;
}

// The glass of the bulbs at rest, which throw no light: a dull point each.
vec3 embers(vec3 ro, vec3 rd, float far) {
    vec3 seen = vec3(0.0);
    for (int i = lit; i < N; i++) {
        vec3 d = bulbs[i].xyz - ro;
        float b = dot(d, rd);
        float q = (dot(d, d) - b * b) / (BULB * BULB);
        if (b > 0.0 && b < far && q < 3.0) seen += core[i] * exp(-q * q) / (2.784 * BULB * BULB);
    }
    return seen;
}

// The light falling on a surface at `p` that faces `n`.
vec3 falling(vec3 p, vec3 n) {
    vec3 fallen = vec3(0.0);
    for (int i = 0; i < lit; i++) {
        vec3 d = bulbs[i].xyz - p;
        float d2 = dot(d, d);
        fallen += glow[i] * max(dot(d, n), 0.0) / (d2 * sqrt(d2) + 1e-4);
    }
    return fallen;
}

// The stands: a thin rod from the floor to each bulb, lit from above by its own bulb.
// Returns the rods' colour, and in a how much of the pixel they cover.
vec4 stands(vec3 ro, vec3 rd, float far, float pixel) {
    float inv = 1.0 / max(dot(rd.xz, rd.xz), 1e-6);
    vec3 colour = vec3(0.0);
    float cover = 0.0;
    for (int i = 0; i < N; i++) {
        vec2 d = bulbs[i].xz - ro.xz;
        float t = dot(d, rd.xz) * inv;
        if (t <= 0.0 || t >= far) continue;
        float fall = bulbs[i].y - BULB - (ro.y + t * rd.y);   // how far under the bulb
        if (fall < 0.0 || fall > bulbs[i].y) continue;
        float miss = length(d - t * rd.xz);
        float width = max(ROD, 0.7 * pixel * t);              // never thinner than a pixel
        float c = (1.0 - smoothstep(0.5 * width, width, miss)) * min(1.0, ROD / width);
        colour += c * (glow[i] * 0.2 / (0.05 + fall) + room * 0.08);
        cover = max(cover, c);
    }
    return vec4(colour, cover);
}

vec4 shade(Material m) {
    vec2 s = (m.position - 0.5 * m.resolution) / m.resolution.y;
    vec3 fwd = normalize(look - eye);
    vec3 right = normalize(cross(vec3(0.0, 1.0, 0.0), fwd));
    vec3 up = cross(fwd, right);
    vec3 rd = normalize(zoom * fwd + 2.0 * (s.x * right - s.y * up));
    float pixel = 2.0 / (zoom * m.resolution.y);              // a pixel's width, a metre away

    // The floor or the wall, whichever the ray reaches first.
    float t = rd.y < 0.0 ? -eye.y / rd.y : 1e5;
    bool on_floor = true;
    if (rd.z > 0.0 && (WALL - eye.z) / rd.z < t) {
        t = (WALL - eye.z) / rd.z;
        on_floor = false;
    }
    t = min(t, 80.0);
    vec3 p = eye + t * rd;
    vec3 colour, fallen;

    if (on_floor) {
        // The floor: dark and polished. It reflects more the flatter the eye looks along it.
        vec3 r = vec3(rd.x, -rd.y, rd.z);
        float fresnel = 0.04 + 0.96 * pow(1.0 + rd.y, 5.0);
        vec3 mirrored = gather(p, r, 40.0, GLOSS, STREAK, vec3(0.0, 1.0, 0.0), fallen);
        // Glitter: a fleck here and there that catches the light, and twinkles.
        float cell = 0.03;
        float fleck = rand2(floor(p.xz / cell));
        float lit_fleck = step(0.994, fleck) * (0.55 + 0.45 * sin(clock * (0.7 + 2.5 * fract(fleck * 57.0)) + fleck * 700.0));
        lit_fleck *= clamp(cell * -rd.y / (pixel * t), 0.0, 1.0);        // gone once smaller than a pixel
        colour = 0.14 / PI * vec3(1.0, 0.93, 0.85) * (fallen + room) + 10.0 * lit_fleck * fallen + fresnel * mirrored;
    } else {
        // The wall: rows of panels with dark joints.
        vec2 g = p.xy / vec2(1.2, 0.6) + vec2(0.5 * floor(p.y / 0.6), 0.0);
        vec2 f = abs(fract(g) - 0.5);
        float joint = max(smoothstep(0.488, 0.497, f.x), smoothstep(0.476, 0.494, f.y));
        float panel = 0.75 + 0.5 * rand2(floor(g));
        colour = 0.35 / PI * vec3(1.0, 0.9, 0.8) * panel * (1.0 - 0.7 * joint) * (falling(p, vec3(0.0, 0.0, -1.0)) + room);
    }

    vec4 rods = stands(eye, rd, t, pixel);
    colour = colour * (1.0 - rods.a) + rods.rgb;

    vec3 unused;
    colour += gather(eye, rd, t, 0.0, 1.0, vec3(0.0), unused) + embers(eye, rd, t);
    return vec4(colour, 1.0);
}
