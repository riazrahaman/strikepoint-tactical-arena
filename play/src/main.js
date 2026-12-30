import * as THREE from 'three';
import { me, save } from './account.js';
import { progress } from './files.js';
import { Hud } from './hud.js';
import { Input } from './input.js';
import { MAPS } from './level.js';
import { loadTables, quality } from './looks.js';
import { Match } from './match.js';
import { Menu } from './menu.js';
import { cleanRules, Online } from './online.js';
import { Room } from './room.js';
import { Sound } from './sound.js';

const $ = id => document.getElementById(id);
const canvas = $('view'), sound = new Sound(me.volume), hud = new Hud(sound), input = new Input(canvas, hud, me);
let renderer, match, paused = false, last = 0, scale = 1, slow = 0, count = 0;

const menu = new Menu({
  play, click: () => { sound.wake(); sound.load(['Click']).then(() => sound.play('Click', null, 0.4)); },
  changed: () => { sound.setVolume(me.volume); if (match) resize(); },
  invite, join, leaveRoom: () => room?.close(), picked: () => room?.open && room.update(card(), me.map),
});

// ------------------------------------------------------------------ friends

let room;
const card = () => ({ name: me.name || 'You', operator: me.operator, skin: menu.skin, guns: [...me.guns] });

/** Ends what is going on, also a match that is still loading, and says why. */
function breakOff(...why) {
  if (match) home();
  if (starting) stopped = why;
  else menu.notice(...why);
}

async function openRoom() {
  const { operators } = await loadTables();
  return menu.room = room ??= new Room(operators, {
    changed: () => menu.refresh(),
    joined: name => match && match.phase !== 'loading' && hud.message(`${name} is in your squad and waits for the next match`, 4),
    start: setup => play(setup),
    message: (data, seat) => {
      if (data.t !== 'stop') return match?.net?.message(data, seat);
      if (match) breakOff('The host ended the match', 'You are still in the squad. The next match starts when the host starts it.');
    },
    left: seat => match?.net?.left(seat),
    ended: why => {
      breakOff(why, 'You can play on by yourself, or join again with a new code.');
    },
  });
}

/** Opens a room if there is none yet, and gives its code. */
async function invite() {
  await openRoom();
  if (!room.open) await room.host(card());
  room.update(card(), me.map);
  return room.code;
}

/** A link with the code in it works too. */
function followLink() {
  const code = new URLSearchParams(location.hash.slice(1)).get('join');
  if (!code) return;
  history.replaceState(null, '', location.pathname);
  join(code);
}
addEventListener('hashchange', followLink);

async function join(code) {
  if (match || starting) return;
  await openRoom();
  room.close();
  menu.notice('Joining your friend', 'One moment.', true);
  try {
    await room.join(code, card());
    menu.uncover();
    menu.go('squad');
  } catch (problem) {
    console.warn(problem);
    menu.notice('That did not work', problem.type === 'peer-unavailable' ? `There is no squad with the code ${code}. Check the letters with your friend. The host has to keep the game open.` : 'Some networks block direct connections. Try another Wi-Fi or mobile data, and type the code again.');
  }
}

// ------------------------------------------------------------------ picture quality

const weak = matchMedia('(pointer: coarse)').matches || (navigator.deviceMemory ?? 8) <= 4 || (navigator.hardwareConcurrency ?? 8) <= 4;
const sharp = () => me.quality === 'high' || (me.quality === 'auto' && !weak);

function makeRenderer() {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.92;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  quality.textures = sharp() ? 8 : 3;
}

function resize() {
  menu.fit();
  if (!renderer) return;
  const most = me.quality === 'low' ? 0.85 : sharp() ? 2 : 1.5;
  renderer.setPixelRatio(Math.min(devicePixelRatio, most) * scale);
  renderer.setSize(innerWidth, innerHeight, false);
  match?.resize(innerWidth, innerHeight);
}

/** Fewer pixels when the device can't keep up, more again when it can. */
function balance(dt) {
  slow += dt;
  if (++count < 50) return;
  const average = slow / count;
  slow = count = 0;
  const next = average > 1 / 38 ? scale * 0.86 : average < 1 / 56 ? scale * 1.06 : scale, held = Math.min(Math.max(next, 0.45), 1);
  if (Math.abs(held - scale) > 0.02) { scale = held; resize(); }
}

// ------------------------------------------------------------------ playing

let starting = false, stopped = null;
/** setup: what the host sent, for a guest. */
async function play(setup) {
  if (starting || (room?.open && !room.hosting && !setup)) return;
  if (room?.hosting && !room.seats.length) {         // friends are on their way, so no match against the computer
    if (match) home();
    return menu.go('squad');
  }
  starting = true;
  stopped = null;
  sound.wake();
  if (matchMedia('(pointer: coarse)').matches && document.documentElement.requestFullscreen && !document.fullscreenElement) {
    // Phones: the whole screen, on its side. Browsers that refuse just stay as they are.
    try { await document.documentElement.requestFullscreen({ navigationUI: 'hide' }); await screen.orientation?.lock?.('landscape'); } catch { /* fine */ }
  }
  if (match) stop();
  const map = setup && Object.hasOwn(MAPS, setup.map) ? setup.map : me.map;
  progress.asked = progress.done = 0;
  menu.loading(0, map);
  const watch = setInterval(() => menu.loading(progress.asked ? progress.done / progress.asked * 0.85 : 0.05), 120);
  try {
    match?.dispose();
    if (!renderer) makeRenderer();
    const rules = cleanRules(setup?.rules ?? me.rules), seats = room?.hosting ? [...room.seats] : [];
    let list = setup?.list;
    if (!list) {
      const people = [card(), ...seats.map(s => ({ ...s.card, person: true }))];
      // Friends play against each other. Someone alone plays against the computer
      list = seats.length ? people : [...people, ...Match.bots(await loadTables(), people, rules.bots)];
      seats.forEach((s, i) => room.send({ t: 'start', map, rules, list, you: i + 1 }, s));
    }
    match = new Match(renderer, { map, rules, list, you: setup?.you ?? 0 }, hud, sound, sharp());
    if (setup || seats.length) {
      match.net = new Online(room, match);
      match.net.seat(seats);
    }
    match.onEnd = ended;
    resize();
    const loading = match;
    await loading.load();
    if (stopped || match !== loading) throw new Error('Stopped');
    resize();
    document.body.classList.add('playing');
    canvas.hidden = $('hud').hidden = false;
    $('home').hidden = true;
    hud.start(match.rules);
    match.begin();
    match.update(0.001);
    match.draw();                                   // the first picture takes longest, so it is made behind the loading screen
    menu.loading(1);
  } catch (problem) {
    match = null;
    if (stopped) {
      clearInterval(watch);
      menu.loaded();
      return menu.notice(...stopped);
    }
    console.error(problem);
    if (room?.open) room.close();
    menu.failed(() => play());
    return;
  } finally {
    clearInterval(watch);
    starting = false;
  }
  paused = false;
  menu.loaded();
  if (input.touching) return begin();
  menu.ready(begin);
  if (match.net) { match.player.idle = true; run(); }             // the others don't wait
}

function run() {
  last = performance.now();
  renderer.setAnimationLoop(frame);
}

function begin() {
  menu.uncover();
  input.start(match);
  paused = false;
  match.player.idle = false;
  run();
}

function frame(now) {
  const dt = Math.min((now - last) / 1000, 0.05);
  balance((now - last) / 1000);
  last = now;
  if (dt <= 0) return;
  if (input.on) input.update(dt);
  match.update(dt);
  match.draw();
}

function pause() {
  if (paused || !input.on || match.phase === 'ended') return;
  paused = true;
  input.stop();
  match.player.pull(false);
  Object.assign(match.player.wish, { x: 0, z: 0, sprint: false });
  if (!match.net) {                                 // with friends the match goes on
    renderer.setAnimationLoop(null);
    sound.context?.suspend();
  }
  hud.board(false);
  menu.pause(() => { sound.wake(); begin(); }, home);
}
input.onPause = pause;
document.addEventListener('visibilitychange', () => document.hidden && match && pause());
// A hidden page draws nothing, but friends still need its match to go on
setInterval(() => {
  if (!document.hidden || !match?.net || match.phase === 'loading') return;
  const now = performance.now();
  for (let left = Math.min((now - last) / 1000, 1.2); left > 0; left -= 0.04) match?.update(Math.min(left, 0.04));
  last = now;
}, 100);

function ended(order) {
  const mine = order.find(f => f.isPlayer), alone = order.length < 2;     // everyone else has left: nobody won
  if (!alone) me.matches++;
  me.kills += mine.kills;
  if (!alone && mine.kills === order[0].kills) me.wins++;
  save();
  input.stop();
  hud.board(false);
  const over = match;
  setTimeout(() => match === over && menu.results(order, room?.open && !room.hosting ? null : () => { stop(); play(); }, home), 1200);
}

function stop() {
  renderer.setAnimationLoop(null);
  sound.stopLoop();
}

function home() {
  if (room?.open && match.net) room.send({ t: room.hosting ? 'stop' : 'quit' });
  stop();
  sound.wake();
  input.stop();
  match.dispose();
  match = null;
  document.body.classList.remove('playing');
  canvas.hidden = $('hud').hidden = true;
  $('home').hidden = false;
  menu.uncover();
  menu.draw();
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
}

addEventListener('resize', resize);
canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); if (match) { pause(); menu.failed(() => location.reload()); } });
menu.open().then(followLink);

// For trying things out: play/#test exposes the pieces
if (new URLSearchParams(location.hash.slice(1)).has('test')) Object.assign(window, { game: { get match() { return match; }, get renderer() { return renderer; }, menu, input, hud, get room() { return room; }, frame, sound, THREE, play, stop } });
// Closing the page tells friends at once
addEventListener('pagehide', () => room?.close());
