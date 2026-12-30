// Someone in the match, you or a bot: moving, carrying two weapons, being hit.
import * as THREE from 'three';
import { Body, ease } from './body.js';
import { GUNS } from './guns.js';

const { min, max, abs, PI } = Math;
export const SPEED = { walk: 4.5, sprint: 6.5, aim: 2.8, crouch: 2.4 };
const RADIUS = 0.35, STEP_UP = 0.45, GRAVITY = 9.8, JUMP = 4.8, SWAP_TIME = 0.45;
const DOWN = new THREE.Vector3(0, -1, 0), UP = new THREE.Vector3(0, 1, 0);
const AROUND = [[0, 0], [0.2, 0], [-0.2, 0], [0, 0.2], [0, -0.2]];
// Joints that make up what bullets can hit, and how thick
// Your own shots are a little kinder than the computer's: less spread, less climb, and a near miss counts
const EASE = { spread: 0.5, climb: 0.4, near: 0.05, perMetre: 0.004, most: 0.22 }, TAP = 0.25;
const LIMBS = [['pelvis', 'spine_04', 0.185], ['spine_04', 'neck_01', 0.19], ['thigh_l', 'calf_l', 0.10], ['thigh_r', 'calf_r', 0.10], ['calf_l', 'foot_l', 0.08], ['calf_r', 'foot_r', 0.08], ['upperarm_l', 'lowerarm_l', 0.065], ['upperarm_r', 'lowerarm_r', 0.065]];

const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), d = new THREE.Vector3(), line = new THREE.Line3(), box = new THREE.Box3(), move = new THREE.Vector3();
const near = new THREE.Vector3(), onLine = new THREE.Vector3(), segment = new THREE.Vector3(), rayEnd = new THREE.Vector3();

export class Fighter {
  constructor(match, name, look, isPlayer = false) {
    Object.assign(this, { match, name, look, isPlayer, kills: 0, deaths: 0, alive: false, bodies: null, remote: false, idle: false, life: 0 });     // remote: another device moves it
    this.at = new THREE.Vector3();
    this.speed = new THREE.Vector3();
    this.eyes = new THREE.Vector3();
    this.wish = { x: 0, z: 0, sprint: false, crouch: false, jump: false };      // where it wants to go, in the world
  }

  async load() {
    this.body = await Body.make(this.look.operator, this.look.skin, this.match.sharp || this.isPlayer);
    this.body.hold(this.look.guns[0]);
    this.body.group.visible = false;
    this.match.level.scene.add(this.body.group);
  }

  spawn(spot, now) {
    const [x, y, z, yaw] = this.spot = spot;
    this.life++;                                    // tells states from before this start apart
    this.target = null;
    this.at.set(x, y, z);
    this.speed.set(0, 0, 0);
    Object.assign(this, { yaw: yaw + PI / 2, pitch: 0, health: 100, alive: true, fellIn: false, grounded: true, crouching: false, tall: 1, protectedUntil: now + 1.5, lastHurt: -99, attacker: null, walked: 0 });
    this.guns = this.look.guns.map(id => ({ id, data: GUNS[id], loaded: GUNS[id].magazine, spare: GUNS[id].reserve }));
    Object.assign(this, { slot: 0, trigger: false, pulled: false, tapped: 0, aiming: false, aimAmount: 0, reloadEnds: 0, nextShot: 0, swapEnds: 0, climb: 0 });
    this.body.dead = 0;
    this.body.hold(this.gun.id);
    this.body.group.visible = true;
    this.setEyes();
  }

  get gun() { return this.guns[this.slot]; }
  get reloading() { return this.reloadEnds > 0; }
  get sprinting() { return this.wish.sprint && !this.aiming && !this.crouching && (this.speed.x * Math.sin(this.yaw) + this.speed.z * Math.cos(this.yaw)) > 1.5; }
  setEyes() { this.eyes.set(this.at.x, this.at.y + 1.62 * this.tall + 0.02, this.at.z); }
  aimWay(out) { const p = Math.cos(this.pitch); return out.set(Math.sin(this.yaw) * p, Math.sin(this.pitch), Math.cos(this.yaw) * p); }

  // ---------------------------------------------------------------- moving

  update(dt, now) {
    if (!this.alive) {
      if (!this.fellIn) this.body.update(dt);
      return;
    }
    if (this.idle) this.protectedUntil = now + 1.5;
    if (this.remote) this.chase(dt, now);
    else {
      this.walk(dt);
      this.useGun(dt, now);
    }
    this.setEyes();
    this.pose(dt, now);
  }

  walk(dt) {
    const { wish, speed, at } = this, level = this.match.level;
    if (wish.crouch !== this.crouching) this.crouching = wish.crouch || !this.canStand(level);
    this.tall = ease(this.tall, this.crouching ? 0.70 : 1, 11, dt);
    const top = this.crouching ? SPEED.crouch : this.aiming ? SPEED.aim : this.sprinting || (wish.sprint && !this.aiming) ? SPEED.sprint : SPEED.walk;
    const size = Math.hypot(wish.x, wish.z), scale = size > 1 ? top / size : top, grip = (this.grounded ? 30 : 9) * dt;
    const gapX = wish.x * scale - speed.x, gapZ = wish.z * scale - speed.z, gap = Math.hypot(gapX, gapZ), share = gap > grip ? grip / gap : 1;
    if (this.grounded || size > 0.05) { speed.x += gapX * share; speed.z += gapZ * share; }
    if (wish.jump && this.grounded && !this.crouching) {
      speed.y = JUMP;
      this.grounded = false;
    }
    wish.jump = false;
    if (!this.grounded) speed.y -= GRAVITY * dt;

    const steps = Math.ceil(max(speed.length() * dt / 0.18, 1));
    for (let i = 0; i < steps; i++) {
      at.addScaledVector(speed, dt / steps);
      this.pushOut(level);
      this.land(level);
    }
    const half = level.info.halfSize;
    if (half) {
      at.x = min(max(at.x, -half[0] + 0.4), half[0] - 0.4);
      at.z = min(max(at.z, -half[1] + 0.4), half[1] - 0.4);
    }
    this.steps(dt);
  }

  steps(dt) {
    const { speed, at } = this, { level } = this.match;
    if (this.grounded) {
      this.walked += Math.hypot(speed.x, speed.z) * dt;
      if (this.walked > (this.sprinting ? 2.1 : 1.65)) {
        this.walked = 0;
        this.match.sound.play(level.look.step, this.isPlayer ? null : at, (this.crouching ? 0.12 : this.sprinting ? 0.6 : 0.35) * (this.isPlayer ? 0.7 : 1), 0.9 + Math.random() * 0.2);
      }
    }
  }

  /** The latest from the device that moves this fighter. s: life, place, speed, yaw, pitch, ... */
  follow(s, does) { this.target = { at: new THREE.Vector3(s[1], s[2], s[3]), speed: new THREE.Vector3(s[4], s[5], s[6]), yaw: s[7], pitch: s[8], does, age: 0 }; }

  /** Glides after the latest news, and guesses on for a moment when there is none. */
  chase(dt, now) {
    const { target: t } = this;
    this.raise(dt, now);
    if (!t) return;
    const { does } = t;
    t.age += dt;
    if (t.age < 0.3) t.at.addScaledVector(t.speed, dt);
    this.speed.copy(t.speed);
    if (this.at.distanceToSquared(t.at) > 9) this.at.copy(t.at);
    else this.at.lerp(t.at, 1 - Math.exp(-14 * dt));
    this.yaw += Math.atan2(Math.sin(t.yaw - this.yaw), Math.cos(t.yaw - this.yaw)) * (1 - Math.exp(-18 * dt));
    this.pitch = ease(this.pitch, t.pitch, 18, dt);
    this.crouching = does.crouch;
    this.aiming = does.aim;
    this.wish.sprint = does.sprint;
    this.grounded = does.grounded;
    this.tall = ease(this.tall, this.crouching ? 0.70 : 1, 11, dt);
    if (does.slot !== this.slot) this.swap(does.slot, now);
    if (does.reload && !this.reloading) { this.reloadEnds = now + this.gun.data.reload; this.match.sound.play('Reload', this.at, 0.6, 1); }
    if (!does.reload || now > this.reloadEnds) this.reloadEnds = 0;
    this.steps(dt);
  }

  canStand(level) {
    return !level.cast(a.set(this.at.x, this.at.y + 1.0, this.at.z), UP, 0.85);
  }

  pushOut(level) {
    const low = this.grounded ? STEP_UP + RADIUS : 0.15 + RADIUS, high = 1.8 * this.tall - RADIUS;
    line.start.copy(this.at).y += min(low, high - 0.05);
    line.end.copy(this.at).y += high;
    box.setFromPoints([line.start, line.end]).expandByScalar(RADIUS);
    const before = a.copy(line.start);
    level.bvh.shapecast({
      intersectsBounds: other => other.intersectsBox(box),
      intersectsTriangle: t => {
        const far = t.closestPointToSegment(line, near, onLine);
        if (far < RADIUS && far > 1e-6) {
          const way = onLine.sub(near).multiplyScalar(1 / far);
          line.start.addScaledVector(way, RADIUS - far);
          line.end.addScaledVector(way, RADIUS - far);
        }
      },
    });
    move.subVectors(line.start, before);
    if (this.grounded) move.y = 0;
    else if (move.y < 0) this.speed.y = min(this.speed.y, 0);                  // head against a ceiling
    const size = move.length();
    if (size < 1e-5) return;
    this.at.add(move);
    move.divideScalar(size);
    const into = this.speed.x * move.x + this.speed.z * move.z;
    if (into < 0) { this.speed.x -= move.x * into; this.speed.z -= move.z * into; }
  }

  land(level) {
    if (!this.grounded && this.speed.y > 0) return;
    const above = this.grounded ? STEP_UP : 0.3, below = this.grounded ? 0.42 : 0.02;
    let best = -Infinity;
    for (const [x, z] of AROUND) {
      const hit = level.cast(a.set(this.at.x + x, this.at.y + above, this.at.z + z), DOWN, above + below);
      if (hit && hit.face.normal.y > 0.55 && hit.point.y > best) best = hit.point.y;
    }
    if (best > -Infinity) {
      this.at.y = best > this.at.y && this.grounded ? min(best, this.at.y + 0.09) : best;     // steps are climbed, not jumped
      this.speed.y = 0;
      this.grounded = true;
    } else this.grounded = false;
  }

  // ---------------------------------------------------------------- weapon

  spread() {
    const { data } = this.gun, base = THREE.MathUtils.lerp(data.hip, data.aim, this.aimAmount);
    return base * THREE.MathUtils.mapLinear(min(max(Math.hypot(this.speed.x, this.speed.z), 1), 6), 1, 6, 1, 1.6) * (this.grounded ? 1 : 1.6) * (this.isPlayer && !data.single ? EASE.spread : 1);
  }

  useGun(dt, now) {
    this.raise(dt, now);
    if (this.reloading && now >= this.reloadEnds) this.finishReload(now);
    if (this.trigger) this.fire(now);
    else if (now < this.tapped && now >= this.nextShot && !this.reloading) { this.tapped = 0; this.fire(now); this.pulled = false; }
    if (this.climb > 0 && now > this.nextShot) {
      const back = min(this.climb, 0.14 * dt * 1.6);
      this.pitch -= back;
      this.climb -= back;
    }
  }

  /** Raising the sights. */
  raise(dt, now) {
    const step = dt / this.gun.data.aimTime, wants = this.aiming && !this.reloading && now > this.swapEnds;
    this.aimAmount = min(max(this.aimAmount + (wants ? step : -step), 0), 1);
  }

  fire(now) {
    const { gun } = this, { data } = gun;
    if (now < this.nextShot || (!data.auto && this.pulled) || !this.match.fighting) return;
    if (!gun.loaded) {
      if (!this.pulled) this.match.sound.play('Empty', this.isPlayer ? null : this.at, 0.5);
      this.pulled = true;
      this.reload(now);
      return;
    }
    if (this.reloading) {
      if (!data.single) return;
      this.reloadEnds = 0;                          // shells already loaded are kept
    }
    this.pulled = true;
    this.tapped = 0;
    this.nextShot = now + 60 / data.rpm;
    this.protectedUntil = 0;
    gun.loaded--;
    this.body.kick = min(this.body.kick + (data.climb > 1.5 ? 2 : 1), 2.2);
    this.match.shoot(this);
    if (this.isPlayer) {
      const climb = data.climb * (1 - 0.25 * this.aimAmount) * EASE.climb * PI / 180;
      this.pitch = min(this.pitch + climb, 1.45);
      this.yaw += (Math.random() * 2 - 1) * data.side * PI / 180;
      this.climb += climb;
    }
  }

  /** A quick tap can begin and end between two pictures, or come a moment too early. It still counts. */
  pull(yes) {
    if (yes && !this.trigger && this.isPlayer) this.tapped = this.match.time + TAP;
    this.trigger = yes;
    if (!yes) this.pulled = false;
  }

  reload(now) {
    const { gun } = this;
    if (this.reloading || !gun.spare || gun.loaded >= gun.data.magazine || now < this.swapEnds) return;
    this.reloadEnds = now + gun.data.reload;
    this.match.sound.play('Reload', this.isPlayer ? null : this.at, 0.6, 1);
  }

  finishReload(now) {
    const { gun } = this, moved = min(gun.data.single ? 1 : gun.data.magazine - gun.loaded, gun.spare);
    this.reloadEnds = 0;
    gun.loaded += moved;
    gun.spare -= moved;
    if (gun.data.single && !this.trigger) this.reload(now);
  }

  swap(slot, now) {
    if (slot === this.slot || !this.guns[slot] || now < this.swapEnds) return;
    Object.assign(this, { slot, reloadEnds: 0, aimAmount: 0, climb: 0, pulled: true, swapEnds: now + SWAP_TIME });
    this.nextShot = max(this.nextShot, now + SWAP_TIME);
    this.shown = false;
  }

  // ---------------------------------------------------------------- body

  pose(dt, now) {
    const { group } = this.body, { data } = this.gun, sin = Math.sin(this.yaw), cos = Math.cos(this.yaw), swapping = this.swapEnds - now;
    if (!this.shown && swapping < SWAP_TIME / 2) {
      this.body.hold(this.gun.id);
      this.shown = true;
    }
    group.position.copy(this.at);
    group.rotation.y = this.yaw;
    const close = this.match.eye.distanceToSquared(this.at);
    // Feet find the height of what they stand on, where someone is near enough to see it
    if (this.grounded && close < 200) {
      this.body.ground ??= [0, 0];
      ['foot_l', 'foot_r'].forEach((name, i) => {
        const foot = this.body.at[name], x = this.at.x + foot.x * cos + foot.z * sin, z = this.at.z - foot.x * sin + foot.z * cos;
        const hit = this.match.level.cast(a.set(x, this.at.y + 0.5, z), DOWN, 0.9);
        this.body.ground[i] = ease(this.body.ground[i], hit ? min(max(hit.point.y - this.at.y, -0.3), 0.4) : 0, 18, dt);
      });
    } else this.body.ground = null;
    this.body.update(dt, {
      vx: this.speed.x * cos - this.speed.z * sin, vz: this.speed.x * sin + this.speed.z * cos, pitch: this.pitch, aiming: this.aiming || now - this.nextShot < 0.15 && !this.isPlayer, sprinting: this.sprinting, crouching: this.crouching, inAir: !this.grounded,
      reload: this.reloading ? 1 - (this.reloadEnds - now) / data.reload : -1, single: data.single, swap: swapping > 0 ? 1 - swapping / SWAP_TIME : 0,
    });
  }

  /** Where a line meets this body: { distance, head } or null. `from` and `way` in the world. */
  struck(from, way, far, by) {
    const { at } = this, extra = by?.isPlayer ? min(EASE.near + EASE.perMetre * at.distanceTo(from), EASE.most) : 0;
    a.set(at.x - from.x, at.y + 0.9 - from.y, at.z - from.z);
    const along = a.dot(way);
    if (along < -1.2 || along > far + 1.2 || a.lengthSq() - along * along > 1.7) return null;
    const { group } = this.body, joint = (name, out) => out.copy(this.body.at[name]).applyQuaternion(group.quaternion).add(group.position);
    let best = null;
    const test = (p, q, thin, head) => {
      const thick = head ? thin : thin + extra;
      rayEnd.copy(from).addScaledVector(way, far);
      const gap = betweenSegments(from, rayEnd, p, q, c, d);
      if (gap > thick * thick) return;
      const distance = max(c.distanceTo(from) - Math.sqrt(max(thick * thick - gap, 0)), 0);
      if (!best || head && distance < best.distance + 0.12 || distance < best.distance) best = { distance, head };
    };
    for (const [p, q, thick] of LIMBS) test(joint(p, near), joint(q, onLine), thick, false);
    joint('head', near);
    onLine.set(0, 0.13, 0.02).applyQuaternion(this.body.turn.head).applyQuaternion(group.quaternion).add(near);
    test(near, onLine, 0.115, true);
    return best;
  }

  hurt(amount, by, head, way, now) {
    if (!this.alive || now < this.protectedUntil) return;
    const health = max(0, this.health - amount), killed = health <= 0;
    this.health = health;
    this.match.net?.hurt(this, by, head, way, killed);
    this.struckBy(health, by, head, way, now, killed, by.gun.id);
  }

  /** What being hit looks like. The host has already decided what it did. */
  struckBy(health, by, head, way, now, killed, gun) {
    this.health = health;
    this.lastHurt = now;
    this.attacker = by;
    this.body.flinch = 1;
    if (by.isPlayer) this.match.hud.hit(head, killed);
    if (this.isPlayer) this.match.hud.hurt(way, this.yaw);
    if (!killed) return;
    this.alive = false;
    this.trigger = this.aiming = false;
    this.body.die(a.copy(way).applyAxisAngle(UP, -this.yaw));
    this.match.killed(this, by, GUNS[gun].name, head);
  }

  /** quiet: another device has already counted it. */
  fallIn(quiet = false) {
    const wasAlive = this.alive;
    this.fellIn = true;
    this.health = 0;
    this.alive = this.trigger = this.aiming = false;
    this.body.group.visible = false;
    this.match.splash(this.at);
    if (wasAlive && !quiet) this.match.drowned(this);
  }
}

/** Squared distance between two line pieces, with the nearest points in outA and outB. */
function betweenSegments(p1, q1, p2, q2, outA, outB) {
  const d1 = move.subVectors(q1, p1), d2 = segment.subVectors(q2, p2), rx = p1.x - p2.x, ry = p1.y - p2.y, rz = p1.z - p2.z;
  const aa = d1.dot(d1), e = max(d2.dot(d2), 1e-9), f = d2.x * rx + d2.y * ry + d2.z * rz, cc = d1.x * rx + d1.y * ry + d1.z * rz, bb = d1.dot(d2), den = aa * e - bb * bb;
  let s = den > 1e-9 ? min(max((bb * f - cc * e) / den, 0), 1) : 0, t = (bb * s + f) / e;
  if (t < 0) { t = 0; s = min(max(-cc / aa, 0), 1); } else if (t > 1) { t = 1; s = min(max((bb - cc) / aa, 0), 1); }
  outA.copy(p1).addScaledVector(d1, s);
  outB.copy(p2).addScaledVector(d2, t);
  return outA.distanceToSquared(outB);
}
