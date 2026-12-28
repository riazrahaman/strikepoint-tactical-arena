// Works out, once and offline, what the browser game would be slow to work out itself:
//   <map>_nav.bin    where feet can stand and which spots connect (Int16: column, row, height in cm, 8 link bits)
//   <map>_light.bin  how much of the sky each cell of air sees (one byte per cell), for soft shade under roofs and in alleys
// Usage: node tools/prepare_maps.mjs M01 [M02 M03]      after sp_web_export.py maps
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import * as THREE from 'three';
import { MeshBVH } from 'three-mesh-bvh';

const OUT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'assets');
const STEP = 0.6, HEADROOM = 1.85, WAIST = 0.33, CLIMB = 0.5;
const AIR = [1.25, 1.5, 1.25], RAYS = 40;
export const WAYS = [[1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1], [1, -1]];
const DOWN = new THREE.Vector3(0, -1, 0);

for (const code of process.argv.slice(2)) {
  const info = JSON.parse(fs.readFileSync(path.join(OUT, `${code}.json`)));
  const raw = fs.readFileSync(path.join(OUT, `${code}_solid.bin`));
  const shorts = new Int16Array(raw.buffer, raw.byteOffset, raw.length / 2);
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(Float32Array.from(shorts, v => v / 200), 3));
  const bvh = new MeshBVH(geometry);
  const [hx, hz] = info.halfSize ?? [56, 15];
  const ray = new THREE.Ray();
  const hits = (x, y, z, way, far) => bvh.raycastFirst((ray.origin.set(x, y, z), ray.direction.copy(way), ray), THREE.DoubleSide, 0, far);

  // ---------------------------------------------------------------- standing room
  const columns = Math.floor(hx * 2 / STEP), rows = Math.floor(hz * 2 / STEP);
  const wet = (x, y, z) => info.water.some(w => x > w.min[0] && x < w.max[0] && z > w.min[2] && z < w.max[2] && y < w.max[1] + 0.3);
  const body = new THREE.Box3(), spine = new THREE.Line3(), near = new THREE.Vector3(), onSpine = new THREE.Vector3();
  const fits = (x, y, z) => {
    spine.start.set(x, y + CLIMB + WAIST, z);
    spine.end.set(x, y + HEADROOM - WAIST, z);
    body.setFromPoints([spine.start, spine.end]).expandByScalar(WAIST);
    return !bvh.shapecast({
      intersectsBounds: box => box.intersectsBox(body),
      intersectsTriangle: t => t.closestPointToSegment(spine, near, onSpine) < WAIST,
    });
  };
  const nodes = [], grid = new Map();
  for (let i = 0; i <= columns; i++) for (let j = 0; j <= rows; j++) {
    const x = -hx + i * STEP + 0.013, z = -hz + j * STEP + 0.017, here = [];      // off the seams, where rays slip through
    let y = 60;
    for (let n = 0; n < 30; n++) {
      const hit = hits(x, y, z, DOWN, 100);
      if (!hit) break;
      if (hit.face.normal.y > 0.62 && !wet(x, hit.point.y, z) && !here.some(h => Math.abs(nodes[h].y - hit.point.y) < 0.4) && fits(x, hit.point.y, z)) {
        here.push(nodes.length);
        nodes.push({ i, j, x, y: hit.point.y, z, links: 0, to: [] });
      }
      y = hit.point.y - 0.02;
    }
    grid.set(i * 4096 + j, here);
  }
  const way = new THREE.Vector3();
  for (const node of nodes) WAYS.forEach(([di, dj], bit) => {
    for (const other of grid.get((node.i + di) * 4096 + node.j + dj) ?? []) {
      const to = nodes[other], rise = to.y - node.y, run = STEP * Math.hypot(di, dj);
      if (Math.abs(rise) > CLIMB * (di && dj ? 1.3 : 1)) continue;
      const knee = Math.max(node.y, to.y) + CLIMB + 0.1;
      way.set(di, 0, dj).normalize();
      if (hits(node.x, knee, node.z, way, run) || hits(node.x, knee + 0.7, node.z, way, run)) continue;
      node.links |= 1 << bit;
      node.to.push(other);
      break;
    }
  });
  // Only what can be reached from the spawns
  const seen = new Set(), list = [];
  let lost = 0;
  for (const [x, y, z] of info.spawns) {
    let best = -1, far = 1.5;
    nodes.forEach((n, k) => { const d = Math.hypot(n.x - x, n.y - y, n.z - z); if (d < far) { far = d; best = k; } });
    if (best < 0) { lost++; continue; }
    if (!seen.has(best)) { if (seen.size) console.log(`${code}: spawn ${x},${z} starts another island`); seen.add(best); list.push(best); }
    while (list.length) for (const to of nodes[list.pop()].to) if (!seen.has(to)) { seen.add(to); list.push(to); }
  }
  const kept = nodes.filter((_, k) => seen.has(k));
  const table = new Int16Array(4 + kept.length * 4);
  table.set([Math.round(hx * 100), Math.round(hz * 100), Math.round(STEP * 1000), kept.length > 32767 ? -1 : kept.length]);
  kept.forEach((n, k) => table.set([n.i, n.j, Math.round(n.y * 100), n.links], 4 + k * 4));
  fs.writeFileSync(path.join(OUT, `${code}_nav.bin`), table);

  // ---------------------------------------------------------------- light from the sky
  geometry.computeBoundingBox();
  const low = info.halfSize ? -7 : -12, size = [Math.ceil((hx + 12) * 2 / AIR[0]), Math.ceil((26 - low) / AIR[1]), Math.ceil((hz + 12) * 2 / AIR[2])];
  const ways = Array.from({ length: RAYS }, (_, k) => {
    const up = 0.04 + 0.96 * (k + 0.5) / RAYS, turn = k * 2.39996, flat = Math.sqrt(1 - up * up);
    return new THREE.Vector3(Math.cos(turn) * flat, up, Math.sin(turn) * flat);
  });
  const total = ways.reduce((sum, w) => sum + 0.35 + w.y, 0);
  const light = new Float32Array(size[0] * size[1] * size[2]);
  const at = (i, j, k) => i + size[0] * (j + size[1] * k);
  const start = [-hx - 12, low, -hz - 12];
  for (let k = 0; k < size[2]; k++) for (let j = 0; j < size[1]; j++) for (let i = 0; i < size[0]; i++) {
    const [x, y, z] = [i, j, k].map((c, a) => start[a] + (c + 0.5) * AIR[a]);
    let open = 0, buried = 0;
    for (const w of ways) {
      const hit = hits(x, y, z, w, 45);
      if (!hit) open += 0.35 + w.y;
      else if (hit.face.normal.dot(w) > 0) buried++;
    }
    light[at(i, j, k)] = buried > RAYS * 0.5 ? -1 : open / total;
  }
  // Cells inside walls take the light of their neighbours, so it does not leak dark onto the surface
  for (let pass = 0; pass < 3; pass++) {
    const old = light.slice();
    for (let k = 0; k < size[2]; k++) for (let j = 0; j < size[1]; j++) for (let i = 0; i < size[0]; i++) if (old[at(i, j, k)] < 0) {
      let sum = 0, count = 0;
      for (const [a, b, c] of [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, 0, 1], [0, 0, -1]]) {
        const [u, v, w] = [i + a, j + b, k + c];
        if (u < 0 || v < 0 || w < 0 || u >= size[0] || v >= size[1] || w >= size[2] || old[at(u, v, w)] < 0) continue;
        sum += old[at(u, v, w)]; count++;
      }
      if (count) light[at(i, j, k)] = sum / count;
    }
  }
  fs.writeFileSync(path.join(OUT, `${code}_light.bin`), Uint8Array.from(light, v => Math.round(Math.max(v, 0) * 255)));
  info.light = { start, cell: AIR, size };
  fs.writeFileSync(path.join(OUT, `${code}.json`), JSON.stringify(info));
  console.log(`${code}: ${kept.length} of ${nodes.length} spots to stand on, ${lost} spawns lost, light ${size.join(' x ')}`);
}
