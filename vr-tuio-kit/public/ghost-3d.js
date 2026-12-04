// 유령 잡기 3D 화면 (으스스 아파트 + 전래 귀신). 블렌더 모델: /assets/ghost/*.glb (vr-tuio-kit/blender/build_ghost_*.py)
// 게임 규칙·점수·터치 판정은 ghost-vr.html 의 2D 좌표 그대로. 여기서는 그 좌표를 세 벽 카메라의 3D 장면으로 옮겨 그린다.
// 2D 캔버스는 위에 투명하게 겹쳐 점수·고리·글자·끈적이만 그린다. 모델을 못 불러오면 window.K3 를 안 만들어 예전 2D 그대로.
import * as THREE from 'three';
import {GLTFLoader} from '/lib/jsm/loaders/GLTFLoader.js';

const glc = document.getElementById('gl');
let renderer;
try { renderer = new THREE.WebGLRenderer({canvas: glc, antialias: true, powerPreference: 'high-performance'}); }
catch (e) { console.warn('3D 화면을 못 켜서 2D 로 놀아요', e); glc.remove(); throw e; }
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.setScissorTest(true);
renderer.setClearColor(0x000000, 1);
function size() { renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 1.5)); renderer.setSize(innerWidth, innerHeight, false); }
addEventListener('resize', size); size();

/* ---------- 카메라·좌표 ---------- */
// 카메라는 원점 높이 1.28m, 세로 화각 50°. 2D 판의 픽셀 (px,py) 는 깊이 z 의 평면 위 점으로 옮긴다.
// 판 높이 h 가 깊이 D 에서 3.2m → 바닥(y=0)이 화면 0.9h 에 온다 (2D 의 땅 높이와 같음).
const FOV = 50, TAN = Math.tan(FOV / 2 * Math.PI / 180), CAMH = 1.28, D = 3.2 / (2 * TAN), GHOST_Z = D + 0.35;
const WALL = {
  left: {yaw: Math.PI / 2, fwd: new THREE.Vector3(-1, 0, 0), right: new THREE.Vector3(0, 0, -1)},
  front: {yaw: 0, fwd: new THREE.Vector3(0, 0, -1), right: new THREE.Vector3(1, 0, 0)},
  right: {yaw: -Math.PI / 2, fwd: new THREE.Vector3(1, 0, 0), right: new THREE.Vector3(0, 0, 1)}};
const cams = {};
for (const k in WALL) { const c = new THREE.PerspectiveCamera(FOV, 1, 0.1, 400); c.rotation.set(0, WALL[k].yaw, 0, 'YXZ'); c.position.set(0, CAMH, 0); cams[k] = c; }
const hp = z => 2 * z * TAN;
function place(o, b, px, py, z) {
  const R = b.rect, W = WALL[b.wall], H = hp(z);
  const x = (px - R.w / 2) / R.h * H, y = (R.h / 2 - py) / R.h * H + CAMH;
  o.position.copy(W.fwd).multiplyScalar(z).addScaledVector(W.right, x); o.position.y = y;
}
const px2m = (b, p, z) => p / b.rect.h * hp(z);

/* ---------- 장면 ---------- */
const scene = new THREE.Scene();
const hemi = new THREE.HemisphereLight(0x9fb4ff, 0x20242c, 1.1); scene.add(hemi);
const moon = new THREE.DirectionalLight(0xbfd0ff, 0.9); moon.position.set(-3, 8, 4); scene.add(moon);
const keys = [];   // 벽마다 유령판을 비추는 등
for (const k in WALL) { const L = new THREE.PointLight(0xffffff, 14, 0, 2); L.position.copy(WALL[k].fwd).multiplyScalar(1.6); L.position.y = 2.5; scene.add(L); keys.push(L); }
const MOODS = {
  hall: {bg: 0x05060a, fog: [0x05060a, 7, 26], hemi: [0x8ea4e8, 0x1e2026, 0.5], key: 0xd8ffe8, keyI: 6, moon: 0.25, flicker: true},
  parking: {bg: 0x030504, fog: [0x040706, 9, 40], hemi: [0x8fd4b4, 0x141c18, 0.5], key: 0xd0ffe0, keyI: 7, moon: 0.2, flicker: true},
  roof: {bg: 0x0b1433, fog: [0x0b1433, 60, 220], hemi: [0x7e98f0, 0x18241e, 0.7], key: 0xffd9a0, keyI: 6, moon: 0.9, flicker: false}};

const GL = new GLTFLoader(), M = {};
const load = f => new Promise((ok, no) => GL.load('/assets/ghost/' + f, g => ok(g.scene), undefined, no));
const ENV = {};
let cur = null;

function setMood(key) {
  if (cur === key) return; cur = key;
  for (const k in ENV) ENV[k].visible = k === key;
  const m = MOODS[key];
  scene.background = new THREE.Color(m.bg);
  scene.fog = new THREE.Fog(m.fog[0], m.fog[1], m.fog[2]);
  hemi.color.set(m.hemi[0]); hemi.groundColor.set(m.hemi[1]); hemi.intensity = m.hemi[2];
  moon.intensity = m.moon;
  for (const L of keys) { L.color.set(m.key); L.intensity = m.keyI; }
}

/* ---------- 모델 꺼내 쓰기 ---------- */
function proto(name) { const o = M[name]; if (!o) throw new Error('모델 없음 ' + name); return o; }
function inst(name, fade) {   // fade = 재질 복제 (사라질 때 투명도)
  const o = proto(name).clone(true);
  if (fade) o.traverse(m => { if (m.isMesh) { m.material = m.material.clone(); m.userData.own = true; } });
  return o;
}
function setAlpha(o, a) { const tr = a < 0.999; o.traverse(m => { if (m.isMesh) { m.material.opacity = a; m.visible = a > 0.01; if (m.material.transparent !== tr) { m.material.transparent = tr; m.material.needsUpdate = true; } } }); }
function setFlash(o, k) { o.traverse(m => { if (m.isMesh) { if (!m.userData.e0) m.userData.e0 = m.material.emissive.clone(); m.material.emissive.copy(m.userData.e0).lerp(new THREE.Color(1, 1, 1), k * 0.6); } }); }
function drop(o) { if (!o) return; o.parent && o.parent.remove(o); o.traverse(m => { if (m.isMesh && m.userData.own) m.material.dispose(); }); }

const GHOST_M = ['G_Dokkaebi', 'G_Egg', 'G_DokkaebiG', 'G_Fox', 'G_Wisp'];
const FRIEND_M = {'🐰': 'F_Rabbit', '🐱': 'F_Cat', '🐶': 'F_Dog', '🐥': 'F_Chick', '🐻': 'F_Bear'};
const DECO_M = ['G_Wisp', 'G_Dokkaebi', 'G_Egg', 'G_Fox', 'G_DokkaebiG', 'G_Star'];
function targetModel(t) {
  if (t.kind === 'gold') return 'G_Star';
  if (t.kind === 'friend') return FRIEND_M[t.e] || 'F_Rabbit';
  return GHOST_M[Math.floor(t.wob / 6 * GHOST_M.length) % GHOST_M.length];
}

/* ---------- 엄폐물 (무대마다 물건을 쌓아 2D 엄폐물 높이에 맞춤) ---------- */
// base 는 아래 고정, fill 은 높이가 찰 때까지 반복, top 은 맨 위
const RECIPES = {
  hall: [{base: ['P_ShoeCab'], fill: 'P_Box', top: 'P_BoxS'}, {base: ['P_Bin'], fill: 'P_BoxS', top: 'P_Box'}, {base: [], fill: 'P_Box', top: 'P_BoxS'}],
  parking: [{base: ['P_Drum'], fill: 'P_Crate'}, {base: ['P_Tire', 'P_Tire'], fill: 'P_Tire', top: 'P_Drum'}, {base: ['P_Crate'], fill: 'P_Crate'}],
  roof: [{base: ['P_StoneBase'], fill: 'P_StoneBase', top: 'P_Jar'}, {base: ['P_Rack'], fill: 'P_AC'}, {base: ['P_StoneBase'], fill: 'P_Crate', top: 'P_Jar'}]};
const DIM = {};   // 이름 → {w, h}
function coverObj(stageKey, k, need, width, rnd) {
  const rc = RECIPES[stageKey][k % RECIPES[stageKey].length];
  const list = [...rc.base];
  const H = n => DIM[n].h, sum = a => a.reduce((s, n) => s + H(n), 0);
  const topH = rc.top ? H(rc.top) : 0;
  while (sum(list) + topH + H(rc.fill) * (rc.top ? 0.5 : 0.5) < need && list.length < 12) list.push(rc.fill);
  if (rc.top) list.push(rc.top);
  if (!list.length) list.push(rc.fill);
  const g = new THREE.Group(), inner = new THREE.Group(); g.add(inner);
  let y = 0;
  list.forEach((n, i) => {
    const o = inst(n, false);
    o.position.y = y; y += H(n);
    if (i) { o.rotation.y = (rnd() - 0.5) * 0.35; o.position.x = (rnd() - 0.5) * 0.06; }
    inner.add(o);
  });
  const sx = width / DIM[list[0]].w;
  inner.scale.set(sx, Math.max(0.6, Math.min(1.7, need / y)), sx);
  inner.rotation.y = (rnd() - 0.5) * 0.2;
  return g;
}
function rng(seed) { let s = seed >>> 0 || 1; return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; }; }

/* ---------- 벽 하나 ---------- */
class View {
  constructor(b) {
    this.b = b; this.g = new THREE.Group(); scene.add(this.g);
    this.cov = new THREE.Group(); this.g.add(this.cov);
    this.covSrc = null; this.tm = new Map(); this.boss = null; this.wps = new Map(); this.deco = [];
  }
  dispose() { for (const o of this.tm.values()) drop(o); for (const o of this.wps.values()) drop(o); drop(this.boss); this.deco.forEach(drop); scene.remove(this.g); }
  sync(t, mov) {
    const b = this.b, W = WALL[b.wall], key = stageKey(b);
    this.g.rotation.set(0, 0, 0);
    // 엄폐물: 판이 새로 만든 covers 배열을 보면 다시 쌓는다
    if (b.covers !== this.covSrc) {
      this.covSrc = b.covers; while (this.cov.children.length) this.cov.remove(this.cov.children[0]);
      const r = rng((b.seed || 1) * 31 + (b.stage + 2) * 7 + WALL_IDX[b.wall]);
      b.covers.forEach((c, k) => {
        const need = px2m(b, b.rect.h * 0.9 - c.top, D), o = coverObj(key, (k + b.stage + WALL_IDX[b.wall]) % 3, need, px2m(b, c.w, D) * 0.98, r);
        o.userData.c = c; o.rotation.y = W.yaw; this.cov.add(o);
      });
    }
    const coverOff = Game.phase === 'move' ? (1 - ease(Math.min(1, Game.moveP * 1.4))) * b.rect.w : 0;
    for (const o of this.cov.children) { place(o, b, o.userData.c.x + coverOff, b.rect.h * 0.9, D); o.position.y = 0; }
    // 유령·친구·별
    const live = new Set();
    for (const tg of b.targets) {
      live.add(tg);
      let o = this.tm.get(tg);
      if (!o) { o = new THREE.Group(); const m = inst(targetModel(tg), true); o.add(m); o.userData.m = m; this.g.add(o); this.tm.set(tg, o); }
      const a = clamp(tg.a, 0, 1), ty = tg.y0 + (tg.y1 - tg.y0) * ease(a), hit = tg.st === 'hit';
      place(o, b, tg.x + coverOff + Math.sin(tg.t * 3 + tg.wob) * tg.r * 0.08, ty, GHOST_Z);
      const s = px2m(b, tg.r, GHOST_Z) * 0.95 * (hit ? 1 + (1 - tg.a) * 0.5 : 1);
      o.scale.setScalar(s);
      o.rotation.set(0, W.yaw + Math.sin(tg.t * 1.7 + tg.wob) * 0.35, 0, 'YXZ');
      o.userData.m.rotation.z = Math.sin(tg.t * 4 + tg.wob) * 0.12;
      if (tg.kind === 'gold') o.userData.m.rotation.y = tg.t * 2.5;
      setAlpha(o.userData.m, hit ? Math.max(0, tg.a) : 1);
    }
    for (const [tg, o] of this.tm) if (!live.has(tg)) { drop(o); this.tm.delete(tg); }
    // 대왕 도깨비
    const B = b.boss;
    if (B && !this.boss) { this.boss = inst('B_King', true); this.g.add(this.boss); }
    if (!B && this.boss) { drop(this.boss); this.boss = null; }
    if (B) {
      const o = this.boss, rad = 0.22;
      const k = B.dead ? Math.max(0, 1 - B.deadT * 0.8) + B.deadT * 0.3 : 1;
      place(o, b, B.x, B.y, D);
      o.scale.setScalar(px2m(b, b.rect.h * rad, D) * k);
      o.rotation.set(0, W.yaw + Math.sin(B.t * 0.9) * 0.25, Math.sin(B.t * 1.7) * 0.08, 'YXZ');
      setAlpha(o, B.dead ? Math.max(0, 1 - B.deadT * 0.7) : 1);
      setFlash(o, B.hit);
      const lw = new Set();
      for (const p of B.wps) {
        lw.add(p);
        let s = this.wps.get(p);
        if (!s) { s = inst('W_Star', true); this.g.add(s); this.wps.set(p, s); }
        const z = D - 0.6;
        place(s, b, B.x + p.dx, B.y + p.dy, z);
        s.scale.setScalar(px2m(b, p.r, z) * 0.8 * (1 + Math.sin(p.t * 8) * 0.06));
        s.rotation.set(0, W.yaw + Math.sin(p.t * 3) * 0.5, p.t * 0.8, 'YXZ');
      }
      for (const [p, s] of this.wps) if (!lw.has(p)) { drop(s); this.wps.delete(p); }
    } else if (this.wps.size) { for (const s of this.wps.values()) drop(s); this.wps.clear(); }
    // 처음 화면·혼자 놀이의 옆 벽: 떠다니는 귀신들
    if (b.kind === 'deco') {
      while (this.deco.length < b.deco.length) { const i = this.deco.length, o = inst(DECO_M[i % DECO_M.length], false); this.g.add(o); this.deco.push(o); }
      b.deco.forEach((d, i) => {
        const o = this.deco[i], z = D + 0.8;
        place(o, b, d.x * b.rect.w, b.rect.h * d.y + Math.sin(d.t * 2 + d.ph) * b.rect.h * 0.04, z);
        o.scale.setScalar(px2m(b, b.rect.h * d.s, z) * 0.42);
        o.rotation.set(0, W.yaw + Math.sin(d.t * 0.8 + d.ph) * 0.6, Math.sin(d.t * 2 + d.ph) * 0.1, 'YXZ');
      });
    }
  }
}
const WALL_IDX = {left: 0, front: 1, right: 2};
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = t => 1 - Math.pow(1 - t, 3);
function stageKey(b) { return b && b.kind === 'play' && b.stage >= 0 ? STAGES[b.stage].key : (Game.on ? STAGES[Math.max(0, Game.stageIdx)].key : 'hall'); }

/* ---------- 그리기 ---------- */
const views = new Map();
let T = 0;
function render(dt) {
  T += dt;
  const boards = Game.boards;
  for (const [b, v] of views) if (!boards.includes(b)) { v.dispose(); views.delete(b); }
  const play = boards.find(b => b.kind === 'play');
  setMood(stageKey(play));
  const m = MOODS[cur];
  if (m.flicker) { const f = Math.sin(T * 23) > 0.96 || (Math.sin(T * 0.7) > 0.985) ? 0.35 : 1; for (const L of keys) L.intensity = m.keyI * f; }
  const mov = Game.phase === 'move' && Game.moveP < 1 ? Game.moveP : 1;
  const H = innerHeight;
  for (const b of boards) {
    let v = views.get(b); if (!v) { v = new View(b); views.set(b, v); }
    v.sync(T, mov);
  }
  renderer.setScissor(0, 0, innerWidth, innerHeight); renderer.setViewport(0, 0, innerWidth, innerHeight); renderer.clear();
  for (const b of boards) {
    const r = b.rect; if (!r) continue;
    if (b.wall === 'front' && Game.phase === 'home') continue;
    const cam = cams[b.wall], W = WALL[b.wall];
    // 각 벽은 자기 판만 보이게 (다른 벽 판이 화각 끝에 걸리지 않도록)
    for (const [bb, v] of views) v.g.visible = bb === b;
    cam.aspect = r.w / r.h; cam.updateProjectionMatrix();
    const back = (1 - ease(mov)) * 2.5, sh = b.shake ? (Math.random() - 0.5) * 0.03 * b.shake : 0;
    cam.position.set(0, CAMH + sh, 0).addScaledVector(W.fwd, -back).addScaledVector(W.right, sh);
    renderer.setViewport(r.x, H - r.y - r.h, r.w, r.h); renderer.setScissor(r.x, H - r.y - r.h, r.w, r.h);
    renderer.render(scene, cam);
  }
}

/* ---------- 불러오기 ---------- */
Promise.all(['chars.glb', 'props.glb', 'env_hall.glb', 'env_parking.glb', 'env_roof.glb'].map(load)).then(([chars, props, hall, parking, roof]) => {
  for (const root of [chars, props]) for (const o of [...root.children]) { M[o.name] = o; o.position.set(0, 0, 0); }
  const bx = new THREE.Box3(), sz = new THREE.Vector3();
  for (const n in M) if (n.startsWith('P_')) { bx.setFromObject(M[n]).getSize(sz); DIM[n] = {w: sz.x, h: sz.y}; }
  // 캐릭터 재질: 어두운 무대에서도 보이게 살짝 자체 빛
  for (const n in M) if (!n.startsWith('P_')) M[n].traverse(m => { if (m.isMesh && m.material.emissive && m.material.emissive.getHex() === 0) { m.material.emissive = m.material.color.clone().multiplyScalar(0.12); } });
  Object.assign(ENV, {hall, parking, roof});
  for (const k in ENV) { ENV[k].visible = false; scene.add(ENV[k]); }
  setMood('hall');
  renderer.compile(scene, cams.front);
  window.K3 = {ready: true, render, scene, cams, M};
  if (new URLSearchParams(location.search).has('debug')) window.__gh = {THREE, scene, cams, views, M, DIM, place, D};
}).catch(e => { console.warn('3D 모델을 못 불러와서 2D 로 놀아요', e); glc.remove(); });
