// What every material of the models looks like. The numbers come from the same tables as the Unreal version (assets/looks.json).
import * as THREE from 'three';
import { fetchJson } from './files.js';

export const quality = { textures: 8, detail: true };
export const shared = {
  time: { value: 0 },
  air: { value: null }, airStart: { value: new THREE.Vector3() }, airSize: { value: new THREE.Vector3(1, 1, 1) }, airOn: { value: 0 },
};

export let tables;
const loader = new THREE.TextureLoader();
const loaded = new Map(), made = new Map();

export async function loadTables() {
  tables ??= await fetchJson('assets/looks.json');
  return tables;
}

export function picture(name, color = false) {
  if (!loaded.has(name)) {
    const texture = loader.load(`assets/textures/${name}.webp`);
    texture.flipY = false;
    texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
    texture.anisotropy = quality.textures;
    texture.colorSpace = color ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    loaded.set(name, texture);
  }
  return loaded.get(name);
}

/** Waits until every picture asked for so far has arrived. */
export function picturesReady() {
  return Promise.all([...loaded.values()].map(t => t.image?.width ? 0 : new Promise(done => {
    const look = () => t.image?.width ? done() : setTimeout(look, 40);
    setTimeout(done, 20000);
    look();
  })));
}

// ------------------------------------------------------------------ shared pieces of shader

const AIR_CODE = `
uniform highp sampler3D air; uniform vec3 airStart, airSize; uniform float airOn;
float skySeen(vec3 p, vec3 n) {
  if (airOn < 0.5) return 1.0;
  vec3 q = (p + n * 0.8 - airStart) / airSize;
  vec3 edge = step(vec3(0.0), q) * step(q, vec3(1.0));
  return mix(1.0, texture(air, q).r, edge.x * edge.y * edge.z);
}`;
const BUMP_CODE = `
vec3 bumped(vec3 n, vec3 p, vec2 uv, vec3 bump) {
  vec3 px = dFdx(p), py = dFdy(p); vec2 ux = dFdx(uv), uy = dFdy(uv);
  vec3 a = cross(py, n), b = cross(n, px);
  vec3 t = a * ux.x + b * uy.x, s = a * ux.y + b * uy.y;
  float size = inversesqrt(max(max(dot(t, t), dot(s, s)), 1e-12));
  return normalize(t * size * bump.x - s * size * bump.y + n * bump.z);
}`;

/** A standard material whose colour, roughness and bumps come from a piece of shader code. */
function custom({ uniforms = {}, head = '', vertex = '', body, options = {}, key }) {
  const material = new THREE.MeshStandardMaterial({ roughness: 1, metalness: 0, ...options });
  material.onBeforeCompile = shader => {
    Object.assign(shader.uniforms, shared, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec2 vM; varying vec3 vW, vUp, vRand; uniform float time;\n#ifndef USE_COLOR\nvarying float vShade;\n#endif')
      .replace('#include <project_vertex>', `
        vec4 placed = vec4(transformed, 1.0); vec3 up = objectNormal; vec3 origin = modelMatrix[3].xyz;
        #ifdef USE_SKINNING
          up = objectNormal;
        #endif
        #ifdef USE_INSTANCING
          placed = instanceMatrix * placed; up = mat3(instanceMatrix) * up; origin = instanceMatrix[3].xyz;
        #endif
        vW = (modelMatrix * placed).xyz; vUp = normalize(mat3(modelMatrix) * up); vM = uv; vRand = fract(origin.xzy * 0.137);
        ${vertex}
        #include <project_vertex>`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying vec2 vM; varying vec3 vW, vUp, vRand; uniform float time;\n${AIR_CODE}\n${BUMP_CODE}\n${head}\nvec3 bumpFound; vec2 bumpAt; float roughFound; float openSky;`)
      .replace('#include <map_fragment>', `
        vec3 up = normalize(vUp); vec3 c = diffuseColor.rgb; bumpFound = vec3(0.0, 0.0, 1.0); bumpAt = vM; roughFound = roughness;
        openSky = skySeen(vW, up);
        ${body}
        diffuseColor.rgb = c;`)
      .replace('#include <color_fragment>', '')
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = clamp(roughFound, 0.045, 1.0);')
      .replace('#include <normal_fragment_maps>', 'normal = bumped(normal, -vViewPosition, bumpAt, bumpFound);')
      .replace('#include <aomap_fragment>', `
        float dim = mix(0.26, 1.0, openSky);
        reflectedLight.indirectDiffuse *= dim; reflectedLight.indirectSpecular *= mix(0.12, 1.0, openSky);`);
  };
  material.customProgramCacheKey = () => key;
  return material;
}

const sampleBump = 'vec3 readBump(sampler2D t, vec2 uv) { vec2 b = texture2D(t, uv).xy * 2.0 - 1.0; return vec3(b, sqrt(max(1.0 - dot(b, b), 0.0))); }\n';
const numbers = row => Object.fromEntries(Object.entries(row).filter(([, v]) => typeof v === 'number').map(([k, v]) => [`k${k}`, { value: v }]));
const vector = v => ({ value: new THREE.Vector3(...v) });

// ------------------------------------------------------------------ the maps

function city(row) {
  return custom({
    key: 'city', options: { metalness: row.Metal },
    uniforms: { ...numbers(row), colorA: vector(row.A), colorB: vector(row.B), lineColor: vector(row.Line), mask: { value: picture(`T_${row.texture}_M`) }, bump: { value: picture(`T_${row.texture}_N`) }, patches: { value: picture('T_Concrete_M') } },
    head: `uniform sampler2D mask, bump, patches; uniform vec3 colorA, colorB, lineColor; uniform float kTile, kRough, kDirt, kMoss, kBump, kRust, kLines;\n${sampleBump}`,
    body: `
      vec2 at = vM / kTile; bumpAt = at;
      vec2 wide = abs(up.y) > 0.6 ? vW.xz : vec2(vW.x + vW.z, vW.y);
      vec4 m = texture2D(mask, at);
      float patchy = clamp((texture2D(patches, wide / 23.0).b * 0.65 + texture2D(patches, wide / 7.3).b * 0.35 - 0.28) * 2.6, 0.0, 1.0);
      c = mix(colorA, colorB, m.g);
      c = mix(c, lineColor, clamp(m.r * kLines, 0.0, 1.0));
      float rust = kRust > 0.01 ? smoothstep(1.0 - kRust, 1.12 - kRust * 0.6, patchy * 0.7 + m.r + m.b * 0.25) : 0.0;
      c = mix(c, mix(vec3(0.060, 0.026, 0.014), vec3(0.19, 0.080, 0.034), m.g), rust);
      float grime = clamp(m.b * 0.7 + patchy * 0.45, 0.0, 1.0) * kDirt * 0.8;
      c = mix(c, colorA * 0.28, grime);
      float moss = clamp((up.y - 0.4) * 2.5, 0.0, 1.0) * patchy * clamp(m.g + 0.25, 0.0, 1.0) * kMoss * smoothstep(0.35, 0.7, openSky);
      c = mix(c, mix(vec3(0.045, 0.060, 0.016), vec3(0.085, 0.108, 0.030), m.g), moss);
      roughFound = mix(kRough + (m.g - 0.5) * 0.10 * clamp(kBump * 4.0, 0.0, 1.0), 0.92, clamp(moss + rust * 0.8 + grime * 0.4, 0.0, 1.0));
      bumpFound = readBump(bump, at); bumpFound.xy *= kBump;`,
  });
}

function ship(row) {
  return custom({
    key: 'ship', options: { metalness: row.Metal },
    uniforms: { ...numbers(row), paint: vector(row.Paint), mask: { value: picture(`T_${row.texture}_M`) }, bump: { value: picture(`T_${row.texture}_N`) } },
    head: `uniform sampler2D mask, bump; uniform vec3 paint; uniform float kTile, kRough, kDirt, kWet, kVary, kPlates, kBump, kRust;\n${sampleBump}`,
    body: `
      vec2 at = vM / kTile + vRand.xy; bumpAt = at;
      vec3 m = texture2D(mask, at).rgb, macro = texture2D(mask, vM / kTile * 0.137 + vRand.yx).rgb;
      c = paint * mix(1.0, mix(0.55, 1.15, vRand.x), kVary);
      c = mix(c, vec3(dot(c, vec3(0.333))), kVary * vRand.y * 0.35);
      c = mix(c, c * 0.62 + 0.10, clamp(m.b * macro.b * 1.3, 0.0, 1.0) * 0.32);
      c *= mix(0.80, 1.08, macro.b);
      c = mix(c, mix(c, vec3(0.055, 0.045, 0.035), 0.82), m.g * kDirt * (0.45 + 0.75 * macro.r));
      vec2 cell = abs(fract(vM / vec2(2.4, 2.3)) - 0.5) * 2.0, soft = fwidth(vM) * 1.2 + 0.012;
      float seam = max(smoothstep(1.0 - soft.x, 1.0, cell.x), smoothstep(1.0 - soft.y, 1.0, cell.y));
      c *= 1.0 - seam * kPlates * 0.45;
      float amount = m.r * (0.62 + 0.62 * macro.r) + seam * kPlates * 0.12, edge = 1.04 - kRust * 0.62;
      float rust = kRust > 0.01 ? smoothstep(edge - 0.05, edge + 0.05, amount) : 0.0;
      float stain = kRust > 0.01 ? smoothstep(edge - 0.45, edge, amount) * 0.45 : 0.0;
      c = mix(c, c * 0.5 + vec3(0.085, 0.032, 0.012), stain);
      c = mix(c, mix(vec3(0.050, 0.019, 0.010), vec3(0.24, 0.088, 0.032), m.b), rust);
      float wet = m.g * kWet;
      c *= 1.0 - 0.55 * wet;
      roughFound = mix(mix(kRough + (m.b - 0.5) * 0.16 + m.g * kDirt * 0.18, 0.86, rust), 0.07, wet * 0.95);
      bumpFound = readBump(bump, at); bumpFound.xy = bumpFound.xy * kBump + (fract(vM / vec2(2.4, 2.3)) - 0.5) * 0.10 * kPlates;`,
  });
}

function plants() {
  const material = custom({
    key: 'plants', options: { side: THREE.DoubleSide, alphaTest: 0.4 },
    uniforms: { leaf: { value: picture('T_Plants_D', true) } }, head: 'uniform sampler2D leaf;',
    vertex: 'float sway = sin(time * 1.3 + vW.x * 0.35 + vW.z * 0.27) * 0.02 * clamp(vW.y, 0.0, 6.0); transformed.xz += vec2(sway, sway * 0.6);',
    body: `
      vec4 l = texture2D(leaf, vM); diffuseColor.a = l.a;
      c = mix(vec3(dot(l.rgb, vec3(0.3, 0.6, 0.1))), l.rgb, 0.82) * 1.05; roughFound = 0.85;`,
  });
  return material;
}

function water(color, strength) {
  return custom({
    key: 'water', uniforms: { deep: vector(color), ripple: { value: picture('T_Water_N') }, strength: { value: strength } },
    head: 'uniform sampler2D ripple; uniform vec3 deep; uniform float strength;',
    body: `
      vec2 a = texture2D(ripple, vW.xz / 6.1 + vec2(0.012, 0.006) * time).xy * 2.0 - 1.0, b = texture2D(ripple, vW.xz / 2.7 + vec2(-0.014, 0.019) * time).xy * 2.0 - 1.0;
      c = deep; roughFound = 0.07; bumpAt = vW.xz; bumpFound = vec3((a + b) * strength, 1.0);`,
  });
}

/** Material for a slot name of a map's meshes, such as M_City_Brick or M_M03_Deck. */
export function mapMaterial(name) {
  if (!made.has(name)) {
    const kind = name.split('_').pop();
    made.set(name, kind === 'Plants' ? plants()
      : kind === 'Water' ? water([0.010, 0.026, 0.024], 0.10)
      : kind === 'Pool' ? water([0.050, 0.180, 0.205], 0.22)
      : name.startsWith('M_M03') ? ship(tables.ship[kind] ?? tables.ship.Grey) : city(tables.city[kind] ?? tables.city.Concrete));
  }
  return made.get(name);
}

// ------------------------------------------------------------------ operators

const PLAIN = {     // colour, roughness, metal
  Glove: [[0.035, 0.034, 0.032], 0.75, 0], Strap: [[0.045, 0.043, 0.038], 0.8, 0], Plastic: [[0.022, 0.022, 0.023], 0.48, 0],
  Metal: [[0.20, 0.20, 0.20], 0.35, 1], Lens: [[0.012, 0.016, 0.020], 0.06, 0], Shell: [[0.35, 0.02, 0.015], 0.45, 0],
  Brass: [[0.60, 0.42, 0.16], 0.3, 1], White: [[0.62, 0.62, 0.60], 0.8, 0], Red: [[0.012, 0.16, 0.055], 0.75, 0],
};
const CLOTH = { Gear: [1, 1, 0.88, 1], Webbing: [1, 0.6, 0.9, 0.8], Scarf: [1, 1, 0.92, 0.9], Trousers: [1.4, 1, 0.86, 0.6], Hard: [1.6, 1, 0.6, 0.25] };     // repeats, shade, roughness, weave
const HAIR = ['Hair', 'BrowsM', 'BrowsF', 'Lashes'];
const SHADE = 'float crease = vColor.r; crease = mix(crease, crease * crease, 0.6);';
const SOFT = 'float crease = mix(0.55, 1.0, smoothstep(0.0, 0.8, vColor.r));';

export function operatorMaterial(operator, skin, slot) {
  const key = `${slot}_${PLAIN[slot] ? '' : `${operator}_${skin}`}`;
  if (made.has(key)) return made.get(key);
  const look = tables.operators[operator], worn = look.skins[skin];
  const base = { vertexColors: true };
  let material;
  if (PLAIN[slot]) {
    const [color, rough, metal] = PLAIN[slot];
    material = custom({ key: 'plain', options: { ...base, color: new THREE.Color(...color), roughness: rough, metalness: metal }, body: `${SHADE} c *= crease; openSky *= crease;` });
  } else if (slot === 'Skin') {
    material = custom({
      key: 'skin', options: base, uniforms: { photo: { value: picture(`T_${operator}_Skin_D`, true) } }, head: 'uniform sampler2D photo;',
      // Light that wanders through skin: shadows turn red before they turn dark
      body: `${SOFT} c = texture2D(photo, vM).rgb; c = mix(c * vec3(0.62, 0.36, 0.30), c, crease) ; openSky *= mix(0.5, 1.0, crease);
        float oily = dot(c, vec3(0.33)); roughFound = 0.52 - oily * 0.10;
        float h = dot(texture2D(photo, vM).rgb, vec3(0.6)); vec2 g = vec2(dFdx(h), dFdy(h)); bumpFound = vec3(-g * 1.2, 1.0);`,
    });
  } else if (slot === 'Eyes' || HAIR.includes(slot)) {
    const hair = slot !== 'Eyes';
    const tint = hair ? look.hair.map(v => Math.min((v * (slot === 'Hair' ? 1 : 0.5)) ** 1.5 * 1.6, 1)) : [1, 1, 1];
    const name = hair ? `T_${slot}_D` : `T_Eyes_${look.eyes[0].toUpperCase()}${look.eyes.slice(1)}_D`;
    material = custom({
      key: hair ? 'hair' : 'eyes', options: { ...base, alphaTest: hair ? 0.35 : 0.5, side: hair ? THREE.DoubleSide : THREE.FrontSide },
      uniforms: { photo: { value: picture(name, true) }, tint: vector(tint) }, head: 'uniform sampler2D photo; uniform vec3 tint;',
      body: `${SOFT} vec4 p = texture2D(photo, vM); c = p.rgb * tint * mix(0.45, 1.0, crease); diffuseColor.a = p.a; roughFound = ${hair ? '0.48' : '0.09'}; openSky *= crease;`,
    });
  } else if (slot === 'Uniform') {
    material = custom({
      key: 'uniform', options: base,
      uniforms: { shirt: { value: picture(`T_Cloth_${worn.shirt}_D`, true) }, legs: { value: picture(`T_Cloth_${worn.trousers}_D`, true) }, folds: { value: picture('T_Uniform_M') }, foldBump: { value: picture(`T_${operator}_Uniform_N`) }, weave: { value: picture('T_Cloth_N') } },
      head: 'uniform sampler2D shirt, legs, folds, foldBump, weave;',
      body: `${SHADE} vec4 m = texture2D(folds, vM);
        c = mix(texture2D(shirt, vM * 3.0).rgb, texture2D(legs, vM * 3.0).rgb, m.g) * m.r * 2.0 * mix(0.35, 1.0, crease); openSky *= crease;
        roughFound = 0.92 - 0.10 * m.r;
        bumpFound = vec3((texture2D(foldBump, vM).xy * 2.0 - 1.0) * 1.3 + (texture2D(weave, vM * 3.0).xy * 2.0 - 1.0) * 0.35, 1.0);`,
    });
  } else {
    const boots = slot === 'Boots', sand = ['Coyote', 'Tan'].includes(worn.gear);
    const color = { Hard: worn.hard, Trousers: worn.trousers }[slot] ?? worn.gear;
    const [repeats, shade, rough, weave] = boots ? [1, 1, 0.7, 0.2] : CLOTH[slot];
    material = custom({
      key: 'cloth', options: base,
      uniforms: { cloth: { value: picture(boots ? 'T_Boots_D' : `T_Cloth_${color}_D`, true) }, weave: { value: picture(slot === 'Gear' ? 'T_Gear_N' : 'T_Cloth_N') }, tint: vector(boots ? (sand ? [0.16, 0.115, 0.075] : [0.05, 0.046, 0.042]) : [shade, shade, shade]), kRepeats: { value: repeats }, kRough: { value: rough }, kWeave: { value: weave } },
      head: 'uniform sampler2D cloth, weave; uniform vec3 tint; uniform float kRepeats, kRough, kWeave;',
      body: `${SHADE} vec2 at = vM * kRepeats; bumpAt = at; c = texture2D(cloth, at).rgb * tint * mix(0.30, 1.0, crease); openSky *= crease; roughFound = kRough;
        bumpFound = vec3((texture2D(weave, at).xy * 2.0 - 1.0) * kWeave, 1.0);`,
    });
  }
  made.set(key, material);
  return material;
}

// ------------------------------------------------------------------ weapons

const GUN = {       // colour, roughness, metal
  Metal: [[0.035, 0.037, 0.040], 0.38, 0.9], Polymer: [[0.022, 0.023, 0.025], 0.62, 0], Rubber: [[0.012, 0.012, 0.013], 0.85, 0], Tan: [[0.215, 0.150, 0.080], 0.55, 0],
  Green: [[0.085, 0.090, 0.040], 0.55, 0], Glass: [[0.02, 0.05, 0.06], 0.05, 0], Lens: [[0.010, 0.018, 0.026], 0.04, 0], Reticle: [[1, 0.05, 0.02], 1, 0], Shell: [[0.45, 0.02, 0.015], 0.5, 0], Brass: [[0.60, 0.38, 0.12], 0.3, 1],
};

export function gunMaterial(slot) {
  const kind = slot.replace('MI_Gun', '');
  const key = `Gun_${kind}`;
  if (!made.has(key)) {
    const [color, rough, metal] = GUN[kind] ?? GUN.Metal;
    const options = { vertexColors: true, color: new THREE.Color(...color), roughness: rough, metalness: metal };
    if (kind === 'Reticle') Object.assign(options, { emissive: new THREE.Color(1, 0.05, 0.02), emissiveIntensity: 6 });
    if (kind === 'Glass') Object.assign(options, { transparent: true, opacity: 0.25 });
    made.set(key, custom({
      key: 'gun', options, uniforms: { wear: { value: picture('T_Paint_M') }, kWear: { value: ['Metal', 'Tan', 'Green'].includes(kind) ? 1 : 0.3 } }, head: 'uniform sampler2D wear; uniform float kWear;',
      body: `float crease = vColor.r; float w = texture2D(wear, vM * 6.0).b; c *= mix(0.4, 1.0, crease) * (0.85 + 0.3 * w); openSky *= mix(0.4, 1.0, crease); roughFound = roughness + (w - 0.5) * 0.18 * kWear;`,
    }));
  }
  return made.get(key);
}

// ------------------------------------------------------------------ sea

export function seaMaterial() {
  const waves = `
    float height; vec2 slope;
    vec3 seaMove(vec2 p) {
      vec4 wave[5]; wave[0] = vec4(0.94, 0.34, 41.0, 0.46); wave[1] = vec4(0.72, -0.69, 27.0, 0.26); wave[2] = vec4(0.99, 0.12, 17.0, 0.17); wave[3] = vec4(0.42, 0.91, 11.0, 0.09); wave[4] = vec4(0.80, 0.60, 7.0, 0.055);
      float fade = clamp(1.0 - (length(p) - 90.0) / 500.0, 0.0, 1.0); vec3 o = vec3(0.0); slope = vec2(0.0);
      for (int i = 0; i < 5; i++) { float k = 6.28318 / wave[i].z, a = k * dot(wave[i].xy, p) - sqrt(9.81 * k) * time; o += vec3(-wave[i].x * sin(a) * 0.75, cos(a), -wave[i].y * sin(a) * 0.75) * wave[i].w; slope += wave[i].xy * sin(a) * wave[i].w * k; }
      slope *= fade; height = o.y * fade; return o * fade;
    }`;
  const material = custom({
    key: 'sea', uniforms: { ripple: { value: picture('T_Water_N') }, foamy: { value: picture('T_Sky_M') } },
    head: `uniform sampler2D ripple, foamy;\n${waves}`, vertex: 'transformed += seaMove(vW.xz);',
    body: `
      vec2 p = vW.xz; seaMove(p); openSky = 1.0;
      float bow = clamp((p.x - 14.0) / 40.5, 0.0, 1.0), side = abs(p.y) - 12.6 * pow(max(1.0 - pow(bow, 2.1), 0.0), 0.85);
      float away = max(max(max(side, -p.x - 55.0), p.x - 54.0), 0.0), wash = exp(-away / 1.7) * 0.95 + exp(-away / 9.0) * 0.28;
      float crest = smoothstep(0.42, 0.95, height) * 0.75, far = clamp(length(p) / 1500.0, 0.0, 1.0);
      float foamA = texture2D(foamy, p / 23.0 + vec2(0.004, 0.002) * time).b, foamB = texture2D(foamy, p / 9.0 + vec2(-0.006, 0.007) * time).b;
      float foam = clamp((foamA * 0.6 + foamB * 0.7) * 1.25 - (1.0 - clamp(wash + crest * (1.0 - far), 0.0, 1.0)), 0.0, 1.0); foam = clamp(foam * 1.5, 0.0, 1.0);
      c = mix(mix(vec3(0.0022, 0.0135, 0.0195), vec3(0.006, 0.050, 0.052), clamp(height * 0.6 + 0.25, 0.0, 1.0)), vec3(0.62, 0.68, 0.70), foam);
      roughFound = mix(mix(0.10, 0.26, sqrt(far)), 0.62, foam);
      vec2 a = texture2D(ripple, p / 13.0 + vec2(0.028, 0.012) * time).xy * 2.0 - 1.0, b = texture2D(ripple, p / 5.3 + vec2(-0.031, 0.045) * time).xy * 2.0 - 1.0;
      vec2 tilt = slope + (a * 0.55 + b * 0.45) * 0.55 * mix(1.0, 0.3, clamp(length(p) / 700.0, 0.0, 1.0));
      seaTilt = tilt;`,
  });
  const patch = material.onBeforeCompile;
  material.onBeforeCompile = shader => {
    patch(shader);
    shader.vertexShader = shader.vertexShader.replace('void main() {', `${waves}\nvoid main() {`);
    shader.fragmentShader = shader.fragmentShader.replace('vec3 bumpFound;', 'vec2 seaTilt; vec3 bumpFound;')
      .replace('normal = bumped(normal, -vViewPosition, bumpAt, bumpFound);', 'normal = normalize((viewMatrix * vec4(normalize(vec3(seaTilt.x, 1.0, seaTilt.y)), 0.0)).xyz);');
  };
  return material;
}
