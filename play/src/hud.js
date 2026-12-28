// What lies over the picture during a match.
const $ = id => document.getElementById(id);
const time = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

function put(node, text) { if (node.textContent !== text) node.textContent = text; }
function row(cells, mine) {
  const line = document.createElement('div');
  line.className = mine ? 'row mine' : 'row';
  for (const text of cells) line.append(Object.assign(document.createElement('span'), { textContent: text }));
  return line;
}

export class Hud {
  constructor(sound) {
    this.sound = sound;
    this.nextList = 0;
  }

  start(rules) {
    $('goal').textContent = `First to ${rules.kills}`;
    $('feed').replaceChildren();
    $('centre').textContent = $('detail').textContent = '';
    $('board').hidden = true;
    this.until = this.hitLeft = this.hurtLeft = 0;
    this.downUntil = null;
  }

  message(text, seconds) { this.note = text; this.noteLeft = seconds; }

  down(text, seconds) {
    this.downText = text;
    this.downLeft = seconds;
  }

  back() { this.downLeft = 0; this.downText = null; }

  hit(head, kill) {
    this.hitLeft = 0.22;
    $('cross').classList.toggle('head', head);
    $('cross').classList.toggle('kill', kill);
    this.sound.play('Hit', null, 0.5, head ? 1.35 : 1);
  }

  hurt(way, yaw) {
    this.hurtLeft = 0.9;
    // Where the shot came from, seen from above with your view at the top
    $('wound').style.transform = `rotate(${Math.atan2(way.x, way.z) * -1 + yaw + Math.PI}rad)`;
  }

  feed(text, mine) {
    const line = Object.assign(document.createElement('div'), { textContent: text, className: mine ? 'mine' : '' });
    $('feed').append(line);
    while ($('feed').children.length > (innerHeight < 500 ? 3 : 5)) $('feed').firstChild.remove();
    setTimeout(() => line.remove(), 6000);
  }

  board(yes) { $('board').hidden = !yes; this.nextList = 0; }

  lists(match) {
    const order = match.ranking();
    $('top').replaceChildren(...order.map((f, i) => [f, i]).filter(([f, i]) => i < 3 || f.isPlayer).map(([f, i]) => row([i + 1, f.name, f.kills], f.isPlayer)));
    if (!$('board').hidden) $('board').replaceChildren(row(['', 'Player', 'Kills', 'Deaths']), ...order.map((f, i) => row([i + 1, f.name, f.kills, f.deaths], f.isPlayer)));
  }

  update(match, dt) {
    const me = match.player, { gun } = me, data = gun.data;
    put($('health'), String(Math.ceil(me.health)));
    $('bar').style.transform = `scaleX(${me.health / 100})`;
    $('status').classList.toggle('low', me.health <= 35);
    put($('loaded'), String(gun.loaded));
    put($('spare'), String(gun.spare));
    $('ammo').classList.toggle('low', gun.loaded <= data.magazine / 4);
    put($('gun'), me.reloading ? 'Reloading' : data.name);
    const left = Math.max(match.ends - match.time, 0) || 0;
    put($('clock'), time(Math.ceil(left)));
    $('clock').classList.toggle('urgent', match.phase === 'sudden' || left < 30);

    // The crosshair opens as far as the shots spread
    const cross = $('cross'), gap = Math.tan(me.spread() * Math.PI / 180) / Math.tan(match.camera.fov * Math.PI / 360) * innerHeight / 2;
    cross.style.setProperty('--gap', `${Math.min(Math.max(gap, 3), 90).toFixed(1)}px`);
    cross.hidden = !me.alive || match.scoped;
    cross.classList.toggle('enemy', !!match.under);
    $('scope').hidden = !match.scoped;
    this.hitLeft -= dt;
    $('mark').style.opacity = Math.max(this.hitLeft / 0.22, 0);
    this.hurtLeft -= dt;
    $('wound').style.opacity = Math.max(this.hurtLeft / 0.9, 0);
    $('red').style.opacity = me.alive ? Math.max(this.hurtLeft * 0.5, (35 - me.health) / 90, 0) : 0.35;

    this.noteLeft -= dt;
    this.downLeft -= dt;
    put($('centre'), match.phase === 'ended' ? '' : this.downText ? 'YOU ARE DOWN' : '');
    put($('detail'), match.phase === 'ended' ? '' : this.downText ? `${this.downText} · back in ${Math.max(Math.ceil(this.downLeft), 1)}` : this.noteLeft > 0 ? this.note : '');
    if ((this.nextList -= dt) < 0) { this.nextList = 0.25; this.lists(match); }
  }
}
