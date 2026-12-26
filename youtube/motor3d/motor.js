// Motor 3D de escenas para los vídeos (Three.js). Dibuja el instante T que le pida el grabador:
// window.pintar(T) es determinista (mismo T = mismo fotograma), así se graba fotograma a fotograma.
//
// Estilos: "ps2" (consola de 2000: poca resolución, polígonos planos, niebla, cuadro de diálogo),
//          "plano" (vector plano: cámara ortográfica y colores lisos, tarjetas de serie),
//          "explicativo" (3D limpio con sombras suaves, etiquetas y rótulos),
//          "juguete" (muñecos 3D cabezones de colores pastel, chats y opciones A/B: serie «¿Qué harías?»).
import * as THREE from 'three';
import { RoundedBoxGeometry } from './RoundedBoxGeometry.js';

const C = JSON.parse(document.getElementById('config').textContent);
const W = C.W, H = C.H, E = C.estilo;
const EST = {
  ps2: { escala: 0.36, aa: false, sombras: false, luz: 'lambert', seg: 6 },
  plano: { escala: 1, aa: true, sombras: false, luz: 'basic', seg: 32 },
  explicativo: { escala: 1, aa: true, sombras: true, luz: 'standard', seg: 28 },
  juguete: { escala: 1, aa: true, sombras: true, luz: 'standard', seg: 40 },
}[E];
const RAD = Math.PI / 180;
const lerp = (a, b, u) => a + (b - a) * u;
const clamp01 = (u) => Math.max(0, Math.min(1, u));
const suave = (u) => u * u * (3 - 2 * u);
const rebote = (u) => { const c = 1.70158, v = u - 1; return 1 + (c + 1) * v * v * v + c * v * v; };

// ------------------------------------------------------------------ render
const renderer = new THREE.WebGLRenderer({ antialias: EST.aa, preserveDrawingBuffer: true, alpha: false });
renderer.setPixelRatio(1);
renderer.setSize(Math.round(W * EST.escala), Math.round(H * EST.escala), false);
const lienzo = renderer.domElement;
lienzo.id = 'lienzo';
lienzo.style.width = W + 'px'; lienzo.style.height = H + 'px';
document.getElementById('escena').appendChild(lienzo);
if (EST.sombras) { renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; }
if (E === 'juguete') { renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.2; }
if (E === 'explicativo') { renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05; }

// ------------------------------------------------------------------ materiales y piezas
function mat(color, o = {}) {
  const c = new THREE.Color(color || '#cccccc');
  const comun = { color: c, transparent: o.op != null && o.op < 1, opacity: o.op ?? 1, side: o.dobles ? THREE.DoubleSide : THREE.FrontSide };
  if (EST.luz === 'basic') return new THREE.MeshBasicMaterial(comun);
  const em = o.brillo ? { emissive: c.clone(), emissiveIntensity: o.brillo } : {};
  if (EST.luz === 'lambert') return new THREE.MeshLambertMaterial({ ...comun, flatShading: true, ...em });
  return new THREE.MeshStandardMaterial({ ...comun, roughness: o.rugoso ?? 0.55, metalness: o.metal ?? 0.05, ...em });
}
function malla(geo, color, o = {}) {
  const m = new THREE.Mesh(geo, mat(color, o));
  m.castShadow = EST.sombras && !o.sinSombra; m.receiveShadow = EST.sombras;
  return m;
}
const S = () => EST.seg;
const caja = (w, h, d, c, o) => malla(E === 'ps2' || !o?.redondo ? new THREE.BoxGeometry(w, h, d) : new RoundedBoxGeometry(w, h, d, 3, Math.min(w, h, d) * 0.18), c, o);
const esfera = (r, c, o) => malla(new THREE.SphereGeometry(r, S(), Math.max(4, S() * 0.7 | 0)), c, o);
const cilindro = (r1, r2, h, c, o) => malla(new THREE.CylinderGeometry(r1, r2, h, S()), c, o);
const capsula = (r, l, c, o) => malla(E === 'ps2' ? new THREE.BoxGeometry(r * 2, l + r * 2, r * 2) : new THREE.CapsuleGeometry(r, Math.max(0.001, l), 6, S()), c, o);
const sombrear = (color, k) => '#' + new THREE.Color(color).multiplyScalar(k).getHexString();

function lienzoTextura(w, h, dibujar) {
  const cv = document.createElement('canvas'); cv.width = w; cv.height = h;
  dibujar(cv.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace;
  if (E === 'ps2') { t.magFilter = THREE.NearestFilter; t.minFilter = THREE.NearestFilter; }
  return t;
}

// ------------------------------------------------------------------ persona articulada
const POSES = {
  de_pie: {}, explicar: { hD: [35, 15], cD: 70 }, senalar: { hD: [88, 8], cD: 0 }, senalar_arriba: { hD: [150, 10], cD: 0, cab: [-15, 0] },
  saludar: { hD: [0, 150], cD: 30, osc: { cD: [25, 6] } }, brazos_arriba: { hI: [0, 160], hD: [0, 160], osc: { hI: [8, 5], hD: [8, 5] } },
  pensar: { hD: [40, 10], cD: 125, cab: [-8, 10], hI: [15, 10], cI: 85 }, sorpresa: { hI: [25, 55], hD: [25, 55], cI: 35, cD: 35, tor: -8, cab: [-10, 0] },
  triste: { tor: 14, cab: [28, 0], hI: [2, 4], hD: [2, 4] }, miedo: { hI: [60, 20], hD: [60, 20], cI: 110, cD: 110, tor: 10, cab: [10, 0], osc: { tor: [2, 9] } },
  sentado: { pI: 88, rI: 88, pD: 88, rD: 88, alt: -0.44, hI: [12, 8], hD: [12, 8], cI: 40, cD: 40 },
  agachado: { pI: 75, rI: 125, pD: 75, rD: 125, alt: -0.38, tor: 28, hI: [40, 8], hD: [40, 8], cI: 30, cD: 30 },
  cargar: { hI: [55, 5], hD: [55, 5], cI: 45, cD: 45 }, linterna: { hD: [80, 0], cD: 5, hI: [10, 8] },
  brazos_cruzados: { hI: [35, 0], cI: 115, hD: [35, 0], cD: 115 }, confiado: { hI: [5, 35], cI: 90, hD: [5, 35], cD: 90 },
  celebrar: { hI: [0, 150], hD: [0, 150], osc: { alt: [0.06, 8] } }, telefono: { hD: [20, 30], cD: 140, cab: [5, 10] },
  tumbado: { tumbado: true }, remar: { tor: 20, hI: [70, 10], hD: [70, 10], cI: 20, cD: 20, osc: { hI: [25, 2.4], hD: [25, 2.4], tor: [6, 2.4] } },
  frotar: { hI: [55, 0], cI: 60, hD: [55, 0], cD: 60, tor: 20, osc: { hI: [15, 9], hD: [-15, 9] } },
  enfadado: { hI: [5, 35], cI: 95, hD: [5, 35], cD: 95, tor: -4 }, // brazos en jarra
  movil: { hI: [40, 12], cI: 75, hD: [40, 12], cD: 75, cab: [18, 0] }, // mirando el móvil con las dos manos
  sentado_movil: { pI: 88, rI: 88, pD: 88, rD: 88, alt: -0.44, hI: [40, 12], hD: [40, 12], cI: 75, cD: 75, cab: [18, 0] },
  manos_arriba: { hI: [40, 50], hD: [40, 50], cI: 90, cD: 90, osc: { hI: [10, 6], hD: [-10, 6] } }, // «¿qué quieres que te diga?»
  abrazo: { hI: [80, 25], hD: [80, 25], cI: 30, cD: 30 },
};
// cara de los muñecos (estilo juguete): por defecto según la pose
const CARA_POSE = { sorpresa: 'sorpresa', miedo: 'sorpresa', triste: 'triste', enfadado: 'enfadado', brazos_cruzados: 'serio', pensar: 'serio', celebrar: 'feliz', saludar: 'feliz', abrazo: 'feliz' };
function poseValores(nombre, t) {
  const p = POSES[nombre] || POSES.de_pie;
  const v = { tor: p.tor || 0, cab: [...(p.cab || [0, 0])], hI: [...(p.hI || [0, 8])], hD: [...(p.hD || [0, 8])], cI: p.cI ?? 8, cD: p.cD ?? 8,
    pI: p.pI || 0, rI: p.rI || 0, pD: p.pD || 0, rD: p.rD || 0, alt: p.alt || 0, tumbado: p.tumbado ? 1 : 0 };
  if (p.osc) for (const k in p.osc) {
    const [amp, f] = p.osc[k], s = Math.sin(t * f) * amp;
    if (Array.isArray(v[k])) v[k][0] += s; else v[k] += s;
  }
  return v;
}
function andarValores(fase, correr) {
  const a = correr ? 42 : 26, s = Math.sin(fase), c = Math.cos(fase);
  return { tor: correr ? 14 : 3, cab: [0, 0], hI: [-s * a * 0.8, 8], hD: [s * a * 0.8, 8], cI: correr ? 80 : 15, cD: correr ? 80 : 15,
    pI: s * a, rI: Math.max(0, -c) * (correr ? 70 : 35) + 5, pD: -s * a, rD: Math.max(0, c) * (correr ? 70 : 35) + 5,
    alt: Math.abs(c) * (correr ? 0.06 : 0.025), tumbado: 0 };
}
function mezclar(a, b, u) {
  const r = {};
  for (const k in a) r[k] = Array.isArray(a[k]) ? a[k].map((x, i) => lerp(x, b[k][i], u)) : lerp(a[k], b[k], u);
  return r;
}

// Muñeco cabezón (estilo «juguete»): mismas articulaciones que la persona normal, así sirven todas las poses.
function personaJuguete(o) {
  const piel = o.piel || '#f2c7a5', camisa = o.camisa || o.color || '#ff7eb6', pantalon = o.pantalon || '#3b4a8c',
    pelo = o.pelo || '#6b3d22', zapato = o.zapatos || '#ffffff';
  const g = new THREE.Group(), j = {};
  const m = (geo, c, op) => malla(geo, c, { rugoso: 0.45, ...op });
  j.cadera = new THREE.Group(); j.cadera.position.y = 0.9; g.add(j.cadera);
  j.torso = new THREE.Group(); j.cadera.add(j.torso);
  const t = m(new THREE.CapsuleGeometry(0.25, 0.22, 8, 40), camisa); t.position.y = 0.3; t.scale.z = 0.8; j.torso.add(t);
  const vientre = m(new THREE.CapsuleGeometry(0.22, 0.04, 8, 40), pantalon); vientre.position.y = 0.02; vientre.scale.z = 0.85; j.cadera.add(vientre);
  j.cabeza = new THREE.Group(); j.cabeza.position.y = 0.6; j.torso.add(j.cabeza);
  const R = 0.4;
  const cab = esfera(R, piel); cab.position.y = R * 0.95; cab.scale.set(1, 0.96, 0.92); j.cabeza.add(cab);
  const cy = R * 0.95;
  // pelo: casquete + flequillo (+ melena)
  if (o.pelo !== 'no') {
    const cas = m(new THREE.SphereGeometry(R * 1.06, 40, 28, 0, Math.PI * 2, 0, Math.PI * 0.5), pelo); cas.position.y = cy + 0.02; cas.rotation.x = -0.32; cas.scale.set(1, 0.95, 0.96); j.cabeza.add(cas);
    const fle = m(new THREE.SphereGeometry(R * 1.02, 40, 16, -Math.PI * 0.42, Math.PI * 0.84, Math.PI * 0.28, Math.PI * 0.14), pelo); fle.position.y = cy + 0.03; fle.rotation.y = 0; j.cabeza.add(fle);
    if (o.peloLargo) {
      const mel = m(new THREE.CapsuleGeometry(R * 0.92, R * 0.7, 8, 40), pelo); mel.position.set(0, cy - 0.12, -0.12); mel.scale.set(1.08, 1, 0.7); j.cabeza.add(mel);
    }
    if (o.coleta) { const co = esfera(0.14, pelo); co.position.set(0, cy + 0.2, -R * 0.95); j.cabeza.add(co); }
  }
  // ojos grandes con brillo
  const ojos = new THREE.Group(); ojos.position.set(0, cy + 0.02, R * 0.83); j.cabeza.add(ojos);
  const pupilas = [];
  for (const sx of [-1, 1]) {
    const bl = esfera(0.1, '#ffffff'); bl.scale.set(0.95, 1.12, 0.5); bl.position.set(sx * 0.14, 0, 0); ojos.add(bl);
    const pu = esfera(0.066, '#1c1530'); pu.scale.set(1, 1.15, 0.45); pu.position.set(sx * 0.14, -0.005, 0.045); ojos.add(pu); pupilas.push(pu);
    const br = esfera(0.022, '#ffffff', { brillo: 0.6 }); br.position.set(sx * 0.14 + 0.025, 0.035, 0.075); ojos.add(br);
    const ce = m(new THREE.CapsuleGeometry(0.016, 0.07, 4, 12), pelo === 'no' ? '#3a2516' : sombrear(pelo, 0.8)); ce.rotation.z = Math.PI / 2; ce.position.set(sx * 0.14, 0.15, 0.02); ojos.add(ce);
    j['ceja' + (sx < 0 ? 'D' : 'I')] = ce;
    const mo = malla(new THREE.CircleGeometry(0.06, 24), '#ff9db0', { op: 0.55, sinSombra: true }); mo.position.set(sx * 0.24, -0.13, 0.03); mo.rotation.y = sx * 0.45; ojos.add(mo);
  }
  // bocas (se enseña una según la cara)
  const bocas = {}, by = cy - 0.17, bz = R * 0.86;
  const arco = (inv) => { const b = malla(new THREE.TorusGeometry(0.06, 0.014, 8, 24, Math.PI), '#5a1f2a'); b.rotation.z = inv ? 0 : Math.PI; b.position.set(0, by + (inv ? -0.03 : 0.02), bz); return b; };
  bocas.feliz = arco(false); bocas.triste = arco(true);
  bocas.serio = m(new THREE.CapsuleGeometry(0.012, 0.07, 4, 12), '#5a1f2a'); bocas.serio.rotation.z = Math.PI / 2; bocas.serio.position.set(0, by, bz);
  bocas.sorpresa = esfera(0.04, '#5a1f2a'); bocas.sorpresa.scale.set(1, 1.3, 0.4); bocas.sorpresa.position.set(0, by - 0.01, bz);
  bocas.enfadado = bocas.serio.clone(); bocas.enfadado.rotation.z = Math.PI / 2 + 0.25;
  for (const k in bocas) { bocas[k].visible = false; j.cabeza.add(bocas[k]); }
  j.bocas = bocas; j.pupilas = pupilas;
  if (o.gorra) { const gr = m(new THREE.SphereGeometry(R * 1.08, 32, 16, 0, Math.PI * 2, 0, Math.PI * 0.42), o.gorra); gr.position.y = cy + 0.03; j.cabeza.add(gr); const v = cilindro(0.2, 0.2, 0.02, o.gorra); v.scale.z = 0.7; v.position.set(0, cy + 0.2, R * 0.75); j.cabeza.add(v); }
  if (o.gafas) for (const sx of [-1, 1]) { const ga = malla(new THREE.TorusGeometry(0.11, 0.012, 8, 32), '#1d1d1f'); ga.position.set(sx * 0.14, cy + 0.02, R * 0.92); j.cabeza.add(ga); }
  // brazos y piernas cortitos
  for (const [n, sx] of [['I', 1], ['D', -1]]) {
    const h = new THREE.Group(); h.position.set(sx * 0.3, 0.46, 0); j.torso.add(h); j['h' + n] = h;
    const bs = m(new THREE.CapsuleGeometry(0.075, 0.12, 6, 24), camisa); bs.position.y = -0.1; h.add(bs);
    const co = new THREE.Group(); co.position.y = -0.22; h.add(co); j['c' + n] = co;
    const bi = m(new THREE.CapsuleGeometry(0.065, 0.1, 6, 24), piel); bi.position.y = -0.08; co.add(bi);
    const mano = esfera(0.08, piel); mano.position.y = -0.19; co.add(mano); j['m' + n] = mano;
    const p = new THREE.Group(); p.position.set(sx * 0.12, -0.02, 0); j.cadera.add(p); j['p' + n] = p;
    const mu = m(new THREE.CapsuleGeometry(0.11, 0.24, 6, 24), pantalon); mu.position.y = -0.2; p.add(mu);
    const ro = new THREE.Group(); ro.position.y = -0.44; p.add(ro); j['r' + n] = ro;
    const pi = m(new THREE.CapsuleGeometry(0.1, 0.2, 6, 24), pantalon); pi.position.y = -0.18; ro.add(pi);
    const pie = esfera(0.14, zapato); pie.scale.set(0.95, 0.6, 1.4); pie.position.set(0, -0.4, 0.06); ro.add(pie);
  }
  if (o.movil) { // móvil en la mano derecha
    const mv = caja(0.16, 0.28, 0.03, o.movil === true ? '#2b2b33' : o.movil, { redondo: true }); mv.position.set(0.02, -0.24, 0.08); mv.rotation.x = -0.5; j.cD.add(mv);
    const pa = caja(0.13, 0.24, 0.005, '#8fd3ff', { brillo: 0.6 }); pa.position.set(0.02, -0.235, 0.098); pa.rotation.x = -0.5; j.cD.add(pa);
  }
  g.userData.rig = j;
  return g;
}

function persona(o) {
  if (E === 'juguete') return personaJuguete(o);
  const piel = o.piel || '#e8b48a', camisa = o.camisa || o.color || '#3d7bd9', pantalon = o.pantalon || '#2d3446',
    pelo = o.pelo || '#3a2516', zapato = o.zapatos || '#222222';
  const g = new THREE.Group(), j = {};
  const lado = (c, izq) => (E === 'plano' && izq ? sombrear(c, 0.82) : c); // en plano, lo de atrás un poco más oscuro
  j.cadera = new THREE.Group(); j.cadera.position.y = 0.9; g.add(j.cadera);
  j.torso = new THREE.Group(); j.cadera.add(j.torso);
  const t = E === 'ps2' ? caja(0.44, 0.62, 0.24, camisa) : capsula(0.2, 0.26, camisa); t.position.y = 0.33; t.scale.z = 0.62; j.torso.add(t);
  const vientre = E === 'ps2' ? caja(0.36, 0.14, 0.22, pantalon) : capsula(0.17, 0.08, pantalon); vientre.position.y = 0.02; vientre.scale.z = 0.7; j.cadera.add(vientre);
  if (o.mochila) { const m = caja(0.3, 0.36, 0.14, o.mochila, { redondo: true }); m.position.set(0, 0.36, -0.2); j.torso.add(m); }
  j.cabeza = new THREE.Group(); j.cabeza.position.y = 0.66; j.torso.add(j.cabeza);
  const cuello = cilindro(0.06, 0.07, 0.08, piel); cuello.position.y = -0.02; j.cabeza.add(cuello);
  const cab = E === 'ps2' ? caja(0.27, 0.3, 0.27, piel) : esfera(0.155, piel); cab.position.y = 0.17; j.cabeza.add(cab);
  if (o.pelo !== 'no') {
    const pl = E === 'ps2' ? caja(0.29, 0.1, 0.29, pelo) : malla(new THREE.SphereGeometry(0.165, S(), S(), 0, Math.PI * 2, 0, Math.PI * 0.55), pelo);
    pl.position.y = E === 'ps2' ? 0.3 : 0.19; j.cabeza.add(pl);
    if (o.peloLargo) { const pl2 = caja(0.3, 0.32, 0.12, pelo); pl2.position.set(0, 0.12, -0.11); j.cabeza.add(pl2); }
  }
  if (E !== 'ps2' || true) {
    const ojoC = E === 'plano' ? '#1d1d1f' : '#151515';
    for (const sx of [-1, 1]) { const ojo = esfera(E === 'ps2' ? 0.025 : E === 'plano' ? 0.03 : 0.022, ojoC); ojo.position.set(sx * 0.055, 0.19, E === 'ps2' ? 0.14 : 0.145); j.cabeza.add(ojo); }
  }
  if (o.gorra) { const gr = cilindro(0.17, 0.17, 0.08, o.gorra); gr.position.y = 0.29; j.cabeza.add(gr); const v = caja(0.2, 0.02, 0.16, o.gorra); v.position.set(0, 0.26, 0.15); j.cabeza.add(v); }
  for (const [n, sx] of [['I', 1], ['D', -1]]) {
    const h = new THREE.Group(); h.position.set(sx * 0.27, 0.56, 0); j.torso.add(h); j['h' + n] = h;
    const bs = capsula(0.065, 0.2, lado(camisa, n === 'I')); bs.position.y = -0.15; h.add(bs);
    const co = new THREE.Group(); co.position.y = -0.3; h.add(co); j['c' + n] = co;
    const bi = capsula(0.055, 0.18, lado(piel, n === 'I')); bi.position.y = -0.14; co.add(bi);
    const mano = esfera(0.06, lado(piel, n === 'I')); mano.position.y = -0.3; co.add(mano); j['m' + n] = mano;
    const p = new THREE.Group(); p.position.set(sx * 0.1, -0.02, 0); j.cadera.add(p); j['p' + n] = p;
    const mu = capsula(0.085, 0.27, lado(pantalon, n === 'I')); mu.position.y = -0.22; p.add(mu);
    const ro = new THREE.Group(); ro.position.y = -0.44; p.add(ro); j['r' + n] = ro;
    const pi = capsula(0.07, 0.29, lado(pantalon, n === 'I')); pi.position.y = -0.22; ro.add(pi);
    const pie = caja(0.12, 0.08, 0.22, lado(zapato, n === 'I'), { redondo: true }); pie.position.set(0, -0.44, 0.05); ro.add(pie);
  }
  if (o.linterna) {
    const lt = cilindro(0.035, 0.05, 0.2, '#333333'); lt.rotation.x = Math.PI / 2; lt.position.set(0, -0.32, 0.08); j.cD.add(lt);
    const foco = new THREE.SpotLight(o.luzColor || '#fff4cc', o.linterna === true ? 40 : o.linterna, 26, 0.38, 0.5, 1.2);
    foco.position.set(0, -0.32, 0.15); const blanco = new THREE.Object3D(); blanco.position.set(0, -0.6, 4); j.cD.add(foco, blanco); foco.target = blanco;
  }
  g.userData.rig = j;
  return g;
}
function aplicarPose(g, v) {
  const j = g.userData.rig;
  j.cadera.position.y = 0.9 + v.alt;
  j.torso.rotation.x = v.tor * RAD;
  j.cabeza.rotation.set(v.cab[0] * RAD, v.cab[1] * RAD, 0);
  j.hI.rotation.set(-v.hI[0] * RAD, 0, v.hI[1] * RAD); j.hD.rotation.set(-v.hD[0] * RAD, 0, -v.hD[1] * RAD);
  j.cI.rotation.x = -v.cI * RAD; j.cD.rotation.x = -v.cD * RAD;
  j.pI.rotation.x = -v.pI * RAD; j.pD.rotation.x = -v.pD * RAD; j.rI.rotation.x = v.rI * RAD; j.rD.rotation.x = v.rD * RAD;
  g.userData.tumbado = v.tumbado;
}

// ------------------------------------------------------------------ modelos compuestos
function arbol(o) {
  const g = new THREE.Group(), h = o.alto || 3;
  const tr = cilindro(0.12, 0.18, h * 0.45, o.tronco || '#6b4a2f'); tr.position.y = h * 0.22; g.add(tr);
  const n = E === 'ps2' ? 2 : 3;
  for (let i = 0; i < n; i++) { const co = malla(new THREE.ConeGeometry(h * (0.38 - i * 0.08), h * 0.45, S()), sombrear(o.color || '#3f8f4f', 1 - i * 0.06)); co.position.y = h * (0.5 + i * 0.2); g.add(co); }
  return g;
}
function palmera(o) {
  const g = new THREE.Group(), h = o.alto || 4;
  for (let i = 0; i < 6; i++) { const s = cilindro(0.13 - i * 0.012, 0.15 - i * 0.012, h / 6 + 0.02, sombrear('#9a7448', i % 2 ? 0.9 : 1)); s.position.set(Math.sin(i * 0.4) * 0.12 * i, h / 12 + i * h / 6, 0); s.rotation.z = -0.06 * i; g.add(s); }
  const copa = new THREE.Group(); copa.position.set(Math.sin(2) * 0.6, h, 0); g.add(copa);
  for (let k = 0; k < 7; k++) {
    const hoja = esfera(1, sombrear(o.color || '#3fa35a', k % 2 ? 0.86 : 1)); hoja.scale.set(0.95, 0.07, 0.24); hoja.position.x = 0.85;
    const piv = new THREE.Group(); piv.rotation.y = k * Math.PI * 2 / 7; piv.rotation.z = -0.45; piv.add(hoja); copa.add(piv);
  }
  for (let k = 0; k < 3; k++) { const coco = esfera(0.13, '#6b4a2f'); coco.position.set(Math.cos(k * 2) * 0.18, -0.15, Math.sin(k * 2) * 0.18); copa.add(coco); }
  return g;
}
function ventanas(w, h, color, luz, filas, cols) {
  return lienzoTextura(128, 256, (x, cw, ch) => {
    x.fillStyle = color; x.fillRect(0, 0, cw, ch);
    const fw = cw / cols, fh = ch / filas;
    for (let f = 0; f < filas; f++) for (let c = 0; c < cols; c++) {
      x.fillStyle = (f * 7 + c * 3) % 5 === 0 ? luz : sombrear(color, 0.55);
      x.fillRect(c * fw + fw * 0.22, f * fh + fh * 0.2, fw * 0.56, fh * 0.55);
    }
  });
}
function edificio(o) {
  const w = o.ancho || 3, h = o.alto || 8, d = o.fondo || 3;
  const tex = ventanas(w, h, o.color || '#8a8f9c', o.luzVentana || (E === 'ps2' ? '#e8d48a' : '#ffd77a'), Math.max(2, Math.round(h / 1.3)), Math.max(2, Math.round(w / 1)));
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), E === 'plano' ? new THREE.MeshBasicMaterial({ map: tex }) :
    (E === 'ps2' ? new THREE.MeshLambertMaterial({ map: tex, flatShading: true }) : new THREE.MeshStandardMaterial({ map: tex, roughness: 0.8 })));
  m.position.y = h / 2; m.castShadow = m.receiveShadow = EST.sombras;
  const g = new THREE.Group(); g.add(m); return g;
}
function casa(o) {
  const g = new THREE.Group(), w = o.ancho || 4, h = o.alto || 2.6;
  const base = caja(w, h, w * 0.8, o.color || '#d9c7a8'); base.position.y = h / 2; g.add(base);
  const tejado = malla(new THREE.ConeGeometry(w * 0.78, 1.6, 4), o.tejado || '#9c4a3a'); tejado.position.y = h + 0.8; tejado.rotation.y = Math.PI / 4; tejado.scale.z = 0.8; g.add(tejado);
  const puerta = caja(0.8, 1.5, 0.05, '#5a3b26'); puerta.position.set(0, 0.75, w * 0.4 + 0.03); g.add(puerta);
  for (const sx of [-1, 1]) { const v = caja(0.7, 0.6, 0.05, o.luzVentana || '#9fc4e8', { brillo: o.luzVentana ? 0.6 : 0 }); v.position.set(sx * w * 0.3, h * 0.62, w * 0.4 + 0.03); g.add(v); }
  return g;
}
function farola(o) {
  const g = new THREE.Group(), h = o.alto || 4;
  const p = cilindro(0.06, 0.09, h, '#3a3d44'); p.position.y = h / 2; g.add(p);
  const b = caja(0.7, 0.08, 0.08, '#3a3d44'); b.position.set(0.3, h, 0); g.add(b);
  const l = esfera(0.16, o.luz || '#ffe9a8', { brillo: 1.2 }); l.position.set(0.6, h - 0.1, 0); g.add(l);
  if (E !== 'plano' && o.encendida !== false) { const pl = new THREE.PointLight(o.luz || '#ffe2a0', o.intensidad || 18, 12, 1.6); pl.position.set(0.6, h - 0.3, 0); g.add(pl); }
  return g;
}
function coche(o) {
  const g = new THREE.Group(), c = o.color || '#c0392b';
  const base = caja(4, 0.8, 1.8, c, { redondo: true, metal: 0.3, rugoso: 0.35 }); base.position.y = 0.7; g.add(base);
  const cab = caja(2.1, 0.7, 1.6, sombrear(c, 0.92), { redondo: true }); cab.position.set(-0.2, 1.4, 0); g.add(cab);
  const cristal = caja(2.12, 0.42, 1.5, '#7fa7c9', { metal: 0.2, rugoso: 0.15 }); cristal.position.set(-0.2, 1.45, 0); cristal.scale.set(1.0, 1, 1.07); g.add(cristal);
  for (const [x, z] of [[-1.3, 0.85], [1.3, 0.85], [-1.3, -0.85], [1.3, -0.85]]) { const r = cilindro(0.38, 0.38, 0.3, '#1d1d1f'); r.rotation.x = Math.PI / 2; r.position.set(x, 0.38, z); g.add(r); }
  for (const z of [-0.6, 0.6]) {
    const f = esfera(0.14, '#fff6d0', { brillo: o.faros ? 1.5 : 0.2 }); f.position.set(2.0, 0.85, z); g.add(f);
    if (o.faros && E !== 'plano') { const sl = new THREE.SpotLight('#fff3c4', 60, 30, 0.45, 0.6, 1.3); sl.position.set(2.1, 0.85, z); const tg = new THREE.Object3D(); tg.position.set(12, 0, z); g.add(sl, tg); sl.target = tg; }
  }
  if (o.policia) {
    // coche patrulla (original): puertas blancas, barra de luces rojo/azul que parpadea y luz que tiñe el suelo
    for (const z of [-0.91, 0.91]) { const p = caja(1.6, 0.5, 0.02, '#f2f2f2'); p.position.set(-0.1, 0.75, z); g.add(p); }
    const roja = caja(0.3, 0.16, 0.6, '#ff2a2a', { brillo: 1.5 }), azul = caja(0.3, 0.16, 0.6, '#2a5bff', { brillo: 1.5 });
    roja.position.set(-0.2, 1.83, 0.33); azul.position.set(-0.2, 1.83, -0.33); g.add(roja, azul);
    const lr = E !== 'plano' ? new THREE.PointLight('#ff2a2a', 30, 14, 1.6) : null, la = E !== 'plano' ? new THREE.PointLight('#2a5bff', 30, 14, 1.6) : null;
    if (lr) { lr.position.set(-0.2, 2.2, 0.6); la.position.set(-0.2, 2.2, -0.6); g.add(lr, la); }
    g.userData.vivo = (t) => {
      const on = Math.floor(t * 6) % 2 === 0;
      roja.visible = on; azul.visible = !on;
      if (lr) { lr.intensity = on ? 30 : 0; la.intensity = on ? 0 : 30; }
    };
  }
  return g;
}
function fogata(o) {
  const g = new THREE.Group();
  for (let i = 0; i < 5; i++) { const l = cilindro(0.07, 0.07, 1, '#6b4a2f'); l.rotation.z = Math.PI / 2; l.rotation.y = i * Math.PI / 5; l.position.y = 0.08; g.add(l); }
  const llamas = [];
  for (const [r, h, c] of [[0.38, 1.1, '#ff7a1a'], [0.24, 0.8, '#ffc23a'], [0.12, 0.5, '#fff1a8']]) {
    const f = new THREE.Group();
    const punta = malla(new THREE.ConeGeometry(r, h * 0.75, E === 'ps2' ? 5 : 16), c, { brillo: 1.0, sinSombra: true }); punta.position.y = h * 0.5; f.add(punta);
    const gota = malla(new THREE.SphereGeometry(r, E === 'ps2' ? 5 : 16, 12), c, { brillo: 1.0, sinSombra: true }); gota.position.y = h * 0.12; f.add(gota);
    f.position.y = 0.1; g.add(f); llamas.push(f);
  }
  if (E !== 'plano') { const pl = new THREE.PointLight('#ff9a3a', o.intensidad || 25, 14, 1.5); pl.position.y = 1; g.add(pl); g.userData.luz = pl; }
  g.userData.llamas = llamas;
  g.userData.vivo = (t) => { llamas.forEach((f, i) => { const s = 1 + Math.sin(t * (9 + i * 3)) * 0.08 + Math.sin(t * 23 + i) * 0.05; f.scale.set(s, 1 + Math.sin(t * (7 + i)) * 0.15, s); }); if (g.userData.luz) g.userData.luz.intensity = (o.intensidad || 25) * (0.85 + Math.sin(t * 17) * 0.15); };
  return g;
}
function barco(o) {
  const g = new THREE.Group(), c = o.color || '#ffffff';
  const casco = caja(6, 1.2, 2, o.casco || '#c0392b', { redondo: true }); casco.position.y = 0.4; g.add(casco);
  const cub = caja(3, 1.2, 1.6, c, { redondo: true }); cub.position.set(-0.6, 1.5, 0); g.add(cub);
  const ch = cilindro(0.25, 0.3, 1.2, '#1d1d1f'); ch.position.set(-0.6, 2.6, 0); g.add(ch);
  return g;
}
function balsa(o) {
  const g = new THREE.Group();
  for (let i = 0; i < 6; i++) { const t = cilindro(0.16, 0.16, 2.6, sombrear('#9a7448', i % 2 ? 0.88 : 1)); t.rotation.z = Math.PI / 2; t.position.set(0, 0.16, (i - 2.5) * 0.32); g.add(t); }
  if (o.vela) { const m = cilindro(0.05, 0.05, 2.4, '#6b4a2f'); m.position.y = 1.3; g.add(m); const v = caja(0.04, 1.4, 1.3, '#f2ead8', { dobles: true }); v.position.set(0.05, 1.6, 0); g.add(v); }
  return g;
}
function roca(o) {
  const m = malla(new THREE.DodecahedronGeometry(o.tam || 0.6, 0), o.color || '#8a8580'); m.scale.y = 0.65; m.position.y = (o.tam || 0.6) * 0.35; const g = new THREE.Group(); g.add(m); return g;
}
function nube(o) {
  const g = new THREE.Group();
  for (const [x, y, r] of [[0, 0, 1], [1, -0.2, 0.75], [-1, -0.25, 0.7], [0.4, 0.45, 0.7]]) { const s = esfera(r, o.color || '#ffffff', { sinSombra: true }); s.position.set(x, y, 0); g.add(s); }
  return g;
}
function telefono(o) {
  const g = new THREE.Group();
  const c = caja(0.75, 1.5, 0.08, o.color || '#1d1d1f', { redondo: true, metal: 0.4, rugoso: 0.3 }); g.add(c);
  const p = caja(0.68, 1.42, 0.01, o.pantalla || '#2f7fe0', { brillo: 0.5 }); p.position.z = 0.045; g.add(p);
  return g;
}
function chip(o) {
  const g = new THREE.Group();
  const base = caja(2.4, 0.18, 2.4, '#2a2d34', { redondo: true }); g.add(base);
  const n = caja(1.4, 0.06, 1.4, o.color || '#8f96a3', { metal: 0.6, rugoso: 0.3 }); n.position.y = 0.12; g.add(n);
  for (let i = 0; i < 8; i++) for (const s of [-1, 1]) {
    const p1 = caja(0.08, 0.04, 0.3, '#d4af37', { metal: 0.8, rugoso: 0.3 }); p1.position.set(-1.05 + i * 0.3, -0.05, s * 1.32); g.add(p1);
    const p2 = caja(0.3, 0.04, 0.08, '#d4af37', { metal: 0.8, rugoso: 0.3 }); p2.position.set(s * 1.32, -0.05, -1.05 + i * 0.3); g.add(p2);
  }
  return g;
}
function satelite(o) {
  const g = new THREE.Group();
  const cu = caja(0.7, 0.7, 0.9, o.color || '#d4af37', { metal: 0.7, rugoso: 0.35 }); g.add(cu);
  for (const s of [-1, 1]) { const p = caja(1.6, 0.03, 0.7, '#2b4d8f', { metal: 0.4, rugoso: 0.3 }); p.position.x = s * 1.25; g.add(p); }
  const an = cilindro(0.02, 0.25, 0.3, '#dddddd'); an.position.y = 0.5; g.add(an);
  return g;
}
function planeta(o) {
  const r = o.radio || 2, g = new THREE.Group();
  const tex = o.tierra ? lienzoTextura(512, 256, (x, w, h) => {
    x.fillStyle = '#2e6fd0'; x.fillRect(0, 0, w, h);
    x.fillStyle = '#4fa35a';
    const manchas = [[90, 80, 60, 45], [120, 150, 40, 55], [250, 70, 70, 40], [270, 140, 45, 60], [380, 90, 80, 45], [420, 175, 40, 25]];
    for (const [cx, cy, rx, ry] of manchas) { x.beginPath(); x.ellipse(cx, cy, rx, ry, 0.3, 0, Math.PI * 2); x.fill(); }
    x.fillStyle = '#eef3f7'; x.fillRect(0, 0, w, 14); x.fillRect(0, h - 14, w, 14);
  }) : null;
  const m = new THREE.Mesh(new THREE.SphereGeometry(r, E === 'ps2' ? 10 : 48, E === 'ps2' ? 8 : 32),
    tex ? (EST.luz === 'basic' ? new THREE.MeshBasicMaterial({ map: tex }) : new THREE.MeshStandardMaterial({ map: tex, roughness: 0.75 })) : mat(o.color || '#c98b4f'));
  g.add(m);
  if (o.anillo) { const a = malla(new THREE.RingGeometry(r * 1.3, r * 1.9, 48), o.anillo, { dobles: true }); a.rotation.x = Math.PI / 2.3; g.add(a); }
  if (o.atmosfera) { const at = new THREE.Mesh(new THREE.SphereGeometry(r * 1.04, 32, 24), new THREE.MeshBasicMaterial({ color: o.atmosfera, transparent: true, opacity: 0.18 })); g.add(at); }
  return g;
}
function bateria(o) {
  const g = new THREE.Group(), c = o.color || '#2fb85a';
  const cuerpo = cilindro(0.5, 0.5, 2, '#d9dde3', { metal: 0.5, rugoso: 0.3 }); g.add(cuerpo);
  const banda = cilindro(0.51, 0.51, 1.3, c); banda.position.y = -0.2; g.add(banda);
  const pol = cilindro(0.15, 0.15, 0.15, '#c4c8ce', { metal: 0.7 }); pol.position.y = 1.07; g.add(pol);
  return g;
}
function router(o) {
  const g = new THREE.Group();
  const c = caja(2, 0.35, 1.3, o.color || '#f2f2f5', { redondo: true }); g.add(c);
  for (const x of [-0.7, 0, 0.7]) { const a = cilindro(0.05, 0.06, 1.1, '#2a2d34'); a.position.set(x, 0.7, -0.55); g.add(a); }
  for (let i = 0; i < 4; i++) { const l = esfera(0.04, '#2fb85a', { brillo: 1 }); l.position.set(-0.45 + i * 0.3, 0.05, 0.66); g.add(l); }
  return g;
}
function microondas(o) {
  const g = new THREE.Group();
  const c = caja(3, 1.8, 2, o.color || '#e9ebee', { redondo: true }); c.position.y = 0.9; g.add(c);
  const v = caja(1.9, 1.3, 0.05, '#20252c', { metal: 0.3, rugoso: 0.2 }); v.position.set(-0.4, 0.9, 1.01); g.add(v);
  const pan = caja(0.6, 1.3, 0.05, '#cfd3d9'); pan.position.set(1.05, 0.9, 1.01); g.add(pan);
  return g;
}
function avion(o) {
  const g = new THREE.Group(), c = o.color || '#f5f6f8';
  const f = capsula(0.45, 5, c); f.rotation.z = Math.PI / 2; g.add(f);
  const ala = caja(1.4, 0.1, 7, sombrear(c, 0.93), { redondo: true }); ala.position.set(0.2, -0.15, 0); g.add(ala);
  const col = caja(0.9, 1.3, 0.1, o.cola || '#2f7fe0'); col.position.set(-2.7, 0.7, 0); g.add(col);
  const est = caja(0.7, 0.08, 2.2, sombrear(c, 0.9)); est.position.set(-2.7, 0.1, 0); g.add(est);
  for (const z of [-1.6, 1.6]) { const m = cilindro(0.25, 0.25, 0.9, '#9aa1ab', { metal: 0.5 }); m.rotation.z = Math.PI / 2; m.position.set(0.5, -0.45, z); g.add(m); }
  return g;
}
function servidor(o) {
  const g = new THREE.Group();
  const c = caja(1.2, 2.6, 1.2, '#2a2d34', { redondo: true }); c.position.y = 1.3; g.add(c);
  for (let i = 0; i < 7; i++) { const r = caja(1.05, 0.22, 0.02, '#3b404a'); r.position.set(0, 0.35 + i * 0.33, 0.61); g.add(r); const l = esfera(0.03, i % 3 ? '#2fb85a' : '#2f7fe0', { brillo: 1.2 }); l.position.set(0.4, 0.35 + i * 0.33, 0.63); g.add(l); }
  return g;
}
function antena(o) {
  const g = new THREE.Group(), h = o.alto || 6;
  for (const [x, z] of [[-0.5, -0.5], [0.5, -0.5], [0, 0.5]]) { const p = cilindro(0.04, 0.06, h, '#b8bec8', { metal: 0.6 }); p.position.set(x * (1 - 0), h / 2, z); p.rotation.z = x * 0.05; g.add(p); }
  const top = esfera(0.15, '#e23b2e', { brillo: 1 }); top.position.y = h; g.add(top);
  return g;
}
function cable(o) {
  const pts = (o.puntos || [[0, 0, 0], [4, 0, 0]]).map((p) => new THREE.Vector3(...p));
  const curva = new THREE.CatmullRomCurve3(pts);
  const m = malla(new THREE.TubeGeometry(curva, 64, o.grosor || 0.08, E === 'ps2' ? 5 : 10, false), o.color || '#2a2d34');
  const g = new THREE.Group(); g.add(m); g.userData.curva = curva; return g;
}
function flecha(o) {
  const a = new THREE.Vector3(...(o.desde || [0, 0, 0])), b = new THREE.Vector3(...(o.hasta || [2, 0, 0]));
  const dir = b.clone().sub(a), L = dir.length(), g = new THREE.Group();
  const cuerpo = cilindro(o.grosor || 0.06, o.grosor || 0.06, Math.max(0.01, L - 0.35), o.color || '#e23b2e', { sinSombra: true }); cuerpo.position.y = (L - 0.35) / 2;
  const punta = malla(new THREE.ConeGeometry((o.grosor || 0.06) * 3, 0.35, S()), o.color || '#e23b2e', { sinSombra: true }); punta.position.y = L - 0.175;
  const piv = new THREE.Group(); piv.add(cuerpo, punta); piv.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize()); piv.position.copy(a);
  g.add(piv); g.userData.crece = piv; return g;
}
function ondas(o) {
  // anillos que se expanden desde el centro (wifi, sonido, microondas)
  const g = new THREE.Group(), n = o.cuantas || 4, aros = [];
  for (let i = 0; i < n; i++) {
    const a = new THREE.Mesh(new THREE.TorusGeometry(1, o.grosor || 0.04, 6, E === 'ps2' ? 16 : 64, o.arco ? o.arco * RAD : Math.PI * 2),
      new THREE.MeshBasicMaterial({ color: o.color || '#2f7fe0', transparent: true, opacity: 1 }));
    if (o.arco) a.rotation.z = Math.PI / 2 - (o.arco * RAD) / 2;
    if (o.plano === 'suelo') a.rotation.x = Math.PI / 2;
    g.add(a); aros.push(a);
  }
  g.userData.vivo = (t) => aros.forEach((a, i) => { const f = ((t * (o.velocidad || 0.6)) + i / n) % 1; const r = 0.2 + f * (o.radio || 3); a.scale.setScalar(r); a.material.opacity = (1 - f) * (o.op ?? 0.9); });
  return g;
}
function flujo(o) {
  // bolitas que viajan por un camino (datos, electrones, iones, sangre…)
  const pts = (o.puntos || [[0, 0, 0], [4, 0, 0]]).map((p) => new THREE.Vector3(...p));
  const curva = new THREE.CatmullRomCurve3(pts), g = new THREE.Group(), n = o.cuantas || 10, bolas = [];
  for (let i = 0; i < n; i++) { const b = esfera(o.tam || 0.09, o.color || '#ffc81f', { brillo: o.brillo ?? 0.8, sinSombra: true }); g.add(b); bolas.push(b); }
  if (o.carril) { const t = new THREE.Mesh(new THREE.TubeGeometry(curva, 64, (o.tam || 0.09) * 0.35, 6), new THREE.MeshBasicMaterial({ color: o.carril, transparent: true, opacity: 0.35 })); g.add(t); }
  g.userData.vivo = (t) => bolas.forEach((b, i) => { const f = ((t * (o.velocidad || 0.25)) + i / n) % 1; b.position.copy(curva.getPointAt(o.vuelta ? 1 - f : f)); });
  return g;
}
function red(o) {
  // red neuronal: capas de nodos unidos por líneas
  const g = new THREE.Group(), capas = o.capas || [3, 5, 5, 2], sep = o.sep || 2.2, nodos = [];
  capas.forEach((n, ci) => { const fila = []; for (let i = 0; i < n; i++) { const s = esfera(0.22, o.color || '#2f7fe0', { brillo: 0.15 }); s.position.set((ci - (capas.length - 1) / 2) * sep, (i - (n - 1) / 2) * 0.75, 0); g.add(s); fila.push(s); } nodos.push(fila); });
  const pos = [];
  for (let c = 0; c < nodos.length - 1; c++) for (const a of nodos[c]) for (const b of nodos[c + 1]) pos.push(...a.position.toArray(), ...b.position.toArray());
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  const lin = new THREE.LineSegments(geo, new THREE.LineBasicMaterial({ color: o.lineas || '#9aa6bd', transparent: true, opacity: 0.5 })); g.add(lin);
  g.userData.vivo = (t) => nodos.forEach((fila, ci) => fila.forEach((s, i) => { const on = Math.sin(t * 4 - ci * 1.3 + i) > 0.55; s.material.emissiveIntensity !== undefined && (s.material.emissiveIntensity = on ? 0.9 : 0.1); if (s.material.color && EST.luz === 'basic') s.material.color.set(on ? (o.activo || '#ffc81f') : (o.color || '#2f7fe0')); }));
  return g;
}
function bobina(o) {
  const g = new THREE.Group(), r = o.radio || 1, v = o.vueltas || 6;
  const pts = []; for (let i = 0; i <= v * 40; i++) { const a = i / 40 * Math.PI * 2, rr = r * (0.35 + 0.65 * i / (v * 40)); pts.push(new THREE.Vector3(Math.cos(a) * rr, 0, Math.sin(a) * rr)); }
  g.add(malla(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), v * 40, o.grosor || 0.04, 6), o.color || '#c97a3a', { metal: 0.7, rugoso: 0.3 }));
  return g;
}
function texto3d(o) {
  // texto pintado en un plano, con el lienzo ajustado al largo del texto (las letras no se deforman)
  const fuente = `${o.peso || 900} 180px ${o.fuente || 'Anton, InterX, sans-serif'}`;
  const medir = document.createElement('canvas').getContext('2d'); medir.font = fuente;
  const anchoTxt = Math.ceil(medir.measureText(o.texto || ' ').width) + 60, altoTxt = 256;
  const t = lienzoTextura(anchoTxt, altoTxt, (x, w, h) => {
    x.clearRect(0, 0, w, h); if (o.fondo) { x.fillStyle = o.fondo; x.fillRect(0, 0, w, h); }
    x.fillStyle = o.color || '#ffffff'; x.font = fuente; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(o.texto || '', w / 2, h / 2 + 10);
  });
  let alto = o.alto || (o.ancho ? o.ancho / 4 : 1), ancho = alto * anchoTxt / altoTxt;
  if (o.ancho && ancho > o.ancho) { ancho = o.ancho; alto = ancho * altoTxt / anchoTxt; }
  const m = new THREE.Mesh(new THREE.PlaneGeometry(ancho, alto), new THREE.MeshBasicMaterial({ map: t, transparent: true, side: THREE.DoubleSide }));
  const g = new THREE.Group(); g.add(m); return g;
}
function particulas(o) {
  const n = o.cuantas || 400, pos = [], r = o.radio || 30;
  for (let i = 0; i < n; i++) { const a = Math.sin(i * 12.9898) * 43758.5453, b = Math.sin(i * 78.233) * 12345.678, c = Math.sin(i * 39.425) * 24634.6345;
    pos.push((a - Math.floor(a) - 0.5) * r * 2, (b - Math.floor(b)) * (o.alto || r), (c - Math.floor(c) - 0.5) * r * 2); }
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  const p = new THREE.Points(geo, new THREE.PointsMaterial({ color: o.color || '#ffffff', size: o.tam || (E === 'ps2' ? 0.15 : 0.08), transparent: true, opacity: o.op ?? 0.9 }));
  const g = new THREE.Group(); g.add(p);
  if (o.lluvia) g.userData.vivo = (t) => { p.position.y = -((t * o.lluvia) % (o.alto || r)); };
  return g;
}
function mar(o) {
  const tam = o.tam || 120, seg = E === 'ps2' ? 24 : 80;
  const geo = new THREE.PlaneGeometry(tam, tam, seg, seg); geo.rotateX(-Math.PI / 2);
  const m = new THREE.Mesh(geo, E === 'plano' ? new THREE.MeshBasicMaterial({ color: o.color || '#3a9bd9' }) :
    (E === 'ps2' ? new THREE.MeshLambertMaterial({ color: o.color || '#2f6f9a', flatShading: true }) : new THREE.MeshStandardMaterial({ color: o.color || '#2f86c9', roughness: 0.25, metalness: 0.1, flatShading: true })));
  m.receiveShadow = EST.sombras;
  const base = geo.attributes.position.array.slice();
  const g = new THREE.Group(); g.add(m);
  if (E !== 'plano') g.userData.vivo = (t) => { const a = geo.attributes.position.array; for (let i = 0; i < a.length; i += 3) a[i + 1] = base[i + 1] + Math.sin(base[i] * 0.35 + t * 1.3) * 0.18 + Math.cos(base[i + 2] * 0.4 + t * 1.1) * 0.14; geo.attributes.position.needsUpdate = true; geo.computeVertexNormals(); };
  return g;
}

function molecula(o) {
  // molécula de agua: oxígeno rojo con dos hidrógenos blancos (y signos + / -)
  const g = new THREE.Group();
  const ox = esfera(0.5, o.color || '#e2533a'); g.add(ox);
  for (const sx of [-1, 1]) { const h = esfera(0.3, '#f4f6f8'); h.position.set(sx * 0.5, -0.42, 0.05); g.add(h); }
  return g;
}
function iman(o) {
  const g = new THREE.Group(), l = o.largo || 2;
  const n = caja(l / 2, 0.5, 0.5, '#e23b2e', { redondo: true }); n.position.x = l / 4; g.add(n);
  const s2 = caja(l / 2, 0.5, 0.5, '#2f7fe0', { redondo: true }); s2.position.x = -l / 4; g.add(s2);
  return g;
}
function ala(o) {
  // perfil de ala visto de lado: gota alargada más curvada por arriba
  const forma = new THREE.Shape();
  forma.moveTo(-2, 0); forma.bezierCurveTo(-1.6, 0.55, 0.2, 0.6, 2, 0.02); forma.bezierCurveTo(0.4, -0.12, -1.5, -0.2, -2, 0);
  const geo = new THREE.ExtrudeGeometry(forma, { depth: o.fondo || 1.2, bevelEnabled: false, curveSegments: E === 'ps2' ? 4 : 24 });
  geo.translate(0, 0, -(o.fondo || 1.2) / 2);
  const g = new THREE.Group(); g.add(malla(geo, o.color || '#dfe4ea', { metal: 0.3, rugoso: 0.35 })); return g;
}


// ------------------------------------------------------------------ muebles y salas de colores (estilo juguete)
function azulejos(c1, c2, n, junta) {
  return lienzoTextura(512, 512, (x, w, h) => {
    const k = w / n;
    for (let i = 0; i < n; i++) for (let j2 = 0; j2 < n; j2++) { x.fillStyle = (i + j2) % 2 || !c2 ? c1 : c2; x.fillRect(i * k, j2 * k, k, k); }
    if (junta) { x.strokeStyle = junta; x.lineWidth = 6; for (let i = 0; i <= n; i++) { x.beginPath(); x.moveTo(i * k, 0); x.lineTo(i * k, h); x.stroke(); x.beginPath(); x.moveTo(0, i * k); x.lineTo(w, i * k); x.stroke(); } }
  });
}
function planoTex(w, h, tex, rep) {
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(rep[0], rep[1]);
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshStandardMaterial({ map: tex, roughness: 0.8 }));
  m.receiveShadow = true; return m;
}
function mesa(o) {
  const g = new THREE.Group(), r = o.radio || 0.75, h = o.alto || 0.78;
  const tab = cilindro(r, r, 0.07, o.color || '#ffffff'); tab.position.y = h; g.add(tab);
  const pata = cilindro(0.05, 0.05, h, o.pata || '#2b2b33'); pata.position.y = h / 2; g.add(pata);
  const base = cilindro(0.32, 0.36, 0.05, o.pata || '#2b2b33'); base.position.y = 0.025; g.add(base);
  return g;
}
function silla(o) {
  const g = new THREE.Group(), c = o.color || '#4aa3ff';
  const as = caja(0.5, 0.08, 0.5, c, { redondo: true }); as.position.y = 0.46; g.add(as);
  const re = caja(0.5, 0.55, 0.08, c, { redondo: true }); re.position.set(0, 0.76, -0.22); g.add(re);
  for (const [x, z] of [[-0.2, -0.2], [0.2, -0.2], [-0.2, 0.2], [0.2, 0.2]]) { const p = cilindro(0.025, 0.025, 0.44, '#f2b31c'); p.position.set(x, 0.22, z); g.add(p); }
  return g;
}
function sofa(o) {
  const g = new THREE.Group(), c = o.color || '#7ec8e3', an = o.ancho || 2.4;
  const b = caja(an, 0.45, 0.9, c, { redondo: true }); b.position.y = 0.3; g.add(b);
  const re = caja(an, 0.7, 0.25, c, { redondo: true }); re.position.set(0, 0.75, -0.35); g.add(re);
  for (const sx of [-1, 1]) { const br = caja(0.25, 0.6, 0.9, sombrear(c, 0.92), { redondo: true }); br.position.set(sx * (an / 2 - 0.12), 0.45, 0); g.add(br); }
  return g;
}
function planta(o) {
  const g = new THREE.Group();
  const ma = cilindro(0.22, 0.17, 0.4, o.maceta || '#ff8a5c'); ma.position.y = 0.2; g.add(ma);
  for (let i = 0; i < 6; i++) { const h = esfera(0.2, o.color || '#47c76f'); h.scale.set(0.7, 1.4, 0.4); h.position.set(Math.sin(i) * 0.15, 0.6 + (i % 3) * 0.1, Math.cos(i * 2) * 0.12); h.rotation.z = Math.sin(i * 3) * 0.6; g.add(h); }
  return g;
}
function cama(o) {
  const g = new THREE.Group(), c = o.color || '#ffd6e7';
  const b = caja(1.6, 0.4, 2.2, '#f5e6d0', { redondo: true }); b.position.y = 0.25; g.add(b);
  const co = caja(1.62, 0.12, 1.6, c, { redondo: true }); co.position.set(0, 0.5, 0.3); g.add(co);
  const al = caja(0.9, 0.18, 0.45, '#ffffff', { redondo: true }); al.position.set(0, 0.55, -0.75); g.add(al);
  const ca = caja(1.7, 1.0, 0.12, '#c99a6b', { redondo: true }); ca.position.set(0, 0.6, -1.1); g.add(ca);
  return g;
}
function taza(o) {
  const g = new THREE.Group(); const t = cilindro(0.08, 0.07, 0.16, o.color || '#ff6b8a'); t.position.y = 0.08; g.add(t);
  const asa = malla(new THREE.TorusGeometry(0.045, 0.014, 8, 20), o.color || '#ff6b8a'); asa.position.set(0.09, 0.08, 0); asa.rotation.y = Math.PI / 2; g.add(asa); return g;
}
function escritorio(o) {
  const g = new THREE.Group();
  const t = caja(1.6, 0.07, 0.8, o.color || '#f4f4f6', { redondo: true }); t.position.y = 0.76; g.add(t);
  for (const sx of [-1, 1]) { const p = caja(0.06, 0.74, 0.7, '#c9ccd6'); p.position.set(sx * 0.74, 0.37, 0); g.add(p); }
  const pa = caja(0.7, 0.42, 0.04, '#2b2b33', { redondo: true }); pa.position.set(0, 1.12, -0.2); g.add(pa);
  const pp = caja(0.64, 0.36, 0.01, '#8fd3ff', { brillo: 0.4 }); pp.position.set(0, 1.12, -0.175); g.add(pp);
  const pi = cilindro(0.03, 0.03, 0.15, '#2b2b33'); pi.position.set(0, 0.86, -0.2); g.add(pi);
  return g;
}
function corazon(o) {
  const g = new THREE.Group(), c = o.color || '#ff3b5c';
  const f = new THREE.Shape(); f.moveTo(0, -0.5); f.bezierCurveTo(-0.6, -0.05, -0.55, 0.45, 0, 0.2); f.bezierCurveTo(0.55, 0.45, 0.6, -0.05, 0, -0.5);
  const m = malla(new THREE.ExtrudeGeometry(f, { depth: 0.18, bevelEnabled: true, bevelSize: 0.06, bevelThickness: 0.06, bevelSegments: 4, curveSegments: 24 }), c); m.position.z = -0.09; g.add(m);
  return g;
}
function salaJuguete(escena, sc, m) {
  const add = (o, x, y, z, ry = 0) => { o.position.set(x, y, z); o.rotation.y = ry; escena.add(o); return o; };
  const T = {
    cocina: { pared: ['#fff1b8', '#ffe98f'], suelo: ['#ffd1e0', '#ffffff'], zocalo: '#a8ecd9' },
    salon: { pared: ['#e6dcff', '#d9ccff'], suelo: ['#f6d7b5', '#ecc79c'], zocalo: '#ffffff' },
    oficina: { pared: ['#d6efff', '#c4e6ff'], suelo: ['#e3e6ee', '#d4d8e3'], zocalo: '#ffffff' },
    dormitorio: { pared: ['#ffe0ec', '#ffd2e3'], suelo: ['#f3dcc0', '#e9cba6'], zocalo: '#ffffff' },
    teatro: { pared: ['#6a2fd1', '#5c27bd'], suelo: ['#ffc0d8', '#ffadc9'], zocalo: '#ff4f8b' },
  }[m];
  const ps = azulejos(T.suelo[0], T.suelo[1], 2, null);
  const sue = planoTex(40, 40, ps, [20, 20]); sue.rotation.x = -Math.PI / 2; escena.add(sue);
  const pw = azulejos(T.pared[0], T.pared[1], m === 'teatro' ? 1 : 4, m === 'teatro' ? null : '#ffffff');
  const pared = planoTex(40, 12, pw, [m === 'teatro' ? 1 : 20, m === 'teatro' ? 1 : 6]); pared.position.set(0, 6, -3.5); escena.add(pared);
  const zo = caja(40, 0.25, 0.1, T.zocalo); zo.position.set(0, 0.12, -3.45); escena.add(zo);
  if (m === 'teatro') { // cortinas rojas a los lados
    for (const sx of [-1, 1]) for (let k = 0; k < 4; k++) { const c = cilindro(0.28, 0.28, 12, '#e8264f'); c.position.set(sx * (2.6 + k * 0.45), 6, -3.2 + k * 0.05); escena.add(c); }
    return;
  }
  if (sc.ventana !== false) { // ventana con cielo y nubes
    const vx = sc.ventanaX ?? 0;
    const marco = caja(2.3, 1.7, 0.12, '#ffffff', { redondo: true }); marco.position.set(vx, 2.55, -3.44); escena.add(marco);
    const cielo = malla(new THREE.PlaneGeometry(2.0, 1.4), '#8fd3ff', { brillo: 0.35 }); cielo.position.set(vx, 2.55, -3.36); escena.add(cielo);
    const nu = esfera(0.18, '#ffffff', { brillo: 0.3 }); nu.scale.set(2, 1, 0.3); nu.position.set(vx - 0.4, 2.8, -3.3); escena.add(nu);
    const so = esfera(0.16, '#ffe14d', { brillo: 0.5 }); so.scale.z = 0.3; so.position.set(vx + 0.6, 2.95, -3.3); escena.add(so);
    const cruz = caja(0.06, 1.4, 0.04, '#ffffff'); cruz.position.set(vx, 2.55, -3.32); escena.add(cruz);
  }
  if (m === 'cocina') {
    for (const x of [-4.2, -2.4, 2.4, 4.2]) { const mu = caja(1.75, 0.95, 0.7, '#a8ecd9', { redondo: true }); mu.position.set(x, 0.48, -3.05); escena.add(mu);
      const en = caja(1.8, 0.06, 0.75, '#ffffff'); en.position.set(x, 0.98, -3.05); escena.add(en);
      const ti = caja(0.3, 0.05, 0.04, '#ffffff'); ti.position.set(x, 0.75, -2.68); escena.add(ti); }
    const ne = caja(0.9, 1.9, 0.75, '#ff5a6e', { redondo: true }); ne.position.set(3.0, 0.95, -2.9); escena.add(ne);
    if (sc.taza !== false) add(taza({ color: '#ff6b8a' }), -2.2, 1.01, -3.0);
  }
  if (m === 'salon') { add(sofa({ color: '#7ec8e3' }), -2.8, 0, -2.6); add(planta({}), 3.2, 0, -2.9); }
  if (m === 'oficina') { add(escritorio({}), -3.2, 0, -2.7); add(planta({}), 3.4, 0, -2.9); }
  if (m === 'dormitorio') { add(planta({ color: '#ff8fb1' }), 3.2, 0, -2.9); }
}
function exteriorJuguete(escena, sc) {
  const add = (o, x, y, z, ry = 0) => { o.position.set(x, y, z); o.rotation.y = ry; escena.add(o); return o; };
  add(suelo(sc.colorSuelo || '#9be36b', 120), 0, 0, 0);
  for (const [x, z, h, c] of [[-9, -22, 9, '#8e7cc3'], [2, -26, 12, '#7b68b5'], [12, -20, 8, '#9b8bd0']]) {
    const mo = malla(new THREE.ConeGeometry(h * 0.8, h, 4), c); mo.position.set(x, h / 2, z); mo.rotation.y = Math.PI / 4; escena.add(mo);
    const ni = malla(new THREE.ConeGeometry(h * 0.27, h * 0.33, 4), '#ffffff'); ni.position.set(x, h - h * 0.165 + 0.02, z); ni.rotation.y = Math.PI / 4; escena.add(ni);
  }
  add(casa({ color: '#ff8a8a', ancho: 3.5 }), -5, 0, -6, 0.3);
  for (const [x, z] of [[4.5, -4], [6, -7], [-8, -3]]) { const t = cilindro(0.15, 0.2, 0.8, '#8b5a3c'); t.position.set(x, 0.4, z); escena.add(t);
    for (let k = 0; k < 3; k++) { const c = malla(new THREE.ConeGeometry(1.1 - k * 0.25, 1.1, 24), '#2fae6b'); c.position.set(x, 1.2 + k * 0.6, z); escena.add(c); } }
  if (sc.banco !== false) { const b = caja(2, 0.1, 0.5, '#c0392b', { redondo: true }); b.position.set(0, 0.5, -0.4); escena.add(b); const r = caja(2, 0.4, 0.08, '#c0392b', { redondo: true }); r.position.set(0, 0.8, -0.65); escena.add(r);
    for (const sx of [-0.85, 0.85]) { const p = caja(0.08, 0.5, 0.5, '#2b2b33'); p.position.set(sx, 0.25, -0.4); escena.add(p); } }
}

const MODELOS = {
  mesa, silla, sofa, planta, cama, taza, escritorio, corazon,
  molecula, iman, ala,
  persona, arbol, palmera, edificio, casa, farola, coche, fogata, barco, balsa, roca, nube, telefono, chip, satelite, planeta, bateria,
  router, microondas, avion, servidor, antena, cable, flecha, ondas, flujo, red, bobina, texto3d, particulas, mar,
  caja: (o) => { const g = new THREE.Group(); const m = caja(o.tam?.[0] ?? 1, o.tam?.[1] ?? 1, o.tam?.[2] ?? 1, o.color, o); if (o.apoyado !== false) m.position.y = (o.tam?.[1] ?? 1) / 2; g.add(m); return g; },
  esfera: (o) => { const g = new THREE.Group(); g.add(esfera(o.radio || 0.5, o.color, o)); return g; },
  cilindro: (o) => { const g = new THREE.Group(); const m = cilindro(o.radio || 0.5, o.radio2 ?? o.radio ?? 0.5, o.alto || 1, o.color, o); if (o.apoyado !== false) m.position.y = (o.alto || 1) / 2; g.add(m); return g; },
  cono: (o) => { const g = new THREE.Group(); const m = malla(new THREE.ConeGeometry(o.radio || 0.5, o.alto || 1, S()), o.color, o); m.position.y = (o.alto || 1) / 2; g.add(m); return g; },
  toro: (o) => { const g = new THREE.Group(); g.add(malla(new THREE.TorusGeometry(o.radio || 1, o.grosor || 0.15, 12, 48), o.color, o)); return g; },
  plano: (o) => { const g = new THREE.Group(); const m = malla(new THREE.PlaneGeometry(o.tam?.[0] ?? 2, o.tam?.[1] ?? 2), o.color, { ...o, dobles: true }); g.add(m); return g; },
  vacio: () => new THREE.Group(),
};

// ------------------------------------------------------------------ mundos (fondos ya montados)
function suelo(color, tam = 200) {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(tam, tam), EST.luz === 'basic' ? new THREE.MeshBasicMaterial({ color }) :
    (EST.luz === 'lambert' ? new THREE.MeshLambertMaterial({ color }) : new THREE.MeshStandardMaterial({ color, roughness: 0.95 })));
  m.rotation.x = -Math.PI / 2; m.receiveShadow = EST.sombras; return m;
}
function luces(escena, tipo) {
  const L = {
    dia: ['#ffffff', 2.6, '#cfe3ff', '#8a7a60', 1.1], noche: ['#9fb4ff', E === 'ps2' ? 0.9 : 0.4, '#4a5880', '#141826', E === 'ps2' ? 1.1 : 0.55], atardecer: ['#ffb27a', 2.2, '#ffd2b0', '#4a3a50', 0.8],
    niebla: ['#c9d3dc', 0.6, '#aab4bf', '#3a3f46', 0.9], estudio: ['#ffffff', 2.2, '#ffffff', '#b9c2d0', 1.2], espacio: ['#fff6e8', 2.8, '#22263a', '#000000', 0.25],
  }[tipo || 'dia'];
  const sol = new THREE.DirectionalLight(L[0], L[1]); sol.position.set(8, 14, 9);
  if (EST.sombras) { sol.castShadow = true; sol.shadow.mapSize.set(2048, 2048); const sc = sol.shadow.camera; sc.left = sc.bottom = -18; sc.right = sc.top = 18; sc.far = 60; sol.shadow.bias = -0.0004; sol.shadow.radius = 4; }
  escena.add(sol, new THREE.HemisphereLight(L[2], L[3], L[4]));
}
function mundo(escena, sc) {
  if (E === 'juguete') {
    const m = sc.mundo || 'cocina';
    escena.background = new THREE.Color(sc.cielo || (m === 'calle' ? '#8fd3ff' : '#fff1b8'));
    const sol = new THREE.DirectionalLight('#ffffff', 2.2); sol.position.set(4, 9, 7); sol.castShadow = true; sol.shadow.mapSize.set(2048, 2048);
    const scm = sol.shadow.camera; scm.left = scm.bottom = -8; scm.right = scm.top = 8; scm.far = 40; sol.shadow.bias = -0.0005; sol.shadow.radius = 6;
    escena.add(sol, new THREE.HemisphereLight('#ffffff', '#ffd9e6', 1.5), new THREE.AmbientLight('#ffffff', 0.35));
    if (m === 'calle') exteriorJuguete(escena, sc); else salaJuguete(escena, sc, m);
    return;
  }
  const m = sc.mundo || 'vacio', fondo = sc.cielo || ({ ciudad: '#9cc3e6', pueblo: '#9aa4ad', bosque: '#a9c9b0', playa: '#8fd0f0', isla: '#8fd0f0', habitacion: '#e9e3d8',
    estudio: '#eef1f6', espacio: '#05060c', carretera: '#7d8791', vacio: '#eef1f6' })[m] || '#eef1f6';
  escena.background = new THREE.Color(fondo);
  const niebla = sc.niebla ?? ({ pueblo: [4, 30], carretera: [6, 40], bosque: [10, 60] })[m];
  if (niebla) escena.fog = new THREE.Fog(sc.colorNiebla || fondo, niebla[0], niebla[1]);
  luces(escena, sc.luz || (m === 'espacio' ? 'espacio' : m === 'estudio' || m === 'vacio' ? 'estudio' : 'dia'));
  const add = (o, x, y, z, ry = 0) => { o.position.set(x, y, z); o.rotation.y = ry; escena.add(o); return o; };
  if (m === 'estudio' || m === 'vacio') { if (sc.suelo !== false) add(suelo(sc.colorSuelo || sombrear(fondo, 0.96)), 0, 0, 0); }
  if (m === 'ciudad' || m === 'pueblo') {
    add(suelo(sc.colorSuelo || (m === 'pueblo' ? '#5b6168' : '#8d939c')), 0, 0, 0);
    const calle = new THREE.Mesh(new THREE.PlaneGeometry(200, 6), EST.luz === 'basic' ? new THREE.MeshBasicMaterial({ color: '#4a4f57' }) : new THREE.MeshLambertMaterial({ color: '#3d4148' }));
    calle.rotation.x = -Math.PI / 2; calle.position.y = 0.01; escena.add(calle);
    const pal = m === 'pueblo' ? ['#8f8a80', '#7f8790', '#9a8c7a', '#6f7680'] : ['#c9b79c', '#9fb0c4', '#d8a58c', '#a7b7a0', '#b9a6c9'];
    for (let i = -6; i <= 6; i++) for (const z of [-8, 8]) {
      const h = m === 'pueblo' ? 3 + ((i * 7 + z) % 3 + 3) % 3 : 6 + ((i * 5 + z) % 5 + 5) % 5 * 2;
      if (m === 'pueblo' && (i + z) % 2) add(casa({ color: pal[(i + 6) % pal.length], ancho: 4.5, luzVentana: sc.luz === 'noche' ? '#e8c46a' : null }), i * 6.5, 0, z, z > 0 ? Math.PI : 0);
      else add(edificio({ ancho: 5, alto: h, fondo: 5, color: pal[((i + 6) * 3) % pal.length] }), i * 6.5, 0, z + Math.sign(z) * 1);
    }
    for (let i = -5; i <= 5; i += 2) add(farola({ encendida: sc.luz === 'noche' || m === 'pueblo' }), i * 6.5, 0, 3.6, Math.PI / 2);
  }
  if (m === 'carretera') {
    add(suelo(sc.colorSuelo || '#4f5a4a'), 0, 0, 0);
    const c = new THREE.Mesh(new THREE.PlaneGeometry(7, 300), new THREE.MeshLambertMaterial({ color: '#33363b' })); c.rotation.x = -Math.PI / 2; c.position.y = 0.01; escena.add(c);
    for (let z = -140; z < 140; z += 6) { const l = new THREE.Mesh(new THREE.PlaneGeometry(0.18, 2.4), new THREE.MeshBasicMaterial({ color: '#d9c88a' })); l.rotation.x = -Math.PI / 2; l.position.set(0, 0.02, z); escena.add(l); }
    for (let z = -120; z < 120; z += 7) for (const x of [-9, 9]) add(arbol({ alto: 4 + (z % 3 + 3) % 3, color: '#2f4a38' }), x + (z % 4), 0, z);
    for (let z = -100; z < 100; z += 25) add(farola({ encendida: true, intensidad: 10 }), 4.4, 0, z, Math.PI);
  }
  if (m === 'bosque') {
    add(suelo(sc.colorSuelo || '#5c7d4f'), 0, 0, 0);
    for (let i = 0; i < 90; i++) {
      const a = Math.sin(i * 91.7) * 999, b = Math.sin(i * 47.3) * 999, x = (a - Math.floor(a) - 0.5) * 60, z = (b - Math.floor(b) - 0.5) * 60 - 10;
      if (Math.abs(x) < 5 && z > -7) continue; // claro despejado donde pasa la acción (y donde va la cámara)
      add(arbol({ alto: 3 + (a - Math.floor(a)) * 3, color: sc.colorArbol }), x, 0, z);
    }
  }
  if ((m === 'playa' || m === 'isla') && E === 'plano') {
    // vector plano: la playa como una ilustración por capas (cielo, mar al fondo, arena delante)
    const banda = (y0, y1, z, color) => { const b = new THREE.Mesh(new THREE.PlaneGeometry(400, y1 - y0), new THREE.MeshBasicMaterial({ color })); b.position.set(0, (y0 + y1) / 2, z); escena.add(b); return b; };
    const mar = sc.colorMar || '#3aa4d9';
    if (sc.enAgua) { banda(-30, 1.7, -6, mar); banda(-30, sc.enAgua, 2, sombrear(mar, 0.88)); banda(sc.enAgua - 0.06, sc.enAgua, 2.01, '#d9f0fb'); }
    else {
      banda(-30, 1.7, -6, mar); banda(1.62, 1.7, -5.9, sombrear(mar, 1.18));
      banda(-30, 0.95, -4, sc.colorArena || '#f0d9a8'); banda(0.85, 0.95, -3.9, '#d9f0fb');
    }
  } else if (m === 'playa' || m === 'isla') {
    add(mar({ color: sc.colorMar }), 0, 0, 0);
    const arena = malla(new THREE.CylinderGeometry(m === 'isla' ? 9 : 60, m === 'isla' ? 11 : 62, 1, E === 'ps2' ? 10 : 64), sc.colorArena || '#f0d9a8'); arena.position.y = -0.3; arena.scale.z = m === 'isla' ? 0.8 : 0.5; arena.receiveShadow = EST.sombras;
    if (m === 'playa') arena.position.z = -26;
    escena.add(arena);
    const palm = m === 'isla' ? [[-4, -2], [3, -3], [5, 1]] : [[-9, -4], [7, -6], [12, -3], [-14, -7]];
    palm.forEach(([x, z], i) => add(palmera({ alto: 3.5 + i % 2 }), x, 0.2, z, i));
  }
  if (m === 'habitacion') {
    add(suelo(sc.colorSuelo || '#b48a62', 30), 0, 0, 0);
    const pared = caja(30, 8, 0.2, sc.colorPared || '#e3d9c6'); pared.position.set(0, 4, -5); escena.add(pared);
    const ven = caja(3, 2, 0.1, sc.luz === 'noche' ? '#1e2638' : '#bfe0f5', { brillo: 0.3 }); ven.position.set(3.5, 4, -4.85); escena.add(ven);
  }
  if (m === 'espacio') add(particulas({ cuantas: 1500, radio: 80, alto: 160, tam: E === 'ps2' ? 0.4 : 0.18 }), 0, -80, 0);
  if (sc.estrellas) add(particulas({ cuantas: 600, radio: 60, alto: 40, tam: 0.12 }), 0, 15, 0);
  if (sc.lluvia) add(particulas({ cuantas: 1500, radio: 25, alto: 25, tam: 0.06, lluvia: 14, color: '#c9d6e6', op: 0.6 }), 0, 0, 0);
}

// ------------------------------------------------------------------ escena actual
let escena = null, camara = null, indice = -1, objetos = [];
const capaEtiquetas = document.getElementById('etiquetas');

function desechar(o) { o.traverse((n) => { n.geometry?.dispose(); const m = n.material; (Array.isArray(m) ? m : m ? [m] : []).forEach((x) => { x.map?.dispose(); x.dispose(); }); }); }

function construir(i) {
  if (escena) desechar(escena);
  const sc = C.escenas[i];
  escena = new THREE.Scene();
  mundo(escena, sc);
  const asp = W / H;
  if (E === 'plano') { const z = sc.camara?.[0]?.zoom || 8; camara = new THREE.OrthographicCamera(-z * asp / 2, z * asp / 2, z / 2, -z / 2, 0.1, 500); }
  else camara = new THREE.PerspectiveCamera(sc.camara?.[0]?.fov || 40, asp, 0.1, 600);
  capaEtiquetas.innerHTML = '';
  objetos = (sc.objetos || []).map((o) => {
    const g = (MODELOS[o.tipo] || MODELOS.vacio)(o);
    escena.add(g);
    let et = null;
    if (o.etiqueta) { et = document.createElement('div'); et.className = 'etiqueta ' + (o.etiquetaClase || ''); et.innerHTML = `<span>${String(o.etiqueta).replace(/</g, '&lt;')}</span>`; capaEtiquetas.appendChild(et); }
    if (o.tipo === 'persona') g.userData.posePrevia = o.pose || 'de_pie';
    return { o, g, et, materiales: (() => { const l = []; g.traverse((n) => { if (n.material) (Array.isArray(n.material) ? n.material : [n.material]).forEach((m) => { if (!l.includes(m)) l.push(m); }); }); return l; })() };
  });
  indice = i;
}

// Valor de una propiedad en el instante u (0-1 de la escena), a partir de sus claves.
function pista(o, prop, u, inicial) {
  let v = o[prop] ?? inicial, desde = v, tA = 0;
  const claves = (o.anim || []).filter((k) => k[prop] !== undefined);
  for (const k of claves) {
    const dur = k.dur ?? 0.12;
    if (u < k.t) break;
    const w = suave(clamp01((u - k.t) / dur));
    desde = v;
    v = Array.isArray(k[prop]) ? k[prop].map((x, i) => lerp(desde[i], x, w)) : (typeof k[prop] === 'number' ? lerp(desde, k[prop], w) : (w > 0.5 ? k[prop] : desde));
    if (w < 1) return v;
    tA = k.t;
  }
  return v;
}

function animarPersona(item, u, Tesc, dur) {
  const { o, g } = item;
  // posición: claves con pos (andando entre ellas)
  const claves = [{ t: 0, pos: o.pos || [0, 0, 0] }, ...(o.anim || []).filter((k) => k.pos)];
  let pos = new THREE.Vector3(...claves[0].pos), andando = false, correr = false, dist = 0, dir = null;
  for (let i = 1; i < claves.length; i++) {
    const a = claves[i - 1], b = claves[i], d = b.dur ?? 0.25;
    const pa = new THREE.Vector3(...(a.pos.length === 2 ? [a.pos[0], 0, a.pos[1]] : a.pos)), pb = new THREE.Vector3(...(b.pos.length === 2 ? [b.pos[0], 0, b.pos[1]] : b.pos));
    if (u < b.t) { pos = pa; break; }
    const w = clamp01((u - b.t) / d), ws = b.lineal ? w : suave(w);
    pos = pa.clone().lerp(pb, ws); dist += pa.distanceTo(pb) * ws;
    if (w < 1) { andando = !b.salto; correr = !!b.correr; dir = pb.clone().sub(pa); break; }
  }
  g.position.copy(pos);
  // orientación
  let ry = (o.rot?.[1] ?? 0) * RAD;
  const giro = pista(o, 'mira', u, null);
  if (dir && dir.lengthSq() > 1e-6) ry = Math.atan2(dir.x, dir.z);
  else if (typeof giro === 'number') ry = giro * RAD;
  g.rotation.y = ry;
  // pose
  let ultimaPose = o.pose || 'de_pie', tCambio = 0;
  for (const k of (o.anim || [])) if (k.pose && u >= k.t) { tCambio = k.t; ultimaPose = k.pose; }
  const previa = (() => { let p = o.pose || 'de_pie'; for (const k of (o.anim || [])) if (k.pose && k.t < tCambio) p = k.pose; return p; })();
  const mezclaU = clamp01((u - tCambio) * dur / 0.35);
  let v = mezclar(poseValores(previa, Tesc), poseValores(ultimaPose, Tesc), suave(mezclaU));
  if (andando) { const fase = (Tesc * (correr ? 11 : 7.5)); v = mezclar(v, andarValores(fase, correr), 1); }
  aplicarPose(g, v);
  const j = g.userData.rig;
  if (j.bocas) { // cara del muñeco: «cara» en el guion o según la pose; «habla» mueve la boca
    let cara = o.cara || CARA_POSE[ultimaPose] || 'feliz';
    for (const k of (o.anim || [])) if (k.cara && u >= k.t) cara = k.cara;
    let habla = !!o.habla;
    for (const k of (o.anim || [])) if (k.habla !== undefined && u >= k.t) habla = k.habla;
    const abre = habla && Math.sin(Tesc * 17) > 0.1;
    for (const k in j.bocas) j.bocas[k].visible = abre ? k === 'sorpresa' : k === cara;
    const ang = cara === 'enfadado' ? 0.35 : cara === 'triste' ? -0.3 : cara === 'sorpresa' ? 0 : 0;
    const alto = cara === 'sorpresa' ? 0.035 : 0;
    j.cejaI.rotation.z = Math.PI / 2 - ang; j.cejaD.rotation.z = Math.PI / 2 + ang;
    j.cejaI.position.y = j.cejaD.position.y = 0.15 + alto;
    const mx = pista(o, 'mirada', u, [0, 0]); // hacia dónde miran las pupilas
    j.pupilas.forEach((p, k) => { p.position.x = (k ? 1 : -1) * 0.14 + mx[0] * 0.03; p.position.y = -0.005 + mx[1] * 0.03; });
    // parpadeo
    const parp = ((Tesc + (o.pos?.[0] || 0)) % 3.1) < 0.09;
    j.pupilas.forEach((p) => { p.scale.y = parp ? 0.15 : 1.15; });
  }
  if (v.tumbado > 0.5) { g.rotation.z = Math.PI / 2; g.position.y += 0.2; } else g.rotation.z = 0;
  const e = o.esc ?? 1; g.scale.setScalar(e);
}

function animarObjeto(item, u, Tesc, dur) {
  const { o, g } = item;
  const p = pista(o, 'pos', u, [0, 0, 0]); g.position.set(p[0], p[1] ?? 0, p[2] ?? 0);
  const r = pista(o, 'rot', u, [0, 0, 0]); g.rotation.set(r[0] * RAD, r[1] * RAD + (o.gira ? o.gira * RAD * Tesc : 0), r[2] * RAD);
  let e = pista(o, 'esc', u, 1); e = Array.isArray(e) ? e : [e, e, e];
  let k = 1;
  if (o.late) k *= 1 + Math.sin(Tesc * (o.late[1] || 4)) * (o.late[0] || 0.06);
  if (o.flota) g.position.y += Math.sin(Tesc * 1.6 + (o.fase || 0)) * o.flota;
  g.scale.set(e[0] * k, e[1] * k, e[2] * k);
  if (g.userData.crece && o.dibuja !== false) { const a0 = o.aparece ?? 0; const w = clamp01((u - a0) * dur / 0.5); g.userData.crece.scale.set(1, Math.max(0.001, suave(w)), 1); }
}

function visibilidad(item, u, dur) {
  const { o, g } = item;
  const a = o.aparece ?? -1, d = o.desaparece ?? 2;
  let s = 1;
  if (u < a) s = 0;
  else if (a >= 0 && !g.userData.crece) s = rebote(clamp01((u - a) * dur / 0.4));
  if (u >= d) s = 1 - clamp01((u - d) * dur / 0.3);
  g.visible = s > 0.001;
  if (s < 1 && g.visible && !g.userData.crece) g.scale.multiplyScalar(Math.max(0.001, s));
  const op = pista(o, 'op', u, o.op ?? 1);
  if (op < 1 || o.op !== undefined) item.materiales.forEach((m) => { m.transparent = true; m.opacity = op * (m.userData.opBase ?? (m.userData.opBase = m.opacity)); });
  return s;
}

const v3 = new THREE.Vector3();
function colocarEtiqueta(item, u, s) {
  const { o, g, et } = item;
  if (!et) return;
  const t0 = o.etiquetaT ?? o.aparece ?? 0, t1 = o.etiquetaHasta ?? o.desaparece ?? 2;
  const w = clamp01((u - t0) * C.escenas[indice].duracion / 0.3) * (u < t1 ? 1 : 1 - clamp01((u - t1) * C.escenas[indice].duracion / 0.25));
  g.getWorldPosition(v3); const off = o.etiquetaPos || [0, 1.2, 0]; v3.x += off[0]; v3.y += off[1]; v3.z += off[2];
  v3.project(camara);
  const x = (v3.x + 1) / 2 * W, y = (1 - v3.y) / 2 * H;
  et.style.left = x + 'px'; et.style.top = y + 'px';
  et.style.opacity = w * (s > 0 ? 1 : 0); et.style.transform = `translate(-50%,-100%) scale(${0.85 + 0.15 * rebote(w)})`;
}

function moverCamara(sc, u) {
  const cl = sc.camara && sc.camara.length ? sc.camara : [{ t: 0, pos: [0, 4, 12], mira: [0, 1, 0] }];
  let a = cl[0], b = cl[0];
  for (let i = 0; i < cl.length; i++) { if (u >= cl[i].t) { a = cl[i]; b = cl[i + 1] || cl[i]; } }
  const w = b === a ? 0 : suave(clamp01((u - a.t) / Math.max(1e-6, b.t - a.t)));
  const pos = a.pos.map((x, i) => lerp(x, b.pos[i], w)), mira = (a.mira || [0, 1, 0]).map((x, i) => lerp(x, (b.mira || a.mira || [0, 1, 0])[i], w));
  if (a.orbita) { // vuelta alrededor de "mira"
    const ang = (a.orbita * RAD) * (u - a.t) / Math.max(1e-6, (b.t - a.t) || 1) + Math.atan2(pos[0] - mira[0], pos[2] - mira[2]);
    const r = Math.hypot(pos[0] - mira[0], pos[2] - mira[2]); pos[0] = mira[0] + Math.sin(ang) * r; pos[2] = mira[2] + Math.cos(ang) * r;
  }
  if (sc.temblor) { pos[0] += Math.sin(u * 97) * sc.temblor; pos[1] += Math.cos(u * 71) * sc.temblor; }
  camara.position.set(...pos); camara.lookAt(...mira);
  if (E === 'plano') { const z = lerp(a.zoom || 8, b.zoom || a.zoom || 8, w), asp = W / H; camara.left = -z * asp / 2; camara.right = z * asp / 2; camara.top = z / 2; camara.bottom = -z / 2; }
  else camara.fov = lerp(a.fov || 40, b.fov || a.fov || 40, w);
  camara.updateProjectionMatrix();
}

function localizar(T) {
  const n = C.escenas.length;
  for (let i = 0; i < n; i++) { const s = C.escenas[i]; if (T < s.inicio + s.duracion || i === n - 1) return i; }
  return 0;
}

window.pintar = function (T) {
  const i = localizar(T), sc = C.escenas[i];
  if (i !== indice) construir(i);
  const Tesc = T - sc.inicio, u = clamp01(Tesc / sc.duracion);
  moverCamara(sc, u);
  for (const it of objetos) {
    if (it.o.tipo === 'persona') animarPersona(it, u, Tesc, sc.duracion); else animarObjeto(it, u, Tesc, sc.duracion);
    const s = visibilidad(it, u, sc.duracion);
    it.g.userData.vivo?.(T);
    colocarEtiqueta(it, u, s);
  }
  renderer.render(escena, camara);
  window.capas?.(T, i, u);
  return i;
};
window.listo = true;
