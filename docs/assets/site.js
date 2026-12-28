// Download button: turns into a real download as soon as a GitHub release has a Windows file.
const REPO = 'riazrahaman/strikepoint-tactical-arena';

async function findDownload() {
  const response = await fetch(`https://api.github.com/repos/${REPO}/releases?per_page=10`);
  if (!response.ok) return;
  for (const release of await response.json()) {
    if (release.draft) continue;
    const file = release.assets.find((a) => /\.(zip|exe|msi)$/i.test(a.name) && a.state === 'uploaded');
    if (!file) continue;
    const size = file.size > 1e9 ? `${(file.size / 1e9).toFixed(1)} GB` : `${Math.max(1, Math.round(file.size / 1e6))} MB`;
    for (const box of document.querySelectorAll('.get')) {
      const link = box.querySelector('.btn');
      link.href = file.browser_download_url;
      link.querySelector('span').textContent = 'Download for Windows';
      box.querySelector('p').textContent =
        `${release.name || release.tag_name}, ${size}.${release.prerelease ? ' This is an early test version.' : ''}`;
    }
    return;
  }
}
findDownload().catch(() => {}); // offline or rate limited: the link to the releases page still works

// Pictures of the ship. Each one loads when its button is pressed.
const VIEWS = {
  lanes: ['view-lanes.webp', 'The side lane at eye height: a wet steel deck between containers and the rail', '45% 50%'],
  cranes: ['view-cranes.webp', 'Two yellow deck cranes above stacked containers', '70% 50%'],
  bridge: ['view-bridge.webp', 'The container blocks and both cranes, seen from the bridge', '50% 50%'],
  helipad: ['view-helipad.webp', 'The helipad behind the white bridge tower', '42% 50%'],
  rail: ['view-rail.webp', 'Looking down over the rail at the sea', '50% 50%'],
};
const stage = document.querySelector('.stage');
const under = document.querySelector('.under');
const buttons = [...document.querySelectorAll('.views button')];
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
let wanted = 'ship';

async function load(name) {
  let shot = stage.querySelector(`[data-shot="${name}"]`);
  if (!shot) {
    const [file, alt, position] = VIEWS[name];
    shot = Object.assign(new Image(1920, 1080), { className: 'shot', alt, src: `assets/${file}` });
    shot.dataset.shot = name;
    shot.style.objectPosition = position;
    stage.append(shot);
  }
  if (shot.decode) await shot.decode();
  return shot;
}

async function show(name) {
  wanted = name;
  buttons.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.view === name)));
  try {
    await load(name);
  } catch {
    stage.querySelector(`img[data-shot="${name}"]`)?.remove(); // let the next press try again
    return;
  }
  if (wanted !== name) return; // another button was pressed while this one loaded
  for (const shot of stage.children) {
    const on = shot.dataset.shot === name;
    shot.classList.toggle('on', on);
    shot.ariaHidden = String(!on);
  }
}

// Step off the rail, hit the water, come back on deck.
async function overboard() {
  load('lanes').catch(() => {});
  await show('rail');
  await wait(1300);
  stage.classList.add('fall');
  await wait(850);
  under.classList.add('on');
  await show('lanes');
  stage.classList.remove('fall');
  await wait(1500);
  under.classList.remove('on');
}

for (const button of buttons) {
  button.addEventListener('click', async () => {
    if (button.dataset.view) {
      show(button.dataset.view);
      return;
    }
    buttons.forEach((b) => { b.disabled = true; });
    await overboard();
    buttons.forEach((b) => { b.disabled = false; });
    button.focus({ preventScroll: true });
  });
}
