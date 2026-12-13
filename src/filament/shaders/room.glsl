// Filament's room, traced per pixel: a dark glossy floor that runs off into the dark, and 88
// bulbs on thin stands in a drifting haze, seen through a lens that is sharp at one distance.
// There are no walls.
//
// Lengths are metres: x across the room, y up, z away from the audience. The colour written
// is linear light, far brighter than 1 at a filament: grade.glsl brings it to the screen.

const int N = 88;
const float PI = 3.14159265;
const float BULB = 0.042;      // the glass's radius
const float CORE = 0.017;      // the radius of the glow round the filament, inside the glass
const float ROD = 0.012;       // a stand's radius
const float SOCKET = 0.021;    // the brass socket's radius, under the glass
const float SOCKET_LENGTH = 0.07;
const float REACH = 80.0;      // metres: past this the floor is lost in the dark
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
uniform float focus;           // metres from the lens to what is sharp
uniform float bokeh;           // metres of blur a thing gets when it is a whole focus distance off
uniform float clock;           // seconds: the haze drifts and the floor's glitter twinkles

float rand2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float rand3(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }

// Smooth noise, 0 to 1.
float cloud(vec3 p) {
    vec3 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = mix(mix(rand3(i), rand3(i + vec3(1, 0, 0)), f.x), mix(rand3(i + vec3(0, 1, 0)), rand3(i + vec3(1, 1, 0)), f.x), f.y);
    float b = mix(mix(rand3(i + vec3(0, 0, 1)), rand3(i + vec3(1, 0, 1)), f.x), mix(rand3(i + vec3(0, 1, 1)), rand3(i + vec3(1, 1, 1)), f.x), f.y);
    return mix(a, b, f.z);
}

// The arc tangent to within 0.005 radians, at a fraction of the cost.
float arc(float x) {
    float a = abs(x);
    float r = a < 1.0 ? a / (1.0 + 0.28 * a * a) : 1.5707963 - a / (a * a + 0.28);
    return x < 0.0 ? -r : r;
}

// The radius the lens blurs a point to, `dist` metres away.
float blur(float dist) { return bokeh * abs(dist - focus) / focus; }

// A disc of radius sqrt(r2) with a soft edge, that holds one unit of light; h2 is the squared distance from its middle.
float disc(float h2, float r2) { return (1.0 - smoothstep(0.64 * r2, r2, h2)) / (2.576 * r2); }

// What a ray from `ro` along `rd` sees of the lit bulbs before it has gone `far` metres: each
// glass, and each bulb's light scattered by the haze along the way (the light falls off as
// 1/d^2 from the bulb, summed along the ray in closed form; `wisp` scales it). With `lens` 1 it
// is the camera's own ray: a bulb off the focus distance spreads into a disc. Otherwise it is a
// reflection: `rough` blurs it by that many metres per metre travelled, and `stretch` draws it
// that much taller than wide, as a floor reflects. `fallen` gets the light falling on a
// surface at `ro` that faces `n`.
vec3 gather(vec3 ro, vec3 rd, float far, float lens, float rough, float stretch, float wisp, vec3 n, out vec3 fallen) {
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
        float c = lens * blur(b);
        float r = BULB + rough * max(b, 0.0);
        float r2 = r * r + c * c;
        float h = sqrt(h2 + r2);
        float air = (arc((far - b) / h) + arc(b / h)) / h * exp(-HALO * h);
        // A halo is yellow near its bulb and reddens away from it.
        vec3 warmth = mix(vec3(1.0), vec3(1.0, 0.7, 0.42), smoothstep(0.0, 2.5, h));
        float glass = 0.0;
        if (b > 0.0 && b < far) {
            float q = h2 / r2;
            glass = lens > 0.0
                ? 0.85 * disc(h2, CORE * CORE + c * c) + 0.15 * disc(h2, BULB * BULB + c * c)
                : exp(-q * q) / (2.784 * r2 * stretch);
        }
        seen += glow[i] * warmth * (haze * wisp * air) + core[i] * glass;
        fallen += glow[i] * max(dot(d, n), 0.0) / (d2 * sqrt(d2) + 1e-4);
    }
    return seen;
}

// The bulbs at rest, which throw no light: a dull point in each, and the glass's rim catching the room.
vec3 embers(vec3 ro, vec3 rd, float far) {
    vec3 seen = vec3(0.0);
    for (int i = lit; i < N; i++) {
        vec3 d = bulbs[i].xyz - ro;
        float b = dot(d, rd);
        float h2 = dot(d, d) - b * b;
        float c = blur(b);
        float g2 = BULB * BULB + c * c;
        if (b <= 0.0 || b >= far || h2 >= g2) continue;
        float rim = pow(h2 / g2, 3.0) * (1.0 - smoothstep(0.8 * g2, g2, h2)) * BULB * BULB / g2;
        seen += core[i] * disc(h2, CORE * CORE + c * c) + (2.5 * room + vec3(0.0007, 0.0006, 0.0005)) * rim;
    }
    return seen;
}

// The stands: a brass socket under each glass, then a thin rod down to the floor, lit from above
// by their own bulb. Returns their colour, and in a how much of the pixel they cover.
vec4 stands(vec3 ro, vec3 rd, float far, float pixel) {
    float inv = 1.0 / max(dot(rd.xz, rd.xz), 1e-6);
    vec3 colour = vec3(0.0);
    float cover = 0.0;
    for (int i = 0; i < N; i++) {
        vec2 d = bulbs[i].xz - ro.xz;
        float t = dot(d, rd.xz) * inv;
        if (t <= 0.0 || t >= far) continue;
        float fall = bulbs[i].y - 0.9 * BULB - (ro.y + t * rd.y);   // how far under the glass
        if (fall < 0.0 || fall > bulbs[i].y) continue;
        bool socket = fall < SOCKET_LENGTH;
        float body = socket ? SOCKET : ROD;
        float miss = length(d - t * rd.xz);
        float width = max(body, 0.7 * pixel * t) + blur(t);       // never thinner than a pixel, and out of focus it spreads
        float c = (1.0 - smoothstep(0.5 * width, width, miss)) * min(1.0, body / width);
        vec3 metal = socket ? vec3(0.85, 0.58, 0.22) : vec3(0.75, 0.72, 0.68);
        colour += c * metal * (glow[i] * 0.2 / (0.05 + fall) + room * 0.1);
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

    // The floor, or past it the dark.
    bool on_floor = rd.y < 0.0 && -eye.y / rd.y < REACH;
    float t = on_floor ? -eye.y / rd.y : REACH;
    vec3 p = eye + t * rd;
    vec3 colour, fallen;

    if (on_floor) {
        // The floor: dark and polished, worn duller in places. It reflects more the flatter the eye looks along it.
        vec3 r = vec3(rd.x, -rd.y, rd.z);
        float worn = 0.55 + 0.9 * cloud(vec3(p.x * 0.6, 0.0, p.z * 2.2));
        float fresnel = (0.04 + 0.96 * pow(1.0 + rd.y, 5.0)) * worn;
        vec3 mirrored = gather(p, r, 40.0, 0.0, GLOSS, STREAK, 1.0, vec3(0.0, 1.0, 0.0), fallen);
        // Glitter: a fleck here and there that catches the light, and twinkles.
        float cell = 0.03;
        float fleck = rand2(floor(p.xz / cell));
        float lit_fleck = step(0.994, fleck) * (0.55 + 0.45 * sin(clock * (0.7 + 2.5 * fract(fleck * 57.0)) + fleck * 700.0));
        lit_fleck *= clamp(cell * -rd.y / (pixel * t), 0.0, 1.0);        // gone once smaller than a pixel
        colour = 0.3 / PI * vec3(1.0, 0.9, 0.8) * (fallen + room) + 4.0 * lit_fleck * fallen + fresnel * mirrored;
        colour *= 1.0 - smoothstep(0.5 * REACH, REACH, t);                 // and fades out toward the horizon
    } else {
        colour = vec3(0.0);
    }

    vec4 rods = stands(eye, rd, t, pixel);
    colour = colour * (1.0 - rods.a) + rods.rgb;

    // The haze is not even: slow wisps drift through it.
    vec3 q = (eye + 12.0 * rd) * 0.3 + clock * vec3(0.02, 0.006, 0.012);
    float wisp = 0.62 + 0.76 * (0.65 * cloud(q) + 0.35 * cloud(2.7 * q + 5.0));

    vec3 unused;
    colour += gather(eye, rd, t, 1.0, 0.0, 1.0, wisp, vec3(0.0), unused) + embers(eye, rd, t);
    return vec4(colour, 1.0);
}
