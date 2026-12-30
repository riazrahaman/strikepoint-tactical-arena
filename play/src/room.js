// Playing with friends. One player hosts: their device runs the match. The others connect to it straight from browser to browser (WebRTC).
// PeerJS's free public server only introduces them to each other. Nothing about a match is stored anywhere.
import { Peer } from 'peerjs';
import { GUNS } from './guns.js';

export const SEATS = 4;
// Four letters, easy to say and to type. Without I and O, which look like digits
export const CODE = 4;
const LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ', PLACE = 'strikepoint-arena-', BEAT = 2000, LOST = 30000;
const known = (table, key) => typeof key === 'string' && Object.hasOwn(table, key);

/** What another device says about its player, reduced to what can be right. */
function cleanCard(card, operators) {
  const operator = known(operators, card?.operator) ? card.operator : Object.keys(operators)[0], fits = slot => known(GUNS, card?.guns?.[slot]) && GUNS[card.guns[slot]].slot === slot;
  return {
    name: String(card?.name ?? '').replace(/[\p{C}]/gu, '').trim().slice(0, 16) || 'Guest', operator,
    skin: Math.min(Math.max(Math.floor(+card?.skin) || 0, 0), operators[operator].skins.length - 1),
    guns: [fits(0) ? card.guns[0] : 'W01_M4A1', fits(1) ? card.guns[1] : 'W06_Shotgun'],
  };
}

export class Room {
  /** on: { changed(), joined(name), start(setup), message(data, seat), left(seat), ended(why) } */
  constructor(operators, on) {
    Object.assign(this, { operators, on, code: null, hosting: false, state: 'off', seats: [], map: null });
  }

  get open() { return this.state !== 'off'; }
  get names() { return this.hosting ? [this.card.name, ...this.seats.map(s => s.card.name)] : this.list ?? []; }

  /** Opens a room for friends. */
  async host(card) {
    this.card = card;
    this.hosting = true;
    for (let tries = 0; ; tries++) {
      this.code = Array.from(crypto.getRandomValues(new Uint8Array(CODE)), n => LETTERS[n % LETTERS.length]).join('');
      try { await this.connect(PLACE + this.code); break; } catch (problem) { if (tries > 6 || problem.type !== 'unavailable-id') { this.close(); throw problem; } }
    }
    this.state = 'on';
    this.peer.on('connection', line => this.welcome(line));
    this.beat();
    this.on.changed();
  }

  /** Enters a friend's room. */
  async join(code, card) {
    this.card = card;
    this.hosting = false;
    this.code = String(code).toUpperCase().replace(/[^A-Z]/g, '').slice(0, CODE);
    try {
      await this.connect();
      await new Promise((ready, fail) => {
        const line = this.upstream = this.peer.connect(PLACE + this.code, { reliable: true, serialization: 'json' });
        const late = setTimeout(() => fail(new Error('No answer')), 15000);
        this.peer.on('error', fail);
        line.on('error', fail);
        line.on('open', () => { clearTimeout(late); ready(); });
      });
    } catch (problem) { this.close(); throw problem; }
    this.heard = performance.now();
    this.upstream.on('data', data => this.hear(data));
    this.upstream.on('close', () => this.lost());
    this.upstream.send({ t: 'card', card });
    this.state = 'on';
    this.beat();
    this.on.changed();
  }

  connect(id) {
    this.peer?.destroy();
    this.state = 'connecting';
    this.on.changed();
    // Tests run their own introduction server
    const options = window.STRIKEPOINT_PEER ?? {};
    return new Promise((ready, fail) => {
      const peer = this.peer = id ? new Peer(id, options) : new Peer(options), late = setTimeout(() => fail(new Error('No connection')), 15000);
      peer.once('open', () => { clearTimeout(late); ready(); });
      peer.once('error', problem => { clearTimeout(late); fail(problem); });
      peer.on('error', () => {});
      // Losing the introduction server does not hurt a running match, but new friends need it
      peer.on('disconnected', () => setTimeout(() => { if (this.peer === peer && !peer.destroyed) peer.reconnect(); }, 3000));
    });
  }

  // ---------------------------------------------------------------- the host's side

  welcome(line) {
    line.on('open', () => {
      if (this.seats.length >= SEATS - 1) {
        line.send({ t: 'full' });
        setTimeout(() => line.close(), 1000);
        return;
      }
      const seat = { line, card: null, heard: performance.now(), ready: false };
      line.on('data', data => {
        seat.heard = performance.now();
        if (typeof data !== 'object' || data === null) return;
        if (data.t === 'card') {
          const fresh = !seat.card;
          seat.card = cleanCard(data.card, this.operators);
          if (fresh) this.seats.push(seat);
          this.tell();
          if (fresh) this.on.joined(seat.card.name);
        } else if (seat.card && data.t !== 'beat') this.on.message(data, seat);
      });
      line.on('close', () => this.drop(seat));
      line.on('error', () => this.drop(seat));
    });
  }

  drop(seat) {
    if (!this.seats.includes(seat)) return;
    this.seats = this.seats.filter(s => s !== seat);
    seat.line.close();
    this.on.left(seat);
    this.tell();
  }

  /** Tells everyone who is here. */
  tell() {
    if (this.hosting) this.send({ t: 'squad', names: this.names, map: this.map });
    this.on.changed();
  }

  /** A message to all, or to one seat. Guests only ever talk to the host. */
  send(data, seat) {
    if (!this.hosting) return void (this.upstream?.open && this.upstream.send(data));
    for (const s of seat ? [seat] : this.seats) if (s.line.open) s.line.send(data);
  }

  update(card, map) {
    this.card = card;
    this.map = map;
    if (this.state !== 'on') return;
    this.hosting ? this.tell() : this.send({ t: 'card', card });
  }

  // ---------------------------------------------------------------- a guest's side

  hear(data) {
    this.heard = performance.now();
    if (typeof data !== 'object' || data === null) return;
    if (data.t === 'squad') {
      this.list = (Array.isArray(data.names) ? data.names : []).slice(0, SEATS).map(n => String(n).slice(0, 16));
      this.map = data.map;
      this.on.changed();
    } else if (data.t === 'full') this.lost('This squad is full');
    else if (data.t === 'start') {
      const list = Array.isArray(data.list) ? data.list.slice(0, 12).map(card => cleanCard(card, this.operators)) : [];
      if (list.length && Number.isInteger(data.you) && list[data.you]) this.on.start({ map: data.map, rules: data.rules, list, you: data.you });
    } else if (data.t !== 'beat') this.on.message(data);
  }

  lost(why = 'The host has left') {
    if (!this.open) return;
    this.close();
    this.on.ended(why);
  }

  // ---------------------------------------------------------------- both

  beat() {
    clearInterval(this.beating);
    let last = performance.now();
    this.beating = setInterval(() => {
      const now = performance.now(), away = now - last - BEAT;
      last = now;
      // This device was busy, for example loading a match. What the others sent meanwhile is still to be read
      if (away > 1000) { this.heard += away; for (const seat of this.seats) seat.heard += away; }
      this.send({ t: 'beat' });
      if (this.hosting) for (const seat of [...this.seats]) { if (now - seat.heard > LOST) this.drop(seat); }
      else if (now - this.heard > LOST) this.lost('The connection was lost');
    }, BEAT);
  }

  close() {
    clearInterval(this.beating);
    this.state = 'off';
    this.peer?.destroy();
    Object.assign(this, { peer: null, upstream: null, seats: [], list: null, code: null, hosting: false });
    this.on.changed();
  }
}
