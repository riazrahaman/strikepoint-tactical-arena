// The hero scene: the game's Cargo Ship blockout with baked light, on a moving sea.
import {
  ACESFilmicToneMapping, BackSide, Mesh, MeshBasicMaterial, PerspectiveCamera, PlaneGeometry,
  Scene, ShaderMaterial, SphereGeometry, SRGBColorSpace, TextureLoader, Vector3, WebGLRenderer,
} from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

const SEA_LEVEL = -10;
const LIGHT_RANGE = 2.5; // RANGE in tools/bake_ship.py
const SUN = new Vector3(0.62, 0.36, -0.7).normalize(); // same direction as the baked sun
const calm = matchMedia('(prefers-reduced-motion: reduce)');

const SKY = /* glsl */`
  uniform vec3 uSun;
  uniform float uTime;
  float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
  float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
  }
  vec3 skyBase(vec3 d) {
    float up = max(d.y, 0.0);
    vec3 c = mix(vec3(0.205, 0.265, 0.285), vec3(0.040, 0.080, 0.112), 1.0 - exp(-up * 4.6));
    float toSun = max(dot(normalize(d.xz), normalize(uSun.xz)), 0.0);
    c += vec3(1.0, 0.45, 0.14) * pow(toSun, 3.0) * exp(-up * 7.0) * 0.75;
    return c;
  }`;

const sky = new ShaderMaterial({
  side: BackSide,
  depthWrite: false,
  uniforms: { uSun: { value: SUN }, uTime: { value: 0 } },
  vertexShader: `varying vec3 vDir; void main() { vDir = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: `varying vec3 vDir; ${SKY}
    float fbm(vec2 p) { float s = 0.0, a = 0.5; for (int i = 0; i < 5; i++) { s += a * noise(p); p = p * 2.07 + 11.3; a *= 0.5; } return s; }
    void main() {
      vec3 d = normalize(vDir);
      vec3 c = skyBase(d);
      vec2 p = d.xz / (max(d.y, 0.0) + 0.16) * 1.35 + uTime * 0.004;
      float cover = smoothstep(0.36, 0.74, fbm(p + fbm(p * 0.8) * 0.9));
      float lit = max(dot(normalize(d.xz), normalize(uSun.xz)), 0.0);
      vec3 cloud = mix(vec3(0.030, 0.050, 0.066), vec3(0.62, 0.36, 0.22), lit * lit * exp(-d.y * 3.5));
      c = mix(c, cloud, cover * smoothstep(0.015, 0.16, d.y) * 0.85);
      gl_FragColor = vec4(c, 1.0);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }`,
});

const sea = new ShaderMaterial({
  uniforms: { uSun: { value: SUN }, uTime: { value: 0 } },
  vertexShader: `varying vec3 vPos; void main() { vec4 w = modelMatrix * vec4(position, 1.0); vPos = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
  fragmentShader: `varying vec3 vPos; ${SKY}
    float swell(vec2 p) {
      float h = 0.0, a = 1.0; vec2 dir = vec2(0.8, 0.6);
      for (int i = 0; i < 5; i++) {
        float n = noise(p + dir * uTime * 0.55);
        h += a * (1.0 - abs(n * 2.0 - 1.0));
        p = mat2(1.6, 1.2, -1.2, 1.6) * p; dir = vec2(-dir.y, dir.x); a *= 0.42;
      }
      return h;
    }
    // Distance to the hull outline at the waterline. The bow narrows ahead of x = 33.
    float hull(vec2 p) {
      float halfWidth = 13.0 - max(p.x - 33.0, 0.0) * 0.38;
      return max(abs(p.y) - halfWidth, abs(p.x) - 55.0);
    }
    void main() {
      vec3 toEye = cameraPosition - vPos;
      float far = length(toEye);
      vec3 v = toEye / far;
      vec2 p = vPos.xz * 0.16;
      float e = 0.035 + far * 0.00035;
      float h = swell(p);
      vec2 slope = vec2(swell(p + vec2(e, 0.0)) - h, swell(p + vec2(0.0, e)) - h) / e;
      vec3 n = normalize(vec3(-slope.x, 5.0 + far * 0.055, -slope.y));
      vec3 r = reflect(-v, n); r.y = abs(r.y);
      float fresnel = 0.03 + 0.97 * pow(1.0 - max(dot(n, v), 0.0), 5.0);
      vec3 mirrored = skyBase(r);
      // Reflect the hull itself with one ray against a box.
      vec3 lo = (vec3(-55.0, -10.0, -13.0) - vPos) / r, hi = (vec3(44.0, 1.0, 13.0) - vPos) / r;
      vec3 near = min(lo, hi), farther = max(lo, hi);
      float enter = max(max(near.x, near.y), near.z), leave = min(min(farther.x, farther.y), farther.z);
      if (leave > max(enter, 0.0)) mirrored = mix(vec3(0.03, 0.06, 0.10), mirrored, 0.25);
      vec3 body = mix(vec3(0.006, 0.040, 0.055), vec3(0.02, 0.13, 0.145), smoothstep(0.7, 1.7, h));
      vec3 c = mix(body, mirrored, fresnel);
      c += vec3(1.0, 0.62, 0.32) * pow(max(dot(r, uSun), 0.0), 90.0) * 1.3;
      float d = hull(vPos.xz);
      float froth = noise(vPos.xz * 0.9 + uTime * 0.35) * 0.6 + noise(vPos.xz * 2.7 - uTime * 0.5) * 0.4;
      float foam = smoothstep(0.42, 0.75, froth + 0.42 * exp(-max(d, 0.0) * 0.45) - 0.12) * exp(-max(d, 0.0) * 0.28);
      foam += smoothstep(1.62, 1.95, h) * 0.22 * exp(-far * 0.006);
      c = mix(c, vec3(0.34, 0.42, 0.44), clamp(foam, 0.0, 1.0) * 0.8);
      c = mix(c, skyBase(normalize(vec3(-v.x, 0.012, -v.z))), 1.0 - exp(-far * far * 0.0000011));
      gl_FragColor = vec4(c, 1.0);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }`,
});

// Camera positions in metres, bow along +x, deck at y = 0. `shift` slides the picture aside for the title.
const VIEWS = {
  ship: { eye: [84, 25, -56], look: [4, 1, 0], fov: 34, shift: 1 },
  lanes: { eye: [31, 1.75, -9.6], look: [0, 3.4, -7.6], fov: 74, shift: 0 },
  cranes: { eye: [41, 9, -16], look: [10, 11, 0], fov: 58, shift: 0.6 },
  bridge: { eye: [-14.5, 15, -15], look: [32, 3, 2], fov: 62, shift: 0.4 },
  helipad: { eye: [-58, 12, -20], look: [-33, 4.5, 0], fov: 58, shift: 0.6 },
  rail: { eye: [12, 1.9, -11.2], look: [22, -5, -30], fov: 74, shift: 0 },
  water: { eye: [15, -9.4, -21], look: [24, -13, -34], fov: 84, shift: 0 },
};

const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
const wait = (ms) => new Promise((done) => setTimeout(done, ms));

export async function startShip(canvas) {
  const renderer = new WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  renderer.toneMapping = ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.12;

  const scene = new Scene();
  const camera = new PerspectiveCamera(34, 1, 0.3, 4000);
  const dome = new Mesh(new SphereGeometry(3000, 32, 16), sky);
  dome.renderOrder = -1;
  scene.add(dome);
  const water = new Mesh(new PlaneGeometry(5600, 5600), sea);
  water.rotation.x = -Math.PI / 2;
  water.position.y = SEA_LEVEL;
  scene.add(water);

  const [model, light] = await Promise.all([
    new GLTFLoader().loadAsync(new URL('ship.glb', import.meta.url).href),
    new TextureLoader().loadAsync(new URL('ship-light.webp', import.meta.url).href),
  ]);
  light.flipY = false;
  light.colorSpace = SRGBColorSpace;
  light.anisotropy = 4;
  model.scene.traverse((part) => {
    if (!part.isMesh) return;
    part.material = new MeshBasicMaterial({
      color: part.material.color.offsetHSL(0, -0.1, 0), lightMap: light, lightMapIntensity: LIGHT_RANGE * Math.PI * 0.62,
    });
  });
  scene.add(model.scene);

  const eye = new Vector3(), look = new Vector3();
  const now = { eye: new Vector3(), look: new Vector3(), fov: 34, shift: 1 };
  let move = null, view = 'ship', turn = 0, turnGoal = 0, time = 20, last = 0, visible = true, frame = 0;
  let slow = 0, ratio = Math.min(devicePixelRatio, 1.75);

  const place = (name) => {
    const v = VIEWS[name];
    now.eye.set(...v.eye); now.look.set(...v.look); now.fov = v.fov; now.shift = v.shift;
  };
  place('ship');

  function resize() {
    const { clientWidth: w, clientHeight: h } = canvas;
    if (!w || !h) return;
    renderer.setPixelRatio(ratio);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    draw();
  }

  function draw() {
    const { clientWidth: w, clientHeight: h } = canvas;
    const tall = w / h < 1;
    const wide = w > 900;
    look.copy(now.look);
    eye.copy(now.eye).sub(look);
    if (view === 'ship') eye.multiplyScalar(tall ? 1.12 : 1);
    eye.applyAxisAngle(camera.up, turn).add(look);
    camera.position.copy(eye);
    camera.lookAt(look);
    camera.fov = tall ? Math.min(now.fov * 1.55, 88) : now.fov;
    const x = wide ? -w * 0.17 * now.shift : 0;
    const y = tall ? h * 0.2 * now.shift : h * 0.03 * now.shift;
    camera.setViewOffset(w, h, x, y, w, h);
    sky.uniforms.uTime.value = sea.uniforms.uTime.value = time;
    dome.position.copy(eye);
    renderer.render(scene, camera);
  }

  function tick(stamp) {
    frame = 0;
    const step = Math.min((stamp - last) / 1000, 0.1);
    if (last) slow = stamp - last > 30 ? slow + 1 : Math.max(slow - 1, 0);
    last = stamp;
    if (slow > 40 && ratio > 0.8) { ratio *= 0.75; slow = 0; resize(); }
    if (!calm.matches) time += step;
    if (move) {
      const t = Math.min((stamp - (move.start ??= stamp)) / move.ms, 1);
      const k = move.curve(t);
      now.eye.lerpVectors(move.from.eye, move.to.eye, k);
      now.look.lerpVectors(move.from.look, move.to.look, k);
      now.fov = move.from.fov + (move.to.fov - move.from.fov) * k;
      now.shift = move.from.shift + (move.to.shift - move.from.shift) * k;
      if (t === 1) { const { done } = move; move = null; done(); }
    }
    turn += (turnGoal - turn) * Math.min(step * 6, 1);
    draw();
    wake();
  }

  function wake() {
    const busy = !calm.matches || move || Math.abs(turnGoal - turn) > 0.001;
    if (!frame && visible && !document.hidden && busy) frame = requestAnimationFrame(tick);
  }

  function go(name, ms = 1900, curve = ease) {
    move?.done();
    move = null;
    view = name;
    turnGoal = 0;
    if (calm.matches || ms === 0) {
      turn = 0;
      place(name);
      draw();
      return Promise.resolve();
    }
    return new Promise((done) => {
      const v = VIEWS[name];
      move = {
        from: { eye: now.eye.clone(), look: now.look.clone(), fov: now.fov, shift: now.shift },
        to: { eye: new Vector3(...v.eye), look: new Vector3(...v.look), fov: v.fov, shift: v.shift },
        ms, curve, done,
      };
      last = 0;
      wake();
    });
  }

  // Step off the rail, hit the water, come back somewhere else on deck.
  async function overboard(onSplash) {
    await go('rail', 1500);
    await wait(calm.matches ? 300 : 350);
    await go('water', 1050, (t) => t * t);
    onSplash(true);
    await wait(1500);
    await go('lanes', 0);
    onSplash(false);
  }

  let grab = null;
  canvas.addEventListener('pointerdown', (e) => { grab = { x: e.clientX, turn: turnGoal }; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener('pointermove', (e) => {
    if (!grab) return;
    const limit = view === 'ship' ? Infinity : 0.35;
    turnGoal = Math.max(-limit, Math.min(limit, grab.turn - (e.clientX - grab.x) * 0.005));
    wake();
  });
  for (const end of ['pointerup', 'pointercancel']) canvas.addEventListener(end, () => { grab = null; });

  new ResizeObserver(resize).observe(canvas);
  new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; last = 0; wake(); }).observe(canvas);
  document.addEventListener('visibilitychange', () => { last = 0; wake(); });
  calm.addEventListener('change', wake);
  resize();
  wake();
  return { go, overboard };
}
