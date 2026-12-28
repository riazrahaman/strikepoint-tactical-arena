// Fetching, with a count of what has arrived for the loading bar.
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const gltf = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const kept = new Map();
export const progress = { asked: 0, done: 0 };

function once(key, make) {
  if (!kept.has(key)) {
    progress.asked++;
    const waiting = make().then(result => { progress.done++; return result; });
    waiting.catch(() => { kept.delete(key); progress.asked--; });          // a lost connection can be tried again
    kept.set(key, waiting);
  }
  return kept.get(key);
}

async function get(url) {
  const answer = await fetch(url);
  if (!answer.ok) throw new Error(`${url}: ${answer.status}`);
  return answer;
}

export const fetchJson = url => once(url, async () => (await get(url)).json());
export const fetchBinary = url => once(url, async () => (await get(url)).arrayBuffer());
export const fetchModel = url => once(url, () => gltf.loadAsync(url));
