// Keeps one match the same on every device. Each device moves its own player and decides what its shots hit.
// The host's device has the last word on health, kills, starts and the clock.
import * as THREE from 'three';
import { RULES } from './match.js';

const RATE = 1 / 20, { round, min, max, PI } = Math;
const short = v => round(v * 1000) / 1000, number = (v, low, high) => min(max(Number.isFinite(v) ? v : 0, low), high);
const way = new THREE.Vector3();
const list = v => (v = v.toArray()).map(short), read = (v, size = 1) => way.set(number(v?.[0], -size, size), number(v?.[1], -size, size), number(v?.[2], -size, size));

export class Online {
  constructor(room, match) {
    Object.assign(this, { room, match, hosting: room.hosting, next: 0, nextScore: 0, owners: new Map(), early: new Set() });
  }

  /** On the host: which seat plays which fighter. */
  seat(seats) { seats.forEach((s, i) => this.owners.set(s, i + 1)); }
  /** Everyone who started, in the same order on every device, also those who have left since. */
  get all() { return this.everyone ??= [...this.match.fighters]; }
  index(fighter) { return this.all.indexOf(fighter); }
  send(data, seat) { this.room.send(data, seat); }

  // ---------------------------------------------------------------- where everyone is

  update(dt) {
    if ((this.next -= dt) > 0) return;
    this.next = RATE;
    const { match } = this;
    if (!this.hosting) return this.send({ t: 'me', s: this.state(match.player) });
    this.send({ t: 'all', s: this.all.map(f => this.state(f)) });
    if ((this.nextScore -= RATE) > 0) return;
    this.nextScore = 0.4;
    this.score();
  }

  score() {
    const { match } = this;
    this.send({ t: 'score', k: this.all.map(f => f.kills), d: this.all.map(f => f.deaths), h: this.all.map(f => round(f.health)), n: this.all.map(f => f.name), phase: match.phase, left: short(match.ends - match.time) });
  }

  state(f) {
    const flags = (f.crouching ? 1 : 0) | (f.aiming ? 2 : 0) | (f.wish.sprint ? 4 : 0) | (f.grounded ? 8 : 0) | (f.reloading ? 16 : 0) | (f.idle ? 32 : 0);
    return [f.life, ...list(f.at), ...list(f.speed), short(f.yaw % (2 * PI)), short(f.pitch), flags, f.slot];
  }

  take(f, s) {
    if (!f?.remote || !Array.isArray(s) || s[0] !== f.life || !s.every(Number.isFinite)) return;       // from before the last start
    const flags = s[9];
    f.idle = !!(flags & 32);
    f.follow(s, { crouch: !!(flags & 1), aim: !!(flags & 2), sprint: !!(flags & 4), grounded: !!(flags & 8), reload: !!(flags & 16), slot: s[10] ? 1 : 0 });
  }

  // ---------------------------------------------------------------- what this device did

  shot(by, aim) { this.send({ t: 'shot', i: this.index(by), a: list(aim) }); }
  hit(victim, damage, head, aim) { this.send({ t: 'hit', v: this.index(victim), d: short(damage), head, a: list(aim) }); }
  fell(f, by) { this.send(this.hosting ? { t: 'fell', i: this.index(f), by: by ? this.index(by) : -1 } : { t: 'fell' }); }
  hurt(victim, by, head, aim, killed) { this.send({ t: 'hurt', v: this.index(victim), by: this.index(by), h: round(victim.health), head, a: list(aim), killed, gun: by.slot }); }
  spawn(f, seat) { this.send({ t: 'spawn', i: this.index(f), life: f.life, spot: f.spot }, seat); }
  end() { this.score(); this.send({ t: 'end' }); }
  /** This device has loaded the match. */
  ready() {
    if (!this.hosting) return this.send({ t: 'ready' });
    const here = new Set(this.owners.values());
    this.all.forEach((f, i) => { if (f.remote && !here.has(i)) this.gone(f); });       // left while it loaded
    for (const seat of this.early) this.greet(seat);
  }

  greet(seat) {
    for (const f of this.all) this.match.fighters.includes(f) ? this.spawn(f, seat) : this.send({ t: 'gone', i: this.index(f) }, seat);
    this.score();
  }

  // ---------------------------------------------------------------- what the others did

  message(data, seat) {
    if (this.match.phase !== 'loading') this.hosting ? this.fromGuest(data, seat) : this.fromHost(data);
    else if (data.t === 'ready') this.early.add(seat);
    else if (data.t === 'quit') this.left(seat);
  }

  fromGuest(data, seat) {
    const { match } = this, f = this.all[this.owners.get(seat)];
    if (!f) return;
    if (data.t === 'me') this.take(f, data.s);
    else if (data.t === 'ready') this.greet(seat);
    else if (data.t === 'quit') this.left(seat);
    else if (!f.alive) return;
    else if (data.t === 'shot') {
      match.shoot(f, read(data.a).normalize().clone());
      for (const other of this.owners.keys()) if (other !== seat) this.send({ t: 'shot', i: this.index(f), a: data.a }, other);
    } else if (data.t === 'hit') {
      const victim = this.all[data.v], { data: gun } = f.gun;
      if (victim && victim !== f && match.fighting) victim.hurt(number(data.d, 0, gun.damage * gun.pellets * gun.head), f, !!data.head, read(data.a).clone(), match.time);
    } else if (data.t === 'fell') f.fallIn();
  }

  fromHost(data) {
    const { match } = this, f = this.all[data.i];
    if (data.t === 'all') data.s?.forEach?.((s, i) => this.take(this.all[i], s));
    else if (data.t === 'shot') { if (f?.remote && f.alive) match.shoot(f, read(data.a).normalize().clone()); }
    else if (data.t === 'gone') { if (f?.remote) match.remove(f); }
    else if (data.t === 'spawn') {
      if (!f || !Array.isArray(data.spot) || !data.spot.every(Number.isFinite)) return;
      f.spawn(data.spot, match.time);
      f.life = data.life;
      if (f.isPlayer) match.hud.back();
    } else if (data.t === 'hurt') {
      const victim = this.all[data.v], by = this.all[data.by];
      if (victim?.alive && by) victim.struckBy(number(data.h, 0, 100), by, !!data.head, read(data.a).clone(), match.time, !!data.killed, by.look.guns[data.gun ? 1 : 0]);
    } else if (data.t === 'fell') {
      if (!f) return;
      if (f.remote) f.fallIn(true);
      match.fellNews(f, this.all[data.by]);
    } else if (data.t === 'score') {
      this.all.forEach((g, i) => {
        g.kills = number(data.k?.[i], -999, 999);
        g.deaths = number(data.d?.[i], 0, 999);
        if (g.isPlayer && g.alive) g.health = max(number(data.h?.[i], 0, 100), 1);
        if (!g.isPlayer && typeof data.n?.[i] === 'string') g.name = data.n[i].slice(0, 16);
      });
      match.ends = match.time + number(data.left, 0, 3600);
      if (data.phase === 'sudden' && match.phase === 'playing') { match.phase = 'sudden'; match.hud.message('Sudden death: the next kill wins', 4); }
    } else if (data.t === 'end' && match.phase !== 'ended') match.finish();
  }

  /** A friend has left. The match goes on for as long as there are two. */
  left(seat) {
    const i = this.owners.get(seat);
    this.owners.delete(seat);
    if (i !== undefined && this.match.phase !== 'loading') this.gone(this.all[i]);
  }

  gone(f) {
    this.match.remove(f);
    this.send({ t: 'gone', i: this.index(f) });
    if (this.match.fighters.length < 2 && this.match.fighting) this.match.finish();
  }
}
export const cleanRules = r => ({ ...RULES, kills: number(r?.kills, 1, 100), seconds: number(r?.seconds, 60, 3600), bots: round(number(r?.bots, 0, 7)), penalty: !!r?.penalty });
