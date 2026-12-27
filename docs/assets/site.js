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

const hero = document.querySelector('.hero');
const under = document.querySelector('.under');
const buttons = [...document.querySelectorAll('.views button')];
const press = (name) => buttons.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.view === name)));

try {
  const { startShip } = await import('./ship.js');
  const ship = await startShip(hero.querySelector('canvas'));
  hero.classList.add('live');
  for (const button of buttons) {
    button.addEventListener('click', async () => {
      if (button.dataset.view) {
        press(button.dataset.view);
        ship.go(button.dataset.view);
        return;
      }
      buttons.forEach((b) => { b.disabled = true; });
      press('');
      await ship.overboard((wet) => under.classList.toggle('on', wet));
      press('lanes');
      buttons.forEach((b) => { b.disabled = false; });
      button.focus({ preventScroll: true });
    });
  }
} catch (error) {
  console.warn('3D view unavailable, showing the still picture instead.', error);
}
