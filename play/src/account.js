// Who is playing, what they picked, and their record. Everything stays in this browser.
const KEY = 'strikepoint';
const FRESH = { name: '', google: false, matches: 0, wins: 0, kills: 0, map: 'M03', operator: 'OP01_Assault', skins: {}, guns: ['W01_M4A1', 'W06_Shotgun'], look: 1, volume: 0.8, invert: false, quality: 'auto', help: 'auto', rules: { kills: 25, seconds: 600, bots: 5, penalty: false } };

function read() {
  try { return { ...FRESH, ...JSON.parse(localStorage.getItem(KEY)) }; } catch { return { ...FRESH }; }
}
export const me = read();
export function save() {
  try { localStorage.setItem(KEY, JSON.stringify(me)); } catch { /* private windows may refuse: play on without */ }
}
export const level = () => 1 + Math.floor(Math.sqrt(me.kills / 5));
export const credits = () => me.kills * 25 + me.wins * 250;
export function rank() {
  const step = Math.min(Math.floor(me.wins / 3), 11);
  return `${['BRONZE', 'SILVER', 'GOLD'][Math.floor(step / 4)]} ${['IV', 'III', 'II', 'I'][step % 4]}`;
}

export function playAsGuest(name) {
  me.name = name.trim().slice(0, 16) || `Guest ${100 + Math.floor(Math.random() * 900)}`;
  me.google = false;
  save();
}

// ------------------------------------------------------------------ Google

/** The public id of the web client, from console.cloud.google.com. It is not a secret. Empty: the button stays hidden. */
export const GOOGLE_CLIENT_ID = '';

/** Draws Google's own button into `place`. Only the first name is kept. */
export async function googleButton(place, done) {
  if (!GOOGLE_CLIENT_ID) return;
  try {
    await new Promise((ready, fail) => {
      if (window.google?.accounts) return ready();
      const script = Object.assign(document.createElement('script'), { src: 'https://accounts.google.com/gsi/client', async: true, onload: ready, onerror: fail });
      document.head.append(script);
    });
    google.accounts.id.initialize({
      client_id: GOOGLE_CLIENT_ID,
      callback: ({ credential }) => {
        const text = atob(credential.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'));
        const card = JSON.parse(new TextDecoder().decode(Uint8Array.from(text, c => c.charCodeAt(0))));
        me.name = (card.given_name || card.name || 'Player').slice(0, 16);
        me.google = true;
        save();
        done();
      },
    });
    google.accounts.id.renderButton(place, { theme: 'filled_black', size: 'large', width: 300, text: 'signin_with' });
  } catch { /* offline or blocked: guests can still play */ }
}
