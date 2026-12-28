// The six weapons: numbers (the same as SourceArt/Scripts/sp_setup_project.py) and models.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { fetchJson, fetchModel } from './files.js';
import { gunMaterial } from './looks.js';

// Distances in metres, spread and recoil in degrees, times in seconds
export const GUNS = {
  W01_M4A1: { name: 'M4A1 Tactical Carbine', slot: 0, auto: true, rpm: 750, magazine: 30, reserve: 120, reload: 2.2, noise: 25, damage: 28, head: 1.5, pellets: 1, near: 30, far: 70, least: 0.7, hip: 2.0, aim: 0.1, climb: 0.45, side: 0.2, fov: 65, aimTime: 0.22, sound: 'Fire_M4A1' },
  W02_DMR762: { name: 'DMR-762 Recon Rifle', slot: 0, auto: false, rpm: 280, magazine: 20, reserve: 80, reload: 2.6, noise: 30, damage: 52, head: 1.9, pellets: 1, near: 50, far: 90, least: 0.8, hip: 3.0, aim: 0.05, climb: 1.1, side: 0.3, fov: 42, aimTime: 0.3, sound: 'Fire_DMR762' },
  W04_LMG249: { name: 'LMG-249 Heavy Support', slot: 0, auto: true, rpm: 800, magazine: 100, reserve: 200, reload: 5.0, noise: 60, damage: 27, head: 1.4, pellets: 1, near: 35, far: 80, least: 0.7, hip: 3.2, aim: 0.3, climb: 0.5, side: 0.35, fov: 62, aimTime: 0.38, sound: 'Fire_LMG249' },
  W05_Sniper338: { name: '.338 Bolt-Action Sniper Rifle', slot: 0, auto: false, manual: true, rpm: 42, magazine: 5, reserve: 30, reload: 3.2, noise: 80, damage: 110, head: 2.0, pellets: 1, near: 90, far: 150, least: 0.9, hip: 5.0, aim: 0, climb: 2.8, side: 0.5, fov: 20, aimTime: 0.42, sound: 'Fire_Sniper338' },
  W03_MP9C: { name: 'MP9-C Submachine Gun', slot: 1, auto: true, rpm: 950, magazine: 30, reserve: 120, reload: 1.8, noise: 18, damage: 20, head: 1.4, pellets: 1, near: 15, far: 40, least: 0.5, hip: 1.6, aim: 0.35, climb: 0.32, side: 0.28, fov: 72, aimTime: 0.16, sound: 'Fire_MP9C' },
  W06_Shotgun: { name: '12GA Breacher Shotgun', slot: 1, auto: false, single: true, rpm: 150, magazine: 7, reserve: 28, reload: 0.55, noise: 60, damage: 14, head: 1.25, pellets: 8, near: 8, far: 22, least: 0.25, hip: 3.5, aim: 2.5, climb: 2.2, side: 0.6, fov: 75, aimTime: 0.25, sound: 'Fire_Shotgun' },
};

let sockets;
const shapes = new Map();       // gun: [{ material, geometry, magazine }]

/** Undoes the packing of a mesh so that parts can be joined. */
function unpack(mesh, matrix) {
  const shape = new THREE.BufferGeometry(), count = mesh.geometry.attributes.position.count;
  for (const [name, size] of [['position', 3], ['normal', 3], ['uv', 2], ['color', 3]]) {
    const from = mesh.geometry.attributes[name], to = new Float32Array(count * size);
    for (let i = 0; i < count; i++) for (let c = 0; c < size; c++) to[i * size + c] = from ? from.getComponent(i, c) : 1;
    shape.setAttribute(name, new THREE.BufferAttribute(to, size));
  }
  shape.setIndex(Array.from(mesh.geometry.index.array));
  return shape.applyMatrix4(matrix);
}

export async function loadGuns() {
  if (sockets) return;
  const [model, places] = await Promise.all([fetchModel('assets/weapons.glb'), fetchJson('assets/weapons.json')]);
  model.scene.updateMatrixWorld(true);
  for (const gun of Object.keys(GUNS)) {
    const groups = new Map();
    model.scene.traverse(mesh => {
      if (!mesh.isMesh) return;
      let part = mesh;
      while (part && !/^W\d\d_/.test(part.name)) part = part.parent;
      if (!part?.name.startsWith(gun.slice(0, 4))) return;
      const magazine = part.name.endsWith('_Magazine'), key = `${mesh.material.name}|${magazine}`;
      if (!groups.has(key)) groups.set(key, { slot: mesh.material.name, magazine, parts: [] });
      groups.get(key).parts.push(unpack(mesh, mesh.matrixWorld));
    });
    shapes.set(gun, [...groups.values()].map(g => ({ material: gunMaterial(g.slot), magazine: g.magazine, geometry: mergeGeometries(g.parts) })));
  }
  sockets = places;
}

/** A new copy. Muzzle along +X, up is +Y, the grip at the origin. */
export function makeGun(gun) {
  const group = new THREE.Group();
  group.magazine = [];
  for (const { material, magazine, geometry } of shapes.get(gun)) {
    const mesh = new THREE.Mesh(geometry, material);
    mesh.castShadow = mesh.receiveShadow = true;
    if (magazine) group.magazine.push(mesh);
    group.add(mesh);
  }
  group.sockets = Object.fromEntries(Object.entries(sockets[gun]).map(([name, p]) => [name, new THREE.Vector3(...p)]));
  return group;
}
