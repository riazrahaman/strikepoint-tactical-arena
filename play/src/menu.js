// The home screen. Its pieces and their places follow the menu sheet, 1280 by 720. Small screens get the same pieces, regrouped in style.css.
import { credits, googleButton, GOOGLE_CLIENT_ID, level, me, playAsGuest, rank, save } from './account.js';
import { GUNS } from './guns.js';
import { MAPS } from './level.js';
import { CODE } from './room.js';
import { loadTables } from './looks.js';

const SEASON_END = Date.UTC(2027, 2, 31);
const $ = id => document.getElementById(id);

/** make('button.tab', { onclick }, child, 'text') */
export function make(what, values = {}, ...children) {
  const [tag, ...classes] = what.split('.'), node = document.createElement(tag || 'div');
  node.className = classes.join(' ');
  for (const [key, value] of Object.entries(values)) key in node && key !== 'style' ? node[key] = value : node.setAttribute(key, value);
  node.append(...children.filter(c => c !== null && c !== undefined && c !== false));
  return node;
}
const icon = name => make('i.icon', { style: `--icon:url(assets/icons/${name}.svg)`, 'aria-hidden': 'true' });
const art = name => `assets/ui/${name}.webp`;

export class Menu {
  constructor(actions) {
    this.actions = actions;                         // play(), changed(), click(), invite(), join(code), leaveRoom(), picked()
    this.page = 'home';
  }

  async open() {
    this.tables ??= await loadTables();
    this.heads = Object.keys(this.tables.operators);
    if (!this.heads.includes(me.operator)) me.operator = this.heads[0];
    this.fit();
    this.draw();
    if (!me.name) await new Promise(done => this.askName(done));
  }

  /** The squad has changed. */
  refresh() { if (this.tables && !document.body.classList.contains('playing')) this.draw(); }

  /** Following a friend's lead: they choose the map and start the match. */
  get follows() { return !!this.room?.open && !this.room.hosting; }
  get map() { return this.follows && MAPS[this.room.map] ? this.room.map : me.map; }

  get operator() { return this.tables.operators[me.operator]; }
  get skin() { return Math.min(me.skins[me.operator] ?? 0, this.operator.skins.length - 1); }

  fit() {
    const w = innerWidth, h = innerHeight, small = w < 900 || h < 520, body = document.body.classList;
    body.toggle('small', small);
    body.toggle('tall', small && h > w);
    document.documentElement.style.setProperty('--fit', small ? 1 : Math.min(w / 1280, h / 720));
    document.documentElement.style.setProperty('--fill', Math.max(w / 1280, h / 720));
  }

  go(page) {
    this.page = page;
    this.actions.click();
    this.draw();
    $('stage').querySelector('.page')?.scrollTo(0, 0);
  }

  pick(changes) {
    Object.assign(me, changes);
    save();
    this.actions.click();
    this.actions.picked();
    this.draw();
  }

  wear(skin) { this.pick({ skins: { ...me.skins, [me.operator]: skin } }); }
  turn(by) { this.pick({ operator: this.heads[(this.heads.indexOf(me.operator) + by + this.heads.length) % this.heads.length] }); }
  arm(gun) {
    const guns = [...me.guns];
    guns[GUNS[gun].slot] = gun;
    this.pick({ guns });
  }

  // ---------------------------------------------------------------- the whole screen

  draw() {
    const hero = art(`T_Hero_${me.operator}_${this.skin}`);
    if (!$('hero').src.endsWith(hero)) {
      // Waits for the picture, so the figure does not vanish in between
      const next = new Image();
      next.onload = () => { $('hero').src = hero; };
      next.src = hero;
    }
    const focus = document.activeElement?.dataset?.key, scroll = this.shown === this.page ? $('stage').querySelector('.page .scroll')?.scrollTop ?? 0 : 0, at = $('stage').scrollTop;
    document.body.classList.toggle('paged', this.page !== 'home');
    $('stage').replaceChildren(this.top(), this.page === 'home' ? this.front() : this.sheet(), this.wardrobe(), this.foot());
    this.shown = this.page;
    $('stage').querySelector('.page .scroll')?.scrollTo(0, scroll);
    $('stage').scrollTop = at;
    if (focus) $('stage').querySelector(`[data-key="${focus}"]`)?.focus({ preventScroll: true });
  }

  top() {
    const tab = (name, page) => make(`button.tab${this.page === page ? '.here' : ''}`, { onclick: () => this.go(page), 'data-key': `tab-${page}` }, name);
    const square = (name, hint, page) => make('button.square', { onclick: () => this.go(page), title: hint, 'aria-label': hint, 'data-key': `square-${page}` }, icon(name));
    return make('header', {},
      make('button.logo', { onclick: () => this.go('home'), 'aria-label': 'Home' }, icon('Emblem'), make('span', {}, make('b', {}, 'STRIKEPOINT:'), make('b', {}, 'TACTICAL ARENA'), make('small', {}, 'SEASON 01: FIRST STRIKE'))),
      make('nav', {}, tab('HOME', 'home'), tab('OPERATORS', 'operators'), tab('WEAPONS', 'weapons'), tab('MAPS', 'maps'), tab('BATTLE PASS', 'pass'), tab('STORE', 'store')),
      make('button.player', { onclick: () => this.askName(), title: 'Change player' }, make('img', { src: art('T_Home_Avatar'), alt: '' }),
        make('span', {}, make('b', {}, `[OP] ${me.name.toUpperCase()}`), make('small', {}, `LVL ${level()} `, icon('Rank'), make('em', {}, rank()))),
        make('span.coins', {}, make('b', {}, icon('Coin'), credits().toLocaleString('en')), make('b.gold', {}, icon('Coin'), '0'))),
      make('div.squares', {}, square('Plus', 'Store', 'store'), square('Invite', 'Play with friends', 'squad'), square('Mail', 'Messages', 'inbox'), square('Gear', 'Settings', 'settings')));
  }

  front() {
    const section = (name, title, detail, page) => make('button.section', { onclick: () => this.go(page), 'data-key': page }, icon(name), make('b', {}, title), make('small', {}, detail));
    const others = Object.keys(MAPS).filter(m => m !== this.map), names = this.room?.open ? this.room.names : [], ask = () => this.go('squad');
    return make('div.front', {},
      make('button.play', { onclick: () => this.play(), 'data-key': 'play' }, make('b', {}, 'PLAY'), make('span', {}, 'MATCHMAKING')),
      make('div.sections', {},
        section('Operators', 'OPERATORS', `(${this.heads.length}/6 UNLOCKED)`, 'operators'), section('Loadout', 'LOADOUT', '(WEAPONS & GEAR)', 'weapons'), section('Map', 'MAP SELECTION', '', 'maps'),
        section('BattlePass', 'BATTLE PASS', `(LVL ${level()})`, 'pass'), section('Leaderboards', 'LEADERBOARDS', '', 'record'), section('Store', 'STORE', '', 'store')),
      make('div.news', { style: `background-image:url(${art('T_Home_News')})` }, make('b', {}, 'NEWS'), make('p', {}, make('strong', {}, 'SEASON EVENT: CARGO SHIP ARENA LIVE!'), 'WATER HAZARD: FALL IN WATER = RESPAWN', make('br'), 'OBJECTIVE: MOST KILLS WINS')),
      make('section.match.corners', {},
        make('h2', {}, 'CURRENT MATCHMAKING'), make('h3', {}, 'DEATHMATCH • FREE-FOR-ALL'), make('p.rules', {}, `FALL INTO WATER = ${me.rules.penalty && !this.follows ? 'LOSE A KILL' : 'RESPAWN'}  |  MOST KILLS WINS`),
        make('button.map', { onclick: () => this.go('maps'), 'aria-label': 'Choose a map' }, make('img', { src: art(MAPS[this.map].art), alt: '' }), make('small', {}, 'MAP SELECTOR'), make('b', {}, MAPS[this.map].name.toUpperCase())),
        make('div.others', {}, ...others.map((m, i) => make(`button.box${i ? '' : '.lit'}`, { onclick: () => this.pick({ map: m }), 'data-key': `map${i}`, disabled: this.follows }, MAPS[m].short.toUpperCase()))),
        make('button.start', { onclick: () => this.play(), 'data-key': 'start' }, make('b', {}, this.follows ? 'WAITING FOR HOST' : 'START MATCH'), make('span', {}, make(`span${this.follows ? '' : '.faint'}`, {}, icon('Clock'), 'SEARCHING'), make(`span${this.follows ? '.faint' : ''}`, {}, icon('Target'), 'READY')))),
      make('section.squad.corners', {}, make('h2', {}, 'SQUAD ', make('small', {}, `(${names.length || 1} / 4)`)),
        ...[0, 1, 2].map(i => { const name = names.filter((_, k) => k !== this.mine)[i]; return make(`button.square${name ? '.friend' : ''}`, { onclick: ask, 'aria-label': name ?? 'Invite a friend', title: name ?? '' }, name ? make('b', {}, name.slice(0, 2).toUpperCase()) : icon('Plus')); }), make('button.box.lit', { onclick: ask, 'data-key': 'invite' }, icon('Invite'), this.room?.code && this.room.hosting ? `CODE: ${this.room.code}` : 'INVITE FRIENDS')));
  }

  foot() {
    const left = Math.max(SEASON_END - Date.now(), 0) / 60000, two = n => String(Math.floor(n)).padStart(2, '0');
    return make('footer', {}, make('div.chat', {}, icon('Chat'), make('b', {}, `[SQUAD] ${me.name}`), ': Ready up!'),
      make('div.season', {}, 'SEASON 1 ENDS IN: ', make('b', {}, `${two(left / 1440)}D ${two(left / 60 % 24)}H ${two(left % 60)}M`)));
  }

  play() { this.follows ? this.go('squad') : this.actions.play(); }
  /** Where you are in the list of names. The host is first. */
  get mine() { return this.follows ? Math.max(this.room.names.lastIndexOf(me.name), 1) : 0; }

  swatch(skin) {
    const [cloth, gear] = [skin.shirt, skin.gear].map(name => `rgb(${this.tables.swatches[name]})`);
    return `background:linear-gradient(90deg, ${cloth} 62%, ${gear} 62%)`;
  }

  wardrobe() {
    const { title, role, skins } = this.operator;
    return make('section.wardrobe.corners', {},
      make('button.box.back', { onclick: () => this.turn(-1), 'aria-label': 'Previous operator', 'data-key': 'back' }, '<'), make('h3', {}, `${title} • ${role}`.toUpperCase()), make('button.box.next', { onclick: () => this.turn(1), 'aria-label': 'Next operator', 'data-key': 'next' }, '>'),
      make('div.skins', {}, make('small', {}, 'SKIN'), ...skins.map((s, i) => make(`button.skin${i === this.skin ? '.worn' : ''}`, { onclick: () => this.wear(i), title: s.name, 'aria-label': `Skin ${s.name}`, 'data-key': `skin${i}`, style: this.swatch(s) })), make('b', {}, skins[this.skin].name.toUpperCase())));
  }

  // ---------------------------------------------------------------- the other pages

  sheet() {
    const [title, ...content] = this[`${this.page}Page`]();
    return make('section.page.corners', {}, make('h2', {}, title), make('div.scroll', {}, ...content), make('button.box.leave', { onclick: () => this.go('home'), 'data-key': 'leave' }, 'BACK'));
  }

  card(title, detail, chosen, choose, key, ...more) {
    return make(`button.card${chosen ? '.chosen' : ''}`, { onclick: choose, 'data-key': key }, make('span', {}, make('b', {}, title), make('small', {}, detail), ...more), make('em', {}, chosen ? 'EQUIPPED' : 'CHOOSE'));
  }

  operatorsPage() {
    return ['OPERATORS', ...this.heads.map(id => {
      const o = this.tables.operators[id];
      return this.card(o.title, `${o.role} · ${o.skins.length} ${o.skins.length > 1 ? 'skins' : 'skin'}`, id === me.operator, () => this.pick({ operator: id }), id);
    }), make('p', {}, 'Operators differ in looks only. Health, speed and size are the same for everyone. Every skin is free.')];
  }

  weaponsPage() {
    const stat = (name, share) => make('span.stat', {}, name, make('i', { style: `--share:${Math.min(Math.max(share, 0.03), 1)}` }));
    return ['LOADOUT', ...[0, 1].flatMap(slot => [make('h4', {}, slot ? 'SECONDARY' : 'PRIMARY'), ...Object.entries(GUNS).filter(([, g]) => g.slot === slot).map(([id, g]) =>
      this.card(g.name, `${g.magazine} rounds`, me.guns[slot] === id, () => this.arm(id), id, stat('Damage', g.damage * g.pellets / 120), stat('Fire rate', g.rpm / 950), stat('Range', g.far / 150), stat('Accuracy', 1 - g.aim / 4)))])];
  }

  mapsPage() {
    const now = me.rules, set = (name, key, options) => make('div.line', {}, name, make('span.choice', {}, ...options.map(([value, label]) => make(`button.box${now[key] === value ? '.lit' : ''}`, { onclick: () => this.pick({ rules: { ...now, [key]: value } }), 'data-key': `${key}${value}` }, label))));
    if (this.follows) return ['MAP SELECTION', make('p', {}, 'The host of your squad chooses the map and the rules.')];
    return ['MAP SELECTION', ...Object.entries(MAPS).map(([id, m]) => make(`button.card.wide${id === me.map ? '.chosen' : ''}`, { onclick: () => this.pick({ map: id }), 'data-key': id }, make('img', { src: art(m.art), alt: '' }), make('span', {}, make('b', {}, m.name), make('small', {}, m.detail)), make('em', {}, id === me.map ? 'SELECTED' : 'CHOOSE'))),
      make('h4', {}, 'MATCH RULES'), set('Kills to win', 'kills', [[10, '10'], [25, '25'], [50, '50']]), set('Time', 'seconds', [[300, '5 MIN'], [600, '10 MIN'], [900, '15 MIN']]),
      set('Computer players', 'bots', [[3, '3'], [5, '5'], [7, '7']]), set('Falling in the water', 'penalty', [[false, 'NO PENALTY'], [true, 'COSTS A KILL']]), make('p', {}, 'Computer players are only there when you play alone. With friends it is just you and them.')];
  }

  passPage() {
    const goal = 5 * level() ** 2;
    return ['BATTLE PASS', make('div.big', {}, `LEVEL ${level()}`), make('p', {}, `${goal - me.kills} more ${goal - me.kills === 1 ? 'kill' : 'kills'} to level ${level() + 1}. Levels show how much you have played.`), make('p', {}, 'There is nothing to buy: all operators, weapons, maps and skins are open from the start.')];
  }

  storePage() { return ['STORE', make('p', {}, 'Everything is free. All 15 skins are already yours: pick one below your operator.'), make('button.box', { onclick: () => this.go('operators') }, 'SEE THE OPERATORS')]; }
  inboxPage() { return ['MESSAGES', make('p', {}, make('strong', {}, 'Welcome to Season 01.'), ' Three maps, six operators and six weapons are open. The first to 25 kills wins, or whoever leads after ten minutes.')]; }

  recordPage() {
    const line = (name, value) => make('div.line', {}, name, make('b', {}, String(value)));
    return ['LEADERBOARDS', line('Rank', rank()), line('Matches', me.matches), line('Wins', me.wins), line('Kills', me.kills), make('p', {}, 'Your record is kept in this browser. Matches with friends count too.')];
  }

  squadPage() {
    const { room } = this;
    if (!room?.open) return ['PLAY WITH FRIENDS', make('h4', {}, 'HAVE A CODE?'), this.codeBox(), make('h4', {}, 'OR INVITE FRIENDS'),
      make('p', {}, `Get a ${CODE}-letter code and tell it to up to three friends. They open the game on any phone, tablet or computer, press Invite Friends and type it in.`),
      make('button.box.gold', { onclick: () => this.invite(), 'data-key': 'ask' }, 'GET A CODE')];
    if (room.state !== 'on') return ['SQUAD', make('p', {}, 'Connecting ...')];
    const people = room.names.map((name, i) => make(`div.line${i === this.mine ? '.you' : ''}`, {}, name, make('small', {}, i ? i === this.mine ? 'YOU' : 'READY' : 'HOST')));
    const leave = make('button.box', { onclick: () => { this.actions.leaveRoom(); this.go('home'); }, 'data-key': 'quit' }, this.follows ? 'LEAVE THE SQUAD' : 'CLOSE THE SQUAD');
    if (this.follows) return ['SQUAD', ...people, make('p', {}, `${room.names[0] ?? 'The host'} chooses the map and starts the match. You will be taken there.`), leave];
    const together = room.names.length > 1;
    return ['SQUAD', make('div.code', { 'aria-label': `Code ${[...room.code].join(' ')}` }, ...[...room.code].map(letter => make('b', {}, letter))),
      make('p', {}, 'Tell your friends this code. They press Invite Friends and type it in.'), ...people,
      make('p', {}, together ? 'Start when everyone is here. Keep this page open: the match runs on your device.' : 'Waiting for friends. Keep this page open.'),
      ...together ? [make('button.box.gold', { onclick: () => this.play(), 'data-key': 'go' }, 'START MATCH')] : [], leave];
  }

  /** Where a friend types the code. */
  codeBox() {
    const box = make('input', { type: 'text', maxLength: CODE, placeholder: 'ABCD', value: this.typed ?? '', 'aria-label': `The ${CODE}-letter code of your friend`, autocomplete: 'off', autocapitalize: 'characters', spellcheck: false, 'data-key': 'code' });
    const go = make('button.box.gold', { type: 'submit', disabled: box.value.length < CODE }, 'JOIN');
    box.oninput = () => {
      this.typed = box.value = box.value.toUpperCase().replace(/[^A-Z]/g, '');
      go.disabled = box.value.length < CODE;
    };
    return make('form.join', { onsubmit: e => {
      e.preventDefault();
      this.actions.click();
      if (box.value.length === CODE) this.actions.join(box.value).then(() => { if (this.room?.open) this.typed = ''; });
    } }, box, go);
  }

  settingsPage() { return ['SETTINGS', ...this.settings()]; }

  settings() {
    const slide = (name, key, min, max) => make('label.line', {}, name, make('input', { type: 'range', min, max, step: 0.05, value: me[key], oninput: e => { me[key] = +e.target.value; save(); this.actions.changed(); } }));
    const choice = (name, key, options) => make('div.line', {}, name, make('span.choice', {}, ...options.map(([value, label]) => make(`button.box${me[key] === value ? '.lit' : ''}`, { onclick: e => {
      me[key] = value;
      save();
      for (const other of e.target.parentNode.children) other.classList.toggle('lit', other === e.target);
      this.actions.changed();
    } }, label))));
    const keys = [['Move', 'W A S D'], ['Look and fire', 'Mouse'], ['Fire', 'F'], ['Aim', 'Right button or E'], ['Sprint', 'Shift'], ['Crouch', 'C'], ['Jump', 'Space'], ['Reload', 'R'], ['Other weapon', 'Q or wheel'], ['Scores', 'Tab'], ['Pause', 'Esc']];
    return [slide('Turning speed', 'look', 0.2, 3), slide('Volume', 'volume', 0, 1), choice('Aim help', 'help', [['off', 'OFF'], ['auto', 'AUTO'], ['strong', 'STRONG']]), choice('Up and down', 'invert', [[false, 'NORMAL'], [true, 'INVERTED']]), choice('Picture', 'quality', [['auto', 'AUTO'], ['low', 'FAST'], ['high', 'BEST']]),
      make('p', {}, 'Touch: left thumb walks, push further up to sprint. Right thumb looks, also while it holds the fire button.'), make('dl', {}, ...keys.flatMap(([what, key]) => [make('dt', {}, what), make('dd', {}, key)]))];
  }

  // ---------------------------------------------------------------- over everything

  async invite() {
    this.actions.click();
    try { await this.actions.invite(); } catch { this.notice('No connection', 'Inviting friends needs the internet. Check your connection and try again.'); }
  }

  cover(kind, ...content) {
    $('cover').className = kind;
    $('cover').replaceChildren(...content);
    $('cover').hidden = false;
  }

  uncover() { $('cover').hidden = true; }

  notice(title, text, busy = false) {
    this.cover('dialog', make('div.dialog', {}, make('h1', {}, title), make('p', {}, text), busy ? null : make('button.box.gold', { onclick: () => { this.uncover(); this.draw(); } }, 'OK')));
  }

  askName(after) {
    const box = make('input', { type: 'text', maxLength: 16, placeholder: 'Your name', value: me.google ? '' : me.name, 'aria-label': 'Your name', autocomplete: 'off', spellcheck: false });
    const done = () => { this.uncover(); this.actions.picked(); this.draw(); after?.(); };
    const google = make('div.google');
    this.cover('dialog', make('form.dialog', { onsubmit: e => { e.preventDefault(); playAsGuest(box.value); done(); } }, make('h1', {}, 'Who is playing?'), make('p', {}, 'Your name is shown in the match. Your record stays in this browser.'), GOOGLE_CLIENT_ID ? google : null, box, make('button.box.gold', { type: 'submit' }, 'PLAY AS GUEST'), me.name ? make('button.box', { type: 'button', onclick: done }, 'CANCEL') : null));
    googleButton(google, done);
  }

  loading(share, map = this.map) {
    if (!this.bar) {
      const { name, detail, art: picture } = MAPS[map];
      this.bar = make('i');
      this.cover('loading', make('img', { src: art(picture), alt: '' }), make('div', {}, make('h1', {}, name.toUpperCase()), make('p', {}, detail), make('span.bar', {}, this.bar)));
    }
    this.bar.style.transform = `scaleX(${share})`;
  }

  loaded() { this.bar = null; this.uncover(); }

  ready(go) { this.cover('ready', make('button', { onclick: go }, make('b', {}, 'CLICK TO FIGHT'), make('small', {}, 'W A S D to move, mouse or F to fire, E to aim, Esc to pause'))); }

  pause(resume, leave) {
    this.cover('dialog', make('div.dialog', {}, make('h1', {}, 'Paused'), make('button.box.gold', { onclick: resume }, 'RESUME'), make('div.scroll', {}, ...this.settings()), make('button.box', { onclick: leave }, 'LEAVE THE MATCH')));
  }

  failed(again) {
    this.bar = null;
    this.cover('dialog', make('div.dialog', {}, make('h1', {}, 'That did not load'), make('p', {}, 'Check your connection and try again.'), make('button.box.gold', { onclick: again }, 'TRY AGAIN'), make('button.box', { onclick: () => this.uncover() }, 'HOME')));
  }

  results(order, again, home) {
    const [first, second] = order, mine = order.findIndex(f => f.isPlayer), shared = first.kills === second?.kills && order[mine].kills === first.kills;
    const row = (cells, you) => make(`div.row${you ? '.mine' : ''}`, {}, ...cells.map(c => make('span', {}, String(c))));
    this.cover('dialog', make('div.dialog', {}, make('h1', {}, order.length < 2 ? 'YOUR FRIENDS HAVE LEFT' : shared ? 'SHARED WIN' : mine === 0 ? 'VICTORY' : `${first.name.toUpperCase()} WINS`),
      make('div.scores', {}, row(['', 'Player', 'Kills', 'Deaths']), ...order.map((f, i) => row([i + 1, f.name, f.kills, f.deaths], f.isPlayer))), again ? make('button.box.gold', { onclick: again }, 'PLAY AGAIN') : make('p', {}, 'Waiting for the host to start the next match.'), make('button.box', { onclick: home }, 'HOME')));
  }
}
