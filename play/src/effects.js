// Flashes, tracers, dust, bullet holes, splashes and shells. All in fixed pools, so nothing is made during a fight.
import * as THREE from 'three';

const DUST = 420, HOLES = 90, TRACERS = 28, SHELLS = 24;
const matrix = new THREE.Matrix4(), turn = new THREE.Quaternion(), one = new THREE.Vector3(1, 1, 1), spot = new THREE.Vector3(), way = new THREE.Vector3(), X = new THREE.Vector3(1, 0, 0), Z = new THREE.Vector3(0, 0, 1), none = new THREE.Matrix4().makeScale(0, 0, 0);

function drawn(size, paint) {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  paint(canvas.getContext('2d'), size);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

export class Effects {
  constructor(level, sharp) {
    this.level = level;
    const { scene } = level;
    // Dust, sparks and drops: points that fly, grow and fade
    this.dust = { at: new Float32Array(DUST * 3), look: new Float32Array(DUST * 4), size: new Float32Array(DUST), v: new Float32Array(DUST * 3), life: new Float32Array(DUST), full: new Float32Array(DUST), fall: new Float32Array(DUST), grow: new Float32Array(DUST), fade: new Float32Array(DUST), next: 0 };
    const shape = new THREE.BufferGeometry();
    shape.setAttribute('position', new THREE.BufferAttribute(this.dust.at, 3));
    shape.setAttribute('look', new THREE.BufferAttribute(this.dust.look, 4));
    shape.setAttribute('size', new THREE.BufferAttribute(this.dust.size, 1));
    this.points = new THREE.Points(shape, new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, uniforms: { tall: { value: 600 } },
      vertexShader: 'attribute vec4 look; attribute float size; uniform float tall; varying vec4 v; void main() { v = look; vec4 p = modelViewMatrix * vec4(position, 1.0); gl_Position = projectionMatrix * p; gl_PointSize = min(size * tall / max(-p.z, 0.1), 220.0); }',
      fragmentShader: 'varying vec4 v; void main() { float d = length(gl_PointCoord - 0.5) * 2.0; float a = v.a * smoothstep(1.0, 0.15, d); if (a < 0.01) discard; gl_FragColor = vec4(v.rgb, a);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n }',
    }));
    this.points.frustumCulled = false;
    this.points.renderOrder = 20;

    const hole = drawn(64, (g, s) => {
      const soft = g.createRadialGradient(s / 2, s / 2, 2, s / 2, s / 2, s / 2);
      soft.addColorStop(0, 'rgba(8,7,6,1)'); soft.addColorStop(0.28, 'rgba(14,12,11,.95)'); soft.addColorStop(0.36, 'rgba(120,112,100,.45)'); soft.addColorStop(1, 'rgba(60,55,50,0)');
      g.fillStyle = soft;
      g.fillRect(0, 0, s, s);
    });
    this.holes = new THREE.InstancedMesh(new THREE.PlaneGeometry(0.11, 0.11), new THREE.MeshBasicMaterial({ map: hole, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4 }), HOLES);
    this.tracers = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 0.012, 0.012).translate(0.5, 0, 0), new THREE.MeshBasicMaterial({ color: new THREE.Color(4, 2.6, 1.1), transparent: true, opacity: 0.8, blending: THREE.AdditiveBlending, depthWrite: false }), TRACERS);
    this.shells = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.0055, 0.0055, 0.036, 6).rotateZ(Math.PI / 2), new THREE.MeshStandardMaterial({ color: new THREE.Color(0.62, 0.42, 0.15), metalness: 1, roughness: 0.35 }), SHELLS);
    this.pool = { holes: 0, tracers: Array.from({ length: TRACERS }, () => ({ left: 0, from: new THREE.Vector3(), way: new THREE.Vector3(), far: 0, gone: 0 })), tracer: 0, shells: Array.from({ length: SHELLS }, () => ({ left: 0, at: new THREE.Vector3(), v: new THREE.Vector3(), spin: 0 })), shell: 0 };
    for (const [mesh, count] of [[this.holes, HOLES], [this.tracers, TRACERS], [this.shells, SHELLS]]) {
      for (let i = 0; i < count; i++) mesh.setMatrixAt(i, none);
      mesh.frustumCulled = false;
      scene.add(mesh);
    }

    const star = drawn(128, (g, s) => {
      g.translate(s / 2, s / 2);
      const soft = g.createRadialGradient(0, 0, 0, 0, 0, s / 2);
      soft.addColorStop(0, 'rgba(255,250,225,1)'); soft.addColorStop(0.18, 'rgba(255,205,110,.9)'); soft.addColorStop(0.5, 'rgba(255,120,30,.28)'); soft.addColorStop(1, 'rgba(255,80,10,0)');
      g.fillStyle = soft;
      for (let i = 0; i < 9; i++) {
        const angle = i / 9 * Math.PI * 2 + i * i, r = s * (0.28 + 0.2 * ((i * 7) % 5) / 5);
        g.beginPath(); g.moveTo(Math.cos(angle) * r, Math.sin(angle) * r); g.lineTo(Math.cos(angle + 1.4) * s * 0.10, Math.sin(angle + 1.4) * s * 0.10); g.lineTo(Math.cos(angle - 1.4) * s * 0.10, Math.sin(angle - 1.4) * s * 0.10); g.fill();
      }
      g.beginPath(); g.arc(0, 0, s * 0.2, 0, 7); g.fill();
    });
    this.flashes = Array.from({ length: 6 }, () => {
      const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: star, color: new THREE.Color(3, 2.6, 2), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
      sprite.visible = false;
      scene.add(sprite);
      return sprite;
    });
    this.flash = 0;
    if (sharp) {
      this.lamp = new THREE.PointLight(new THREE.Color(1, 0.72, 0.38), 0, 9, 2);
      scene.add(this.lamp);
    }
    scene.add(this.points);
  }

  puff(x, y, z, vx, vy, vz, [r, g, b, a], size, life, fall, grow) {
    const { dust } = this, i = dust.next = (dust.next + 1) % DUST;
    dust.at.set([x, y, z], i * 3); dust.v.set([vx, vy, vz], i * 3); dust.look.set([r, g, b, a], i * 4);
    dust.size[i] = size; dust.life[i] = dust.full[i] = life; dust.fall[i] = fall; dust.grow[i] = grow; dust.fade[i] = a;
  }

  /** A weapon goes off at `muzzle`. */
  shot(muzzle, big, mine) {
    const sprite = this.flashes[this.flash = (this.flash + 1) % this.flashes.length];
    sprite.position.copy(muzzle);
    sprite.scale.setScalar((big ? 0.62 : 0.40) * (0.8 + Math.random() * 0.5) * (mine ? 0.8 : 1));
    sprite.material.rotation = Math.random() * 6.3;
    sprite.visible = true;
    sprite.left = 0.035;
    if (this.lamp) { this.lamp.position.copy(muzzle); this.lamp.intensity = big ? 26 : 14; }
    this.puff(muzzle.x, muzzle.y, muzzle.z, (Math.random() - 0.5) * 0.4, 0.35, (Math.random() - 0.5) * 0.4, [0.5, 0.5, 0.5, 0.10], 0.12, 0.7, -0.2, 0.7);
  }

  tracer(from, to) {
    const line = this.pool.tracers[this.pool.tracer = (this.pool.tracer + 1) % TRACERS];
    line.from.copy(from);
    line.far = line.way.subVectors(to, from).length();
    line.way.normalize();
    line.gone = Math.min(line.far * 0.3, 2);
    line.left = 1;
  }

  shell(at, side) {
    const it = this.pool.shells[this.pool.shell = (this.pool.shell + 1) % SHELLS];
    it.at.copy(at);
    it.v.copy(side).multiplyScalar(1.6 + Math.random()).setY(1.6 + Math.random());
    it.left = 1.6;
    it.spin = Math.random() * 6;
  }

  impact(point, normal) {
    const { level, pool } = this, wood = level.code === 'M03';
    for (let i = 0; i < 4; i++) this.puff(point.x, point.y, point.z, normal.x * 0.9 + (Math.random() - 0.5) * 0.7, normal.y * 0.9 + Math.random() * 0.6, normal.z * 0.9 + (Math.random() - 0.5) * 0.7, wood ? [0.30, 0.29, 0.28, 0.30] : [0.42, 0.39, 0.34, 0.42], 0.10, 0.65, 0.6, 0.55);
    for (let i = 0; i < (wood ? 6 : 2); i++) this.puff(point.x, point.y, point.z, normal.x * 3 + (Math.random() - 0.5) * 4, normal.y * 3 + Math.random() * 3, normal.z * 3 + (Math.random() - 0.5) * 4, [6, 3.2, 1.0, 1], 0.022, 0.22, 9, 0);
    turn.setFromUnitVectors(Z, normal);
    this.holes.setMatrixAt(pool.holes, matrix.compose(spot.copy(point).addScaledVector(normal, 0.004), turn, one));
    pool.holes = (pool.holes + 1) % HOLES;
    this.holes.instanceMatrix.needsUpdate = true;
  }

  flesh(point, along) {
    for (let i = 0; i < 5; i++) this.puff(point.x, point.y, point.z, along.x * 1.2 + (Math.random() - 0.5), 0.3 + (Math.random() - 0.5), along.z * 1.2 + (Math.random() - 0.5), [0.16, 0.012, 0.010, 0.55], 0.06, 0.34, 3, 0.25);
  }

  splash(at) {
    for (let i = 0; i < 60; i++) {
      const angle = Math.random() * 6.3, out = Math.random();
      this.puff(at.x + Math.cos(angle) * out * 0.5, at.y, at.z + Math.sin(angle) * out * 0.5, Math.cos(angle) * out * 2.4, 3 + Math.random() * 5 * (1.2 - out), Math.sin(angle) * out * 2.4, [0.75, 0.82, 0.86, 0.55], 0.16, 1.1, 9.8, 0.5);
    }
  }

  update(dt) {
    const { dust, pool } = this;
    for (let i = 0; i < DUST; i++) {
      if (dust.life[i] <= 0) continue;
      const left = dust.life[i] -= dt, k = i * 3;
      if (left <= 0) { dust.look[i * 4 + 3] = 0; dust.size[i] = 0; continue; }
      dust.v[k + 1] -= dust.fall[i] * dt;
      if (dust.fall[i] < 5) { const drag = Math.exp(-3 * dt); dust.v[k] *= drag; dust.v[k + 1] *= drag; dust.v[k + 2] *= drag; }
      for (let c = 0; c < 3; c++) dust.at[k + c] += dust.v[k + c] * dt;
      dust.size[i] += dust.grow[i] * dt;
      dust.look[i * 4 + 3] = dust.fade[i] * left / dust.full[i];
    }
    for (const name of ['position', 'look', 'size']) this.points.geometry.attributes[name].needsUpdate = true;

    pool.tracers.forEach((line, i) => {
      if (line.left <= 0) return;
      line.gone += 260 * dt;
      const long = Math.min(5, line.far - line.gone);
      if (long <= 0) { line.left = 0; this.tracers.setMatrixAt(i, none); return; }
      this.tracers.setMatrixAt(i, matrix.compose(spot.copy(line.from).addScaledVector(line.way, line.gone), turn.setFromUnitVectors(X, line.way), way.set(long, 1, 1)));
    });
    this.tracers.instanceMatrix.needsUpdate = true;
    pool.shells.forEach((it, i) => {
      if (it.left <= 0) return;
      it.left -= dt;
      it.v.y -= 9.8 * dt;
      const speed = it.v.length() * dt, hit = speed > 1e-5 && this.level.cast(it.at, way.copy(it.v).normalize(), speed + 0.01);
      if (hit) { it.v.reflect(hit.face.normal).multiplyScalar(0.35); if (it.v.length() < 0.4) it.v.set(0, 0, 0); } else { it.at.addScaledVector(it.v, dt); it.spin += dt * 18; }
      if (it.left <= 0) this.shells.setMatrixAt(i, none);
      else this.shells.setMatrixAt(i, matrix.compose(it.at, turn.setFromAxisAngle(Z, it.spin), one));
    });
    this.shells.instanceMatrix.needsUpdate = true;
    for (const f of this.flashes) if (f.visible && (f.left -= dt) <= 0) f.visible = false;
    if (this.lamp) this.lamp.intensity *= Math.exp(-28 * dt);
  }

  dispose() {
    this.points.geometry.dispose();
    for (const mesh of [this.holes, this.tracers, this.shells]) mesh.dispose();
  }
}
