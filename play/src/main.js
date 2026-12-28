import * as THREE from 'three';
import { me, save } from './account.js';
import { progress } from './files.js';
import { Hud } from './hud.js';
import { Input } from './input.js';
import { quality } from './looks.js';
import { Match } from './match.js';
import { Menu } from './menu.js';
import { Sound } from './sound.js';

const $ = id => document.getElementById(id);
const canvas = $('view'), sound = new Sound(me.volume), hud = new Hud(sound), input = new Input(canvas, hud, me);
let renderer, match, paused = false, last = 0, scale = 1, slow = 0, count = 0;

const menu = new Menu({
  play, click: () => { sound.wake(); sound.load(['Click']).then(() => sound.play('Click', null, 0.4)); },
  changed: () => { sound.setVolume(me.volume); if (match) resize(); },
});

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

let starting = false;
async function play() {
  if (starting) return;
  starting = true;
  sound.wake();
  if (matchMedia('(pointer: coarse)').matches && document.documentElement.requestFullscreen && !document.fullscreenElement) {
    // Phones: the whole screen, on its side. Browsers that refuse just stay as they are.
    try { await document.documentElement.requestFullscreen({ navigationUI: 'hide' }); await screen.orientation?.lock?.('landscape'); } catch { /* fine */ }
  }
  progress.asked = progress.done = 0;
  menu.loading(0);
  const watch = setInterval(() => menu.loading(progress.asked ? progress.done / progress.asked * 0.85 : 0.05), 120);
  try {
    match?.dispose();
    if (!renderer) makeRenderer();
    match = new Match(renderer, { map: me.map, operator: me.operator, skin: menu.skin, guns: [...me.guns], name: me.name || 'You' }, hud, sound, sharp());
    match.onEnd = ended;
    resize();
    await match.load();
    resize();
    document.body.classList.add('playing');
    canvas.hidden = $('hud').hidden = false;
    $('home').hidden = true;
    hud.start();
    match.begin();
    match.update(0.001);
    match.draw();                                   // the first picture takes longest, so it is made behind the loading screen
    menu.loading(1);
  } catch (problem) {
    console.error(problem);
    match = null;
    menu.failed(play);
    return;
  } finally {
    clearInterval(watch);
    starting = false;
  }
  paused = false;
  menu.loaded();
  if (input.touching) begin();
  else menu.ready(begin);
}

function begin() {
  menu.uncover();
  input.start(match);
  paused = false;
  last = performance.now();
  renderer.setAnimationLoop(frame);
}

function frame(now) {
  const dt = Math.min((now - last) / 1000, 0.05);
  balance((now - last) / 1000);
  last = now;
  if (dt <= 0) return;
  input.update(dt);
  match.update(dt);
  match.draw();
}

function pause() {
  if (paused || !input.on || match.phase === 'ended') return;
  paused = true;
  input.stop();
  match.player.pull(false);
  renderer.setAnimationLoop(null);
  sound.context?.suspend();
  hud.board(false);
  menu.pause(() => { sound.wake(); begin(); }, home);
}
input.onPause = pause;
document.addEventListener('visibilitychange', () => document.hidden && match && pause());

function ended(order) {
  const mine = order.find(f => f.isPlayer);
  me.matches++;
  me.kills += mine.kills;
  if (mine.kills === order[0].kills) me.wins++;
  save();
  input.stop();
  hud.board(false);
  setTimeout(() => menu.results(order, () => { stop(); play(); }, home), 1200);
}

function stop() {
  renderer.setAnimationLoop(null);
  sound.stopLoop();
}

function home() {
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
menu.open();

// For trying things out: play/#test exposes the pieces
if (location.hash === '#test') Object.assign(window, { game: { get match() { return match; }, get renderer() { return renderer; }, menu, input, hud, frame, sound, THREE, play, stop } });
