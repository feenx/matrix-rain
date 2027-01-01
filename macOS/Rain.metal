#include <metal_stdlib>
using namespace metal;

struct Scene {
    float2 canvas;
    float clockTime;
    float seed;
    float white;
    float headroom;
    float speed;
    float exposure;
    float2 pitch;
    float columns;
    float layer;
    float intensity;
    float softness;
    float spacing;
    float motion;
};
uint mix32(uint n) {
    n ^= n >> 16;
    n *= 0x7feb352du;
    n ^= n >> 15;
    n *= 0x846ca68bu;
    return n ^ (n >> 16);
}
float rnd(uint n) { return (mix32(n) >> 8) * (1.0/16777216.0); }

struct Out {
    float4 pos [[position]];
    float2 uv;
    float4 color [[flat]];
    float3 lens [[flat]];
};

vertex Out rainVertex(uint v [[vertex_id]], uint instance [[instance_id]],
                      constant Scene &scene [[buffer(0)]]) {
    float2 canvas = scene.canvas, pitch = scene.pitch;
    float seed = scene.seed, layer = scene.layer, columns = scene.columns;
    float spacing = scene.spacing, softness = scene.softness, headroom = scene.headroom;
    float intensity = scene.intensity, white = scene.white, exposure = scene.exposure;
    float clockTime = scene.clockTime, motion = scene.motion, speed = scene.speed;
    Out o = {};
    uint r = instance / uint(columns);
    uint c = instance - r * uint(columns);
    uint key = mix32(c * 7309u + uint(seed) + uint(layer) * 13591u);
    float row = float(r)-3.0;
    float col = float(c)-1.0;
    float t = clockTime * speed * motion;
    float rate = mix(4.8, 12.5, rnd(key+1u)) + .34 + 1.1*rnd(key+2u);
    // Glyph positions are independent of time. Only the illumination moves.
    float2 center = float2(col+.5+(rnd(key+3u)-.5)*.36, row+rnd(key+4u)) * pitch;
    float period = (37.0+44.0*rnd(key+5u))*spacing;
    float progress = (rate*t + 150.0*rnd(key+6u) - row + 300.0)/period;
    uint wave = mix32(key + uint(floor(progress))*919u);
    float distance = fract(progress) * period;
    float length = min(0.86*period,mix(10.0,39.0,rnd(wave+2u)));
    float alive = smoothstep(0.,.84,distance);
    float strength = saturate(1.0-distance/length);
    float hot = alive * (1.0-smoothstep(.93,1.95,distance));
    // Cull empty sections before rasterization. No bitmap clears or CPU glyph updates.
    if (strength <= .001 || center.y < -pitch.y*1.35 || center.y>canvas.y+pitch.y*1.35) {
        o.pos = float4(-3,-3,0,1);
        return o;
    }

    uint cell = mix32(r*1759u + key + wave);
    float change = t * mix(.18,1.42,rnd(cell)) + rnd(cell+1u);
    uint revision = uint(floor(change));
    uint ch = mix32(cell + revision*2311u);
    uint glyph = ch & 127u;
    float variation = mix(.24,1.20,rnd(cell+2u));
    float depth = mix(.19,1.,rnd(wave+4u));
    float flicker = 1.0-.25*smoothstep(.78,1.,fract(change));
    float glint = saturate(1.0-abs(fract(change)-.07)*7.) * step(.76,rnd(ch+7u));
    float trail = (strength*(.20+strength*.80))*alive*variation*flicker*(.90+glint*.73);
    float lead = hot * (.66+.34*rnd(wave+5u));
    float peak = lead * saturate(depth*1.72) * (layer<1.5?.15:(layer>2.5?.68:1.));
    float beam = trail * depth * .83 + lead*depth*.46;
    float3 emerald = mix(float3(.0025,1.,.047),float3(.025,1.,.207),rnd(wave+6u));
    float3 light = beam*emerald + peak*float3(.78,.57,.89)*headroom;
    float2 ndc = center/canvas*2.-1.;
    float vignette = 1.-.22*dot(ndc,ndc);
    float power = intensity*white*exposure*vignette;
    float2 corner = float2(v&1u,v>>1u)-.5;
    float2 xy = center + corner*pitch*float2(2.16,1.75);
    o.pos = float4((xy/canvas*2.-1.)*float2(1,-1),0,1);
    float2 tile = float2(glyph%16u,glyph/16u);
    o.uv = (tile+.5+corner*.965)/float2(16.,8.);
    o.color = float4(light*power, (beam + peak*.88)*power);
    o.lens = float3(softness, min(1.,pitch.y/21.),peak*power);
    return o;
}

fragment float4 rainFragment(Out i [[stage_in]], texture2d<float> glyphs [[texture(0)]]) {
    constexpr sampler ink(filter::linear, address::clamp_to_edge);
    // Four cached scales from a single bilinear texture lookup. Additive quads
    // overlap across glyph boundaries for continuous green light diffusion.
    float4 s = glyphs.sample(ink,i.uv);
    float inkBase = mix(s.g,s.r,mix(.08,1.,i.lens.y));
    float core = mix(inkBase,s.b,i.lens.x);
    float bloom = dot(s.gba,float3(.055,.20,.23));
    float3 color = i.color.rgb*core + i.color.a*bloom*float3(.002,1.,.12);
    color += i.lens.z*(s.b*.16 + s.a*.35)*float3(.17,1.,.49);
    return float4(color,0);
}
