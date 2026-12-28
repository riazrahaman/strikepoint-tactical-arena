// A map: its meshes, sky, light, and the solid shape that feet, cameras and bullets meet.
import * as THREE from 'three';
import { MeshBVH } from 'three-mesh-bvh';
import { fetchBinary, fetchJson, fetchModel } from './files.js';
import { mapMaterial, picture, seaMaterial, shared } from './looks.js';

export const MAPS = {
  M03: { name: 'Cargo Ship (Sea Arena)', short: 'Cargo Ship', art: 'T_Map_CargoShip', detail: 'Fight between the containers. Fall into the sea and you respawn.', step: 'Footstep_Steel', air: 'Sea_Loop',
    sun: [0.45, 0.52, 0.42], light: [1.0, 0.86, 0.68], power: 3.6, sky: [0.10, 0.24, 0.46], horizon: [0.62, 0.68, 0.72], cloud: 0.55, haze: 0.0016, ambient: 1.5 },
  M01: { name: 'Abandoned City', short: 'Abandoned City', art: 'T_Map_AbandonedCity', detail: 'Overgrown ruins, a fallen flyover and a flooded canal.', step: 'Footstep_Stone', air: 'Wind_Loop',
    sun: [-0.55, 0.50, 0.38], light: [1.0, 0.84, 0.64], power: 3.9, sky: [0.20, 0.30, 0.42], horizon: [0.66, 0.65, 0.60], cloud: 0.75, haze: 0.0062, ambient: 2.25 },
  M02: { name: 'Normal City', short: 'Normal City', art: 'T_Map_NormalCity', detail: 'A busy downtown square, a museum and the station footbridge.', step: 'Footstep_Stone', air: 'City_Loop',
    sun: [0.42, 0.66, -0.35], light: [1.0, 0.93, 0.82], power: 3.8, sky: [0.09, 0.25, 0.56], horizon: [0.60, 0.70, 0.79], cloud: 0.35, haze: 0.0030, ambient: 1.75 },
};

const SKY_CODE = {
  vertexShader: 'varying vec3 way; void main() { way = position; vec4 p = projectionMatrix * mat4(mat3(modelViewMatrix)) * vec4(position, 1.0); gl_Position = p.xyww; }',
  fragmentShader: `
    varying vec3 way; uniform vec3 sun, zenith, horizon, sunColor; uniform float cloud, time, bright; uniform sampler2D clouds;
    void main() {
      vec3 d = normalize(way); float up = max(d.y, 0.0);
      vec3 c = mix(horizon, zenith, pow(up, 0.42));
      float glow = max(dot(d, sun), 0.0);
      c += sunColor * (pow(glow, 6.0) * 0.10 + pow(glow, 60.0) * 0.25);
      vec2 at = d.xz / (up + 0.16) * 0.085 + vec2(0.0006, 0.0002) * time;
      vec4 here = texture2D(clouds, at), toward = texture2D(clouds, at + normalize(sun.xz) * 0.012);
      float low = mix(0.62, 0.30, cloud), cover = smoothstep(low, low + 0.36, here.r);
      float lit = clamp(0.62 + (here.r - toward.r) * 2.6 - cover * 0.28, 0.0, 1.0);
      vec3 white = mix(horizon * 0.62, vec3(1.02, 0.98, 0.92), lit) * (1.0 + 0.7 * pow(glow, 12.0));
      c = mix(c, white, clamp(cover * 0.94 + smoothstep(0.45, 1.0, here.g) * 0.3, 0.0, 1.0) * smoothstep(0.0, 0.16, d.y));
      c += sunColor * smoothstep(0.99945, 0.9997, dot(d, sun)) * 12.0 * (1.0 - cover * 0.8) * bright;
      gl_FragColor = vec4(c, 1.0);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }`,
};

export class Level {
  constructor(code) {
    this.code = code;
    this.look = MAPS[code];
    this.scene = new THREE.Scene();
    this.ray = new THREE.Ray();
  }

  async load(renderer, sharp) {
    const file = `assets/${this.code}`;
    const [info, model, solid, nav, air] = await Promise.all([fetchJson(`${file}.json`), fetchModel(`${file}.glb`), fetchBinary(`${file}_solid.bin`), fetchBinary(`${file}_nav.bin`), fetchBinary(`${file}_light.bin`)]);
    this.info = info;
    this.smallReach = sharp ? 95 : 45;
    this.nav = nav;
    this.makeSolid(new Int16Array(solid));
    this.makeAir(new Uint8Array(air));
    this.makeSky(renderer);
    this.makeLight(sharp);
    this.place(model.scene);
    return this;
  }

  // ---------------------------------------------------------------- pictures

  place(model) {
    model.updateMatrixWorld(true);
    const spot = new THREE.Matrix4(), turn = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0), one = new THREE.Vector3(1, 1, 1);
    const small = new Set(this.info.cutOff);
    this.crowds = [];
    for (const [name, places] of Object.entries(this.info.places)) {
      const module = model.getObjectByName(name);
      if (!module) continue;                        // the sea and the sky are made here
      module.traverse(part => {
        if (!part.isMesh) return;
        const mesh = new THREE.InstancedMesh(part.geometry, mapMaterial(part.material.name), places.length);
        places.forEach(([x, y, z, yaw], k) => mesh.setMatrixAt(k, spot.compose(new THREE.Vector3(x, y, z), turn.setFromAxisAngle(up, yaw), one).multiply(part.matrixWorld)));
        mesh.computeBoundingSphere();
        mesh.geometry.boundingSphere ?? mesh.geometry.computeBoundingSphere();
        if (places.length > 1) {
          mesh.frustumCulled = false;               // sorted out one by one in cull()
          const all = mesh.instanceMatrix.array.slice();
          this.crowds.push({ mesh, all, small: small.has(name), shown: '', balls: places.map((_, k) => mesh.geometry.boundingSphere.clone().applyMatrix4(spot.fromArray(all, k * 16))) });
        }
        const wet = /Water|Pool/.test(part.material.name);
        mesh.castShadow = !wet && !small.has(name);
        mesh.receiveShadow = true;
        this.scene.add(mesh);
      });
    }
    if (this.info.seaLevel !== null) this.makeSea();
  }

  /** Draws only the copies that are in view or may throw a shadow into it. */
  cull(camera) {
    const view = this.view ??= new THREE.Frustum(), eye = camera.position;
    camera.updateMatrixWorld();
    view.setFromProjectionMatrix((this.lens ??= new THREE.Matrix4()).multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    const list = this.list ??= [];
    for (const crowd of this.crowds) {
      list.length = 0;
      crowd.balls.forEach((ball, k) => {
        const far = ball.center.distanceTo(eye) - ball.radius;
        if (far < (crowd.small ? this.smallReach : Infinity) && (view.intersectsSphere(ball) || (crowd.mesh.castShadow && far < this.shadowReach * 1.2))) list.push(k);
      });
      const key = list.join();
      if (key === crowd.shown) continue;
      crowd.shown = key;
      list.forEach((k, n) => crowd.mesh.instanceMatrix.array.set(crowd.all.subarray(k * 16, k * 16 + 16), n * 16));
      crowd.mesh.count = list.length;
      crowd.mesh.visible = list.length > 0;
      crowd.mesh.instanceMatrix.needsUpdate = true;
    }
  }

  makeSea() {
    // Rings that grow with distance, so the waves near the ship are fine and the horizon costs little
    const rings = 90, sides = 128, points = [0, 0, 0], faces = [];
    for (let r = 1; r <= rings; r++) for (let s = 0; s < sides; s++) {
      const far = 1.6 * r + 2600 * (r / rings) ** 7, turn = s / sides * Math.PI * 2;
      points.push(Math.cos(turn) * far, 0, Math.sin(turn) * far);
    }
    for (let s = 0; s < sides; s++) faces.push(0, 1 + (s + 1) % sides, 1 + s);
    for (let r = 0; r < rings - 1; r++) for (let s = 0; s < sides; s++) {
      const a = 1 + r * sides + s, b = 1 + r * sides + (s + 1) % sides;
      faces.push(a, b, a + sides, b, b + sides, a + sides);
    }
    const shape = new THREE.BufferGeometry();
    shape.setAttribute('position', new THREE.Float32BufferAttribute(points, 3));
    shape.setAttribute('normal', new THREE.Float32BufferAttribute(points.map((_, i) => i % 3 === 1 ? 1 : 0), 3));
    shape.setAttribute('uv', new THREE.Float32BufferAttribute(new Float32Array(points.length / 3 * 2), 2));
    shape.setIndex(faces);
    const sea = new THREE.Mesh(shape, seaMaterial());
    sea.position.y = this.info.seaLevel;
    sea.receiveShadow = true;
    sea.frustumCulled = false;
    this.scene.add(sea);
  }

  makeSky(renderer) {
    const { sun, light, sky, horizon, cloud, haze } = this.look;
    this.sun = new THREE.Vector3(...sun).normalize();
    const uniforms = {
      sun: { value: this.sun }, sunColor: { value: new THREE.Color(...light) }, zenith: { value: new THREE.Color(...sky) }, horizon: { value: new THREE.Color(...horizon) },
      cloud: { value: cloud }, time: shared.time, bright: { value: 0 }, clouds: { value: picture('T_Sky_M') },
    };
    const dome = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 32), new THREE.ShaderMaterial({ ...SKY_CODE, uniforms, side: THREE.BackSide, depthWrite: false }));
    dome.frustumCulled = false;
    dome.renderOrder = 10;                          // after everything solid, so hidden sky costs nothing
    this.skyUniforms = uniforms;
    this.scene.add(dome);
    this.scene.fog = new THREE.FogExp2(new THREE.Color(...horizon), haze);
  }

  /** The sky lights the scene too. Called once its cloud picture is there. */
  bakeSky(renderer) {
    const maker = new THREE.PMREMGenerator(renderer), scene = new THREE.Scene(), { sky, horizon, light } = this.look;
    // Below the horizon: ground that throws back some light
    const uniforms = { ...this.skyUniforms, bright: { value: 0 } };
    const dome = new THREE.Mesh(new THREE.SphereGeometry(20, 48, 32), new THREE.ShaderMaterial({ ...SKY_CODE, uniforms, side: THREE.BackSide, toneMapped: false }));
    const floor = new THREE.Mesh(new THREE.CircleGeometry(30, 32), new THREE.MeshBasicMaterial({ color: new THREE.Color(horizon[0] * 0.30 * light[0], horizon[1] * 0.28 * light[1], horizon[2] * 0.26), toneMapped: false }));
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = -1;
    scene.add(dome, floor);
    this.baked = maker.fromScene(scene, 0, 0.1, 100);
    this.scene.environment = this.baked.texture;
    this.scene.environmentIntensity = this.look.ambient;
    this.skyUniforms.bright.value = 1;
    maker.dispose();
  }

  makeLight(sharp) {
    const lamp = this.lamp = new THREE.DirectionalLight(new THREE.Color(...this.look.light), this.look.power);
    lamp.castShadow = true;
    lamp.shadow.mapSize.setScalar(sharp ? 2048 : 1024);
    lamp.shadow.bias = -0.0006;
    lamp.shadow.normalBias = 0.05;
    lamp.shadow.radius = 2;
    const box = lamp.shadow.camera;
    this.shadowReach = sharp ? 34 : 24;
    box.left = box.bottom = -this.shadowReach;
    box.right = box.top = this.shadowReach;
    box.near = 1;
    box.far = 170;
    this.scene.add(lamp, lamp.target);
    // The shadow picture moves with the player in whole pixels, so its edges stand still
    this.sunTurn = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().lookAt(this.sun, new THREE.Vector3(), new THREE.Vector3(0, 1, 0)));
    this.sunBack = this.sunTurn.clone().invert();
  }

  follow(point, facing) {
    const texel = this.shadowReach * 2 / this.lamp.shadow.mapSize.x, spot = this.lamp.target.position;
    spot.copy(point).addScaledVector(facing, this.shadowReach * 0.55).applyQuaternion(this.sunBack);
    spot.x = Math.round(spot.x / texel) * texel;
    spot.y = Math.round(spot.y / texel) * texel;
    spot.applyQuaternion(this.sunTurn);
    this.lamp.position.copy(spot).addScaledVector(this.sun, 85);
  }

  makeAir(bytes) {
    const { start, cell, size } = this.info.light;
    this.air?.dispose();
    this.air = new THREE.Data3DTexture(bytes, ...size);
    this.air.format = THREE.RedFormat;
    this.air.minFilter = this.air.magFilter = THREE.LinearFilter;
    this.air.unpackAlignment = 1;
    this.air.needsUpdate = true;
    shared.air.value = this.air;
    shared.airStart.value.set(...start);
    shared.airSize.value.set(...size.map((n, a) => n * cell[a]));
    shared.airOn.value = 1;
  }

  // ---------------------------------------------------------------- the solid shape

  makeSolid(shorts) {
    const points = new Float32Array(shorts.length);
    for (let i = 0; i < shorts.length; i++) points[i] = shorts[i] / 200;
    const shape = new THREE.BufferGeometry();
    shape.setAttribute('position', new THREE.BufferAttribute(points, 3));
    this.bvh = new MeshBVH(shape);
  }

  /** First solid thing on a line, or null. The answer has point, distance and face.normal. */
  cast(from, way, far) {
    this.ray.origin.copy(from);
    this.ray.direction.copy(way);
    return this.bvh.raycastFirst(this.ray, THREE.DoubleSide, 0, far);
  }

  sees(from, to) {
    const way = this.way ??= new THREE.Vector3();
    const far = way.copy(to).sub(from).length();
    return !this.cast(from, way.divideScalar(far), far);
  }

  inWater(p) {
    return this.info.water.some(({ min, max }) => p.x > min[0] && p.x < max[0] && p.z > min[2] && p.z < max[2] && p.y < max[1]) || p.y < -25;
  }

  dispose() {
    this.scene.traverse(o => o.isInstancedMesh && o.dispose());
    this.baked?.dispose();
    this.lamp.shadow.map?.dispose();
    this.air?.dispose();
  }
}
