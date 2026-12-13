// Filament's room, traced per pixel: dark water under a night sky, in the rain, and 88 bulbs on
// thin stands in the mist over it, seen through a lens that is sharp at one distance. Each struck
// bulb sends a ring of ripples out over the water, and its light falls on the glass and the
// stands round it. There are no walls.
//
// Lengths are metres: x across the room, y up, z away from the audience. The colour written
// is linear light, far brighter than 1 at a filament: grade.glsl brings it to the screen.

const int N = 88;
const float PI = 3.14159265;
const float BULB = 0.042;      // the glass's radius
const vec2 FIL = vec2(0.022, 0.006);  // the filament: half its width and half its height, a short bar across the bulb
const float ROD = 0.015;       // a stand's radius
const float SOCKET = 0.021;    // the brass socket's radius, under the glass
const float SOCKET_LENGTH = 0.07;
const float FAR = 4.0e4;       // metres: as far as a ray is followed; the water runs to the horizon
const float GLINT = 8.0;       // how much plainer than life a wave's lit side is
const float MIST = 0.6;        // metres up the mist over the water thins to a third
const float HALO = 1.0;        // per metre: how fast a halo thins away from its bulb
const float GLOSS = 0.025;     // the blur of the water's finest wavelets: metres per metre a reflection has travelled
const float STREAK = 7.0;      // how much longer than wide they draw a reflection
const float STEAM = 4.0;       // how thick the steam off a lit bulb is in the rain
const vec2 GLASS = vec2(0.03, 0.25);   // how much of a lit bulb's light an unlit one's glass scatters, and how much it mirrors
const vec2 METAL = vec2(0.03, 0.1);    // the same for a stand
const vec3 MOON = vec3(-0.49, 0.62, -0.61);  // where the night's light comes from: over the audience's left shoulder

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
uniform float clock;           // seconds: the mist drifts and the water moves
uniform vec4 drops[24];        // a ripple: x and z of the bulb that was struck, its ring's radius now and its width
uniform float steep[24];       // and how steep the ring is now
uniform int dropped;           // how many ripples are still spreading: the first `dropped` of the list
uniform vec4 motes[144];       // specks in the air: x, y, z of each falling drop and each mote of dust; w is half a drop's streak
uniform vec3 mote_light[144];  // the light each one catches from its bulb
uniform float rain;            // 0 none to 1 heavy
uniform int moted;             // how many there are
uniform float swell;           // the slope of the water's own slow waves
uniform float night;           // the night sky's light at the horizon

float PIXEL;                    // a pixel's width a metre away: shade() sets it before anything is drawn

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

// The night sky along `rd`: a little cold light low down, none overhead.
vec3 sky(vec3 rd) { return night * vec3(0.3, 0.5, 1.0) * exp(-7.0 * max(rd.y, 0.0)); }

// A direction for each point of a grid, turning slowly at a rate of its own: noise built on it
// wells up and sinks where it is, as water does, and does not only slide past.
vec2 turned(vec2 p, float spin) {
    float h = fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
    float a = 6.2832 * h + spin * (0.6 + 0.8 * fract(h * 57.0));
    return vec2(cos(a), sin(a));
}

// The slope of smooth noise at `p` (gradient noise, differentiated exactly): each part within about -1.5 to 1.5.
vec2 lean(vec2 p, float spin) {
    vec2 i = floor(p), f = fract(p);
    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    vec2 du = 30.0 * f * f * (f * (f - 2.0) + 1.0);
    vec2 ga = turned(i, spin), gb = turned(i + vec2(1.0, 0.0), spin), gc = turned(i + vec2(0.0, 1.0), spin), gd = turned(i + vec2(1.0, 1.0), spin);
    float va = dot(ga, f), vb = dot(gb, f - vec2(1.0, 0.0)), vc = dot(gc, f - vec2(0.0, 1.0)), vd = dot(gd, f - vec2(1.0, 1.0));
    float bend = va - vb - vc + vd;
    return ga + u.x * (gb - ga) + u.y * (gc - ga) + u.x * u.y * (ga - gb - gc + gd) + du * (u.yx * bend + vec2(vb, vc) - va);
}

const mat2 TURN = mat2(0.8, 0.6, -0.6, 0.8);   // a turn of 37 degrees

// How much of a wave `size` metres long is drawn where a metre of water covers `grain` pixels along
// the view: all of it at four pixels to the wave, none where it could only flicker.
float fade(float size, float grain) { return clamp(0.25 * size * grain, 0.0, 1.0); }

// Rain on the water: in every square of a grid `size` metres wide a drop lands now and then, at a
// new place each time, and its small ring spreads and dies inside the square.
vec2 shower(vec2 p, float size, float seed, float grain) {
    vec2 cell = floor(p / size);
    float h = fract(sin(dot(cell + seed, vec2(127.1, 311.7))) * 43758.5453);
    float every = mix(1.6, 4.0, h) / rain;                              // seconds between this square's drops
    float count = clock / every + 7.0 * h;
    float age = fract(count) * every;
    if (age > 1.0) return vec2(0.0);
    float n = floor(count);
    vec2 where = fract(sin(vec2(dot(cell + n, vec2(269.5, 183.3)), dot(cell - n, vec2(113.5, 271.9)))) * 43758.5453);
    vec2 d = p - (cell + 0.35 + 0.3 * where) * size;
    float r = length(d) + 1e-4;
    float x = (r - 0.2 * age) / 0.06;
    if (abs(x) > 2.2) return vec2(0.0);
    return d / r * (0.14 * (1.0 - age) * (1.0 - age) * fade(0.12, grain) * exp(-x * x) * sin(PI * x));
}

// Rain in the air, as it shows where a bulb lights it: thin streaks falling past, the nearer the longer.
float streaks(vec2 s) {
    s.x += s.y * (0.07 + 0.05 * sin(0.17 * clock) + 0.03 * sin(0.43 * clock + 1.3));   // the wind leans it, more in a gust
    float sum = 0.0;
    for (int k = 0; k < 3; k++) {
        float fk = float(k);
        float columns = 90.0 + 70.0 * fk;
        float col = floor(s.x * columns);
        float h = fract(sin(col * 127.1 + fk * 311.7) * 43758.5453);
        float along = s.y * (1.5 + 2.0 * fk) - clock * (2.6 - 0.6 * fk) * (0.8 + 0.4 * h) + 17.0 * h;
        float v = fract(along);
        float falling = step(1.0 - 0.5 * rain, fract(sin(col * 269.5 + floor(along) * 183.3 + fk) * 43758.5453));
        float thin = 1.0 - smoothstep(0.0, 0.12, abs(fract(s.x * columns) - 0.35 - 0.3 * h));
        sum += falling * thin * smoothstep(0.0, 0.02, v) * (1.0 - smoothstep(0.02, 0.1, v)) * (1.0 - 0.25 * fk);
    }
    return sum;
}

// The water's slope at `p`: its own slow waves, the ring spreading from each struck bulb, and the rain's.
vec2 slope(vec2 p, float grain) {
    // Three sizes of wave, each turned, drifting and welling its own way, so nothing lines up or repeats.
    vec2 s = swell * (1.3 * fade(0.9, grain) * lean(p * 1.1 + clock * vec2(0.24, 0.14), 0.8 * clock)
        + fade(0.43, grain) * (lean(TURN * p * 2.3 + clock * vec2(-0.33, 0.22), 1.2 * clock) * TURN)
        + 0.7 * fade(0.21, grain) * (TURN * lean(p * TURN * 4.7 + clock * vec2(0.2, -0.45), 2.0 * clock)));
    for (int i = 0; i < dropped; i++) {
        // A ring is one swell and its trough. It is wider the further it has gone, and no two bulbs'
        // are the same width, so that many rings at once do not add up to even stripes.
        vec2 d = p - drops[i].xy;
        float d2 = dot(d, d);
        float reach = 2.2 * drops[i].w;
        float inner = max(drops[i].z - reach, 0.0), outer = drops[i].z + reach;
        if (d2 < inner * inner || d2 > outer * outer) continue;
        float r = sqrt(d2) + 1e-4;
        float x = (r - drops[i].z) / drops[i].w;
        s += d / r * (steep[i] * fade(2.0 * drops[i].w, grain) * exp(-x * x) * sin(PI * x) / sqrt(1.0 + r));
    }
    // Three grids of squares, each turned from the last, so the rain's rings show no grid.
    if (rain > 0.0) s += shower(p, 1.0, 0.0, grain) + shower(TURN * p, 1.4, 31.0, grain) * TURN
        + TURN * shower(p * TURN, 0.62, 57.0, grain);
    return s;
}

// The radius the lens blurs a point to, `dist` metres away.
float blur(float dist) { return bokeh * abs(dist - focus) / focus; }

// A disc of radius sqrt(r2) with a soft edge, that holds one unit of light; h2 is the squared distance from its middle.
float disc(float h2, float r2) { return (1.0 - smoothstep(0.64 * r2, r2, h2)) / (2.576 * r2); }

// The night's light on things: a little, and cold.
vec3 moon() { return night * vec3(0.75, 0.95, 1.4); }

// The filament, a short bar across the bulb, `ex` across and sqrt(`ey2`) up from its middle, `b`
// metres away and blurred by `c`: 1 inside it, 0 outside. `area` gets its size as drawn, which is
// never thinner than half a pixel.
float coil(float ex, float ey2, float b, float c, out float area) {
    float m2 = c * c + 0.25 * PIXEL * PIXEL * b * b;
    float ax = FIL.x * FIL.x + m2, ay = FIL.y * FIL.y + m2;
    area = 2.576 * sqrt(ax * ay);
    return 1.0 - smoothstep(0.64, 1.0, ex * ex / ax + ey2 / ay);
}

// What a ray from `ro` along `rd` sees of the lit bulbs before it has gone `far` metres: each
// glass, and each bulb's light scattered by the haze along the way (the light falls off as
// 1/d^2 from the bulb, summed along the ray in closed form; `wisp` scales it). With `lens` 1 it
// is the camera's own ray: a bulb off the focus distance spreads into a disc, and the mist round
// each bulb has its own drifting shape, thicker near the water. Otherwise it is a
// reflection: `rough` blurs it by that many metres per metre travelled, and `stretch` draws it
// that much taller than wide, as a floor reflects. `fallen` gets the light falling on a
// surface at `ro` that faces `n`.
vec3 gather(vec3 ro, vec3 rd, float far, float lens, float rough, float stretch, float wisp, vec3 n, out vec3 fallen) {
    vec3 across = normalize(cross(rd, vec3(0.0, 1.0, 0.0)) + vec3(1e-5, 0.0, 0.0));
    vec3 seen = vec3(0.0);
    vec3 drift = clock * vec3(0.11, 0.03, 0.07);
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
            if (lens > 0.0) {
                float area;
                float hot = coil(ex, dot(e, e) - ex * ex, b, c, area);
                glass = 0.85 * hot / area + 0.15 * disc(h2, BULB * BULB + c * c);
            } else {
                float q = h2 / r2;
                glass = exp(-q * q) / (2.784 * r2 * stretch);
            }
        }
        float thick = 1.3;
        float shaped = lens * clamp((20.0 - float(i)) / 8.0, 0.0, 1.0);       // only the brightest get a shape of their own
        if (shaped > 0.0) {
            vec3 q = ro + clamp(b, 0.0, far) * rd;                       // where the ray passes the bulb closest
            float wave = dot(sin(q * 1.1 + drift), cos(q.zxy * 0.83 + 1.7));    // slow soft shapes, -1.5 to 1.5
            thick = mix(thick, (1.0 + 0.38 * wave) * (0.8 + 1.1 * exp(-max(q.y, 0.0) / MIST)), shaped);
            // Rain on hot glass: a wisp of steam rises off the bulb, widens, and leans with the wind.
            vec3 over = q - bulbs[i].xyz;
            float rise = over.y - 0.5 * BULB;
            if (rain > 0.0 && rise > 0.0 && rise < 1.2) {
                vec2 off = (over.xz + vec2(0.16, 0.03) * rise) / (0.02 + 0.2 * rise);
                float out2 = dot(off, off);
                if (out2 < 5.0) {
                    vec3 at = vec3(over.x * 11.0 + bulbs[i].x * 3.1, rise * 6.0 - clock * 1.9, over.z * 11.0 + bulbs[i].z * 2.3);
                    float curl = cloud(at) * cloud(2.3 * at + 9.0);
                    thick += shaped * STEAM * rain * curl * exp(-out2) * smoothstep(0.0, 0.04, rise) * exp(-rise / 0.3);
                }
            }
        }
        seen += glow[i] * warmth * (haze * wisp * thick * air) + core[i] * glass;
        fallen += glow[i] * max(dot(d, n), 0.0) / (d2 * sqrt(d2) + 1e-4);
    }
    return seen;
}

// The light the lit bulbs throw on a small thing at `p` that faces `n` and is seen along `rd`: what
// falls on it, and in `gleam` what a wet or polished face mirrors of it, the tighter the higher
// `polish`. `own` is the bulb the thing belongs to: its light is left out.
vec3 lamplight(vec3 p, vec3 n, vec3 rd, int own, float polish, out vec3 gleam) {
    vec3 fall = vec3(0.0);
    gleam = vec3(0.0);
    vec3 r = reflect(rd, n);
    for (int j = 0; j < lit; j++) {
        if (j == own) continue;
        vec3 l = bulbs[j].xyz - p;
        float d2 = dot(l, l) + 0.01;
        l *= inversesqrt(d2);
        vec3 light = glow[j] / d2;
        fall += light * max(0.3 + 0.7 * dot(n, l), 0.0);       // a round thing is lit a little past its edge
        gleam += light * pow(max(dot(r, l), 0.0), polish);
    }
    return fall;
}

// Every bulb as a thing: its glass, which shows most at its edge and carries a small shine, and its
// filament, in the night's light and the light of the other bulbs, so that a bulb is there to see
// when nothing is played. And for the bulbs that throw no light on the room, the dull glow of a
// filament going out or coming on.
vec3 embers(vec3 ro, vec3 rd, float far) {
    vec3 seen = vec3(0.0);
    vec3 right = normalize(cross(vec3(0.0, 1.0, 0.0), rd));
    vec3 over = cross(rd, right);
    vec3 lit_by = moon() + 0.1 * room;
    for (int i = 0; i < N; i++) {
        vec3 d = bulbs[i].xyz - ro;
        float b = dot(d, rd);
        if (b <= 0.0 || b >= far) continue;
        vec3 e = d - b * rd;
        float h2 = dot(e, e);
        float c = blur(b);
        float g2 = BULB * BULB + c * c;
        if (h2 >= g2) continue;
        float ex = dot(e, right), ey = dot(e, over);
        float rr = h2 / g2, thin = BULB * BULB / g2, area;
        float wire = coil(ex, ey * ey, b, c, area);
        float inside = 1.0 - smoothstep(0.75, 1.0, rr);
        float rim = 2.5 * (0.08 + 0.92 * rr * rr);
        vec2 from_shine = vec2(-ex, -ey) / sqrt(g2) - vec2(-0.35, 0.4);
        float body = inside * (rim + 9.0 * exp(-dot(from_shine, from_shine) / 0.02));
        float wire_seen = 8.0 * wire * 2.576 * FIL.x * FIL.y / area;
        seen += lit_by * (thin * body + wire_seen);
        if (i >= lit) seen += core[i] * wire / area;
        if (lit > 0) {
            // The lit bulbs show in it: each as a glint on the side of the glass that faces it, and a
            // fainter one across from it, off the inside of the far wall. A glint is never drawn
            // smaller than a pixel, and is the dimmer for it.
            float back = sqrt(g2 - h2);
            vec3 n = (-e - back * rd) / sqrt(g2);
            vec3 r = reflect(rd, n), r2 = reflect(rd, (e - back * rd) / sqrt(g2));
            float polish = clamp(0.9 * g2 / (PIXEL * PIXEL * b * b), 8.0, 60.0);
            vec3 fall = vec3(0.0), gleam = vec3(0.0);
            for (int j = 0; j < lit; j++) {
                if (j == i) continue;
                vec3 l = bulbs[j].xyz - bulbs[i].xyz;
                float d2 = dot(l, l) + 0.01;
                l *= inversesqrt(d2);
                vec3 light = glow[j] / d2;
                fall += light * max(0.3 + 0.7 * dot(n, l), 0.0);
                gleam += light * (pow(max(dot(r, l), 0.0), polish) + 0.35 * pow(max(dot(r2, l), 0.0), polish));
            }
            seen += thin * inside * (GLASS.x * rim * fall + GLASS.y * polish * gleam) + GLASS.x * wire_seen * fall;
        }
    }
    return seen;
}

// The specks in the air: dust near the brightest bulbs, each mote catching its bulb's light, and the
// drop a struck bulb lets fall, a thin streak as long as it falls while the shutter is open. One
// out of focus spreads so thin that it is not seen.
vec3 dust(vec3 ro, vec3 rd, float far, float pixel) {
    vec3 seen = vec3(0.0);
    vec3 u = vec3(0.0, 1.0, 0.0) - rd * rd.y;                           // up, as the ray sees it
    float uu = dot(u, u);
    for (int i = 0; i < moted; i++) {
        vec3 d = motes[i].xyz - ro;
        float b = dot(d, rd);
        if (b <= 0.0 || b >= far) continue;
        float c = blur(b), small = 0.8 * pixel * b;
        float r2 = small * small + c * c;
        vec3 e = d - b * rd;
        float half_length = motes[i].w;
        e += clamp(-dot(e, u) / uu, -half_length, half_length) * u;       // to the nearest point of the streak
        float h2 = dot(e, e);
        if (h2 >= r2) continue;
        seen += mote_light[i] * disc(h2, r2) / (1.0 + 1.27 * half_length / sqrt(r2));
    }
    return seen;
}

// The stands: a brass socket under each glass, then a thin rod down to the water. Each is round, and
// wet: lit by its own bulb from above, by the lit bulbs round it from their side, and by the night.
// Returns their colour, in a how much of the pixel they cover, and in `depth` how far off the one
// that covers most of it is. The ray has already come `gone` metres. `lens` 1 is the camera's own
// ray; a reflection in the water passes `rough`, the metres it blurs for each metre travelled.
// No stand further than `reach` metres to the side of the ray is looked at: none shows from there.
vec4 stands(vec3 ro, vec3 rd, float far, float pixel, float gone, float lens, float rough, float reach, out float depth) {
    float slant = inversesqrt(max(dot(rd.xz, rd.xz), 1e-6));    // metres along the ray for each metre over the ground
    vec2 ahead = rd.xz * slant;                                  // the way the ray goes, seen from above
    vec2 aside = vec2(-ahead.y, ahead.x);
    vec3 colour = vec3(0.0);
    float cover = 0.0;
    depth = far;
    for (int i = 0; i < N; i++) {
        vec2 d = bulbs[i].xz - ro.xz;
        float off = -dot(d, aside);                                 // how far the ray passes to the side of it
        if (abs(off) > reach) continue;
        float t = dot(d, ahead) * slant;
        if (t <= 0.0 || t >= far) continue;
        float y = ro.y + t * rd.y;
        float fall = bulbs[i].y - 0.9 * BULB - y;                   // how far under the glass
        float smear = rough * STREAK * t;                           // the water draws a reflection's end out
        if (fall < -smear || fall > bulbs[i].y) continue;
        bool socket = fall < SOCKET_LENGTH;
        float body = socket ? SOCKET : ROD;
        // Never thinner than a pixel. Out of focus it softens, but far less than the lens would have it:
        // a bulb must be seen to stand on something.
        float fine = pixel * (t + gone);
        float width = max(body, 0.7 * fine) + 0.3 * lens * blur(t) + rough * t;
        float c = (1.0 - smoothstep(0.5 * width, width, abs(off))) * min(1.0, body / width);
        if (smear > 0.0) c *= smoothstep(-smear, smear, fall);
        if (c < (rough > 0.0 ? 0.03 : 0.01)) continue;
        // Its face turns away to either side; one too thin to show that is lit as if flat.
        float u = clamp(off / (0.8 * width), -1.0, 1.0) * smoothstep(0.5, 1.5, body / fine);
        vec2 face = u * aside - sqrt(1.0 - u * u) * ahead;
        vec3 n = vec3(face.x, 0.0, face.y);
        // A reflection is too blurred to show which bulbs light a stand: there the room's light stands in for them.
        vec3 gleam = vec3(0.0), lamps = 8.0 * room;
        if (rough == 0.0) lamps = lamplight(vec3(bulbs[i].x, y, bulbs[i].z), n, rd, i, socket ? 24.0 : 12.0, gleam);
        vec3 metal = socket ? vec3(0.85, 0.58, 0.22) : vec3(0.75, 0.72, 0.68);
        vec3 light = glow[i] * 0.2 / (0.05 + max(fall, 0.0)) + METAL.x * lamps + METAL.y * gleam + room * 0.04
            + 1.5 * moon() * max(0.45 + 0.55 * dot(n, MOON), 0.0);
        colour += c * metal * light;
        if (c > cover) { cover = c; depth = t; }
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
    PIXEL = pixel;

    // The water, or past it the sky.
    bool on_floor = rd.y < -1e-5;
    float t = on_floor ? min(-eye.y / rd.y, FAR) : FAR;
    vec3 p = eye + t * rd;
    vec3 colour, fallen;

    if (on_floor) {
        // The water: dark, and a mirror the flatter the eye looks along it. Its slope bends what it reflects.
        float grain = -rd.y / (pixel * t);                                 // pixels to a metre of water, along the view
        vec2 sl = slope(p.xz, grain);
        vec3 n = normalize(vec3(-sl.x, 1.0, -sl.y));
        vec3 r = reflect(rd, n);
        r.y = abs(r.y);                                                     // never down into the water
        float fresnel = 0.02 + 0.98 * pow(1.0 - max(dot(-rd, n), 0.0), 5.0);
        // The side of a wave that leans toward a bulb catches more of its light: GLINT times over, so a ring shows all the way round.
        vec3 mirrored = gather(p, r, 40.0, 0.0, GLOSS, STREAK, 1.0, vec3(-GLINT * sl.x, 1.0, -GLINT * sl.y), fallen);
        // The stands stand in it: each one's reflection runs down from its foot, sharp there and lost further off.
        float no_depth;
        vec4 below = stands(p, r, 28.0, pixel, t, 0.0, GLOSS, 0.7, no_depth);
        mirrored = mirrored * (1.0 - below.a) + below.rgb;
        // A little of the light that falls on it comes back out of the water itself.
        colour = fresnel * (mirrored + sky(r)) + 0.07 / PI * vec3(1.0, 0.85, 0.7) * fallen;
    } else {
        colour = sky(rd);
    }

    float rod_at;
    vec4 rods = stands(eye, rd, t, pixel, 0.0, 1.0, 0.0, 0.2, rod_at);
    colour = colour * (1.0 - rods.a) + rods.rgb;

    // The haze is not even: slow wisps drift through it.
    vec3 q = (eye + 12.0 * rd) * 0.3 + clock * vec3(0.02, 0.006, 0.012);
    float wisp = 0.62 + 0.76 * (0.65 * cloud(q) + 0.35 * cloud(2.7 * q + 5.0));

    vec3 unused;
    vec3 air = gather(eye, rd, t, 1.0, 0.0, 1.0, wisp, vec3(0.0), unused);
    // A stand hides the lit air and the bulbs behind it: it stands dark against their glow.
    if (rods.a > 0.02) air = mix(air, gather(eye, rd, rod_at + 0.3, 1.0, 0.0, 1.0, wisp, vec3(0.0), unused), rods.a);
    if (rain > 0.0) air += min(air, vec3(0.6)) * (1.2 * streaks(s));      // rain shows only in lit air
    colour += air + embers(eye, rd, t) + dust(eye, rd, t, pixel);
    return vec4(colour, 1.0);
}
