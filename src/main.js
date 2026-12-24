import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

const $ = (s) => document.querySelector(s);
const $$ = (s) => document.querySelectorAll(s);

// ---------- design: everything the user can choose ----------
const STD = { w: 250, d: 250, h: 250 }; // the CAD model: 410 x 410 x 500 mm frame
const LIMIT = { w: [200, 400], d: [200, 400], h: [150, 450] };
const design = {
  ...STD, base: '2020', head: 'sb', lcd: 'center', skirt: true, closed: true,
  primary: '#1b1c1e', accent: '#c4161c',
  profile: 'silver', slots: false, slot: '#c4161c', // slots: coloured strips in the profiles
  scope: {}, // part key -> role, only where it differs from the model's own
  own: {}, // part key -> colour of that part alone
};
try { Object.assign(design, JSON.parse(localStorage.getItem('voron-trident-studio'))); } catch { /* unreadable: keep the defaults */ }
const save = () => localStorage.setItem('voron-trident-studio', JSON.stringify(design));
const BLACK = '#141416';
const lower = () => (design.base === '2040' ? 20 : 0);
// official configurator: frame = build + 160 / 160 / 250
const FRAME = { w: () => 160, d: () => 160, h: () => 250 + lower() };

// mesh groups of each head; inlet = where the filament tube enters
const HEADS = {
  ab: { groups: ['ab', 'abch', 'abcw'], inlet: [182.3, 412, 229.8] },
  sb: { groups: ['sb', 'revo', 'sbcw'], inlet: [186.1, 407, 230] },
};
if (!HEADS[design.head]) design.head = 'sb'; // saved by a version that had more heads
const PORT = [-55.6, 444.2, 184.2]; // hole of the filament inlet above the exhaust
const HOLDER = [28, 510, -42]; // tube holder next to the spool

// ---------- scene ----------
const renderer = new THREE.WebGLRenderer({ canvas: $('#view'), antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.toneMapping = THREE.NeutralToneMapping; // keeps picked colours close to what is shown on the swatch
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.shadowMap.autoUpdate = false;

const scene = new THREE.Scene();
scene.background = new THREE.Color('#c9ccd0');
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.02).texture;
scene.environmentIntensity = 0.75;
const camera = new THREE.PerspectiveCamera(32, 1, 20, 9000);
const controls = new OrbitControls(camera, renderer.domElement);
controls.maxDistance = 5000;
controls.minDistance = 80;

const sun = new THREE.DirectionalLight('#fff', 1.5);
sun.castShadow = true;
sun.shadow.mapSize.set(4096, 4096);
sun.shadow.bias = -0.0004;
sun.shadow.normalBias = 0.6;
sun.shadow.radius = 5;
scene.add(sun, sun.target);
const floor = new THREE.Mesh(new THREE.CircleGeometry(6000, 64), new THREE.ShadowMaterial({ opacity: 0.28 }));
floor.rotation.x = -Math.PI / 2;
floor.receiveShadow = true;
scene.add(floor);

const std = (color, metalness, roughness, extra) =>
  new THREE.MeshStandardMaterial({ color, metalness, roughness, side: THREE.DoubleSide, ...extra });
const M = {
  primary: std('#fff', 0, 0.5, { vertexColors: true }),
  accent: std('#fff', 0, 0.5, { vertexColors: true }),
  black: std('#fff', 0, 0.55, { vertexColors: true }),
  alu: std('#d3d6da', 1, 0.33),
  profile: std('#d3d6da', 1, 0.33),
  slot: std('#fff', 0, 0.5),
  chrome: std('#e6e8ea', 1, 0.09),
  steel: std('#a4a7ab', 1, 0.3),
  screw: std('#26272a', 0.85, 0.38),
  brass: std('#d9a94a', 1, 0.24),
  white: std('#eeeeea', 0, 0.4),
  red: std('#b3202a', 0.7, 0.35),
  blue: std('#4a62c8', 0, 0.4),
  pei: std('#8a6a2c', 0.45, 0.5),
  pcb: std('#17452a', 0, 0.5),
  glass: std('#dfe9ec', 0, 0.03, { transparent: true, opacity: 0.09, depthWrite: false, side: THREE.FrontSide }),
};

let queued = false;
function draw() {
  if (queued) return;
  queued = true;
  requestAnimationFrame(() => { queued = false; renderer.render(scene, camera); });
}
controls.addEventListener('change', draw);

// ---------- model ----------
const groups = {}; // name -> THREE.Group
const meshes = []; // { mesh, base: positions in the CAD, parts: [v0, triangles, rule, name?, role?] }
const panels = []; // straight skirt panels, rebuilt from their honeycomb pitch
const parts = []; // everything that can be coloured
let rules;

const group = (g) => (groups[g] ??= scene.add(new THREE.Group()).children.at(-1));
function newMesh(g, geometry, material) {
  const mesh = new THREE.Mesh(geometry, material);
  mesh.castShadow = mesh.receiveShadow = true;
  group(g).add(mesh);
  return mesh;
}

async function load() {
  const hdr = JSON.parse($('#hdr').textContent);
  const gz = Uint8Array.from(atob($('#bin').textContent), (c) => c.charCodeAt(0));
  const buf = await new Response(new Blob([gz]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  const read = ({ o, nv, ni }) => {
    const idx = new Int32Array(buf, o, ni).slice();
    for (let i = 1; i < idx.length; i++) idx[i] += idx[i - 1];
    const q = new Uint16Array(buf, o + ni * 4, nv * 3);
    const pos = new Float32Array(nv * 3);
    for (let i = 0; i < nv; i++) for (let k = 0; k < 3; k++) pos[i * 3 + k] = hdr.lo[k] + q[k * nv + i] * hdr.sc[k];
    return { idx: new Uint32Array(idx.buffer), pos };
  };
  rules = hdr.rules;
  for (const m of hdr.meshes) {
    const { idx, pos } = read(m);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos.slice(), 3));
    g.setIndex(new THREE.BufferAttribute(idx, 1));
    g.computeVertexNormals(); // CAD faces do not share vertices, so edges stay crisp
    const mesh = newMesh(m.g, g, M[m.m]);
    if (m.m === 'glass') mesh.castShadow = mesh.receiveShadow = false;
    meshes.push({ mesh, base: pos, parts: m.p });
    if (!M[m.m].vertexColors) continue;
    g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(m.nv * 3), 3));
    let t = 0;
    mesh.userData.parts = [];
    m.p.forEach(([v0, nt, , name, role = m.m], i) => {
      if (!name) { // one more piece of the part before it
        t += nt;
        Object.assign(mesh.userData.parts.at(-1), { v1: m.p[i + 1]?.[0] ?? m.nv, t1: t });
        return;
      }
      const p = { key: `${m.g}|${m.m}|${i}`, name, role0: role, mesh, v0, v1: m.p[i + 1]?.[0] ?? m.nv, t0: t, t1: (t += nt) };
      parts.push(p);
      mesh.userData.parts.push(p);
    });
  }
  for (const p of hdr.panels) {
    const seg = p.seg.map((s) => read(s).pos);
    for (const [nx, ny, nz, end, name] of p.names) {
      const mesh = newMesh('skirt', new THREE.BufferGeometry(), std('#fff', 0, 0.5));
      const part = { key: `panel|${name}`, name, role0: 'primary', mesh, t0: 0 };
      mesh.userData.parts = [part];
      parts.push(part);
      panels.push({ mesh, part, seg, n: [nx, ny, nz], end, body: p.body, length: p.length, grow: p.grow });
    }
  }
}

// ---------- size ----------
const PITCH = 25; // honeycomb pitch of the skirt
function between(knots, v) {
  const i = knots.findIndex(([at]) => at > v);
  if (i <= 0) return knots.at(i)[1]; // before the first or after the last one
  const [[a, p], [b, q]] = [knots[i - 1], knots[i]];
  return p + ((q - p) * (v - a)) / (b - a);
}
function applySize() {
  const D = { x: design.d - STD.d, y: design.h - STD.h, z: design.w - STD.w };
  const low = lower();
  // each rule becomes position * scale + offset
  const affine = rules.map((r) => {
    const o = ['x', 'y', 'z'].map((k) => {
      const q = r[k] ?? 0;
      if (!Array.isArray(q)) return [1, q * D[k]];
      if (Array.isArray(q[0])) return [0, q.map(([at, share], i) => [at, share * D[k] - (k === 'y' && r.b === 2 && !i ? low : 0)])];
      let [a, b, lo, hi] = [q[0] * D[k], q[1] * D[k], q[2], q[3]];
      if (k === 'y' && r.b === 2) a -= low;
      const s = (b - a) / (hi - lo);
      return [1 + s, a - s * lo];
    });
    if (r.b === 1) o[1][1] -= low;
    return o.flat();
  });
  for (const { mesh, base, parts: ps } of meshes) {
    const a = mesh.geometry.attributes.position;
    const out = a.array;
    ps.forEach(([v0, , r], i) => {
      const [sx, ox, sy, oy, sz, oz] = affine[r];
      const end = (ps[i + 1]?.[0] ?? a.count) * 3;
      if (Array.isArray(oz)) { // a belt or the rear panel
        for (let j = v0 * 3; j < end; j++) {
          const [s, o] = affine[r].slice((j % 3) * 2);
          out[j] = Array.isArray(o) ? base[j] + between(o, base[j]) : base[j] * s + o;
        }
        return;
      }
      for (let j = v0 * 3; j < end; j += 3) {
        out[j] = base[j] * sx + ox;
        out[j + 1] = base[j + 1] * sy + oy;
        out[j + 2] = base[j + 2] * sz + oz;
      }
    });
    a.needsUpdate = true;
    mesh.geometry.computeBoundingSphere();
    mesh.geometry.computeBoundingBox();
  }
  for (const p of panels) buildPanel(p, D, low);

  // the display swaps places with the skirt panel beside it
  groups.lcd.position.z = { left: 1, center: 0, right: -1 }[design.lcd] * (101.5 + D.z / 2);
  groups.b40.visible = low > 0;
  groups.slot.visible = design.slots;
  groups.slot40.visible = design.slots && low > 0;
  groups.skirt.visible = design.skirt;
  groups.logol.visible = design.skirt && design.lcd !== 'left';
  groups.logor.visible = design.skirt && design.lcd !== 'right';
  groups.enc.visible = design.closed;
  const head = HEADS[design.head];
  for (const k of new Set(Object.values(HEADS).flatMap((h) => h.groups))) groups[k].visible = head.groups.includes(k);

  // tube: spool -> filament inlet on the back -> head
  const at = (p, x, z) => new THREE.Vector3(p[0] + x * D.x, p[1] + D.y, p[2] + z * D.z);
  const up = (p, h) => p.clone().setY(p.y + h);
  const port = at(PORT, -0.5, 0);
  const end = at(head.inlet, 0, 0);
  const outside = new THREE.Vector3(-0.65, 0, -0.76);
  const start = at(HOLDER, -0.5, -0.5);
  const reach = start.distanceTo(port) * 0.5;
  const path = new THREE.CurvePath();
  path.add(new THREE.CubicBezierCurve3(start, up(start, -reach / 2), port.clone().addScaledVector(outside, reach), port));
  path.add(new THREE.CubicBezierCurve3(port, port.clone().addScaledVector(outside, -(150 + D.x / 3)), up(end, Math.min(70, 462 + D.y - end.y)), end));
  tube.geometry.dispose();
  tube.geometry = new THREE.TubeGeometry(path, 160, 2, 12);

  const bottom = -20 - low - 82.5; // the feet are part of the skirt, motors and display hang below the frame
  const top = 480 + D.y;
  floor.position.set(150, bottom, 230);
  box = { bottom, top, size: Math.hypot(410 + D.x, 410 + D.z, top - bottom) / Math.hypot(410, 410, 492.5) };
  const s = box.size;
  sun.target.position.set(150, (bottom + top) / 2, 210);
  sun.position.copy(sun.target.position).add(new THREE.Vector3(550, 850, 550).multiplyScalar(s));
  Object.assign(sun.shadow.camera, { left: -480 * s, right: 480 * s, top: 480 * s, bottom: -480 * s, near: 200 * s, far: 2600 * s });
  sun.shadow.camera.updateProjectionMatrix();
  renderer.shadowMap.needsUpdate = true;
  if (selected && !shown(selected)) select(null);
  else if (selected) outlinePart();
  draw();
}
let box;
let tube; // PTFE tube

function buildPanel(p, D, low) {
  const front = p.n[0] !== 0;
  const move = p.n[0] > 0 && design.lcd === (p.end < 0 ? 'left' : 'right') ? 117.5 : 0; // makes room for the display
  const span = 410 + (front ? D.z : D.x); // length of this side of the frame
  const face = 205 + (front ? D.x : D.z) / 2; // centre to outer face
  const length = p.length + p.grow * (front ? D.z : D.x);
  const more = Math.max(-1, Math.round((length - p.length) / PITCH));
  const scale = length / (p.length + more * PITCH); // what is left after whole pitches
  const [A, B, C] = p.seg;
  const chunks = [[A, 0], ...Array.from({ length: more + 1 }, (_, i) => [B, i * PITCH]), [C, more * PITCH]];
  const out = new Float32Array(chunks.reduce((n, [c]) => n + c.length, 0));
  const [nx, , nz] = p.n;
  const [rx, rz] = [nz, -nx]; // to the right when you look at this side
  let o = 0;
  for (const [c, dt] of chunks) {
    for (let i = 0; i < c.length; i += 9) {
      for (const v of p.end < 0 ? [0, 3, 6] : [0, 6, 3]) { // the right end is mirrored, so turn its triangles
        let t = c[i + v] + dt;
        if (t > p.body) t = p.body + (t - p.body) * scale;
        if (move) t = Math.max(t, p.body) + move; // without the tongue behind the corner
        const along = p.end * (span / 2 - t);
        const w = face + c[i + v + 2];
        out[o++] = 150 + nx * w + rx * along;
        out[o++] = -20 - low + c[i + v + 1];
        out[o++] = 230 + nz * w + rz * along;
      }
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(out, 3));
  g.setIndex(new THREE.BufferAttribute(Uint32Array.from({ length: out.length / 3 }, (_, i) => i), 1));
  g.computeVertexNormals();
  p.mesh.geometry.dispose();
  p.mesh.geometry = g;
  p.part.t1 = out.length / 9;
}

function showSize() {
  for (const k of ['w', 'd', 'h']) {
    $(`#b${k}`).value = design[k];
    $(`#f${k}`).value = design[k] + FRAME[k]();
    for (const [id, add] of [[`#b${k}`, 0], [`#f${k}`, FRAME[k]()]]) [$(id).min, $(id).max] = LIMIT[k].map((x) => x + add);
  }
  $('#bed').textContent = `Tabla plakası ${design.w} × ${design.d} mm`;
  $('#narrow').hidden = design.w >= STD.w;
  $('#std').disabled = ['w', 'd', 'h'].every((k) => design[k] === STD[k]);
}

// ---------- camera ----------
const VIEWS = { genel: [1170, 495, 805], on: [1600, 85, 0], arka: [-1280, 495, -785] };
function view(name) {
  const fit = Math.max(1, 1.05 / camera.aspect); // narrow windows need more distance
  if (name === 'kafa') {
    controls.target.set(189, 345 + design.h - STD.h, 230);
    camera.position.copy(controls.target).add(new THREE.Vector3(470, 40, 150).multiplyScalar(fit));
  } else {
    controls.target.set(150, (box.top + box.bottom) / 2 + 10, 230);
    camera.position.copy(controls.target).add(new THREE.Vector3(...VIEWS[name]).multiplyScalar(fit * box.size));
  }
  controls.update();
  draw();
}
function resized() { // keep the direction, follow the new size
  const old = box;
  applySize();
  const k = box.size / old.size;
  const offset = camera.position.clone().sub(controls.target).multiplyScalar(k);
  controls.target.y += (box.top + box.bottom - old.top - old.bottom) / 2;
  camera.position.copy(controls.target).add(offset);
  controls.update();
  showSize();
  save();
}
function resize() {
  const { clientWidth: w, clientHeight: h } = $('#stage');
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  draw();
}

// ---------- colour ----------
const COLORS = [
  ['Siyah', '#1b1c1e'], ['Antrasit', '#3c4045'], ['Gri', '#8b8f94'], ['Beyaz', '#f1f1ee'],
  ['Kırmızı', '#c4161c'], ['Turuncu', '#ee6a12'], ['Sarı', '#f4c20d'], ['Yeşil', '#1f8f46'],
  ['Turkuaz', '#11a3a8'], ['Mavi', '#1659c7'], ['Lacivert', '#16264f'], ['Mor', '#6a34a8'],
  ['Pembe', '#e2609a'], ['Bej', '#d8c4a0'],
];
const roleOf = (p) => design.scope[p.key] ?? p.role0;
const colorOf = (p) => design.own[p.key] ?? (roleOf(p) === 'black' ? BLACK : design[roleOf(p)]);
const shown = (p) => p.mesh.parent.visible;
const tmp = new THREE.Color();
function paint(p) {
  tmp.set(colorOf(p));
  const a = p.mesh.geometry.attributes.color;
  if (!a) { p.mesh.material.color.copy(tmp); return; } // a skirt panel has its own material
  for (let i = p.v0; i < p.v1; i++) a.setXYZ(i, tmp.r, tmp.g, tmp.b);
  a.needsUpdate = true;
}
function mark(id, hex) {
  const el = $(`#${id}`);
  el.querySelector('input[type=color]').value = hex;
  let label = hex.toUpperCase();
  for (const b of el.querySelectorAll('.sw button')) {
    const on = b.dataset.c === hex;
    b.setAttribute('aria-pressed', on);
    if (on) label = b.title;
  }
  el.querySelector('output').textContent = label;
}
function showPaint() {
  const black = design.profile === 'black'; // anodised
  M.profile.color.set(black ? '#1f2022' : '#d3d6da');
  M.profile.metalness = black ? 0.6 : 1;
  M.slot.color.set(design.slot);
  mark('slot', design.slot);
  if (!design.slots) $('#slot output').textContent = 'Kapalı';
  for (const r of ['primary', 'accent']) {
    mark(r, design[r]);
    const n = parts.filter((p) => shown(p) && roleOf(p) === r).length;
    $(`[data-scope=${r}]`).textContent = mode === r ? 'Seçimi bitir' : `Kapsamı seç (${n} parça)`;
  }
  $('#resetscope').disabled = !Object.keys(design.scope).length;
  $('#resetall').disabled = !Object.keys(design.own).length;
  $('#banner').hidden = !mode;
  document.body.classList.toggle('scoping', !!mode);
  if (mode) {
    $('#banner i').style.background = design[mode];
    $('#banner span').textContent = `${mode === 'primary' ? 'Ana renk' : 'Vurgu rengi'} kapsamı: eklemek veya çıkarmak için parçalara tıkla`;
  }
  if (selected) {
    mark('part', colorOf(selected));
    $(`[name=role][value=${roleOf(selected)}]`).checked = true;
    $('#reset').disabled = !(selected.key in design.own);
  }
}
function repaint(list = parts) {
  for (const p of list) paint(p);
  showPaint();
  save();
  draw();
}
function setRole(p, role) {
  if (role === p.role0) delete design.scope[p.key];
  else design.scope[p.key] = role;
  delete design.own[p.key];
  repaint([p]);
}
function setOwn(hex) {
  if (hex) design.own[selected.key] = hex;
  else delete design.own[selected.key];
  repaint([selected]);
}

let selected = null;
let mode = null; // 'primary' | 'accent' while a scope is being picked
const outline = new THREE.LineSegments(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({ color: '#00a2ff', toneMapped: false }));
outline.visible = false;
outline.matrixAutoUpdate = false;
scene.add(outline);
function outlinePart() {
  const src = selected.mesh.geometry;
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', src.attributes.position);
  g.setIndex(new THREE.BufferAttribute(src.index.array.slice(selected.t0 * 3, selected.t1 * 3), 1));
  outline.geometry.dispose();
  outline.geometry = new THREE.EdgesGeometry(g, 25);
  selected.mesh.updateWorldMatrix(true, false);
  outline.matrix.copy(selected.mesh.matrixWorld);
}
function select(p) {
  selected = p;
  outline.visible = !!p;
  $('#part').hidden = !p;
  $('#hint').hidden = !!p;
  if (p) {
    outlinePart();
    $('#pname').textContent = p.name;
    tab('paint');
    showPaint();
  }
  draw();
}
function setMode(m) {
  mode = m;
  select(null);
  showPaint();
}

const ray = new THREE.Raycaster();
let down = null;
const canvas = renderer.domElement;
canvas.addEventListener('pointerdown', (e) => { down = [e.clientX, e.clientY]; });
canvas.addEventListener('pointerup', (e) => {
  if (!down || e.button !== 0 || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 4) return; // a drag turns the model
  const r = canvas.getBoundingClientRect();
  ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2), camera);
  const hit = ray.intersectObjects(Object.values(groups).filter((g) => g.visible)).find((h) => h.object.material !== M.glass);
  const p = hit?.object.userData.parts?.find((q) => hit.faceIndex >= q.t0 && hit.faceIndex < q.t1) ?? null;
  if (!mode) select(p);
  else if (p) setRole(p, roleOf(p) !== mode ? mode : p.role0 !== mode ? p.role0 : mode === 'accent' ? 'primary' : 'accent');
});

// ---------- controls ----------
function tab(name) {
  for (const t of $$('[role=tab]')) {
    const on = t.id === `tab-${name}`;
    t.setAttribute('aria-selected', on);
    $(`#${t.getAttribute('aria-controls')}`).hidden = !on;
  }
}
for (const t of $$('[role=tab]')) t.onclick = () => tab(t.getAttribute('aria-controls'));
for (const k of ['w', 'd', 'h']) {
  for (const [id, add] of [[`#b${k}`, () => 0], [`#f${k}`, FRAME[k]]]) {
    $(id).onchange = (e) => {
      const v = Math.round(e.target.valueAsNumber - add());
      if (Number.isFinite(v)) design[k] = Math.min(LIMIT[k][1], Math.max(LIMIT[k][0], v));
      resized();
    };
  }
}
$('#std').onclick = () => { Object.assign(design, STD); resized(); };
for (const name of ['base', 'head', 'lcd', 'profile']) {
  for (const r of $$(`[name=${name}]`)) {
    r.checked = r.value === design[name];
    r.onchange = () => { design[name] = r.value; resized(); showPaint(); };
  }
}
for (const k of ['skirt', 'closed', 'slots']) {
  $(`#${k}`).checked = design[k];
  $(`#${k}`).onchange = (e) => { design[k] = e.target.checked; resized(); showPaint(); };
}

const setters = { part: setOwn, ...Object.fromEntries(['primary', 'accent'].map((r) => [r, (hex) => { design[r] = hex; repaint(); }])) };
setters.slot = (hex) => { design.slot = hex; if (!design.slots) $('#slots').click(); repaint(); };
for (const id of ['part', 'primary', 'accent', 'slot']) {
  for (const [name, hex] of COLORS) {
    const b = document.createElement('button');
    b.title = name; b.ariaLabel = name; b.dataset.c = hex; b.style.background = hex;
    b.onclick = () => setters[id](hex);
    $(`#${id} .sw`).append(b);
  }
  $(`#${id} input[type=color]`).oninput = (e) => setters[id](e.target.value);
}
for (const r of $$('[name=role]')) r.onchange = () => setRole(selected, r.value);
for (const b of $$('[data-scope]')) b.onclick = () => setMode(mode === b.dataset.scope ? null : b.dataset.scope);
$('#banner button').onclick = () => setMode(null);
$('#reset').onclick = () => setOwn(null);
$('#resetscope').onclick = () => { design.scope = {}; repaint(); };
$('#resetall').onclick = () => { design.own = {}; repaint(); };
$('#swap').onclick = () => { [design.primary, design.accent] = [design.accent, design.primary]; repaint(); };
for (const b of $$('[data-view]')) b.onclick = () => view(b.dataset.view);

// ---------- start ----------
await load();
tube = newMesh('tube', new THREE.BufferGeometry(), M.white);
applySize();
showSize();
repaint();
new ResizeObserver(resize).observe($('#stage'));
resize();
view('genel');
$('#load').remove();