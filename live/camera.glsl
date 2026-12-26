uniform sampler2D overviewTex;
uniform sampler2D portraitTex;
uniform sampler2D backdropTex;
uniform vec2 overviewSize;
uniform vec2 portraitSize;
uniform vec2 backdropSize;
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

void main() {
    vec2 p = gl_FragCoord.xy - outputSize * 0.5;
    if (flip != 0) p.y = -p.y;
    p /= max(outputSize.x / 3840.0, outputSize.y / 2160.0);
    vec2 local = p - center;

    vec3 space = (portraitReady != 0)
        ? texture(portraitTex, vec2(0.5) / portraitSize).rgb
        : texture(overviewTex, vec2(0.5) / overviewSize).rgb;
    vec3 sky = space;

    if (progress < 1.0) {
        vec2 oPos = clamp(anchor + local / max(zoom, 1e-4), vec2(0.5), overviewSize - 0.5);
        vec2 oUv = oPos / overviewSize;
        sky = (progress > 0.01) ? sampleCR(overviewTex, oUv, overviewSize) : texture(overviewTex, oUv).rgb;
    }

    if (progress > 0.0 && portraitReady != 0) {
        vec2 q = local / max(portraitScale, 1e-4);
        vec3 solo = space;
        if (portraitCrop != 0 && hasBackdrop != 0) {
            float bgT = smoothstep(0.15, 1.0, progress);
            float bgScale = mix(0.86, 1.0, bgT);
            vec2 bUv = clamp((vec2(1920.0, 1080.0) + p * bgScale) / backdropSize,
                             vec2(0.5) / backdropSize, vec2(1.0) - vec2(0.5) / backdropSize);
            vec3 bg = (progress < 0.999) ? sampleCR(backdropTex, bUv, backdropSize) : texture(backdropTex, bUv).rgb;
            vec3 portVoid = texture(portraitTex, vec2(0.5) / portraitSize).rgb;
            vec3 bgVoid = texture(backdropTex, vec2(0.5, 0.5)).rgb;
            bg = clamp(bg + (portVoid - bgVoid), 0.0, 1.0);
            float inPort = 1.0 - smoothstep(774.0, 796.0, length(q));
            vec3 port = bg;
            if (inPort > 0.001) {
                vec2 pUv = clamp(q / 1600.0 + 0.5, vec2(0.5) / portraitSize, vec2(1.0) - vec2(0.5) / portraitSize);
                port = (progress < 0.999) ? sampleCR(portraitTex, pUv, portraitSize) : texture(portraitTex, pUv).rgb;
            }
            solo = mix(bg, port, inPort);
        } else if (portraitCrop != 0) {
            if (abs(q.x) <= 799.0 && abs(q.y) <= 799.0) {
                vec2 pUv = clamp(q / 1600.0 + 0.5, vec2(0.5) / portraitSize, vec2(1.0) - vec2(0.5) / portraitSize);
                solo = (progress < 0.999) ? sampleCR(portraitTex, pUv, portraitSize) : texture(portraitTex, pUv).rgb;
            }
        } else {
            vec2 pUv = clamp((vec2(1920.0, 1080.0) + q) / portraitSize,
                             vec2(0.5) / portraitSize, vec2(1.0) - vec2(0.5) / portraitSize);
            solo = (progress < 0.999) ? sampleCR(portraitTex, pUv, portraitSize) : texture(portraitTex, pUv).rgb;
        }
        // Subtle early detail crystallization strictly inside the planet's own globe ellipse.
        // The medallion circle itself zooms and fades on the exact same progress clock.
        float ct = cos(globeShape.z);
        float st = sin(globeShape.z);
        vec2 qr = vec2(q.x * ct + q.y * st, -q.x * st + q.y * ct);
        vec2 gq = qr / max(globeShape.xy, vec2(1.0));
        float inGlobe = 1.0 - smoothstep(0.92, 0.99, length(gq));
        float blend = max(progress, inGlobe * smoothstep(0.18, 0.52, progress));
        sky = mix(sky, solo, blend);
    }

    // 1-bit Interleaved Gradient Noise dither to keep dark gradients spotless.
    float ign = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
    sky = clamp(sky + (ign - 0.5) / 255.0, 0.0, 1.0);
    color = vec4(sky, 1.0);
}
