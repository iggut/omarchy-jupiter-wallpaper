uniform sampler2D overviewTex;
uniform sampler2D portraitTex;
uniform sampler2D backdropTex;
uniform sampler2D inkTex;
uniform vec2 overviewSize;
uniform vec2 portraitSize;
uniform vec2 backdropSize;
uniform vec2 flowPhase; // sin(theta), cos(theta) - 1 from the portrait PTS
uniform vec2 outputSize;
uniform vec2 anchor;
uniform vec2 center;
uniform float zoom;
uniform float progress;
uniform float portraitScale;
uniform vec3 globeShape;
uniform int portraitReady;
uniform int portraitCrop;
uniform int hasBackdrop;
uniform int flip;
out vec4 color;

// 5-tap optimized Catmull-Rom sampler (keeps zoomed rings & continents razor crisp).
vec3 sampleCR(sampler2D tex, vec2 uv, vec2 texSize) {
    vec2 samplePos = uv * texSize;
    vec2 tc1 = floor(samplePos - 0.5) + 0.5;
    vec2 f = samplePos - tc1;
    vec2 f2 = f * f;
    vec2 f3 = f2 * f;

    vec2 w0 = f2 - 0.5 * (f3 + f);
    vec2 w1 = 1.5 * f3 - 2.5 * f2 + 1.0;
    vec2 w3 = 0.5 * (f3 - f2);
    vec2 w2 = 1.0 - w0 - w1 - w3;

    vec2 w12 = w1 + w2;
    vec2 tc0 = (tc1 - 1.0) / texSize;
    vec2 tc3 = (tc1 + 2.0) / texSize;
    vec2 tc12 = (tc1 + w2 / w12) / texSize;

    vec2 lim = vec2(0.5) / texSize;
    vec2 maxLim = vec2(1.0) - lim;
    tc0 = clamp(tc0, lim, maxLim);
    tc3 = clamp(tc3, lim, maxLim);
    tc12 = clamp(tc12, lim, maxLim);

    vec3 c0 = texture(tex, vec2(tc12.x, tc0.y)).rgb * (w12.x * w0.y);
    vec3 c1 = texture(tex, vec2(tc0.x, tc12.y)).rgb * (w0.x * w12.y);
    vec3 c2 = texture(tex, vec2(tc12.x, tc12.y)).rgb * (w12.x * w12.y);
    vec3 c3 = texture(tex, vec2(tc3.x, tc12.y)).rgb * (w3.x * w12.y);
    vec3 c4 = texture(tex, vec2(tc12.x, tc3.y)).rgb * (w12.x * w3.y);

    float wsum = w12.x * w0.y + w0.x * w12.y + w12.x * w12.y + w3.x * w12.y + w12.x * w3.y;
    return (c0 + c1 + c2 + c3 + c4) / max(wsum, 1e-5);
}

// Use the clear band just outside the dial. The corners of a square crop
// contain stardust and are not reliable samples of the paper color.
vec3 paperColor() {
    if (portraitReady == 0) return texture(overviewTex, vec2(0.5) / overviewSize).rgb;
    return texture(portraitTex, vec2(0.5) + vec2(796.0, 0.0) / portraitSize).rgb;
}

// Forward displacement in centred, 1920 x 1080 illustration coordinates.
// Keep the ink clear of both the compass and the edge of the canvas.
vec2 current(vec2 q) {
    float w = smoothstep(408.0, 515.0, length(q)) * (1.0 - smoothstep(425.0, 518.0, abs(q.y)));
    float phi = 0.010 * q.y * q.x / 580.0 + 0.006 * q.x;
    float s = sin(phi), c = cos(phi);
    float a = dot(vec2(c, s), flowPhase);
    float b = dot(vec2(-s, c), flowPhase);
    vec2 r = q / vec2(680.0, 370.0);
    return w * (vec2(-5.0 * r.y, 4.8 * r.x) * a + 2.35 * b * r);
}

vec3 flowingSky(vec2 plate, vec2 uv) {
    // Invert the gentle warp with two iterations. Leave the fine stars
    // and arcs fixed above the moving clouds.
    vec2 q = plate * 0.5;
    vec2 source = q - current(q - current(q));
    vec3 gas = sampleCR(backdropTex, 0.5 + 2.0 * source / backdropSize, backdropSize);
    vec4 ink = texture(inkTex, uv);
    return gas * (1.0 - ink.a) + ink.rgb;
}

void main() {
    vec2 p = gl_FragCoord.xy - outputSize * 0.5;
    if (flip != 0) p.y = -p.y;
    p /= max(outputSize.x / 3840.0, outputSize.y / 2160.0);
    vec2 local = p - center;
    vec3 paper = paperColor();
    vec3 sky = paper;

    // The view can run off either edge when following an outer planet.
    // Feather only the departing edge, never stretch its last line of pixels.
    if (progress < 0.66 || portraitReady == 0) {
        vec2 pos = anchor + local / zoom;
        vec2 edge = min(pos, overviewSize - pos);
        vec2 uv = pos / overviewSize;
        float fade = smoothstep(0.0, 0.12, progress);
        float inside = mix(1.0, smoothstep(0.0, 112.0, min(edge.x, edge.y)), fade);
        vec3 system = progress > 0.0 ? sampleCR(overviewTex, uv, overviewSize) : texture(overviewTex, uv).rgb;
        sky = mix(paper, system, inside);
    }

    if (progress > 0.0 && portraitReady != 0) {
        vec2 q = local / portraitScale;
        float radius = length(q);
        float inPort = 1.0 - smoothstep(788.0, 800.0, radius);
        bool moving = progress < 1.0;
        vec3 portrait = paper;
        if (inPort > 0.0) {
            vec2 uv = vec2(0.5) + q / portraitSize;
            portrait = moving ? sampleCR(portraitTex, uv, portraitSize) : texture(portraitTex, uv).rgb;
        }

        // Follow a single globe. Pick up its surface first, then open the
        // surrounding sky from the limb out to the moons and the compass.
        float ct = cos(globeShape.z), st = sin(globeShape.z);
        vec2 qr = vec2(q.x * ct + q.y * st, -q.x * st + q.y * ct);
        float limb = length(qr / globeShape.xy);
        float outside = max(0.0, radius - globeShape.x) / (800.0 - globeShape.x);
        float front = smoothstep(0.86, 1.15, limb) * 0.14 + 0.22 * min(1.0, outside);
        float develop = smoothstep(0.075 + front, 0.30 + front, progress);

        // Let the overview fall away before the two luminous arms sweep in.
        // The ground moves much more slowly than the camera's foreground.
        float depart = smoothstep(0.18, 0.59, progress);
        float arrive = smoothstep(0.34, 0.89, progress);
        vec3 ground = paper;
        if (arrive > 0.0) {
            float travel = 1.0 - smoothstep(0.35, 1.0, progress);
            vec2 plate = (p - center * (0.50 * travel)) * (1.0 - 0.20 * travel);
            if (hasBackdrop != 0) {
                vec2 uv = vec2(0.5) + plate / backdropSize;
                vec3 bg = hasBackdrop == 2 ? flowingSky(plate, uv)
                    : (moving ? sampleCR(backdropTex, uv, backdropSize) : texture(backdropTex, uv).rgb);
                vec2 edge = smoothstep(vec2(0.0), 2.0 / backdropSize, uv)
                          * (1.0 - smoothstep(1.0 - 2.0 / backdropSize, vec2(1.0), uv));
                ground = mix(paper, bg + (paper - texture(backdropTex, vec2(0.5)).rgb), edge.x * edge.y);
            } else if (portraitCrop == 0) {
                // A full-frame loop already has the wings baked in. Mask its
                // stationary centre so there is still just one moving planet.
                vec2 uv = vec2(0.5) + plate / portraitSize;
                vec3 bg = moving ? sampleCR(portraitTex, uv, portraitSize) : texture(portraitTex, uv).rgb;
                vec2 edge = smoothstep(vec2(0.0), 2.0 / portraitSize, uv)
                          * (1.0 - smoothstep(1.0 - 2.0 / portraitSize, vec2(1.0), uv));
                ground = mix(paper, bg, smoothstep(788.0, 800.0, length(plate)) * edge.x * edge.y);
            }
        }
        vec3 wings = mix(mix(sky, paper, depart), ground, arrive);
        sky = mix(wings, portrait, develop * inPort);
    }

    float ign = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
    color = vec4(clamp(sky + (ign - 0.5) / 255.0, 0.0, 1.0), 1.0);
}
