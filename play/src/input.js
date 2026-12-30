// Mouse and keyboard, touch, and gamepads. All of them move the same fighter.
const { PI, min, max, hypot, abs } = Math;
const KEYS = { KeyW: 'up', ArrowUp: 'up', KeyS: 'down', ArrowDown: 'down', KeyA: 'left', ArrowLeft: 'left', KeyD: 'right', ArrowRight: 'right', ShiftLeft: 'sprint', ShiftRight: 'sprint', KeyC: 'crouch', ControlLeft: 'crouch' };
// Aim help: how near the aim must be, how fast it leans in while firing, how much the view slows down
const HELP = { off: null, soft: { gap: 0.085, pull: 6, slow: 0.7 }, strong: { gap: 0.13, pull: 9, slow: 0.55 } };

export class Input {
  constructor(canvas, hud, settings) {
    Object.assign(this, { canvas, hud, settings, on: false, held: {}, lookX: 0, lookY: 0, stick: { x: 0, y: 0 }, touching: matchMedia('(pointer: coarse)').matches, pads: {}, free: false, wheel: 0 });
    this.listen();
  }

  start(match) {
    Object.assign(this, { match, on: true, held: {}, stick: { x: 0, y: 0 }, crouched: false, lookX: 0, lookY: 0, aimed: false });
    this.showTouch();
    this.capture();
  }

  stop() {
    this.on = false;
    document.body.classList.remove('touching');
    if (document.pointerLockElement) document.exitPointerLock();
  }

  showTouch() { document.body.classList.toggle('touching', this.on && this.touching); }

  capture() {
    if (this.touching || document.pointerLockElement) return;
    if (!this.canvas.requestPointerLock) { this.free = true; return; }
    this.canvas.requestPointerLock()?.catch?.(() => {});
  }

  listen() {
    addEventListener('keydown', e => {
      if (!this.on || e.repeat) return;
      const { player, time } = this.match;
      if (KEYS[e.code]) { this.held[KEYS[e.code]] = true; if (KEYS[e.code] === 'crouch') this.crouched = !this.crouched; }
      else if (e.code === 'Space') this.jump();
      else if (e.code === 'KeyF') player.pull(true);          // trackpads often ignore clicks while a key is held
      else if (e.code === 'KeyE') this.aimed = !this.aimed;
      else if (e.code === 'KeyR') player.alive && player.reload(time);
      else if (e.code === 'KeyQ') player.alive && player.swap(1 - player.slot, time);
      else if (e.code === 'Digit1' || e.code === 'Digit2') player.alive && player.swap(+e.code.at(-1) - 1, time);
      else if (e.code === 'Tab') this.hud.board(true);
      else if (e.code === 'KeyP') this.onPause?.();
      else return;
      e.preventDefault();
    });
    addEventListener('keyup', e => {
      if (KEYS[e.code]) this.held[KEYS[e.code]] = false;
      if (e.code === 'KeyF' && this.on) this.match.player.pull(false);
      if (e.code === 'Tab') this.hud.board(false);
    });
    addEventListener('blur', () => { this.held = {}; this.match?.player.pull(false); });
    this.canvas.addEventListener('mousedown', e => {
      if (!this.on || this.touching) return;
      if (!document.pointerLockElement) { this.capture(); if (!this.free) return; }
      if (e.button === 0) this.match.player.pull(true);
      if (e.button === 2) this.aimed = true;
    });
    addEventListener('mouseup', e => {
      if (!this.on || this.touching) return;
      if (e.button === 0) this.match.player.pull(false);
      if (e.button === 2) this.aimed = false;
    });
    addEventListener('mousemove', e => {
      this.cursor = e.clientX / innerWidth;
      if (!this.on || this.touching || (document.pointerLockElement !== this.canvas && !this.free) || abs(e.movementX) > 400) return;     // some browsers jump now and then
      this.lookX += e.movementX * 0.0014;
      this.lookY += e.movementY * 0.0014;
    });
    addEventListener('wheel', e => {
      const m = this.match;
      if (!this.on || this.touching || !m.player.alive) return;
      // One notch of a wheel swaps. Fingers resting on a trackpad do not
      if (m.time - (this.wheeled ?? 0) > 0.3) this.wheel = 0;
      this.wheeled = m.time;
      this.wheel += abs(e.deltaY) * (e.deltaMode ? 33 : 1);
      if (this.wheel < 90) return;
      this.wheel = -400;
      m.player.swap(1 - m.player.slot, m.time);
    }, { passive: true });
    addEventListener('contextmenu', e => this.on && e.preventDefault());
    // Some browsers refuse to hold the pointer. Then it stays visible, and the sides of the screen turn the view
    document.addEventListener('pointerlockerror', () => { this.free = true; });
    document.addEventListener('pointerlockchange', () => {
      if (document.pointerLockElement) this.free = false;
      if (!document.pointerLockElement && this.on && !this.touching) this.onPause?.();
    });
    // A tablet with a mouse, or a laptop with a touch screen: whatever was used last counts
    addEventListener('pointerdown', e => {
      const touch = e.pointerType !== 'mouse';
      if (touch !== this.touching) { this.touching = touch; this.showTouch(); }
    }, true);
    this.listenTouch();
  }

  jump() {
    if (this.crouched) this.crouched = false;
    else if (this.match.player.alive) this.match.player.wish.jump = true;
  }

  listenTouch() {
    const pad = document.getElementById('touch'), knob = document.getElementById('knob'), ring = document.getElementById('ring'), fingers = new Map();
    const action = {
      fire: yes => this.match.player.pull(yes),
      aim: yes => { if (yes) this.aimed = !this.aimed; },
      jump: yes => yes && this.jump(),
      crouch: yes => { if (yes) this.crouched = !this.crouched; },
      reload: yes => { const m = this.match; if (yes && m.player.alive) m.player.reload(m.time); },
      swap: yes => { const m = this.match; if (yes && m.player.alive) m.player.swap(1 - m.player.slot, m.time); },
      pause: yes => yes && this.onPause?.(),
      score: yes => this.hud.board(yes),
    };
    pad.addEventListener('pointerdown', e => {
      if (!this.on || e.pointerType === 'mouse') return;
      e.preventDefault();
      pad.setPointerCapture(e.pointerId);
      const name = e.target.closest('[data-do]')?.dataset.do, left = !name && e.clientX < innerWidth * 0.42;
      const finger = { name, x: e.clientX, y: e.clientY, startX: e.clientX, startY: e.clientY, move: left && ![...fingers.values()].some(f => f.move) };
      fingers.set(e.pointerId, finger);
      if (name) { action[name](true); e.target.closest('[data-do]').classList.add('down'); }
      if (finger.move) { ring.style.cssText = `left:${e.clientX}px;top:${e.clientY}px;bottom:auto`; ring.classList.add('down'); }
    });
    pad.addEventListener('pointermove', e => {
      const f = fingers.get(e.pointerId);
      if (!f || !this.on) return;
      if (f.move) {
        const reach = 56, dx = e.clientX - f.startX, dy = e.clientY - f.startY, far = hypot(dx, dy), k = far > reach ? reach / far : 1;
        knob.style.transform = `translate(${dx * k}px, ${dy * k}px)`;
        this.stick = { x: dx * k / reach, y: dy * k / reach };
        this.rush = far > reach * 1.55 && dy < -abs(dx);                // pushing past the ring sprints
        ring.classList.toggle('rush', this.rush);
      } else if (!f.name || f.name === 'fire' || f.name === 'aim') {
        const scale = 0.0052 * min(1.25, 900 / max(innerWidth, 600));
        this.lookX += (e.clientX - f.x) * scale;
        this.lookY += (e.clientY - f.y) * scale;
      }
      f.x = e.clientX;
      f.y = e.clientY;
    });
    const lift = e => {
      const f = fingers.get(e.pointerId);
      if (!f) return;
      fingers.delete(e.pointerId);
      if (f.name) {
        if (this.on || f.name === 'fire') action[f.name](false);
        pad.querySelector(`[data-do=${f.name}]`).classList.remove('down');
      }
      if (f.move) {
        this.stick = { x: 0, y: 0 };
        this.rush = false;
        ring.style.cssText = knob.style.transform = '';
        ring.classList.remove('down', 'rush');
      }
    };
    for (const kind of ['pointerup', 'pointercancel']) pad.addEventListener(kind, lift);
  }

  gamepad(dt, m) {
    const pad = navigator.getGamepads?.().find(p => p?.connected && p.mapping === 'standard');
    if (!pad) return null;
    const dead = v => abs(v) < 0.14 ? 0 : (v - Math.sign(v) * 0.14) / 0.86, [x, y, rx, ry] = pad.axes.map(dead), was = this.pads, now = pad.buttons.map(b => b.pressed);
    this.lookX += rx * abs(rx) * 3.2 * dt;
    this.lookY += ry * abs(ry) * 2.2 * dt;
    const hit = n => now[n] && !was[n];
    if (hit(0)) this.jump();
    if (hit(1)) this.crouched = !this.crouched;
    if (hit(2)) m.player.reload(m.time);
    if (hit(3)) m.player.swap(1 - m.player.slot, m.time);
    if (hit(9)) this.onPause?.();
    if (now[8] !== !!was[8]) this.hud.board(now[8]);
    if (now[7] !== !!was[7]) m.player.pull(now[7]);
    if (now[6] !== !!was[6]) this.aimed = now[6];
    if (hit(10)) this.padRush = true;
    if (!x && !y) this.padRush = false;
    this.pads = now;
    return { x, y };
  }

  update(dt) {
    const m = this.match, me = m.player, pad = this.gamepad(dt, m);
    if (!this.on) return;
    let { x, y } = this.stick;
    const { held } = this;
    x += (held.right ? 1 : 0) - (held.left ? 1 : 0) + (pad?.x ?? 0);
    y += (held.down ? 1 : 0) - (held.up ? 1 : 0) + (pad?.y ?? 0);
    const size = hypot(x, y);
    if (size > 1) { x /= size; y /= size; }
    // Closer views turn slower
    const zoom = 1 - me.aimAmount * (1 - me.gun.data.fov / 85) * 0.9, invert = this.settings.invert ? -1 : 1;
    if (this.free && !this.touching && !document.pointerLockElement) this.lookX += (max(this.cursor - 0.92, 0) + min(this.cursor - 0.08, 0)) * 30 * dt;
    const help = HELP[this.settings.help] ?? (this.settings.help === 'off' ? null : this.touching || pad ? HELP.strong : HELP.soft), slow = help && me.alive ? this.help(dt, m, me, help) : 1;
    me.yaw -= this.lookX * this.settings.look * zoom * slow;
    me.pitch = min(max(me.pitch - this.lookY * this.settings.look * zoom * slow * invert, -1.35), 1.35);
    this.lookX = this.lookY = 0;
    const sin = Math.sin(me.yaw), cos = Math.cos(me.yaw), fighting = m.phase !== 'ended' && me.alive;
    me.wish.x = fighting ? -y * sin - x * cos : 0;
    me.wish.z = fighting ? -y * cos + x * sin : 0;
    me.wish.sprint = (!!held.sprint || !!this.rush || !!this.padRush) && y < -0.3 && !me.trigger;
    if (me.wish.sprint) this.crouched = false;
    me.wish.crouch = this.crouched;
    me.aiming = this.aimed && fighting;
    if (!me.alive) this.aimed = this.touching ? false : this.aimed;
  }

  /** Near an enemy the view slows down and, while you aim or fire, leans in. */
  help(dt, m, me, { gap, pull: strength, slow }) {
    let best = null;
    for (const f of m.fighters) {
      if (f === me || !f.alive) continue;
      const x = f.at.x - m.eye.x, y = f.at.y + 1.1 * f.tall - m.eye.y, z = f.at.z - m.eye.z, far = hypot(x, y, z);
      if (far > 55) continue;
      let yaw = (Math.atan2(x, z) - me.yaw) % (2 * PI);
      if (yaw > PI) yaw -= 2 * PI;
      if (yaw < -PI) yaw += 2 * PI;
      const pitch = Math.asin(y / far) - me.pitch, off = hypot(yaw, pitch);
      if (off < gap && m.level.sees(me.eyes, f.eyes)) { gap = off; best = { yaw, pitch }; }
    }
    if (!best) return 1;
    if (me.trigger || me.aiming) {
      const pull = 1 - Math.exp(-strength * (me.trigger ? 1 : 0.5) * dt);
      me.yaw += best.yaw * pull;
      me.pitch += best.pitch * pull * 0.85;
    }
    return slow;
  }
}
