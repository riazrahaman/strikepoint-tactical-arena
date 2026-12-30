// One match: free-for-all, first to 25 kills or the most after 10 minutes. Falling in water puts you back at a start.
import * as THREE from 'three';
import { Bot, Paths } from './bot.js';
import { Effects } from './effects.js';
import { Fighter } from './fighter.js';
import { GUNS, loadGuns } from './guns.js';
import { Level } from './level.js';
import { loadTables, picturesReady, shared } from './looks.js';

export const RULES = { kills: 25, seconds: 600, sudden: 60, respawn: 3, waterRespawn: 1.5, pushCredit: 5, bots: 5, penalty: false };
const NAMES = ['Harrow', 'Kestrel', 'Dune', 'Moss', 'Tarn', 'Quill', 'Ember', 'Slate', 'Wren', 'Flint'];
const { PI, min, max, random, tan, atan, sin, cos, sqrt } = Math;
const pick = list => list[Math.floor(random() * list.length)];
const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), muzzle = new THREE.Vector3(), way = new THREE.Vector3(), end = new THREE.Vector3(), side = new THREE.Vector3();

export class Match {
  /** choice: { map, rules, list: [{ name, operator, skin, guns: [primary, secondary] }], you }. The list has the people, or one person and the bots. net: see online.js */
  constructor(renderer, choice, hud, sound, sharp) {
    Object.assign(this, { renderer, choice, hud, sound, sharp, time: 0, phase: 'loading', fighters: [], bots: [], waiting: [], zoom: 0, net: null, rules: choice.rules });
    this.eye = new THREE.Vector3();
    this.camera = new THREE.PerspectiveCamera(60, 1, 0.06, 3200);
    this.boom = 2.8;
    this.lift = 1.6;
  }

  get fighting() { return this.phase === 'playing' || this.phase === 'sudden'; }

  async load() {
    const { choice } = this, tables = await loadTables();
    this.level = new Level(choice.map);
    const everyone = choice.list.map((card, i) => new Fighter(this, card.name, { operator: card.operator, skin: card.skin, guns: card.guns }, i === choice.you));
    const guest = this.net && !this.net.hosting;
    for (const f of everyone) f.remote = guest ? !f.isPlayer : f.isPlayer ? false : !!choice.list[everyone.indexOf(f)].person;
    for (const f of everyone) f.idle = !guest && f.remote;        // safe until its player has loaded the match
    await Promise.all([this.level.load(this.renderer, this.sharp), loadGuns(),
      this.sound.load(['Empty', 'Reload', 'Hit', 'Kill', 'Splash', this.level.look.step, this.level.look.air, ...new Set(everyone.flatMap(f => f.look.guns.map(g => GUNS[g].sound)))])]);
    await Promise.all(everyone.map(f => f.load()));
    await picturesReady();
    this.level.bakeSky(this.renderer);
    this.paths = new Paths(this.level.nav);
    this.effects = new Effects(this.level, this.sharp);
    this.fighters = everyone;
    this.player = everyone[choice.you];
    this.bots = guest ? [] : everyone.filter(f => !f.remote && !f.isPlayer).map(f => new Bot(this, f));
    // A guest hears from the host where everyone starts
    everyone.forEach((f, i) => guest ? f.spawn(this.level.info.spawns[i], 0) : this.start(f));
    this.aimCamera(1);
    await this.renderer.compileAsync(this.level.scene, this.camera);
  }

  begin() {
    this.phase = 'playing';
    this.ends = this.time + this.rules.seconds;
    this.net?.ready();
    this.sound.loop(this.level.look.air, 0.35);
  }

  /** The computer's players for a match, none of them looking like the people in it. No snipers: it is no fun to be on the other end. */
  static bots(tables, people, count) {
    const first = Math.floor(random() * NAMES.length), heads = Object.keys(tables.operators), slots = [0, 1].map(s => Object.keys(GUNS).filter(g => GUNS[g].slot === s && !GUNS[g].manual));
    const free = heads.filter(h => !people.some(p => p.operator === h)), order = [...free, ...heads];
    return Array.from({ length: count }, (_, i) => ({ name: NAMES[(first + i) % NAMES.length], operator: order[i], skin: Math.floor(random() * tables.operators[order[i]].skins.length), guns: slots.map(pick) }));
  }

  // ---------------------------------------------------------------- starts and score

  start(fighter) {
    const options = this.level.info.spawns.map(spot => {
      a.set(spot[0], spot[1] + 1.6, spot[2]);
      let safe = 100;
      for (const other of this.fighters) {
        if (!other.alive || other === fighter) continue;
        const far = a.distanceTo(other.at);
        if (far < 2.5) { safe = -200; break; }
        safe = min(safe, far) - (this.level.sees(a, other.eyes) ? 50 : 0);
      }
      return { spot, safe };
    }).sort((p, q) => q.safe - p.safe);
    fighter.spawn(pick(options.slice(0, 3).filter(o => o.safe > options[0].safe - 15)).spot, this.time);
    this.bots.find(b => b.me === fighter)?.reset(this.time);
    this.net?.spawn(fighter);
    if (fighter.isPlayer) this.hud.back();
  }

  get guest() { return !!this.net && !this.net.hosting; }

  killed(victim, by, gun, head) {
    this.hud.feed(head ? `${by.name} shot ${victim.name} in the head · ${gun}` : `${by.name} shot ${victim.name} · ${gun}`, by.isPlayer || victim.isPlayer);
    if (by.isPlayer) { this.hud.message(`Eliminated ${victim.name}`, 1.6); this.sound.play('Kill', null, 0.7); }
    if (victim.isPlayer) this.hud.down(`Shot by ${by.name}`, RULES.respawn);
    if (this.guest) return;
    victim.deaths++;
    this.score(by);
    this.waiting.push({ fighter: victim, at: this.time + RULES.respawn });
  }

  drowned(victim) {
    if (victim.isPlayer) this.hud.down('Water hazard', RULES.waterRespawn);
    if (this.guest) return this.net.fell(victim);
    const by = victim.attacker && this.time - victim.lastHurt < RULES.pushCredit ? victim.attacker : null;
    if (this.rules.penalty && this.fighting) { victim.kills = max(victim.kills - 1, 0); victim.deaths++; }
    else if (by) victim.deaths++;
    if (by) this.score(by);
    this.net?.fell(victim, by);
    this.fellNews(victim, by);
    this.waiting.push({ fighter: victim, at: this.time + RULES.waterRespawn });
  }

  fellNews(victim, by) { this.hud.feed(by ? `${by.name} knocked ${victim.name} into the water` : `${victim.name} fell in the water`, victim.isPlayer || !!by?.isPlayer); }

  /** Someone has left the match. */
  remove(fighter) {
    if (!this.fighters.includes(fighter)) return;
    if (this.phase !== 'ended') this.hud.feed(`${fighter.name} has left`, false);
    fighter.alive = false;
    fighter.body.group.removeFromParent();
    this.fighters = this.fighters.filter(f => f !== fighter);
    this.waiting = this.waiting.filter(it => it.fighter !== fighter);
  }

  score(by) {
    if (!this.fighting) return;
    by.kills++;
    if (by.kills >= this.rules.kills || this.phase === 'sudden') this.finish();
  }

  ranking() { return [...this.fighters].sort((p, q) => q.kills - p.kills || p.deaths - q.deaths); }

  finish() {
    this.phase = 'ended';
    if (this.net?.hosting) this.net.end();
    for (const f of this.fighters) { f.trigger = f.aiming = false; f.wish.x = f.wish.z = 0; }
    this.onEnd?.(this.ranking());
  }

  clock() {
    if (this.guest || !this.fighting || this.time < this.ends) return;
    const [first, second] = this.ranking();
    if (this.phase === 'playing' && first.kills === second?.kills) {
      this.phase = 'sudden';
      this.ends = this.time + RULES.sudden;
      this.hud.message('Sudden death: the next kill wins', 4);
    } else this.finish();
  }

  // ---------------------------------------------------------------- shooting

  /** What the crosshair is on, seen from the camera but not nearer than the body. */
  aimPoint(out) {
    this.player.aimWay(way);
    a.copy(this.eye).addScaledVector(way, max(0, b.subVectors(this.player.eyes, this.eye).dot(way)));
    const hit = this.level.cast(a, way, 300);
    let far = hit ? hit.distance : 300;
    this.under = null;
    const line = way.clone();
    for (const f of this.fighters) {
      if (f === this.player || !f.alive) continue;
      const struck = f.struck(a, line, far, this.player);
      if (struck) { far = struck.distance; this.under = f; }
    }
    // Just beside someone: shots cross the line of sight where that enemy is, not at the wall far behind.
    // The gun is not where the camera is, so they would pass wide of the crosshair otherwise.
    if (!this.under) {
      let near = 0.12;
      for (const f of this.fighters) {
        if (f === this.player || !f.alive) continue;
        const along = b.subVectors(f.at, a).setY(f.at.y + 1.1 * f.tall - a.y).dot(line), beside = sqrt(max(b.lengthSq() - along * along, 0)) / along;
        if (along > 1 && along < far && beside < near && this.level.sees(this.player.eyes, f.eyes)) { near = beside; far = along; }
      }
    }
    return out.copy(a).addScaledVector(line, far);
  }

  /** seen: the direction, when another device fired. That device decides what it hit, here it is only shown. */
  shoot(by, seen) {
    const { data } = by.gun, from = by.eyes, aim = new THREE.Vector3();
    if (seen) {
      aim.copy(seen);
      by.protectedUntil = 0;
      by.nextShot = this.time + 60 / data.rpm;
      by.body.kick = min(by.body.kick + (data.climb > 1.5 ? 2 : 1), 2.2);
    } else if (by.isPlayer) this.aimPoint(aim).sub(from).normalize();
    else by.aimWay(aim);
    if (!seen) this.net?.shot(by, aim);
    by.body.socket('Muzzle', muzzle);
    const near = by.isPlayer || by.at.distanceToSquared(this.eye) < 4900, cone = by.spread() * PI / 180, totals = new Map();
    side.crossVectors(aim, b.set(0, 1, 0)).normalize();
    const up = c.crossVectors(side, aim).clone();
    for (let i = 0; i < data.pellets; i++) {
      const out = tan(cone) * sqrt(random()), turn = random() * 2 * PI, line = way.copy(aim).addScaledVector(side, cos(turn) * out).addScaledVector(up, sin(turn) * out).normalize().clone();
      const wall = this.level.cast(from, line, 300);
      let far = wall ? wall.distance : 300, victim = null, head = false;
      for (const f of this.fighters) {
        if (f === by || !f.alive) continue;
        const struck = f.struck(from, line, far, by);
        if (struck) { far = struck.distance; victim = f; head = struck.head; }
      }
      end.copy(from).addScaledVector(line, far);
      if (victim) {
        const total = totals.get(victim) ?? { damage: 0, head: false }, fade = min(max((far - data.near) / (data.far - data.near), 0), 1);
        total.damage += data.damage * (1 + (data.least - 1) * fade) * (head ? data.head : 1);
        total.head ||= head;
        totals.set(victim, total);
        this.effects.flesh(end, line);
      } else if (wall && end.distanceToSquared(this.eye) < 6400) {
        const normal = wall.face.normal.clone();
        if (normal.dot(line) > 0) normal.negate();
        this.effects.impact(end, normal);
      }
      if (near && (i < 4) && random() < 0.8) this.effects.tracer(muzzle, end);
    }
    this.effects.shot(muzzle, data.climb > 1, by.isPlayer);
    if (near && !data.manual) { by.body.socket('ShellEject', a); this.effects.shell(a, side); }
    this.sound.play(data.sound, by.isPlayer ? null : muzzle, by.isPlayer ? 0.55 : 1, 0.96 + random() * 0.08, 7);
    if (!seen) for (const [victim, { damage, head }] of totals) this.guest ? this.net.hit(victim, damage, head, aim) : victim.hurt(damage, by, head, aim, this.time);
    for (const bot of this.bots) bot.hear(by, data.noise);
  }

  splash(at) {
    a.copy(at).setY(this.level.info.seaLevel ?? at.y + 0.6);
    this.effects.splash(a);
    this.sound.play('Splash', at, 0.9, 1, 10);
  }

  // ---------------------------------------------------------------- camera

  aimCamera(dt) {
    const { player: me, camera, eye } = this, data = me.gun.data, aim = me.aimAmount * me.aimAmount * (3 - 2 * me.aimAmount), scope = data.manual && me.aimAmount > 0.85 && me.alive;
    this.lift += ((me.crouching ? 1.15 : 1.6) - this.lift) * (1 - Math.exp(-10 * dt));
    // Unreal's view angles are across the screen. Tall screens get the same view up and down instead.
    const wide = 85 + (data.fov - 85) * aim, shape = max(camera.aspect, 1.15);
    camera.fov = 2 * atan(tan(wide * PI / 360) / shape) * 180 / PI;
    me.aimWay(way);
    const right = side.set(-cos(me.yaw), 0, sin(me.yaw)), pivot = a.set(me.at.x, me.at.y + this.lift, me.at.z);
    if (!me.alive) pivot.y = me.at.y + max(0.7, this.lift - 0.4);
    if (scope) eye.copy(me.eyes).addScaledVector(way, 0.25);
    else {
      const lateral = 0.6 - 0.1 * aim, back = me.alive ? 2.8 - 1.5 * aim : 3.6;
      // First out to the shoulder, then back. Each time only as far as there is room.
      const over = this.level.cast(pivot, right, lateral + 0.2);
      const from = b.copy(pivot).addScaledVector(right, over ? max(over.distance - 0.2, 0) : lateral);
      from.y += 0.15 - 0.07 * aim;
      const line = c.copy(way).negate(), wall = this.level.cast(from, line, back + 0.25), room = wall ? max(wall.distance - 0.25, 0.1) : back;
      this.boom = room < this.boom ? room : this.boom + (room - this.boom) * (1 - Math.exp(-9 * dt));
      eye.copy(from).addScaledVector(line, this.boom);
    }
    me.body.group.visible = !me.fellIn && !scope && (eye.distanceTo(me.eyes) > 0.6 || !me.alive);
    camera.position.copy(eye);
    camera.lookAt(b.copy(eye).add(way));
    camera.updateProjectionMatrix();
    this.scoped = scope;
    this.level.follow(me.at, b.set(sin(me.yaw), 0, cos(me.yaw)));
  }

  // ---------------------------------------------------------------- one frame

  update(dt) {
    this.time += dt;
    shared.time.value = this.time;
    for (const bot of this.bots) bot.update(dt, this.time);
    for (const f of this.fighters) {
      f.update(dt, this.time);
      if (!f.fellIn && !f.remote && this.level.inWater(f.at)) f.fallIn();
    }
    if (this.phase !== 'ended') {
      for (const it of this.waiting) if (this.time >= it.at) this.start(it.fighter);
      this.waiting = this.waiting.filter(it => this.time < it.at);
    }
    this.clock();
    this.net?.update(dt);
    this.effects.update(dt);
    this.aimCamera(dt);
    for (const f of this.fighters) f.body.showNear(f.isPlayer || this.sharp && f.at.distanceToSquared(this.eye) < 110);
    this.sound.hearFrom(this.eye, this.player.yaw);
    if (this.player.alive) this.aimPoint(this.aimed ??= new THREE.Vector3());
    this.hud.update(this, dt);
  }

  draw() {
    this.level.cull(this.camera);
    // Weaker devices draw the shadows every other time
    const { shadowMap } = this.renderer;
    shadowMap.autoUpdate = this.sharp;
    if (!this.sharp && (this.beat = !this.beat)) shadowMap.needsUpdate = true;
    this.renderer.render(this.level.scene, this.camera);
  }

  resize(width, height) {
    this.camera.aspect = width / height;
    this.effects && (this.effects.points.material.uniforms.tall.value = height * this.renderer.getPixelRatio() * 0.9);
  }

  dispose() {
    this.sound.stopLoop();
    this.effects?.dispose();
    this.level?.dispose();
  }
}
