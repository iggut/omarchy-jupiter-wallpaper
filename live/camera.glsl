uniform sampler2D atlas;
uniform vec2 outputSize;
uniform vec2 tile;
uniform vec2 center;
uniform vec2 anchor;
uniform float zoom;
uniform float progress;
uniform float portraitScale;
uniform bool flip;
out vec4 color;

void main() {
    vec2 p = gl_FragCoord.xy - outputSize * .5;
    if (flip) p.y = -p.y;
    p /= max(outputSize.x / 3840., outputSize.y / 2160.);
    vec2 atlasSize = vec2(6400.,3840.);
    vec2 local = p - center;
    vec3 space = texture(atlas, vec2(.5)/atlasSize).rgb;
    vec3 sky = space;
    if (progress < 1.) {
        // center is the moving planet in the viewport. The original position
        // follows its orbit even during a flight between two moving planets.
        vec2 uv = anchor + local/zoom;
        sky = texture(atlas, clamp(uv, vec2(.5), vec2(3839.5,2159.5))/atlasSize).rgb;
    }
    if (progress > 0.) {
        vec2 q = local / portraitScale;
        vec3 portrait = texture(atlas,(tile+clamp(q,vec2(-639.),vec2(639.)))/atlasSize).rgb;
        // The circle is baked into the portrait. Fade the entire tile on
        // the camera's eased clock so its rim follows the globe at every scale.
        sky = mix(sky,portrait,progress);
    }
    color = vec4(sky,1.);
}
