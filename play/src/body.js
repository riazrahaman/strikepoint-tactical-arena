// An operator's body. There are no recorded animations: every frame the pose is worked out from what the body is doing.
//
// Space of the body: feet at the origin, +Z forward, +X to its left, +Y up, metres.
// Each driven bone gets a turn (a quaternion) away from the pose it was modelled in. Bones in between follow their parent.
import * as THREE from 'three';
import { clone } from 'three/addons/utils/SkeletonUtils.js';
import { fetchModel } from './files.js';
import { makeGun } from './guns.js';
import { operatorMaterial, tables } from './looks.js';

const { PI, sin, cos, min, max, abs, sqrt, atan2, exp } = Math;
const SPINE = ['spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05'];
const FINGERS = ['index', 'middle', 'ring', 'pinky'];
const DRIVEN = ['pelvis', ...SPINE, 'neck_01', 'neck_02', 'head'];
for (const s of 'lr') {
  DRIVEN.push(`clavicle_${s}`, `upperarm_${s}`, `lowerarm_${s}`, `lowerarm_twist_01_${s}`, `lowerarm_twist_02_${s}`, `hand_${s}`, `thigh_${s}`, `calf_${s}`, `foot_${s}`, `ball_${s}`);
  for (const f of FINGERS) for (const n of [1, 2, 3]) DRIVEN.push(`${f}_0${n}_${s}`);
}
// Degrees for the three joints of each finger
const GRIP = { r: { index: [18, 22, 10], middle: [52, 75, 35], ring: [55, 78, 35], pinky: [58, 78, 35] }, l: { index: [38, 40, 20], middle: [42, 44, 22], ring: [44, 46, 22], pinky: [46, 46, 22] } };

// ------------------------------------------------------------------ scratch space, so that posing makes no garbage

const vectors = Array.from({ length: 256 }, () => new THREE.Vector3()), turns = Array.from({ length: 256 }, () => new THREE.Quaternion());
let nextV = 0, nextQ = 0;
const vec = (x = 0, y = 0, z = 0) => vectors[nextV = (nextV + 1) & 255].set(x, y, z);
const quat = () => turns[nextQ = (nextQ + 1) & 255].identity();
const X = new THREE.Vector3(1, 0, 0), Y = new THREE.Vector3(0, 1, 0), Z = new THREE.Vector3(0, 0, 1);
const about = (axis, angle) => quat().setFromAxisAngle(axis, angle);
const times = (a, b) => quat().multiplyQuaternions(a, b);
const between = (from, to) => quat().setFromUnitVectors(vec().copy(from).normalize(), vec().copy(to).normalize());
const matrix = new THREE.Matrix4();
const clamp = (x, a = 0, b = 1) => min(max(x, a), b);
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const mix = (a, b, t) => a + (b - a) * t;
export const ease = (from, to, speed, dt) => to + (from - to) * exp(-speed * dt);
/** The turn whose x axis is `way` and whose y axis lies towards `face`. */
function frame(way, face) {
  const x = vec().copy(way).normalize(), y = vec().copy(face).addScaledVector(x, -face.dot(x)).normalize();
  return quat().setFromRotationMatrix(matrix.makeBasis(x, y, vec().crossVectors(x, y)));
}

// ------------------------------------------------------------------ the pose every operator was modelled in

let rest;
function measure(scene) {
  if (rest) return;
  rest = { at: {}, turn: {}, parentTurn: {}, from: {}, offset: {}, hand: {} };
  scene.updateMatrixWorld(true);
  const back = new THREE.Matrix4().copy(scene.matrixWorld).invert(), whole = new THREE.Matrix4();
  for (const name of DRIVEN) {
    const bone = scene.getObjectByName(name);
    whole.multiplyMatrices(back, bone.matrixWorld);
    rest.at[name] = new THREE.Vector3().setFromMatrixPosition(whole);
    rest.turn[name] = new THREE.Quaternion().setFromRotationMatrix(whole);
    rest.parentTurn[name] = new THREE.Quaternion().setFromRotationMatrix(whole.multiplyMatrices(back, bone.parent.matrixWorld)).invert();
    let up = bone.parent;
    while (up && !DRIVEN.includes(up.name)) up = up.parent;
    rest.from[name] = up?.name ?? null;
  }
  for (const name of DRIVEN) if (rest.from[name]) rest.offset[name] = rest.at[name].clone().sub(rest.at[rest.from[name]]);
  for (const s of 'lr') {
    const fingers = rest.at[`middle_01_${s}`].clone().sub(rest.at[`hand_${s}`]), across = rest.at[`index_01_${s}`].clone().sub(rest.at[`pinky_01_${s}`]).normalize();
    const palm = new THREE.Vector3().crossVectors(fingers, across).multiplyScalar(s === 'l' ? 1 : -1);
    rest.hand[s] = { back: frame(fingers, palm).clone().invert(), bend: across.multiplyScalar(s === 'l' ? -1 : 1) };
  }
}

export const operatorFiles = operator => [`assets/${operator}_near.glb`, `assets/${operator}_far.glb`];

export class Body {
  /** Both files must have been fetched. */
  static async make(operator, skin, near = true) {
    const [a, b] = await Promise.all(operatorFiles(operator).map(fetchModel));
    return new Body(operator, skin, near ? a : null, b);
  }

  constructor(operator, skin, near, far) {
    this.group = new THREE.Group();
    // The skeleton is a broad man's
    this.shoulders = tables.operators[operator].woman ? 0.82 : 0.92;
    const scene = clone((near ?? far).scene);
    measure(scene);
    this.group.add(scene);
    this.bones = Object.fromEntries(DRIVEN.map(name => [name, scene.getObjectByName(name)]));
    this.near = [];
    this.far = [];
    const dress = mesh => {
      mesh.material = operatorMaterial(operator, skin, mesh.material.name.replace('MI_Op_', ''));
      mesh.castShadow = mesh.receiveShadow = true;
      mesh.frustumCulled = false;
    };
    const meshes = [];
    scene.traverse(o => o.isSkinnedMesh && meshes.push(o));
    meshes.forEach(dress);
    (near ? this.near : this.far).push(...meshes);
    if (near) {                                     // the plain version hangs on the same bones
      const joints = {};
      scene.traverse(o => { if (o.isBone) joints[o.name] = o; });
      far.scene.traverse(o => {
        if (!o.isSkinnedMesh) return;
        const mesh = new THREE.SkinnedMesh(o.geometry, o.material);
        mesh.position.copy(o.position); mesh.quaternion.copy(o.quaternion); mesh.scale.copy(o.scale);
        mesh.bind(new THREE.Skeleton(o.skeleton.bones.map(b => joints[b.name]), o.skeleton.boneInverses), meshes[0].bindMatrix);
        dress(mesh);
        this.far.push(mesh);
        meshes[0].parent.add(mesh);
      });
    }
    this.showNear(!!near);
    this.at = Object.fromEntries(DRIVEN.map(n => [n, rest.at[n].clone()]));         // where each joint is now, in the body's space
    this.turn = Object.fromEntries(DRIVEN.map(n => [n, new THREE.Quaternion()]));
    this.guns = new Map();
    this.gunAt = new THREE.Vector3(0, 1.2, 0.3);
    this.gunTurn = new THREE.Quaternion();
    this.step = Math.random();
    Object.assign(this, { time: Math.random() * 9, vx: 0, vz: 0, hips: 0, crouch: 0, aim: 0, sprint: 0, air: 0, kick: 0, flinch: 0, land: 0, hurry: 0, lean: 0, dead: 0 });
  }

  showNear(yes) {
    if (this.isNear === yes || (yes && !this.near.length)) return;
    this.isNear = yes;
    for (const m of this.near) m.visible = yes;
    for (const m of this.far) m.visible = !yes || !this.near.length;
  }

  hold(name) {
    if (this.gun) this.group.remove(this.gun);
    if (!this.guns.has(name)) this.guns.set(name, makeGun(name));
    this.gun = this.guns.get(name);
    this.group.add(this.gun);
  }

  /** Where a socket of the weapon is in the world. */
  socket(name, out) {
    return this.group.localToWorld(out.copy(this.gun.sockets[name]).applyQuaternion(this.gunTurn).add(this.gunAt));
  }

  // ---------------------------------------------------------------- placing bones

  set(name, turn) {
    const from = rest.from[name];
    this.turn[name].copy(turn);
    if (from) this.at[name].copy(rest.offset[name]).multiplyScalar(name.startsWith('upperarm') ? this.shoulders : 1).applyQuaternion(this.turn[from]).add(this.at[from]);
  }

  /** Two bones that reach for a point. `pole` is where the middle joint points. */
  reach(a, b, c, goal, pole) {
    this.set(a, this.turn[rest.from[a]]);
    const start = this.at[a], upper = rest.offset[b].length(), lower = rest.offset[c].length();
    const line = vec().subVectors(goal, start), far = clamp(line.length(), 0.08, (upper + lower) * 0.998);
    line.normalize();
    const along = (upper * upper - lower * lower + far * far) / (2 * far);
    const out = vec().copy(pole).addScaledVector(line, -pole.dot(line)).normalize();
    const wantUpper = vec().copy(line).multiplyScalar(along).addScaledVector(out, sqrt(max(upper * upper - along * along, 0)));
    const wantLower = vec().copy(line).multiplyScalar(far).sub(wantUpper);
    this.set(a, times(between(vec().copy(rest.offset[b]).applyQuaternion(this.turn[a]), wantUpper), this.turn[a]));
    this.set(b, this.turn[a]);
    this.set(b, times(between(vec().copy(rest.offset[c]).applyQuaternion(this.turn[b]), wantLower), this.turn[b]));
  }

  hand(s, turn, grip = 1) {
    const hand = `hand_${s}`, lower = `lowerarm_${s}`;
    this.set(hand, turn);
    // The forearm shares the twist of the wrist
    const axis = vec().copy(rest.offset[hand]).normalize(), rel = times(quat().copy(this.turn[lower]).invert(), turn);
    let twist = 2 * atan2(rel.x * axis.x + rel.y * axis.y + rel.z * axis.z, rel.w);
    if (twist > PI) twist -= 2 * PI;
    if (twist < -PI) twist += 2 * PI;
    this.set(`lowerarm_twist_01_${s}`, times(this.turn[lower], about(axis, twist * 0.65)));
    this.set(`lowerarm_twist_02_${s}`, times(this.turn[lower], about(axis, twist * 0.32)));
    for (const f of FINGERS) {
      let sum = 0;
      for (let n = 0; n < 3; n++) {
        sum += GRIP[s][f][n] * grip * PI / 180;
        this.set(`${f}_0${n + 1}_${s}`, times(turn, about(rest.hand[s].bend, sum)));
      }
    }
  }

  // ---------------------------------------------------------------- one frame

  /**
   * now: { vx, vz (metres a second, to its left and forward), pitch (radians, up is positive), aiming, sprinting, crouching, inAir, reload (0 to 1, or -1), single, swap (0 to 1) }
   */
  update(dt, now) {
    this.time += dt;
    if (this.dead) return this.fall(dt);
    this.vx = ease(this.vx, now.vx, 11, dt);
    this.vz = ease(this.vz, now.vz, 11, dt);
    this.crouch = ease(this.crouch, now.crouching ? 1 : 0, 11, dt);
    this.aim = ease(this.aim, now.aiming ? 1 : 0, 14, dt);
    this.sprint = ease(this.sprint, now.sprinting && now.reload < 0 ? 1 : 0, 9, dt);
    if (this.air > 0.5 && !now.inAir) this.land = 1;
    this.air = ease(this.air, now.inAir ? 1 : 0, now.inAir ? 9 : 15, dt);
    this.kick = ease(this.kick, 0, 16, dt);
    this.flinch = ease(this.flinch, 0, 9, dt);
    this.land = ease(this.land, 0, 9, dt);
    const speed = Math.hypot(this.vx, this.vz), moving = smooth(0.15, 1.1, speed), { crouch, aim, sprint, air } = this;
    const run = smooth(2.2, 5.5, speed), breath = sin(this.time * 1.9);

    // Hips turn towards the way they walk, or away from it when walking backwards
    let way = speed > 0.2 ? atan2(this.vx, this.vz) : 0;
    const back = abs(way) > PI * 0.62;
    if (back) way -= Math.sign(way) * PI;
    this.hips = ease(this.hips, clamp(way, -1.05, 1.05) * 0.72 * moving, 9, dt);
    const stand = (1 - moving) * -0.42, hipYaw = this.hips + stand, chestYaw = mix(-0.40, -0.12, sprint);

    // Pelvis
    const stride = 0.72 + 0.31 * speed, duty = mix(0.62, 0.36, run);
    this.step = (this.step + speed * dt / stride) % 1;
    const swing = this.step * 2 * PI, bounce = moving * mix(0.016, 0.034, run) * -cos(swing * 2 + 0.6);
    const drop = 0.035 + 0.35 * crouch + 0.045 * run + 0.10 * this.land + bounce * -1 + 0.004 * breath;
    const pelvis = this.at.pelvis.copy(rest.at.pelvis);
    pelvis.y -= drop * (1 - air * 0.6);
    pelvis.x += sin(swing) * 0.022 * moving;
    pelvis.z += -0.03 - 0.08 * crouch;
    const lean = (0.05 + 0.20 * sprint + 0.06 * run * (back ? -0.6 : 1) + 0.26 * crouch) * (1 - 0.25 * aim);
    this.lean = ease(this.lean, lean, 10, dt);
    const roll = sin(swing) * 0.045 * moving;
    this.turn.pelvis.copy(times(about(Y, hipYaw + sin(swing) * 0.10 * run), times(about(X, this.lean * 0.45 + 0.05), about(Z, roll))));

    // Feet
    for (const [side, s] of [[1, 'l'], [-1, 'r']]) {
      const phase = (this.step + (side > 0 ? 0 : 0.5)) % 1, reachOut = stride * duty / 2;
      let along, lift, tip;
      if (phase < duty) {                           // on the ground, travelling back
        const t = phase / duty;
        along = mix(reachOut, -reachOut, t);
        lift = 0;
        tip = mix(-0.22, 0, smooth(0, 0.22, t)) + smooth(0.55, 1, t) * mix(0.55, 0.85, run);
      } else {                                      // in the air, swinging forward
        const t = (phase - duty) / (1 - duty), glide = t * t * (3 - 2 * t);
        along = mix(-reachOut, reachOut, glide);
        lift = sin(PI * t ** 0.8) * mix(0.09, 0.30, run) * (1 - 0.35 * crouch);
        tip = mix(mix(0.55, 0.95, run), -0.22, smooth(0.1, 0.9, t));
      }
      if (back) tip *= -0.35;
      const dirX = speed > 0.05 ? this.vx / speed : 0, dirZ = speed > 0.05 ? this.vz / speed : 1;
      const width = side * mix(0.135, 0.085, run) * (1 + 0.25 * crouch);
      const cy = cos(hipYaw), sy = sin(hipYaw);
      // Standing: left foot ahead, right foot behind
      const idleZ = side > 0 ? 0.15 + 0.08 * crouch : -0.16 - 0.10 * crouch, idleX = side * 0.15;
      const goal = vec(mix(idleX, cy * width + dirX * along, moving), lift * moving, mix(idleZ, -sy * width + dirZ * along, moving));
      // Off the ground
      goal.lerp(vec(side * 0.13, side > 0 ? 0.30 : 0.16, side > 0 ? 0.16 : -0.20), air);
      goal.y += (this.ground?.[side > 0 ? 0 : 1] ?? 0) * (1 - air);
      const footTip = mix(mix(side < 0 ? 0.06 + 0.45 * crouch : 0, tip, moving), 0.5, air), footYaw = hipYaw * 0.75 + side * mix(0.16, 0.05, moving);
      const turn = times(about(Y, footYaw), about(X, footTip));
      // The target is the ankle. Tipping turns the foot about its ball or heel, so the ankle rises with it.
      goal.y += rest.at.foot_l.y + 0.012 + max(footTip, 0) ** 1 * 0.115 + max(-footTip, 0) * 0.02;
      goal.z -= 0.03 - max(footTip, 0) * 0.04;
      this.reach(`thigh_${s}`, `calf_${s}`, `foot_${s}`, goal, vec(sin(footYaw) + side * (0.10 + 0.2 * crouch), 0.12, cos(footYaw)));
      this.set(`foot_${s}`, turn);
      this.set(`ball_${s}`, times(turn, about(X, -max(footTip, 0) * 0.75 * (1 - air))));
    }

    // Spine: from the hips' direction to the chest's, bending with the aim
    const pitch = now.pitch * (1 - sprint * 0.7), sway = sin(swing * 2 + 0.4) * 0.02 * moving;
    SPINE.forEach((name, i) => {
      const t = (i + 1) / 5;
      this.set(name, times(about(Y, mix(hipYaw, chestYaw + sin(swing) * -0.13 * run * (1 - aim), t)),
        times(about(X, this.lean * mix(0.5, 1, t) + 0.02 - pitch * 0.42 * t + sway - this.flinch * 0.22 * t - this.kick * 0.035 * t + breath * 0.006 * t), about(Z, roll * (1 - t * 1.2)))));
    });
    const headTurn = times(about(Y, -0.05 - 0.10 * aim), times(about(X, -pitch * 0.85 + 0.03 + 0.07 * aim - this.flinch * 0.15), about(Z, 0.13 * aim * (1 - sprint))));
    this.set('neck_01', quat().copy(this.turn.spine_05).slerp(headTurn, 0.4));
    this.set('neck_02', quat().copy(this.turn.spine_05).slerp(headTurn, 0.7));
    this.set('head', headTurn);

    // Shoulders and weapon
    const chest = this.turn.spine_05;
    this.set('clavicle_r', times(chest, times(about(Y, 0.10 * aim), about(Z, -0.05 - 0.10 * aim))));
    this.set('clavicle_l', times(chest, times(about(Y, -0.16), about(Z, 0.03))));
    this.set('upperarm_r', this.turn.clavicle_r);
    this.set('upperarm_l', this.turn.clavicle_l);
    const shoulder = this.at.upperarm_r;
    const ahead = way0 => vec(0, 0, 1).applyQuaternion(way0);
    const look = about(X, -now.pitch), low = times(look, times(about(Y, 0.06), about(X, 0.16)));
    const bob = sin(swing * 2) * 0.012 * moving, side = sin(swing) * 0.014 * moving;
    const sight = this.gun.sockets.Sight.y;
    // Three ways to carry: ready at the chest, sights to the eye, across the body in a sprint
    const ready = vec(0.045 + side, -0.155 + bob + 0.004 * breath, 0.235).applyQuaternion(look).add(shoulder);
    const aimed = vec(0.095, 0.150 - sight + bob * 0.3, 0.235).applyQuaternion(look).add(shoulder);
    const across = vec(0.02 + side * 2.2, -0.30 + bob * 2, 0.24).add(shoulder);
    const gunAt = this.gunAt.copy(ready).lerp(aimed, aim).lerp(across, sprint);
    const readyTurn = frame(ahead(low), vec(0.10, 1, 0)), aimedTurn = frame(ahead(look), vec(0, 1, 0).applyQuaternion(look)), acrossTurn = frame(vec(0.72, 0.30 + side * 2, 0.52), vec(-0.35, 1, 0.25));
    const gunTurn = this.gunTurn.copy(readyTurn).slerp(aimedTurn, aim).slerp(acrossTurn, sprint);
    // Swapping dips the weapon, reloading rolls it, firing pushes it back
    const dip = sin(PI * clamp(now.swap)), busy = now.reload >= 0 ? smooth(0, 0.12, now.reload) * (1 - smooth(0.88, 1, now.reload)) : 0;
    if (dip > 0.001) { gunAt.y -= dip * 0.28; gunTurn.premultiply(about(X, dip * 0.9)); }
    if (busy > 0.001) { gunAt.add(vec(0.03, -0.02, -0.01).multiplyScalar(busy)); gunTurn.multiply(about(X, -0.42 * busy)).multiply(about(Z, 0.22 * busy)); }
    if (this.kick > 0.001) { gunAt.addScaledVector(vec(1, 0, 0).applyQuaternion(gunTurn), -0.032 * this.kick); gunTurn.multiply(about(Z, 0.030 * this.kick)); }

    // Arms
    const on = (x, y, z) => vec(x, y, z).applyQuaternion(gunTurn).add(gunAt), F = vec(1, 0, 0).applyQuaternion(gunTurn), L = vec(0, 0, -1).applyQuaternion(gunTurn), D = vec(0, -1, 0).applyQuaternion(gunTurn);
    this.reach('upperarm_r', 'lowerarm_r', 'hand_r', on(-0.075, -0.030, 0.030), vec(-0.9, -0.75 - 0.2 * sprint, -0.45));
    this.hand('r', times(frame(vec().copy(F).multiplyScalar(0.8).addScaledVector(D, 0.6), L), rest.hand.r.back));
    const grip = this.gun.sockets.LeftHandIK, support = on(grip.x - 0.075, grip.y - 0.050, -0.045);
    let hold = 1;
    if (now.reload >= 0) {
      // Left hand: to the magazine, down to the belt, back up, and home
      const p = now.reload, well = on(0.06, -0.13, -0.03), belt = vec(0.16, 0.98 - drop, 0.10);
      if (now.single) support.lerp(belt, smooth(0, 0.35, p)).lerp(well, smooth(0.45, 0.8, p) * 0.999);
      else support.lerp(well, smooth(0.08, 0.26, p)).lerp(belt, smooth(0.32, 0.48, p)).lerp(well, smooth(0.54, 0.70, p)).lerp(on(grip.x - 0.075, grip.y - 0.050, -0.045), smooth(0.80, 0.96, p));
      hold = 0.8;
      for (const m of this.gun.magazine) m.visible = now.single || p < 0.36 || p > 0.66;
    } else for (const m of this.gun.magazine) m.visible = true;
    this.reach('upperarm_l', 'lowerarm_l', 'hand_l', support, vec(0.75, -0.95, -0.10));
    this.hand('l', times(frame(vec().copy(F).multiplyScalar(0.86).addScaledVector(L, -0.45).addScaledVector(D, -0.10), vec().copy(D).multiplyScalar(-1).addScaledVector(L, -0.35)), rest.hand.l.back), hold);
    this.write();
  }

  /** Shot down. `away` is the push of the bullet in the body's own space. */
  die(away) {
    this.dead = 1e-4;
    this.fallWay = Math.atan2(away.x, away.z);
    this.start = { pelvis: this.at.pelvis.clone(), turn: this.turn.pelvis.clone(), gun: this.gunAt.clone(), gunTurn: this.gunTurn.clone(), feet: [this.at.foot_l.clone(), this.at.foot_r.clone()], hands: [this.at.hand_l.clone(), this.at.hand_r.clone()], head: this.turn.head.clone(), chest: this.turn.spine_05.clone() };
    this.limp = Math.random();
  }

  fall(dt) {
    this.dead += dt;
    const t = clamp(this.dead / 0.72), a = t * t, settle = t >= 1 ? sin((this.dead - 0.72) * 22) * exp(-(this.dead - 0.72) * 9) * 0.03 : 0;
    const { start } = this, wx = sin(this.fallWay), wz = cos(this.fallWay), axis = vec(wz, 0, -wx);        // tips towards the push
    const tilt = a * 1.50 + settle, down = quat().setFromAxisAngle(axis, tilt);
    const pelvis = this.at.pelvis.copy(start.pelvis);
    pelvis.y = mix(start.pelvis.y, 0.135, smooth(0, 1, a * 0.35 + t * 0.65));
    pelvis.x += wx * 0.62 * a; pelvis.z += wz * 0.62 * a;
    this.turn.pelvis.copy(times(down, start.turn));
    const front = wz > 0 ? 1 : -1;
    SPINE.forEach((name, i) => this.set(name, times(quat().setFromAxisAngle(axis, tilt + (i + 1) * 0.03 * sin(PI * t) + (i + 1) * 0.012 * a), quat().copy(start.turn).slerp(start.chest, (i + 1) / 5))));
    const loose = times(this.turn.spine_05, times(about(Y, (this.limp - 0.5) * 1.3 * a), about(X, front * 0.18 * a)));
    for (const name of ['neck_01', 'neck_02', 'head']) this.set(name, loose);
    [['l', 1], ['r', -1]].forEach(([s, side], i) => {
      const foot = vec().copy(start.feet[i]), spread = side * 0.12 * a;
      foot.y = mix(foot.y, 0.09, a);
      foot.x += wz * spread + wx * 0.05 * a * i; foot.z += -wx * spread;
      this.reach(`thigh_${s}`, `calf_${s}`, `foot_${s}`, foot, vec(side * (0.5 + this.limp * 0.6), 1 * a + 0.1, 1 - a * 0.4));
      this.set(`foot_${s}`, times(about(Y, side * 0.7 * a), quat().copy(this.turn[`calf_${s}`]).slerp(this.turn[`foot_${s}`], 0.6 * (1 - a))));
      this.set(`ball_${s}`, this.turn[`foot_${s}`]);
      this.set(`clavicle_${s}`, this.turn.spine_05);
      this.set(`upperarm_${s}`, this.turn.spine_05);
      const out = vec(side * (0.42 + 0.12 * this.limp), 0.16 - 0.40 * (i ^ (this.limp > 0.5 ? 1 : 0)), 0.02).applyQuaternion(this.turn.spine_05).add(this.at[`upperarm_${s}`]);
      out.y = max(out.y, 0.05);
      const wrist = vec().copy(start.hands[i]).add(vec().subVectors(pelvis, start.pelvis)).lerp(out, smooth(0.1, 0.9, t));
      wrist.y = max(wrist.y, 0.05);
      this.reach(`upperarm_${s}`, `lowerarm_${s}`, `hand_${s}`, wrist, vec(side * 0.4, 0.5, -0.3));
      this.hand(s, this.turn[`lowerarm_${s}`], 0.6);
    });
    // The weapon slips out and lies flat
    const flat = frame(vec(cos(this.limp * 6), 0.02, sin(this.limp * 6)), vec(0.99, 0.12, 0));
    this.gunAt.copy(start.gun);
    this.gunAt.y = mix(start.gun.y, 0.045, a);
    this.gunAt.x += (wx * 0.5 - 0.25) * a; this.gunAt.z += (wz * 0.5 + 0.2) * a;
    this.gunTurn.copy(start.gunTurn).slerp(flat, a);
    this.write();
  }

  write() {
    const { bones, turn } = this;
    for (const name of DRIVEN) {
      const from = rest.from[name], bone = bones[name];
      // World turn of the untouched parent is its driven ancestor's turn on top of the modelled one
      bone.quaternion.multiplyQuaternions(turn[name], rest.turn[name]);
      if (from) bone.quaternion.premultiply(quat().copy(turn[from]).invert());
      bone.quaternion.premultiply(rest.parentTurn[name]);
    }
    bones.pelvis.position.copy(this.at.pelvis).applyQuaternion(rest.parentTurn.pelvis);
    this.gun.position.copy(this.gunAt);
    this.gun.quaternion.copy(this.gunTurn);
  }
}
