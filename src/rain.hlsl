// All positions are physical pixels. Luminance is linear through the blend stage.
cbuffer Scene : register(b0) {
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
Texture2D<float4> glyphs : register(t0);
SamplerState ink : register(s0);

uint mix32(uint n) {
    n ^= n >> 16;
    n *= 0x7feb352du;
    n ^= n >> 15;
    n *= 0x846ca68bu;
    return n ^ (n >> 16);
}
float rnd(uint n) { return (mix32(n) >> 8) * (1.0/16777216.0); }

struct Out {
    float4 pos : SV_Position;
    float2 uv : TEXCOORD0;
    nointerpolation float4 color : COLOR0;
    nointerpolation float3 lens : TEXCOORD1;
};

Out VS(uint vertex : SV_VertexID, uint instance : SV_InstanceID) {
    Out o = (Out)0;
    uint r = instance / uint(columns);
    uint c = instance - r * uint(columns);
    uint key = mix32(c * 7309u + uint(seed) + uint(layer) * 13591u);
    float row = float(r)-3.0;
    float col = float(c)-1.0;
    float t = clockTime * speed * motion;
    float rate = lerp(4.8, 12.5, rnd(key+1u)) + .34 + 1.1*rnd(key+2u);
    // Glyph positions are independent of time. Only the illumination moves.
    float2 center = float2(col+.5+(rnd(key+3u)-.5)*.36, row+rnd(key+4u)) * pitch;
    float period = (37.0+44.0*rnd(key+5u))*spacing;
    float progress = (rate*t + 150.0*rnd(key+6u) - row + 300.0)/period;
    uint wave = mix32(key + uint(floor(progress))*919u);
    float distance = frac(progress) * period;
    float length = min(0.86*period,lerp(10.0,39.0,rnd(wave+2u)));
    float alive = smoothstep(0,.84,distance);
    float strength = saturate(1.0-distance/length);
    float hot = alive * (1.0-smoothstep(.93,1.95,distance));
    // Cull empty sections before rasterization. No bitmap clears or CPU glyph updates.
    if (strength <= .001 || center.y < -pitch.y*1.35 || center.y>canvas.y+pitch.y*1.35) {
        o.pos = float4(-3,-3,0,1);
        return o;
    }

    uint cell = mix32(r*1759u + key + wave);
    float change = t * lerp(.18,1.42,rnd(cell)) + rnd(cell+1u);
    uint revision = uint(floor(change));
    uint ch = mix32(cell + revision*2311u);
    uint glyph = ch & 127u;
    float variation = lerp(.24,1.20,rnd(cell+2u));
    float depth = lerp(.19,1.,rnd(wave+4u));
    float flicker = 1.0-.25*smoothstep(.78,1.,frac(change));
    float glint = saturate(1.0-abs(frac(change)-.07)*7.) * step(.76,rnd(ch+7u));
    float trail = (strength*(.20+strength*.80))*alive*variation*flicker*(.90+glint*.73);
    float lead = hot * (.66+.34*rnd(wave+5u));
    float peak = lead * saturate(depth*1.72) * (layer<1.5?.15:(layer>2.5?.68:1.));
    float beam = trail * depth * .83 + lead*depth*.46;
    float3 emerald = lerp(float3(.0025,1.,.047),float3(.025,1.,.207),rnd(wave+6u));
    float3 light = beam*emerald + peak*float3(.78,.57,.89)*headroom;
    float2 ndc = center/canvas*2.-1.;
    float vignette = 1.-.22*dot(ndc,ndc);
    float power = intensity*white*exposure*vignette;
    float2 corner = float2(vertex&1u,vertex>>1u)-.5;
    float2 xy = center + corner*pitch*float2(2.16,1.75);
    o.pos = float4((xy/canvas*2.-1.)*float2(1,-1),0,1);
    float2 tile = float2(glyph%16u,glyph/16u);
    o.uv = (tile+.5+corner*.965)/float2(16.,8.);
    o.color = float4(light*power, (beam + peak*.88)*power);
    o.lens = float3(softness, min(1.,pitch.y/21.),peak*power);
    return o;
}

float4 PS(Out i) : SV_Target {
    // Four cached scales from a single bilinear texture lookup. Additive quads
    // overlap across glyph boundaries for continuous green light diffusion.
    float4 s = glyphs.SampleLevel(ink,i.uv,0);
    float inkBase = lerp(s.g,s.r,lerp(.08,1.,i.lens.y));
    float core = lerp(inkBase,s.b,i.lens.x);
    float bloom = dot(s.gba,float3(.055,.20,.23));
    float3 color = i.color.rgb*core + i.color.a*bloom*float3(.002,1.,.12);
    color += i.lens.z*(s.b*.16 + s.a*.35)*float3(.17,1.,.49);
    return float4(color,0);
}
