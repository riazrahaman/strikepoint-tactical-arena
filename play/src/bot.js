// The computer players: they patrol, hear shots, look for you, take a moment to react and miss like people do.
import * as THREE from 'three';

const WAYS = [[1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1], [1, -1]];
const { PI, random, min, max, hypot, atan2 } = Math;
const VIEW_COS = Math.cos(65 * PI / 180), VIEW_FAR = 60, REACTION = 0.6, AIM_ERROR = 7 * PI / 180, TURN = 7;
const between = (a, b) => a + random() * (b - a);

/** Where feet can stand, made by tools/prepare_maps.mjs. Finds ways through it. */
export class Paths {
  constructor(buffer) {
    const table = new Int16Array(buffer), count = this.count = (table.length - 4) / 4;
    this.halfX = table[0] / 100; this.halfZ = table[1] / 100; this.step = table[2] / 1000;
    this.x = new Float32Array(count); this.y = new Float32Array(count); this.z = new Float32Array(count);
    this.next = new Int32Array(count * 8).fill(-1);
    this.columns = new Map();
    for (let n = 0; n < count; n++) {
      const [i, j, y] = table.subarray(4 + n * 4, 7 + n * 4), key = i * 4096 + j;
      this.x[n] = -this.halfX + i * this.step; this.y[n] = y / 100; this.z[n] = -this.halfZ + j * this.step;
      if (!this.columns.has(key)) this.columns.set(key, []);
      this.columns.get(key).push(n);
    }
    this.open = new Uint8Array(count);              // how free a spot is: 8 neighbours means away from walls
    for (let n = 0; n < count; n++) {
      const i = table[4 + n * 4], j = table[5 + n * 4], links = table[7 + n * 4];
      WAYS.forEach(([di, dj], w) => {
        if (!(links & (1 << w))) return;
        let best = -1, gap = 1;
        for (const other of this.columns.get((i + di) * 4096 + j + dj) ?? []) if (Math.abs(this.y[other] - this.y[n]) < gap) { gap = Math.abs(this.y[other] - this.y[n]); best = other; }
        this.next[n * 8 + w] = best;
        if (best >= 0) this.open[n]++;
      });
    }
    this.cost = new Float32Array(count); this.from = new Int32Array(count); this.seen = new Uint32Array(count); this.round = 0;
    this.heap = []; this.rank = new Float32Array(count);
  }

  nearest(p, reach = 3) {
    const i = Math.round((p.x + this.halfX) / this.step), j = Math.round((p.z + this.halfZ) / this.step), rings = Math.ceil(reach / this.step);
    let best = -1, far = Infinity;
    for (let r = 0; r <= rings && best < 0; r++) for (let di = -r; di <= r; di++) for (let dj = -r; dj <= r; dj++) {
      if (max(Math.abs(di), Math.abs(dj)) !== r) continue;
      for (const n of this.columns.get((i + di) * 4096 + j + dj) ?? []) {
        const d = hypot(this.x[n] - p.x, this.z[n] - p.z) + Math.abs(this.y[n] - p.y) * 2;
        if (d < far && Math.abs(this.y[n] - p.y) < 2.2) { far = d; best = n; }
      }
    }
    return best;
  }

  random(around, radius) {
    for (let tries = 0; tries < 30; tries++) {
      const n = Math.floor(random() * this.count);
      if (this.open[n] >= 6 && hypot(this.x[n] - around.x, this.z[n] - around.z) < radius) return n;
    }
    return -1;
  }

  push(n) {
    const { heap, rank } = this;
    let k = heap.push(n) - 1;
    while (k) {
      const up = (k - 1) >> 1;
      if (rank[heap[up]] <= rank[n]) break;
      heap[k] = heap[up];
      k = up;
    }
    heap[k] = n;
  }

  pop() {
    const { heap, rank } = this, top = heap[0], last = heap.pop();
    if (heap.length) {
      let k = 0;
      for (;;) {
        let down = 2 * k + 1;
        if (down >= heap.length) break;
        if (down + 1 < heap.length && rank[heap[down + 1]] < rank[heap[down]]) down++;
        if (rank[heap[down]] >= rank[last]) break;
        heap[k] = heap[down];
        k = down;
      }
      heap[k] = last;
    }
    return top;
  }

  /** Spots from a to b, or null. */
  find(a, b) {
    if (a < 0 || b < 0) return null;
    const { cost, from, seen, rank, x, y, z } = this, round = ++this.round;
    const guess = n => hypot(x[n] - x[b], (y[n] - y[b]) * 2, z[n] - z[b]);
    this.heap.length = 0;
    cost[a] = 0; from[a] = -1; seen[a] = round; rank[a] = guess(a);
    this.push(a);
    for (let work = 0; this.heap.length && work < 9000; work++) {
      const n = this.pop();
      if (n === b) {
        const path = [];
        for (let k = b; k >= 0; k = from[k]) path.push(k);
        return path.reverse();
      }
      for (let w = 0; w < 8; w++) {
        const to = this.next[n * 8 + w];
        if (to < 0) continue;
        const total = cost[n] + (w & 1 ? 1.414 : 1) * this.step * (this.open[to] < 8 ? 1.7 : 1);
        if (seen[to] === round && cost[to] <= total) continue;
        seen[to] = round; cost[to] = total; from[to] = n; rank[to] = total + guess(to) * 1.05;
        this.push(to);
      }
    }
    return null;
  }
}

const way = new THREE.Vector3(), goal = new THREE.Vector3();

export class Bot {
  constructor(match, fighter) {
    Object.assign(this, { match, me: fighter });
    this.lastKnown = new THREE.Vector3();
    this.reset(0);
  }

  reset(now) {
    Object.assign(this, { target: null, lead: false, path: null, nextThink: now + random() * 0.3, spotted: 0, nextError: 0, errorYaw: 0, errorPitch: 0, burstEnds: 0, nextBurst: 0, nextStrafe: 0, movedAt: now, sprint: false });
  }

  update(dt, now) {
    const { me } = this;
    if (!me.alive || !this.match.fighting) return;
    if (now >= this.nextThink) {
      this.nextThink = now + between(0.1, 0.16);
      this.think(now);
    }
    this.walk(now);
    this.look(dt);
  }

  sees(other) {
    if (other === this.me || !other.alive) return false;
    way.subVectors(other.eyes, this.me.eyes);
    const far = way.length();
    if (far > VIEW_FAR) return false;
    const { me } = this;
    if (this.target !== other && far > 2.5 && (way.x * Math.sin(me.yaw) + way.z * Math.cos(me.yaw)) / far < VIEW_COS) return false;
    return this.match.level.sees(me.eyes, other.eyes);
  }

  hear(shooter, noise) {
    const { me } = this;
    if (shooter === me || this.target || !me.alive) return;
    const far = me.at.distanceTo(shooter.at);
    if (far > noise) return;
    this.lastKnown.copy(shooter.at).add(way.set(between(-1, 1), 0, between(-1, 1)).multiplyScalar(far * 0.15));
    if (!this.lead) this.path = null;
    this.lead = true;
  }

  think(now) {
    const { me, match } = this;
    let seen = null, best = Infinity;
    for (const other of match.fighters) {
      const far = me.at.distanceTo(other.at) * (this.target === other ? 0.6 : 1);
      if (far < best && this.sees(other)) { seen = other; best = far; }
    }
    if (seen && seen !== this.target) { this.spotted = now; this.nextError = 0; this.path = null; }
    if (seen) { this.lastKnown.copy(seen.at); this.lead = true; }
    else if (now - me.lastHurt < 1 && me.attacker?.alive && !this.target) { this.lastKnown.copy(me.attacker.at); this.lead = true; this.path = null; me.lastHurt -= 1; }
    this.target = seen;
    if (seen) return this.fight(now, best);
    me.pull(false);
    me.aiming = false;
    if (me.gun.loaded < me.gun.data.magazine / 2) me.reload(now);
    this.lead ? this.search() : this.patrol(now);
  }

  fight(now) {
    const { me, target } = this, far = me.at.distanceTo(target.at), wanted = far < 9 ? 1 : 0;
    if (!me.gun.loaded && !me.reloading) me.slot === wanted && far < 15 ? me.swap(1 - me.slot, now) : me.reload(now);
    else if (!me.reloading && now - this.spotted < 0.2) me.swap(wanted, now);
    this.sprint = false;
    me.aiming = far > 12;
    if (now >= this.nextError) {
      const settled = THREE.MathUtils.lerp(1, 0.35, min((now - this.spotted) / 2.5, 1));
      this.errorPitch = between(-0.6, 0.6) * AIM_ERROR * settled;
      this.errorYaw = between(-1, 1) * AIM_ERROR * settled;
      this.nextError = now + between(0.25, 0.5);
    }
    me.aimWay(way);
    const on = way.dot(goal.subVectors(target.at, me.eyes).setY(goal.y + 1.1).normalize()) > 0.985;
    if (now - this.spotted < REACTION || !on) me.pull(false);
    else if (now >= this.nextBurst) {
      this.burstEnds = now + between(0.25, 0.7);
      this.nextBurst = this.burstEnds + between(0.2, 0.5);
      me.pull(true);
    } else me.pull(now < this.burstEnds && (me.gun.data.auto || random() < 0.5));        // others need a fresh pull for every shot
    if (now >= this.nextStrafe) {
      this.nextStrafe = now + between(0.7, 1.6);
      const closer = me.slot === 1 ? far > 7 : now - this.spotted > 4 && far > 14;        // a long exchange ends by moving up
      closer ? this.go(target.at, far * 0.6) : this.go(me.at, 4.5);
      me.wish.crouch = me.aiming && random() < 0.25;
    }
  }

  search() {
    this.sprint = true;
    this.me.wish.crouch = false;
    if (hypot(this.me.at.x - this.lastKnown.x, this.me.at.z - this.lastKnown.z) < 2 || (!this.path && !this.go(this.lastKnown, 2.5))) this.lead = false;
  }

  patrol(now) {
    this.me.wish.crouch = false;
    this.sprint = false;
    if (hypot(this.me.speed.x, this.me.speed.z) > 0.5) this.movedAt = now;
    if (!this.path || now - this.movedAt > 1.5) {
      this.movedAt = now;
      this.go(this.me.at, 45);
    }
  }

  go(around, radius) {
    const { paths } = this.match, to = radius < 3 ? paths.nearest(around, radius) : paths.random(around, radius);
    this.path = paths.find(paths.nearest(this.me.at), to < 0 ? paths.nearest(around) : to);
    this.spot = 1;
    return !!this.path;
  }

  walk(now) {
    const { me, path } = this, { paths } = this.match;
    me.wish.x = me.wish.z = 0;
    me.wish.sprint = this.sprint;
    if (!path) return;
    while (this.spot < path.length && hypot(paths.x[path[this.spot]] - me.at.x, paths.z[path[this.spot]] - me.at.z) < 0.55) this.spot++;
    if (this.spot >= path.length) { this.path = null; return; }
    // Aim a little ahead for smoother corners
    const n = path[min(this.spot + 1, path.length - 1)], m = path[this.spot];
    const x = paths.x[m] * 0.65 + paths.x[n] * 0.35 - me.at.x, z = paths.z[m] * 0.65 + paths.z[n] * 0.35 - me.at.z, size = hypot(x, z) || 1;
    me.wish.x = x / size;
    me.wish.z = z / size;
    // Stuck on something
    if (hypot(me.speed.x, me.speed.z) > 0.6) this.freeAt = now;
    if (now - (this.freeAt ?? now) > 0.8) { this.freeAt = now; me.wish.jump = true; this.path = null; }
  }

  look(dt) {
    const { me, target } = this;
    let yaw = me.yaw, pitch = 0;
    if (target) {
      const x = target.at.x - me.eyes.x, y = target.at.y + 1.15 * target.tall - me.eyes.y, z = target.at.z - me.eyes.z;
      yaw = atan2(x, z) + this.errorYaw;
      pitch = atan2(y, hypot(x, z)) + this.errorPitch;
    } else if (hypot(me.speed.x, me.speed.z) > 0.5) yaw = atan2(me.speed.x, me.speed.z);
    let turn = (yaw - me.yaw) % (2 * PI);
    if (turn > PI) turn -= 2 * PI;
    if (turn < -PI) turn += 2 * PI;
    const share = min(1, TURN * dt);
    me.yaw += turn * share;
    me.pitch += (pitch - me.pitch) * share;
  }
}
