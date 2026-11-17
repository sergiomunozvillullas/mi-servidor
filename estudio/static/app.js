'use strict';
/* Estudio Ritmo — app para hacer beats en el navegador (Web Audio, sin dependencias).
   La tonalidad manda: melodía, acordes y bajo SOLO pueden usar notas de la escala elegida. */

/* =================== Utilidades =================== */
const $ = s => document.querySelector(s);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
function el(tag, attrs = {}, ...hijos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === false || v == null) continue;
    if (k === 'class') e.className = v;
    else if (k === 'html') e.innerHTML = v;
    else if (k.startsWith('on')) e[k] = v;
    else if (k === 'style') e.style.cssText = v;
    else e.setAttribute(k, v === true ? '' : v);
  }
  for (const h of hijos.flat()) if (h != null && h !== false) e.append(h);
  return e;
}
const svg = (d, vb = '0 0 24 24') => `<svg viewBox="${vb}" aria-hidden="true">${d}</svg>`;
const ICO = {
  play: svg('<path d="M7 4.5v15a1 1 0 0 0 1.5.86l12.5-7.5a1 1 0 0 0 0-1.72L8.5 3.64A1 1 0 0 0 7 4.5z"/>'),
  pausa: svg('<rect x="5.5" y="4" width="4.5" height="16" rx="1.2"/><rect x="14" y="4" width="4.5" height="16" rx="1.2"/>'),
  deshacer: svg('<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>'),
  mas: svg('<circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/>'),
  flecha: svg('<path d="m9 6 6 6-6 6"/>'),
  logo: '<svg viewBox="0 0 24 24"><path d="M5 17V8m4.7 9V4m4.6 13v-6M19 17v-7" stroke="#000" stroke-width="2.6" stroke-linecap="round" fill="none"/></svg>',
  beat: svg('<rect x="3" y="3" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="2"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="2"/>'),
  mel: svg('<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>'),
  acordes: svg('<rect x="2.5" y="4" width="19" height="16" rx="2.5"/><path d="M8 4v10M16 4v10M12 14v6M8 14v6M16 14v6"/>'),
  mezcla: svg('<path d="M6 4v16M12 4v16M18 4v16"/><circle cx="6" cy="14" r="2.2" fill="currentColor"/><circle cx="12" cy="8" r="2.2" fill="currentColor"/><circle cx="18" cy="15" r="2.2" fill="currentColor"/>'),
  cancion: svg('<rect x="2.5" y="6" width="5" height="12" rx="1.5"/><rect x="9.5" y="6" width="5" height="12" rx="1.5"/><rect x="16.5" y="6" width="5" height="12" rx="1.5"/>'),
};

/* =================== Música =================== */
const NOTAS_ES = ['Do', 'Do#', 'Re', 'Re#', 'Mi', 'Fa', 'Fa#', 'Sol', 'Sol#', 'La', 'La#', 'Si'];
const NOTAS_EN = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
const ESCALAS = {
  menor:      { nombre: 'Menor', desc: 'Oscura y emotiva — la más usada en trap y rap', i: [0, 2, 3, 5, 7, 8, 10] },
  pentaMenor: { nombre: 'Pentatónica menor', desc: 'Solo 5 notas: todo suena bien', i: [0, 3, 5, 7, 10], padre: 'menor' },
  mayor:      { nombre: 'Mayor', desc: 'Alegre y brillante — pop, reggaetón alegre', i: [0, 2, 4, 5, 7, 9, 11] },
  pentaMayor: { nombre: 'Pentatónica mayor', desc: 'Solo 5 notas, alegre y fácil', i: [0, 2, 4, 7, 9], padre: 'mayor' },
  frigia:     { nombre: 'Frigia', desc: 'Muy oscura — drill y trap duro', i: [0, 1, 3, 5, 7, 8, 10] },
  armonica:   { nombre: 'Menor armónica', desc: 'Épica, sonido oriental', i: [0, 2, 3, 5, 7, 8, 11] },
  dorica:     { nombre: 'Dórica', desc: 'Suave y elegante — lo-fi y R&B', i: [0, 2, 3, 5, 7, 9, 10] },
  blues:      { nombre: 'Blues', desc: 'Con la "nota triste" del blues', i: [0, 3, 5, 6, 7, 10], padre: 'menor' },
};
const escala = () => ESCALAS[P.escala] || ESCALAS.menor;
const escalaAcordes = () => { const e = escala(); return e.padre ? ESCALAS[e.padre] : e; };
function midiGrado(g, oct, iv = escala().i) {
  const n = iv.length, o = Math.floor(g / n), r = ((g % n) + n) % n;
  return 12 * (oct + 1) + P.tono + 12 * o + iv[r];
}
const nombreNota = m => NOTAS_ES[m % 12];
const mtof = m => 440 * Math.pow(2, (m - 69) / 12);
const nombreTono = () => `${NOTAS_ES[P.tono]} ${escala().nombre.toLowerCase()}`;
const ROMANOS = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII'];

function gradosAcorde(d) { return P.acordes.septimas ? [d, d + 2, d + 4, d + 6] : [d, d + 2, d + 4]; }
function infoAcorde(d) {
  const iv = escalaAcordes().i, ns = gradosAcorde(d).map(g => midiGrado(g, 4, iv));
  const tercera = (ns[1] - ns[0]) % 12, quinta = (ns[2] - ns[0]) % 12;
  const tipo = tercera === 3 ? (quinta === 6 ? 'dis' : 'menor') : (quinta === 8 ? 'aum' : 'mayor');
  const raiz = ns[0] % 12;
  let suf = { menor: 'm', mayor: '', dis: 'dim', aum: 'aug' }[tipo];
  if (ns[3] !== undefined) { const s7 = (ns[3] - ns[0]) % 12; suf += s7 === 11 ? (tipo === 'mayor' ? 'maj7' : '(maj7)') : '7'; }
  const rom = tipo === 'mayor' || tipo === 'aum' ? ROMANOS[d] : ROMANOS[d].toLowerCase();
  return { nombre: NOTAS_EN[raiz] + suf, es: NOTAS_ES[raiz] + ' ' + { menor: 'menor', mayor: 'mayor', dis: 'disminuido', aum: 'aumentado' }[tipo], tipo, rom: rom + (tipo === 'dis' ? '°' : '') };
}
function notasAcorde(d) {
  const iv = escalaAcordes().i;
  return gradosAcorde(d).map(g => { let n = midiGrado(g, 4, iv); while (n >= 72) n -= 12; while (n < 53) n += 12; return n; }).sort((a, b) => a - b);
}
function notaBajo(d) { let n = midiGrado(d, 2, escalaAcordes().i); while (n >= 45) n -= 12; while (n < 33) n += 12; return n; }

/* =================== Sonidos =================== */
const BATERIA = [
  { id: 'kick', nombre: 'Bombo', color: '#ff2d3f' }, { id: 'snare', nombre: 'Caja', color: '#ff5a4f' },
  { id: 'clap', nombre: 'Palmas', color: '#ff8a5c' }, { id: 'hat', nombre: 'Charles', color: '#ffb86b' },
  { id: 'ohat', nombre: 'Abierto', color: '#d8d8dc' }, { id: 'tom', nombre: 'Tom', color: '#a0a0a8' },
  { id: 'perc', nombre: 'Perc', color: '#6e6e76' },
];
const KITS = {
  trap:    { nombre: 'Trap', filtro: 18000, p: { kick: [-3, 1.7, 0.8], snare: [3, 0.8, 0.7], clap: [1, 1.1, 0.6], hat: [3, 0.6, 0.9], ohat: [2, 0.7, 0.8], tom: [4, 1, 0.5], perc: [2, 0.6, 0.6] } },
  boombap: { nombre: 'Boom bap', filtro: 9000, p: { kick: [0, 1, 0.9], snare: [-2, 1.3, 0.3], clap: [-1, 1, 0.4], hat: [-3, 1.3, 0.3], ohat: [-2, 1, 0.3], tom: [0, 1, 0.5], perc: [-2, 0.8, 0.4] } },
  house:   { nombre: 'House', filtro: 18000, p: { kick: [1, 1.1, 0.7], snare: [0, 1, 0.6], clap: [0, 1.3, 0.6], hat: [0, 1, 0.7], ohat: [0, 1.2, 0.7], tom: [2, 1, 0.5], perc: [0, 1, 0.6] } },
  lofi:    { nombre: 'Lo-fi', filtro: 3200, p: { kick: [-1, 0.9, 0.2], snare: [-4, 1, 0.2], clap: [-3, 1, 0.2], hat: [-5, 0.8, 0.1], ohat: [-4, 0.8, 0.1], tom: [-2, 1, 0.3], perc: [-3, 0.8, 0.2] } },
};
// x = golpe · 2/3 = redoble · . = nada
const RITMOS = {
  trap: [
    { kick: 'x......x..x.....', clap: '........x.......', hat: 'x.x.x.x.x.x.x3x.' },
    { kick: 'x.....x...x..x..', clap: '........x.......', hat: 'x.xxx.x.x.x.x2x.', perc: '...........x....' },
    { kick: 'x..x......x.....', snare: '........x.......', hat: 'x.x.x.x2x.x.x.x3', ohat: '......x.........' },
  ],
  boombap: [
    { kick: 'x.......x.x.....', snare: '....x.......x...', hat: 'x.x.x.x.x.x.x.x.' },
    { kick: 'x..x....x.x...x.', snare: '....x.......x..x', hat: 'x.xxx.x.x.xxx.x.' },
  ],
  house: [
    { kick: 'x...x...x...x...', clap: '....x.......x...', hat: 'x.x.x.x.x.x.x.x.', ohat: '..x...x...x...x.' },
    { kick: 'x...x...x...x...', clap: '....x.......x...', hat: 'xxxxxxxxxxxxxxxx', perc: '..x.....x.x.....' },
  ],
  lofi: [
    { kick: 'x......x..x.....', snare: '....x.......x...', hat: 'x.x.x.x.x.x.x.x.' },
    { kick: 'x.........x..x..', snare: '....x.......x...', hat: 'x.xxx.x.x.xxx.x.' },
  ],
};
const B = { onda: 'triangle', oct: 0, cut: 3000, res: 1, env: 0.6, att: 0.005, dec: 0.4, sus: 0.4, rel: 0.3, det: 6, vib: 0, drive: 0, punch: 0 };
const PRESETS = {
  Pluck:       { ...B, onda: 'sawtooth', att: 0.002, dec: 0.22, sus: 0, rel: 0.25, cut: 900, res: 4, env: 3, det: 8 },
  Campana:     { ...B, onda: 'sine', oct: 1, att: 0.002, dec: 0.9, sus: 0, rel: 1.2, cut: 8000, env: 0, det: 3 },
  Lead:        { ...B, onda: 'square', att: 0.01, dec: 0.2, sus: 0.6, rel: 0.15, cut: 2600, res: 3, env: 0.8, det: 10, vib: 12 },
  Flauta:      { ...B, onda: 'sine', att: 0.07, dec: 0.3, sus: 0.85, rel: 0.25, cut: 5000, env: 0, det: 0, vib: 18 },
  Piano:       { ...B, onda: 'triangle', att: 0.003, dec: 0.7, sus: 0.2, rel: 0.4, cut: 3200, det: 4 },
  Supersaw:    { ...B, onda: 'supersaw', att: 0.01, dec: 0.3, sus: 0.7, rel: 0.3, cut: 4500, env: 0.5, det: 22 },
  Chip:        { ...B, onda: 'square', att: 0.002, dec: 0.1, sus: 0.7, rel: 0.05, cut: 16000, res: 0, env: 0, det: 0 },
  Pad:         { ...B, onda: 'sawtooth', att: 0.5, dec: 0.8, sus: 0.75, rel: 1.2, cut: 1300, env: 0.3, det: 18 },
  Keys:        { ...B, onda: 'triangle', att: 0.004, dec: 0.9, sus: 0.35, rel: 0.5, cut: 2200, env: 0.8, det: 5, vib: 4 },
  'Órgano':    { ...B, onda: 'square', att: 0.01, dec: 0.1, sus: 1, rel: 0.08, cut: 1800, res: 0, env: 0, det: 3, vib: 6 },
  '808':       { ...B, onda: 'sine', att: 0.002, dec: 1.4, sus: 0.45, rel: 0.35, cut: 3000, env: 0, det: 0, drive: 0.25, punch: 1.2 },
  '808 sucio': { ...B, onda: 'sine', att: 0.002, dec: 1.2, sus: 0.5, rel: 0.3, cut: 2500, env: 0, det: 0, drive: 0.75, punch: 1.5 },
  Sub:         { ...B, onda: 'sine', att: 0.005, dec: 0.5, sus: 0.8, rel: 0.15, cut: 1200, env: 0, det: 0 },
  'Bajo synth':{ ...B, onda: 'sawtooth', att: 0.004, dec: 0.25, sus: 0.55, rel: 0.12, cut: 650, res: 6, env: 1.3, det: 6 },
  Reese:       { ...B, onda: 'supersaw', att: 0.01, dec: 0.4, sus: 0.8, rel: 0.2, cut: 900, res: 2, env: 0.3, det: 26, drive: 0.2 },
};
const LISTA_SONIDOS = {
  mel: ['Pluck', 'Campana', 'Lead', 'Flauta', 'Piano', 'Supersaw', 'Chip'],
  acordes: ['Pad', 'Piano', 'Keys', 'Supersaw', 'Pluck', 'Órgano'],
  bajo: ['808', '808 sucio', 'Sub', 'Bajo synth', 'Reese'],
};
const CAPAS = [
  { id: 'bateria', nombre: 'Batería' }, { id: 'mel', nombre: 'Melodía' },
  { id: 'acordes', nombre: 'Acordes' }, { id: 'bajo', nombre: 'Bajo 808' },
];
const PROGRESIONES = [
  { nombre: 'Oscura', g: [0, 5, 2, 6] }, { nombre: 'Emotiva', g: [5, 3, 0, 4] }, { nombre: 'Pop', g: [0, 4, 5, 3] },
  { nombre: 'Épica', g: [0, 6, 5, 6] }, { nombre: 'Drill', g: [0, 0, 5, 4] }, { nombre: 'Lo-fi', g: [1, 4, 0, 0] },
];

/* =================== Proyecto =================== */
const pasosVacios = () => Object.fromEntries(BATERIA.map(d => [d.id, Array(16).fill(0)]));
function escenaVacia(i) {
  return { nombre: ['Intro', 'Estribillo', 'Verso', 'Final'][i], pasos: pasosVacios(), mel: { len: 64, notas: [] },
    capas: { bateria: true, mel: true, acordes: true, bajo: true } };
}
function proyectoBase() {
  const p = {
    version: 2, nombre: 'Mi beat', bpm: 140, swing: 0, tono: 9, escala: 'menor', kit: 'trap',
    bateria: Object.fromEntries(BATERIA.map(d => [d.id, { vol: 0.8, tono: 0, dec: 1, color: 0.5 }])),
    escenas: [0, 1, 2, 3].map(escenaVacia),
    acordes: { slots: [0, 5, 2, 6], estilo: 'largo', septimas: false },
    bajo: { estilo: 'bombo' },
    sonidos: { mel: { preset: 'Pluck', p: { ...PRESETS.Pluck } }, acordes: { preset: 'Pad', p: { ...PRESETS.Pad } }, bajo: { preset: '808', p: { ...PRESETS['808'] } } },
    mezcla: { master: { vol: 0.85 }, bateria: { vol: 0.85, eco: 0, rev: 0.05, mute: false }, mel: { vol: 0.7, eco: 0.25, rev: 0.3, mute: false },
      acordes: { vol: 0.55, eco: 0, rev: 0.35, mute: false }, bajo: { vol: 0.85, eco: 0, rev: 0, mute: false } },
    cancion: [],
  };
  p.bateria.hat.vol = 0.55; p.bateria.ohat.vol = 0.5; p.bateria.perc.vol = 0.6;
  aplicarKit(p, 'trap');
  return p;
}
function aplicarKit(p, kit) {
  p.kit = kit;
  for (const [id, [tono, dec, color]] of Object.entries(KITS[kit].p)) Object.assign(p.bateria[id], { tono, dec, color });
}
function ponerRitmo(esc, r) {
  esc.pasos = pasosVacios();
  for (const [id, txt] of Object.entries(r)) esc.pasos[id] = [...txt].map(c => c === 'x' ? 1 : c === '2' ? 2 : c === '3' ? 3 : 0);
}
function proyectoDemo() {
  const p = proyectoBase(); p.nombre = 'Mi primer beat';
  const [a, b] = p.escenas;
  ponerRitmo(a, { hat: 'x.x.x.x.x.x.x.x.' });
  ponerRitmo(b, RITMOS.trap[0]);
  const notas = [[0, 11, 2], [3, 9, 1], [4, 11, 2], [6, 14, 2], [10, 11, 2], [12, 9, 4],
    [16, 12, 2], [19, 11, 1], [20, 9, 2], [22, 7, 2], [26, 9, 2], [28, 11, 4],
    [32, 13, 2], [35, 11, 1], [36, 9, 2], [38, 11, 2], [42, 13, 2], [44, 14, 4],
    [48, 13, 2], [51, 12, 1], [52, 10, 2], [54, 8, 2], [58, 10, 2], [60, 11, 4]].map(([s, g, l]) => ({ s, g, l }));
  a.mel.notas = notas.map(n => ({ ...n })); b.mel.notas = notas.map(n => ({ ...n }));
  a.capas.bajo = false;
  p.cancion = [0, 1, 1, 0, 1];
  return p;
}
function normalizar(p) {
  if (!p || p.version !== 2) return null;
  const base = proyectoBase();
  for (const k of Object.keys(base)) if (p[k] === undefined) p[k] = base[k];
  for (const d of BATERIA) p.bateria[d.id] = { ...base.bateria[d.id], ...(p.bateria[d.id] || {}) };
  p.escenas = [0, 1, 2, 3].map(i => {
    const e = { ...escenaVacia(i), ...(p.escenas[i] || {}) };
    for (const d of BATERIA) if (!Array.isArray(e.pasos[d.id])) e.pasos[d.id] = Array(16).fill(0);
    e.capas = { ...escenaVacia(i).capas, ...e.capas };
    return e;
  });
  for (const c of ['mel', 'acordes', 'bajo']) p.sonidos[c] = { preset: p.sonidos[c]?.preset || '', p: { ...B, ...(p.sonidos[c]?.p || base.sonidos[c].p) } };
  for (const c of ['master', 'bateria', 'mel', 'acordes', 'bajo']) p.mezcla[c] = { ...base.mezcla[c], ...(p.mezcla[c] || {}) };
  p.cancion = (p.cancion || []).filter(i => i >= 0 && i < 4);
  p.bpm = clamp(+p.bpm || 140, 50, 200);
  if (!KITS[p.kit]) p.kit = 'trap';
  return p;
}

let P = proyectoDemo();
let escSel = 1;            // escena que se edita
let pestana = 'beat';
let melPagina = 0, slotSel = 0;
const abiertos = {};       // paneles "Ajustar el sintetizador" desplegados
const durPaso = () => 60 / P.bpm / 4;

/* Historial para deshacer */
let historia = [];
function antes() { historia.push(JSON.stringify(P)); if (historia.length > 80) historia.shift(); actualizarDeshacer(); }
function deshacer() {
  if (!historia.length) return;
  P = normalizar(JSON.parse(historia.pop())); actualizarDeshacer(); aplicarMezcla(G); guardarLocal(); render(); aviso('Deshecho');
}
function actualizarDeshacer() { const b = $('#b-deshacer'); if (b) b.disabled = !historia.length; }

/* =================== Motor de audio =================== */
let ctx = null, G = null;
function crearRuido(c) {
  const b = c.createBuffer(1, c.sampleRate, c.sampleRate), d = b.getChannelData(0);
  for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  return b;
}
function crearImpulso(c, seg = 2.6) {
  const n = Math.floor(c.sampleRate * seg), b = c.createBuffer(2, n, c.sampleRate);
  for (let ch = 0; ch < 2; ch++) { const d = b.getChannelData(ch); for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / n, 3.2); }
  return b;
}
function crearGrafo(c, medir) {
  const g = { c, ruido: crearRuido(c), bus: {}, drum: {}, ohat: [], curvas: new Map() };
  const m = { entrada: c.createGain(), vol: c.createGain(), comp: c.createDynamicsCompressor() };
  m.comp.threshold.value = -8; m.comp.ratio.value = 10; m.comp.attack.value = 0.003; m.comp.release.value = 0.12;
  m.entrada.connect(m.vol).connect(m.comp).connect(c.destination);
  if (medir) { m.an = c.createAnalyser(); m.an.fftSize = 512; m.comp.connect(m.an); }
  g.master = m;
  g.eco = { entrada: c.createGain(), delay: c.createDelay(2), fb: c.createGain(), filtro: c.createBiquadFilter() };
  g.eco.filtro.type = 'lowpass'; g.eco.filtro.frequency.value = 3500; g.eco.fb.gain.value = 0.38;
  g.eco.entrada.connect(g.eco.delay); g.eco.delay.connect(g.eco.filtro).connect(g.eco.fb).connect(g.eco.delay);
  g.eco.filtro.connect(m.entrada);
  g.rev = { entrada: c.createGain(), conv: c.createConvolver() };
  g.rev.conv.buffer = crearImpulso(c); g.rev.entrada.connect(g.rev.conv).connect(m.entrada);
  for (const cp of CAPAS) {
    const b = { entrada: c.createGain(), filtro: c.createBiquadFilter(), vol: c.createGain(), eco: c.createGain(), rev: c.createGain() };
    b.filtro.type = 'lowpass'; b.filtro.frequency.value = 20000;
    b.entrada.connect(b.filtro).connect(b.vol).connect(m.entrada);
    b.vol.connect(b.eco).connect(g.eco.entrada); b.vol.connect(b.rev).connect(g.rev.entrada);
    if (medir) { b.an = c.createAnalyser(); b.an.fftSize = 256; b.vol.connect(b.an); }
    g.bus[cp.id] = b;
  }
  for (const d of BATERIA) { g.drum[d.id] = c.createGain(); g.drum[d.id].connect(g.bus.bateria.entrada); }
  aplicarMezcla(g);
  return g;
}
function aplicarMezcla(g) {
  if (!g) return;
  const t = g.c.currentTime, offline = typeof OfflineAudioContext !== 'undefined' && g.c instanceof OfflineAudioContext;
  const fija = offline ? (pa, v) => { pa.value = v; } : (pa, v) => pa.setTargetAtTime(v, t, 0.015);
  const mz = P.mezcla;
  fija(g.master.vol.gain, mz.master.vol * mz.master.vol * 1.3);
  fija(g.eco.delay.delayTime, durPaso() * 3);
  for (const cp of CAPAS) {
    const b = g.bus[cp.id], x = mz[cp.id];
    fija(b.vol.gain, x.mute ? 0 : x.vol * x.vol * 1.4); fija(b.eco.gain, x.eco); fija(b.rev.gain, x.rev * 0.8);
  }
  fija(g.bus.bateria.filtro.frequency, KITS[P.kit]?.filtro || 18000);
  for (const d of BATERIA) fija(g.drum[d.id].gain, P.bateria[d.id].vol * P.bateria[d.id].vol);
}
function envolvente(gn, t, vel, ataque, caida) {
  gn.gain.setValueAtTime(0.0001, t);
  gn.gain.exponentialRampToValueAtTime(Math.max(vel, 0.001), t + ataque);
  gn.gain.exponentialRampToValueAtTime(0.0001, t + ataque + caida);
}
function tocarBateria(g, id, t, vel = 0.9) {
  const c = g.c, p = P.bateria[id], salida = g.drum[id], dec = p.dec ?? 1, tono = Math.pow(2, (p.tono || 0) / 12), col = p.color ?? 0.5;
  const ruido = (desde = 0) => { const r = c.createBufferSource(); r.buffer = g.ruido; r.start(t, desde); return r; };
  switch (id) {
    case 'kick': {
      const o = c.createOscillator(), gn = c.createGain();
      o.frequency.setValueAtTime(170 * tono, t); o.frequency.exponentialRampToValueAtTime(46 * tono, t + 0.08 + 0.04 * dec);
      envolvente(gn, t, vel, 0.003, 0.42 * dec); o.connect(gn).connect(salida); o.start(t); o.stop(t + 0.5 * dec + 0.1);
      const r = ruido(), hp = c.createBiquadFilter(), gc = c.createGain();
      hp.type = 'highpass'; hp.frequency.value = 2500; envolvente(gc, t, vel * 0.5 * col, 0.001, 0.012);
      r.connect(hp).connect(gc).connect(salida); r.stop(t + 0.05);
      break;
    }
    case 'snare': {
      const o = c.createOscillator(), go = c.createGain(); o.type = 'triangle';
      o.frequency.setValueAtTime(220 * tono, t); o.frequency.exponentialRampToValueAtTime(160 * tono, t + 0.1);
      envolvente(go, t, vel * 0.7, 0.002, 0.11 * dec); o.connect(go).connect(salida); o.start(t); o.stop(t + 0.3 * dec + 0.05);
      const r = ruido(), hp = c.createBiquadFilter(), gr = c.createGain();
      hp.type = 'highpass'; hp.frequency.value = 900 + 2000 * col; envolvente(gr, t, vel * 0.8, 0.002, 0.2 * dec);
      r.connect(hp).connect(gr).connect(salida); r.stop(t + 0.3 * dec + 0.05);
      break;
    }
    case 'clap': {
      const r = ruido(), bp = c.createBiquadFilter(), gn = c.createGain();
      bp.type = 'bandpass'; bp.frequency.value = 1100 * tono + 800 * col; bp.Q.value = 0.9;
      gn.gain.setValueAtTime(0.0001, t);
      [0, 0.011, 0.022].forEach(d => { gn.gain.setValueAtTime(vel, t + d); gn.gain.exponentialRampToValueAtTime(vel * 0.15, t + d + 0.009); });
      gn.gain.setValueAtTime(vel * 0.8, t + 0.031); gn.gain.exponentialRampToValueAtTime(0.0001, t + 0.031 + 0.2 * dec);
      r.connect(bp).connect(gn).connect(salida); r.stop(t + 0.3 * dec + 0.1);
      break;
    }
    case 'hat': case 'ohat': {
      const abierto = id === 'ohat';
      const r = ruido(Math.random() * 0.5), hp = c.createBiquadFilter(), pk = c.createBiquadFilter(), gn = c.createGain();
      hp.type = 'highpass'; hp.frequency.value = 6500 * tono; pk.type = 'peaking'; pk.frequency.value = 10000; pk.gain.value = 6 * col;
      const largo = (abierto ? 0.32 : 0.045) * dec;
      envolvente(gn, t, vel * 0.6, 0.001, largo);
      r.connect(hp).connect(pk).connect(gn).connect(salida); r.stop(t + largo + 0.05);
      if (abierto) g.ohat = [gn];
      else for (const og of g.ohat) { og.gain.cancelScheduledValues(t); og.gain.setTargetAtTime(0.0001, t, 0.008); }
      break;
    }
    case 'tom': {
      const o = c.createOscillator(), gn = c.createGain();
      o.frequency.setValueAtTime(150 * tono, t); o.frequency.exponentialRampToValueAtTime(85 * tono, t + 0.3 * dec);
      envolvente(gn, t, vel, 0.003, 0.35 * dec); o.connect(gn).connect(salida); o.start(t); o.stop(t + 0.45 * dec + 0.05);
      break;
    }
    default: {
      const gn = c.createGain(), bp = c.createBiquadFilter();
      bp.type = 'bandpass'; bp.frequency.value = 800 * tono; bp.Q.value = 1 + 3 * col;
      [540, 800].forEach(f => { const o = c.createOscillator(); o.type = 'square'; o.frequency.value = f * tono; o.connect(bp); o.start(t); o.stop(t + 0.4 * dec + 0.05); });
      envolvente(gn, t, vel * 0.5, 0.002, 0.28 * dec); bp.connect(gn).connect(salida);
    }
  }
}
function curvaDrive(g, k) {
  const clave = Math.round(k * 20);
  if (!g.curvas.has(clave)) {
    const n = 1024, cv = new Float32Array(n), a = 1 + clave * 1.5;
    for (let i = 0; i < n; i++) { const x = i / (n - 1) * 2 - 1; cv[i] = Math.tanh(a * x) / Math.tanh(a); }
    g.curvas.set(clave, cv);
  }
  return g.curvas.get(clave);
}
function tocarSynth(g, p, salida, t, nota, dur, vel = 0.8) {
  const c = g.c, f = mtof(nota + 12 * Math.round(p.oct || 0));
  const att = Math.max(0.002, p.att ?? 0.01), dec = Math.max(0.01, p.dec ?? 0.2), sus = clamp(p.sus ?? 0.5, 0, 1), rel = Math.max(0.01, p.rel ?? 0.2);
  const fil = c.createBiquadFilter(), amp = c.createGain();
  fil.type = 'lowpass'; fil.Q.value = p.res ?? 1;
  const corte = clamp(p.cut ?? 2000, 40, 18000);
  fil.frequency.setValueAtTime(clamp(corte * (1 + (p.env ?? 0) * 4), 40, 18000), t);
  fil.frequency.setTargetAtTime(corte, t + 0.003, (att + dec) / 3 + 0.01);
  const fin = t + Math.max(dur, att);
  amp.gain.setValueAtTime(0, t);
  amp.gain.linearRampToValueAtTime(vel * 0.3, t + att);
  amp.gain.setTargetAtTime(vel * 0.3 * sus, t + att, dec / 3);
  amp.gain.setTargetAtTime(0, fin, rel / 4);
  const ss = p.onda === 'supersaw';
  const voces = ss ? [-1, -0.4, 0, 0.4, 1] : (p.det || 0) > 0 ? [-1, 1] : [0];
  let lfo = null;
  if ((p.vib || 0) > 0) {
    const o = c.createOscillator(), prof = c.createGain();
    o.frequency.value = 5.5; prof.gain.setValueAtTime(0, t); prof.gain.linearRampToValueAtTime(p.vib, t + 0.25);
    o.connect(prof); o.start(t); o.stop(fin + rel + 0.1); lfo = prof;
  }
  const mezcla = c.createGain(); mezcla.gain.value = voces.length > 2 ? 0.5 : voces.length === 2 ? 0.8 : 1;
  for (const d of voces) {
    const o = c.createOscillator(); o.type = ss ? 'sawtooth' : (p.onda || 'sawtooth');
    if (p.punch) { o.frequency.setValueAtTime(f * (1 + p.punch), t); o.frequency.exponentialRampToValueAtTime(f, t + 0.045); }
    else o.frequency.value = f;
    o.detune.value = d * Math.max(p.det || 0, ss ? 12 : 0);
    if (lfo) lfo.connect(o.detune);
    o.connect(mezcla); o.start(t); o.stop(fin + rel + 0.1);
  }
  let cola = mezcla;
  if ((p.drive || 0) > 0.01) {
    const ws = c.createWaveShaper(); ws.curve = curvaDrive(g, p.drive); ws.oversample = '2x';
    const pre = c.createGain(); pre.gain.value = 1 + p.drive * 3;
    cola.connect(pre).connect(ws); cola = ws;
  }
  cola.connect(fil).connect(amp).connect(salida);
}
const tocarCapa = (g, capa, t, nota, dur, vel) => tocarSynth(g, P.sonidos[capa].p, g.bus[capa].entrada, t, nota, dur, vel);

/* =================== Secuenciador =================== */
const PASOS_ESCENA = 64;  // cada escena dura 4 compases
const GOLPES = { largo: [[0, 16]], golpes: [[0, 3], [3, 3], [6, 4], [10, 2], [12, 4]], negras: [[0, 3], [4, 3], [8, 3], [12, 3]] };
function pasoEscena(g, esc, s, t, dp) {
  const ds = s % 16, c = esc.capas;
  if (c.bateria) for (const d of BATERIA) {
    const v = esc.pasos[d.id][ds];
    if (v === 1) tocarBateria(g, d.id, t);
    else if (v > 1) for (let k = 0; k < v; k++) tocarBateria(g, d.id, t + k * dp / v, 0.9 - k * 0.12);
  }
  if (c.mel) {
    const ms = s % esc.mel.len;
    for (const n of esc.mel.notas) if (n.s === ms) tocarCapa(g, 'mel', t, midiGrado(n.g, 3), n.l * dp, 0.8);
  }
  const grado = P.acordes.slots[Math.floor(s / 16) % 4];
  if (grado == null) return;
  if (c.acordes) {
    const notas = notasAcorde(grado), est = P.acordes.estilo;
    if (est === 'arpegio') { if (ds % 2 === 0) tocarCapa(g, 'acordes', t, notas[(ds / 2) % notas.length], 2 * dp, 0.7); }
    else for (const [ini, l] of GOLPES[est] || GOLPES.largo) if (ini === ds) for (const n of notas) tocarCapa(g, 'acordes', t, n, l * dp * 0.95, 0.6);
  }
  if (c.bajo) {
    const raiz = notaBajo(grado), est = P.bajo.estilo;
    if (est === 'bombo') {
      const kick = esc.pasos.kick;
      if (kick[ds]) { let l = 1; while (ds + l < 16 && !kick[ds + l]) l++; tocarCapa(g, 'bajo', t, raiz, l * dp * 0.95, 0.9); }
    } else if (est === 'largo') { if (ds === 0) tocarCapa(g, 'bajo', t, raiz, 16 * dp * 0.97, 0.9); }
    else if (ds % 2 === 0) tocarCapa(g, 'bajo', t, raiz + (ds % 4 === 2 ? 12 : 0), dp * 1.6, 0.85);
  }
}
const modoReproduccion = () => (pestana === 'cancion' && P.cancion.length) ? 'cancion' : 'escena';
function posicion(paso, modo) {
  if (modo === 'cancion') {
    const q = paso % (P.cancion.length * PASOS_ESCENA), bloque = Math.floor(q / PASOS_ESCENA);
    return { ei: P.cancion[bloque], s: q % PASOS_ESCENA, bloque };
  }
  return { ei: escSel, s: paso % PASOS_ESCENA, bloque: -1 };
}
const desfaseSwing = paso => (paso % 2) ? durPaso() * (P.swing / 100) * 0.66 : 0;

const reloj = { sonando: false, paso: 0, siguiente: 0, timer: 0, cola: [], modo: 'escena' };
function programar() {
  const dp = durPaso();
  if (reloj.modo === 'cancion' && !P.cancion.length) reloj.modo = 'escena';
  while (reloj.siguiente < ctx.currentTime + 0.12) {
    const pos = posicion(reloj.paso, reloj.modo), t = reloj.siguiente + desfaseSwing(reloj.paso);
    pasoEscena(G, P.escenas[pos.ei], pos.s, t, dp);
    reloj.cola.push({ ...pos, t });
    reloj.paso++; reloj.siguiente += dp;
  }
}
async function asegurarAudio() {
  if (!ctx) { ctx = new (window.AudioContext || window.webkitAudioContext)({ latencyHint: 'interactive' }); G = crearGrafo(ctx, true); }
  if (ctx.state !== 'running') await ctx.resume();
}
async function play() {
  await asegurarAudio();
  if (reloj.sonando) return parar();
  reloj.sonando = true; reloj.cola = []; reloj.paso = 0; reloj.modo = modoReproduccion();
  reloj.siguiente = ctx.currentTime + 0.06;
  aplicarMezcla(G); programar();
  reloj.timer = setInterval(programar, 25);
  pintarPlay();
}
function parar() {
  reloj.sonando = false; clearInterval(reloj.timer); reloj.cola = [];
  pintarPlay(); marcarAhora(null);
}
function reiniciarSiSuena() { if (reloj.sonando) { parar(); play(); } }
function pintarPlay() {
  const b = $('#b-play'); if (!b) return;
  b.classList.toggle('on', reloj.sonando); b.innerHTML = reloj.sonando ? ICO.pausa : ICO.play;
  b.setAttribute('aria-label', reloj.sonando ? 'Pausa' : 'Reproducir');
}
async function probar(capa, grado = 0) {
  await asegurarAudio(); aplicarMezcla(G);
  const t = ctx.currentTime + 0.01;
  if (capa === 'mel') tocarCapa(G, 'mel', t, midiGrado(grado, 3), 0.4, 0.8);
  else if (capa === 'acordes') notasAcorde(grado).forEach(n => tocarCapa(G, 'acordes', t, n, 0.8, 0.6));
  else if (capa === 'bajo') tocarCapa(G, 'bajo', t, notaBajo(grado), 0.6, 0.9);
}

/* =================== Exportar WAV =================== */
async function exportarWav(modo) {
  await asegurarAudio();
  const dp = durPaso(), total = (modo === 'cancion' ? P.cancion.length : 1) * PASOS_ESCENA;
  if (!total) return aviso('La canción está vacía');
  aviso('Exportando…');
  const sr = 44100, off = new OfflineAudioContext(2, Math.ceil(sr * (total * dp + 3)), sr), g = crearGrafo(off, false);
  for (let i = 0; i < total; i++) { const pos = posicion(i, modo); pasoEscena(g, P.escenas[pos.ei], pos.s, 0.02 + i * dp + desfaseSwing(i), dp); }
  const buf = await off.startRendering(), n = buf.length, dv = new DataView(new ArrayBuffer(44 + n * 4));
  const esc = (o, s) => { for (let i = 0; i < s.length; i++) dv.setUint8(o + i, s.charCodeAt(i)); };
  esc(0, 'RIFF'); dv.setUint32(4, 36 + n * 4, true); esc(8, 'WAVE'); esc(12, 'fmt '); dv.setUint32(16, 16, true); dv.setUint16(20, 1, true);
  dv.setUint16(22, 2, true); dv.setUint32(24, sr, true); dv.setUint32(28, sr * 4, true); dv.setUint16(32, 4, true); dv.setUint16(34, 16, true);
  esc(36, 'data'); dv.setUint32(40, n * 4, true);
  const L = buf.getChannelData(0), R = buf.getChannelData(1);
  for (let i = 0, o = 44; i < n; i++, o += 4) { dv.setInt16(o, clamp(L[i], -1, 1) * 32767, true); dv.setInt16(o + 2, clamp(R[i], -1, 1) * 32767, true); }
  const a = el('a', { href: URL.createObjectURL(new Blob([dv], { type: 'audio/wav' })), download: `${P.nombre || 'beat'}${modo === 'cancion' ? '' : ' - ' + P.escenas[escSel].nombre}.wav` });
  document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  aviso('WAV listo ✓');
}

/* =================== Componentes de interfaz =================== */
function seg(opciones, valor, cambia, cls = '') {
  const c = el('div', { class: 'seg ' + cls, role: 'group' });
  for (const [v, txt] of opciones) {
    const b = el('button', { class: v === valor ? 'on' : '', 'aria-pressed': v === valor ? 'true' : 'false',
      onclick: () => { [...c.children].forEach(x => { x.classList.remove('on'); x.setAttribute('aria-pressed', 'false'); }); b.classList.add('on'); b.setAttribute('aria-pressed', 'true'); cambia(v); } }, txt);
    c.append(b);
  }
  return c;
}
function deslizador(etq, valor, { min = 0, max = 1, log = false, paso = 0, fmt = v => v.toFixed(2), defecto }, cambia) {
  const aR = v => (log ? Math.log(v / min) / Math.log(max / min) : (v - min) / (max - min)) * 1000;
  const deR = x => { let v = log ? min * Math.pow(max / min, x / 1000) : min + (max - min) * x / 1000; return paso ? Math.round(v / paso) * paso : v; };
  const r = el('input', { type: 'range', class: 'ios', min: 0, max: 1000, value: aR(valor), 'aria-label': etq });
  const out = el('output', {}, fmt(valor));
  const pinta = () => r.style.setProperty('--p', (r.value / 10) + '%');
  let primero = true;
  r.oninput = () => { if (primero) { antes(); primero = false; } const v = deR(+r.value); out.textContent = fmt(v); pinta(); cambia(v); };
  r.onchange = () => { primero = true; guardarLocal(); };
  if (defecto !== undefined) r.ondblclick = () => { r.value = aR(defecto); r.oninput(); r.onchange(); };
  pinta();
  return el('label', { class: 'desl' }, el('span', {}, etq), r, out);
}
const pct = v => Math.round(v * 100) + '%';
function hoja(titulo, construir) {
  const cuerpo = el('div', { class: 'hoja-cuerpo' });
  const fondo = el('div', { class: 'hoja-fondo', role: 'dialog', 'aria-label': titulo },
    el('div', { class: 'hoja' }, el('div', { class: 'asa' }),
      el('div', { class: 'hoja-cab' }, el('h3', {}, titulo), el('button', { class: 'txt-btn', onclick: () => cerrar() }, 'Listo')), cuerpo));
  const cerrar = () => { fondo.classList.remove('abierta'); setTimeout(() => fondo.remove(), 260); document.removeEventListener('keydown', esc); render(); };
  const esc = e => { if (e.key === 'Escape') cerrar(); };
  fondo.onpointerdown = e => { if (e.target === fondo) cerrar(); };
  document.addEventListener('keydown', esc);
  construir(cuerpo, cerrar);
  document.body.append(fondo);
  requestAnimationFrame(() => fondo.classList.add('abierta'));
}
let tAviso = 0;
function aviso(txt) { const a = $('#aviso'); a.textContent = txt; a.hidden = false; clearTimeout(tAviso); tAviso = setTimeout(() => a.hidden = true, 2200); }
function tarjeta(titulo, extra, ...hijos) {
  return el('div', { class: 'tarjeta' }, titulo ? el('div', { class: 'tarjeta-cab' }, el('h3', {}, titulo), extra) : null, ...hijos);
}
function tituloVista(t, sub, extra) { return el('div', { class: 'titulo-vista' }, el('div', {}, el('h2', {}, t), el('p', {}, sub)), extra); }

/* =================== Cabecera y pestañas =================== */
const PESTANAS = [['beat', 'Beat'], ['mel', 'Melodía'], ['acordes', 'Acordes'], ['mezcla', 'Mezcla'], ['cancion', 'Canción']];
function renderCabecera() {
  const top = $('#top'); top.innerHTML = '';
  const bpm = el('div', { class: 'bpm' },
    el('button', { 'aria-label': 'Más lento', onclick: () => cambiarBpm(-1) }, '−'),
    el('span', { title: 'Pulsa para escribir', onclick: () => { const v = prompt('Tempo (BPM)', P.bpm); if (v && +v) cambiarBpm(+v - P.bpm); } }, String(P.bpm), el('small', {}, 'BPM')),
    el('button', { 'aria-label': 'Más rápido', onclick: () => cambiarBpm(1) }, '+'));
  top.append(
    el('a', { class: 'marca', href: '/panel', title: 'Volver a mi servidor' }, el('i', { html: ICO.logo }), el('span', {}, 'Estudio Ritmo')),
    el('button', { class: 'pastilla tono-movil', onclick: hojaTono, title: 'Cambiar tonalidad' }, '🔒 ', nombreTono()),
    el('div', { class: 'fila-top' },
      el('button', { class: 'icono', id: 'b-deshacer', 'aria-label': 'Deshacer', title: 'Deshacer', html: ICO.deshacer, onclick: deshacer }),
      el('button', { class: 'icono', 'aria-label': 'Proyecto', title: 'Guardar, abrir, exportar', html: ICO.mas, onclick: hojaProyecto })),
    el('div', { class: 'fila-top controles' },
      el('button', { class: 'play', id: 'b-play', onclick: play }),
      seg([0, 1, 2, 3].map(i => [i, 'ABCD'[i]]), escSel, v => { escSel = v; render(); }, 'rojo'),
      bpm,
      el('button', { class: 'pastilla tono-pc', onclick: hojaTono, title: 'Cambiar tonalidad' }, '🔒 ', nombreTono())));
  pintarPlay(); actualizarDeshacer();
  const tb = $('#tabbar'); tb.innerHTML = '';
  for (const [id, txt] of PESTANAS) {
    tb.append(el('button', { class: 'tab' + (pestana === id ? ' on' : ''), role: 'tab', 'aria-selected': pestana === id ? 'true' : 'false',
      html: ICO[id] + `<span>${txt}</span>`, onclick: () => cambiarPestana(id) }));
  }
}
function cambiarBpm(d) {
  P.bpm = clamp(Math.round(P.bpm + d), 50, 200); aplicarMezcla(G); guardarLocal();
  const s = document.querySelector('.bpm span'); if (s) s.firstChild.textContent = String(P.bpm);
}
function cambiarPestana(id) {
  const antesModo = modoReproduccion();
  pestana = id; render(); window.scrollTo({ top: 0 });
  if (reloj.sonando && modoReproduccion() !== antesModo) reiniciarSiSuena();
}
function render() {
  renderCabecera();
  for (const [id] of PESTANAS) $('#v-' + id).hidden = id !== pestana;
  ({ beat: renderBeat, mel: renderMel, acordes: renderAcordes, mezcla: renderMezcla, cancion: renderCancion })[pestana]();
}

/* =================== Hoja: tonalidad =================== */
function hojaTono() {
  hoja('Tonalidad', (c) => {
    c.append(el('p', { class: 'pista' }, 'Elige la nota y la escala. A partir de aquí la melodía, los acordes y el bajo solo podrán usar estas notas: no hay forma de desafinar.'));
    const notas = el('div', { class: 'notas12' });
    NOTAS_ES.forEach((n, i) => notas.append(el('button', { class: i === P.tono ? 'on' : '',
      onclick: () => { antes(); P.tono = i; guardarLocal(); [...notas.children].forEach((b, k) => b.classList.toggle('on', k === i)); probar('acordes', 0); } },
      n, el('small', {}, NOTAS_EN[i]))));
    c.append(notas);
    const lista = el('div', { class: 'lista' });
    for (const [k, e] of Object.entries(ESCALAS)) {
      const marca = el('span', {}, k === P.escala ? '✓' : '');
      lista.append(el('button', { class: 'opcion' + (k === P.escala ? ' on' : ''), 'data-k': k,
        onclick: () => {
          antes(); const nA = escala().i.length; P.escala = k; const n = escala().i.length;
          if (n !== nA) P.escenas.forEach(es => es.mel.notas.forEach(x => { x.g = clamp(Math.round(x.g / nA * n), 0, 2 * n); }));
          guardarLocal();
          [...lista.children].forEach(b => { const on = b.dataset.k === k; b.classList.toggle('on', on); b.lastChild.textContent = on ? '✓' : ''; });
          probar('mel', 0);
        } }, el('span', {}, e.nombre, el('small', {}, e.desc)), marca));
    }
    c.append(lista);
  });
}

/* =================== Hoja: proyecto =================== */
function hojaProyecto() {
  hoja('Proyecto', (c, cerrar) => {
    const nombre = el('input', { class: 'campo-txt', value: P.nombre, placeholder: 'Nombre del beat', maxlength: 60 });
    nombre.oninput = () => { P.nombre = nombre.value; guardarLocal(); };
    c.append(nombre,
      el('button', { class: 'btn-rojo btn-lleno', onclick: guardarServidor }, 'Guardar en el servidor'),
      el('div', { class: 'dos-col' },
        el('button', { class: 'btn-lleno', onclick: () => exportarWav('escena') }, 'Exportar escena'),
        el('button', { class: 'btn-lleno', onclick: () => exportarWav('cancion') }, 'Exportar canción')),
      el('button', { class: 'btn-lleno', onclick: () => { if (confirm('¿Empezar un beat nuevo? Guarda antes el actual si lo quieres.')) { antes(); parar(); P = proyectoBase(); P.nombre = 'Nuevo beat'; escSel = 0; aplicarMezcla(G); guardarLocal(); cerrar(); } } }, 'Beat nuevo vacío'),
      el('h3', { style: 'font-size:15px;margin-top:6px' }, 'Mis beats'));
    const lista = el('div', { class: 'lista' }, el('p', { class: 'pista' }, 'Cargando…'));
    c.append(lista);
    fetch('api/proyectos').then(respuestaJson).then(items => {
      lista.innerHTML = '';
      if (!items.length) lista.append(el('p', { class: 'pista' }, 'Aún no has guardado ningún beat.'));
      for (const it of items) {
        lista.append(el('div', { class: 'proy' },
          el('button', { class: 'opcion', onclick: async () => { if (await abrirProyecto(it.nombre)) cerrar(); } },
            el('span', {}, it.nombre, el('small', {}, new Date(it.modificado * 1000).toLocaleString()))),
          el('button', { 'aria-label': 'Borrar ' + it.nombre, onclick: async ev => {
            const fila = ev.currentTarget.closest('.proy');
            if (!confirm(`¿Borrar «${it.nombre}»?`)) return;
            try { await respuestaJson(await fetch('api/proyectos/' + encodeURIComponent(it.nombre), { method: 'DELETE' })); fila.remove(); } catch (e) { aviso('❌ ' + e.message); }
          } }, '🗑')));
      }
    }).catch(e => { lista.innerHTML = ''; lista.append(el('p', { class: 'pista' }, '❌ ' + e.message)); });
  });
}
async function respuestaJson(r) {
  const tipo = r.headers.get('Content-Type') || '';
  if (!tipo.includes('json')) throw new Error(r.redirected || r.ok ? 'Tu sesión ha caducado: recarga e inicia sesión' : 'Error del servidor (' + r.status + ')');
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || 'Error ' + r.status);
  return j;
}
async function guardarServidor() {
  const nombre = (P.nombre || '').trim() || 'Mi beat';
  try {
    await respuestaJson(await fetch('api/proyectos/' + encodeURIComponent(nombre), { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(P) }));
    aviso('Guardado ✓');
  } catch (e) { aviso('❌ ' + e.message); }
}
async function abrirProyecto(nombre) {
  try {
    const p = normalizar(await respuestaJson(await fetch('api/proyectos/' + encodeURIComponent(nombre))));
    if (!p) { aviso('Ese proyecto es de la versión anterior'); return false; }
    antes(); parar(); P = p; escSel = 0; melPagina = 0; aplicarMezcla(G); guardarLocal(); render(); aviso('Abierto «' + nombre + '»');
    return true;
  } catch (e) { aviso('❌ ' + e.message); return false; }
}

/* =================== Panel de sonido (sintetizador) =================== */
const ONDAS = { sine: ['Suave', 'M1 7 Q8 -4 15 7 T29 7'], triangle: ['Dulce', 'M1 12 L8 2 L15 12 L22 2 L29 12'], square: ['Hueca', 'M1 12 V2 H8 V12 H15 V2 H22 V12 H29'],
  sawtooth: ['Brillante', 'M1 12 L10 2 V12 L19 2 V12 L28 2'], supersaw: ['Gorda', 'M1 12 L10 2 V12 L19 2 V12 L28 2 M2 9 L9 3 M12 10 L19 4'] };
function panelSonido(capa) {
  const s = P.sonidos[capa], abierto = !!abiertos[capa];
  const gradoPrueba = () => capa === 'mel' ? escala().i.length : 0;
  const chips = el('div', { class: 'chips' });
  for (const n of LISTA_SONIDOS[capa]) {
    chips.append(el('button', { class: 'chip' + (s.preset === n ? ' on' : ''), onclick: () => {
      antes(); s.preset = n; s.p = { ...PRESETS[n] }; guardarLocal(); render(); probar(capa, gradoPrueba());
    } }, n));
  }
  let tPrueba = 0;
  const tocado = (k, v) => {
    s.p[k] = v; s.preset = '';
    chips.querySelectorAll('.chip').forEach(x => x.classList.remove('on'));
    if (!reloj.sonando) { clearTimeout(tPrueba); tPrueba = setTimeout(() => probar(capa, gradoPrueba()), 150); }
  };
  const mezcla = (k, v) => { P.mezcla[capa][k] = v; aplicarMezcla(G); };
  const ms = v => v < 1 ? Math.round(v * 1000) + ' ms' : v.toFixed(1) + ' s';
  const ondas = el('div', { class: 'ondas' });
  for (const [o, [nom, d]] of Object.entries(ONDAS)) {
    const b = el('button', { class: s.p.onda === o ? 'on' : '', html: `<svg viewBox="0 0 30 14"><path d="${d}"/></svg>${nom}`,
      onclick: () => { antes(); [...ondas.children].forEach(x => x.classList.toggle('on', x === b)); tocado('onda', o); guardarLocal(); } });
    ondas.append(b);
  }
  const ajustes = el('div', { class: 'ajustes', hidden: !abierto },
    ondas,
    deslizador('Brillo', s.p.cut, { min: 100, max: 14000, log: true, fmt: v => v >= 1000 ? (v / 1000).toFixed(1) + ' kHz' : Math.round(v) + ' Hz' }, v => tocado('cut', v)),
    deslizador('Golpe', s.p.env, { min: 0, max: 4, fmt: v => v.toFixed(1) }, v => tocado('env', v)),
    deslizador('Entrada', s.p.att, { min: 0.002, max: 2, log: true, fmt: ms }, v => tocado('att', v)),
    deslizador('Cola', s.p.rel, { min: 0.02, max: 3, log: true, fmt: ms }, v => tocado('rel', v)),
    deslizador('Mantener', s.p.sus, { min: 0, max: 1, fmt: pct }, v => tocado('sus', v)),
    deslizador('Grosor', s.p.det, { min: 0, max: 40, fmt: v => String(Math.round(v)) }, v => tocado('det', v)),
    deslizador('Vibrato', s.p.vib, { min: 0, max: 60, fmt: v => String(Math.round(v)) }, v => tocado('vib', v)),
    deslizador('Distorsión', s.p.drive, { min: 0, max: 1, fmt: pct }, v => tocado('drive', v)),
    deslizador('Octava', s.p.oct, { min: -2, max: 2, paso: 1, fmt: v => (v > 0 ? '+' : '') + v }, v => tocado('oct', v)),
    deslizador('Resonancia', s.p.res, { min: 0, max: 18, fmt: v => v.toFixed(1) }, v => tocado('res', v)),
    deslizador('Espacio', P.mezcla[capa].rev, { min: 0, max: 1, fmt: pct }, v => mezcla('rev', v)),
    deslizador('Eco', P.mezcla[capa].eco, { min: 0, max: 1, fmt: pct }, v => mezcla('eco', v)));
  const disc = el('button', { class: 'disclosure' + (abierto ? ' abierto' : ''), 'aria-expanded': abierto ? 'true' : 'false',
    onclick: () => { abiertos[capa] = !abiertos[capa]; ajustes.hidden = !abiertos[capa]; disc.classList.toggle('abierto', abiertos[capa]); disc.setAttribute('aria-expanded', String(abiertos[capa])); } },
    el('span', {}, '🎛  Ajustar el sintetizador'), el('span', { html: ICO.flecha }));
  return tarjeta({ mel: 'Sonido de la melodía', acordes: 'Sonido de los acordes', bajo: 'Sonido del bajo' }[capa], null, chips, disc, ajustes);
}

/* =================== Vista: Beat =================== */
let celdasBat = [];
function renderBeat() {
  const v = $('#v-beat'), esc = P.escenas[escSel]; v.innerHTML = '';
  v.append(tituloVista('Beat', `Escena ${'ABCD'[escSel]} · ${esc.nombre}`,
    el('button', { class: 'btn-rojo', onclick: () => {
      antes(); const lista = RITMOS[P.kit]; ponerRitmo(esc, lista[Math.floor(Math.random() * lista.length)]);
      if (P.kit === 'lofi' || P.kit === 'boombap') P.swing = 30; guardarLocal(); renderBeat(); if (!reloj.sonando) play();
    } }, '🎲 Ritmo')));
  const kits = el('div', { class: 'chips' });
  for (const [k, kit] of Object.entries(KITS)) kits.append(el('button', { class: 'chip' + (P.kit === k ? ' on' : ''), onclick: () => {
    antes(); aplicarKit(P, k); aplicarMezcla(G); guardarLocal(); renderBeat(); asegurarAudio().then(() => tocarBateria(G, 'kick', ctx.currentTime + 0.01));
  } }, kit.nombre));
  v.append(tarjeta('Kit', null, kits,
    deslizador('Groove', P.swing, { min: 0, max: 60, fmt: x => x < 3 ? 'Recto' : Math.round(x) + '%', defecto: 0 }, x => { P.swing = x; })));

  const rej = el('div', { class: 'rejilla-bat' });
  celdasBat = [];
  for (const d of BATERIA) {
    const fila = el('div', { class: 'fila-bat' });
    fila.append(el('button', { class: 'nom-bat', title: 'Escuchar', onclick: async () => { await asegurarAudio(); tocarBateria(G, d.id, ctx.currentTime + 0.01); } },
      el('i', { style: `background:${d.color}` }), d.nombre));
    const arr = esc.pasos[d.id];
    arr.forEach((_, s) => {
      const b = el('button', { 'aria-label': `${d.nombre}, paso ${s + 1}` });
      const pinta = () => { b.className = 'paso' + (Math.floor(s / 4) % 2 ? ' t' : '') + (s && s % 4 === 0 ? ' g4' : '') + (arr[s] ? ' on' : '') + (arr[s] > 1 ? ' r' + arr[s] : ''); };
      pinta();
      let timer = 0, hecho = true;
      const redoble = () => { antes(); arr[s] = arr[s] >= 3 ? 1 : arr[s] ? arr[s] + 1 : 2; pinta(); guardarLocal(); aviso(arr[s] > 1 ? `Redoble ×${arr[s]}` : 'Golpe normal'); };
      b.onpointerdown = e => { if (e.button !== 0) return; hecho = false; timer = setTimeout(() => { hecho = true; redoble(); }, 420); };
      b.onpointerup = () => {
        clearTimeout(timer);
        if (hecho) return;
        hecho = true; antes(); arr[s] = arr[s] ? 0 : 1; pinta(); guardarLocal();
        if (arr[s] && !reloj.sonando) asegurarAudio().then(() => tocarBateria(G, d.id, ctx.currentTime + 0.01));
      };
      b.onpointerleave = b.onpointercancel = () => { clearTimeout(timer); hecho = true; };
      b.oncontextmenu = e => { e.preventDefault(); redoble(); };
      fila.append(b); (celdasBat[s] ||= []).push(b);
    });
    rej.append(fila);
  }
  v.append(tarjeta('Pasos', el('button', { class: 'txt-btn', onclick: () => { antes(); esc.pasos = pasosVacios(); guardarLocal(); renderBeat(); } }, 'Borrar'),
    rej, el('p', { class: 'pista' }, 'Toca una casilla para poner un golpe. Mantén pulsado (o clic derecho) para hacer redobles ×2 / ×3, típicos de los charles del trap.')));
}

/* =================== Vista: Melodía =================== */
let celdasMel = [], durMel = 2;
function renderMel() {
  const v = $('#v-mel'), esc = P.escenas[escSel], mel = esc.mel, n = escala().i.length, filas = 2 * n + 1;
  mel.notas = mel.notas.filter(x => x.g < filas && x.s < mel.len);
  const paginas = mel.len / 16; melPagina = clamp(melPagina, 0, paginas - 1);
  v.innerHTML = '';
  v.append(tituloVista('Melodía', `${nombreTono()} · solo notas de la escala`,
    el('button', { class: 'btn-rojo', onclick: ideaMelodia }, '🎲 Idea')));
  v.append(panelSonido('mel'));

  const rej = el('div', { class: 'rej-mel' });
  const ocupa = Array.from({ length: filas }, () => Array(mel.len).fill(null));
  for (const x of mel.notas) for (let k = 0; k < x.l && x.s + k < mel.len; k++) ocupa[x.g][x.s + k] = x;
  celdasMel = Array.from({ length: 16 }, () => []);
  for (let g = filas - 1; g >= 0; g--) {
    const midi = midiGrado(g, 3), ton = g % n === 0;
    rej.append(el('div', { class: 'mel-et' + (ton ? ' ton' : ''), onclick: () => probar('mel', g), title: 'Escuchar' }, `${nombreNota(midi)}${Math.floor(midi / 12) - 1}`));
    for (let c = 0; c < 16; c++) {
      const s = melPagina * 16 + c, x = ocupa[g][s];
      let cls = 'mc' + (ton ? ' ton' : Math.floor(c / 4) % 2 ? ' t' : '') + (c && c % 4 === 0 ? ' g4' : '');
      if (x) cls += (x.s === s ? ' ini' : ' cont') + (s === x.s + x.l - 1 ? ' fin' : '');
      const b = el('button', { class: cls, 'aria-label': `${nombreNota(midi)}, paso ${s + 1}`, onpointerdown: e => { e.preventDefault(); clicMel(g, s, x); } });
      rej.append(b); celdasMel[c].push(b);
    }
  }
  const cab = el('div', { class: 'fila-top' },
    seg([[16, '1 compás'], [32, '2'], [64, '4']], mel.len, x => { antes(); mel.len = x; guardarLocal(); renderMel(); }),
    paginas > 1 ? seg(Array.from({ length: paginas }, (_, i) => [i, String(i + 1)]), melPagina, x => { melPagina = x; renderMel(); }, 'rojo') : null);
  v.append(tarjeta('Notas', el('button', { class: 'txt-btn', onclick: () => { antes(); mel.notas = []; guardarLocal(); renderMel(); } }, 'Borrar'),
    cab, rej,
    el('div', { class: 'fila-top' }, el('span', { class: 'pista' }, 'Al tocar, la nota será'),
      seg([[1, 'Corta'], [2, 'Media'], [4, 'Larga']], durMel, x => { durMel = x; }))));

  const pads = el('div', { class: 'pads' });
  for (let g = n; g <= 2 * n; g++) {
    const m = midiGrado(g, 3);
    const b = el('button', { class: 'pad' + (g % n === 0 ? ' ton' : ''), onpointerdown: () => { probar('mel', g); b.classList.add('toca'); setTimeout(() => b.classList.remove('toca'), 150); } },
      nombreNota(m), el('small', {}, String((g % n) + 1)));
    pads.append(b);
  }
  v.append(tarjeta('Tocar', null, pads, el('p', { class: 'pista' }, 'Pads con las notas de la escala. También con el teclado: A S D F G H J K.')));
}
function clicMel(g, s, existente) {
  const mel = P.escenas[escSel].mel;
  antes();
  if (existente) mel.notas = mel.notas.filter(x => x !== existente);
  else {
    const sig = mel.notas.filter(x => x.g === g && x.s > s).reduce((a, x) => Math.min(a, x.s), mel.len);
    mel.notas.push({ s, g, l: Math.max(1, Math.min(durMel, sig - s)) });
    if (!reloj.sonando) probar('mel', g);
  }
  guardarLocal(); renderMel();
}
function ideaMelodia() {
  antes();
  const mel = P.escenas[escSel].mel, n = escala().i.length, filas = 2 * n + 1, az = a => a[Math.floor(Math.random() * a.length)];
  const frase = 16, motivo = []; let s = 0, g = n + az([0, 2, 4].filter(x => x < n));
  while (s < frase) {
    const l = az([1, 2, 2, 2, 3, 4]);
    if (Math.random() < 0.8) motivo.push({ s, g, l: Math.min(l, frase - s) });
    s += l; g = clamp(g + az([-2, -1, -1, 0, 1, 1, 2, -3, 3]), 0, filas - 1);
  }
  const notas = [];
  for (let r = 0; r * frase < mel.len; r++) motivo.forEach((x, i) => {
    const varia = r % 2 === 1 && i >= motivo.length - 2;
    notas.push({ ...x, s: x.s + r * frase, g: varia ? clamp(x.g + az([-2, -1, 1, 2]), 0, filas - 1) : x.g });
  });
  const ult = notas[notas.length - 1]; if (ult) ult.g = n;
  mel.notas = notas; guardarLocal(); renderMel(); if (!reloj.sonando) play();
}

/* =================== Vista: Acordes =================== */
let celdasSlot = [];
function renderAcordes() {
  const v = $('#v-acordes'), A = P.acordes; v.innerHTML = '';
  v.append(tituloVista('Acordes', `Solo acordes que encajan en ${nombreTono()}`, null));
  celdasSlot = [];
  const slots = el('div', { class: 'slots' });
  A.slots.forEach((gr, i) => {
    const inf = gr == null ? null : infoAcorde(gr);
    const b = el('button', { class: 'slot' + (i === slotSel ? ' sel' : '') + (gr == null ? ' vacio' : ''), onclick: () => { slotSel = i; renderAcordes(); if (gr != null) probar('acordes', gr); } },
      el('small', {}, `Compás ${i + 1}`), el('b', {}, inf ? inf.nombre : '—'), el('small', {}, inf ? inf.rom : 'silencio'));
    slots.append(b); celdasSlot.push(b);
  });
  const paleta = el('div', { class: 'paleta' });
  for (let d = 0; d < 7; d++) {
    const inf = infoAcorde(d);
    paleta.append(el('button', { class: 'acorde ' + inf.tipo, title: inf.es, onclick: () => {
      antes(); A.slots[slotSel] = d; slotSel = (slotSel + 1) % 4; guardarLocal(); renderAcordes(); probar('acordes', d);
    } }, el('b', {}, inf.nombre), el('small', {}, inf.rom)));
  }
  paleta.append(el('button', { class: 'acorde', onclick: () => { antes(); A.slots[slotSel] = null; slotSel = (slotSel + 1) % 4; guardarLocal(); renderAcordes(); } }, el('b', {}, '—'), el('small', {}, 'silencio')));
  const ideas = el('div', { class: 'chips' });
  for (const pr of PROGRESIONES) ideas.append(el('button', { class: 'chip', onclick: () => { antes(); A.slots = [...pr.g]; guardarLocal(); renderAcordes(); if (!reloj.sonando) play(); } }, pr.nombre));
  const sept = el('input', { type: 'checkbox', class: 'switch', 'aria-label': 'Acordes con séptima' }); sept.checked = A.septimas;
  sept.onchange = () => { antes(); A.septimas = sept.checked; guardarLocal(); renderAcordes(); probar('acordes', A.slots[slotSel] ?? 0); };
  v.append(tarjeta('Progresión', null, slots,
    el('p', { class: 'pista' }, 'Elige un compás arriba y toca un acorde abajo. Todos encajan con la escala.'),
    paleta,
    el('div', { class: 'fila-top' }, el('span', { class: 'pista' }, 'Ideas:'), ideas),
    el('label', { class: 'fila-top' }, sept, el('span', {}, 'Acordes con séptima ', el('span', { class: 'muted' }, '(más jazz / R&B)')))));
  v.append(tarjeta('Cómo se tocan', null,
    seg([['largo', 'Largos'], ['golpes', 'Golpes'], ['negras', 'Negras'], ['arpegio', 'Arpegio']], A.estilo, x => { antes(); A.estilo = x; guardarLocal(); })));
  v.append(panelSonido('acordes'));
  v.append(tarjeta('Bajo 808', null,
    el('p', { class: 'pista' }, 'El bajo sigue solo a los acordes: siempre toca la nota correcta.'),
    seg([['bombo', 'Sigue al bombo'], ['largo', 'Largo'], ['saltarin', 'Saltarín']], P.bajo.estilo, x => { antes(); P.bajo.estilo = x; guardarLocal(); })));
  v.append(panelSonido('bajo'));
}

/* =================== Vista: Mezcla =================== */
let vumetros = [];
function renderMezcla() {
  const v = $('#v-mezcla'); v.innerHTML = ''; vumetros = [];
  v.append(tituloVista('Mezcla', 'Volumen y espacio de cada parte', null));
  const lista = el('div', { class: 'lista' });
  for (const cp of CAPAS) {
    const x = P.mezcla[cp.id];
    const on = el('input', { type: 'checkbox', class: 'switch', 'aria-label': 'Activar ' + cp.nombre }); on.checked = !x.mute;
    on.onchange = () => { antes(); x.mute = !on.checked; aplicarMezcla(G); guardarLocal(); };
    const vu = el('div', { class: 'vu' }, el('i'));
    vumetros.push([cp.id, vu.firstChild]);
    lista.append(el('div', { class: 'item' }, el('div', { class: 'item-nom' }, cp.nombre), on, vu,
      deslizador('Volumen', x.vol, { min: 0, max: 1.25, fmt: pct, defecto: 0.8 }, val => { x.vol = val; aplicarMezcla(G); }),
      deslizador('Espacio', x.rev, { min: 0, max: 1, fmt: pct, defecto: 0 }, val => { x.rev = val; aplicarMezcla(G); }),
      deslizador('Eco', x.eco, { min: 0, max: 1, fmt: pct, defecto: 0 }, val => { x.eco = val; aplicarMezcla(G); })));
  }
  v.append(tarjeta('Partes', null, lista));
  const bat = el('div', { class: 'lista' });
  for (const d of BATERIA) bat.append(el('div', { class: 'item' },
    deslizador(d.nombre, P.bateria[d.id].vol, { min: 0, max: 1.25, fmt: pct, defecto: 0.8 }, val => { P.bateria[d.id].vol = val; aplicarMezcla(G); })));
  v.append(tarjeta('Batería', null, bat));
  v.append(tarjeta('General', null, deslizador('Volumen', P.mezcla.master.vol, { min: 0, max: 1.25, fmt: pct, defecto: 0.85 }, val => { P.mezcla.master.vol = val; aplicarMezcla(G); })));
}

/* =================== Vista: Canción =================== */
let bloquesCancion = [];
function renderCancion() {
  const v = $('#v-cancion'); v.innerHTML = '';
  v.append(tituloVista('Canción', 'En esta pestaña ▶ reproduce la canción entera', null));
  const escenas = el('div', { class: 'escenas' });
  P.escenas.forEach((e, i) => {
    const nombre = el('input', { value: e.nombre, maxlength: 20, 'aria-label': 'Nombre de la escena' });
    nombre.onchange = () => { e.nombre = nombre.value || 'Escena'; guardarLocal(); };
    const capas = el('div', { class: 'capas' });
    for (const cp of CAPAS) capas.append(el('button', { class: 'capa' + (e.capas[cp.id] ? ' on' : ''), onclick: ev => {
      antes(); e.capas[cp.id] = !e.capas[cp.id]; ev.currentTarget.classList.toggle('on', e.capas[cp.id]); guardarLocal();
    } }, cp.nombre));
    escenas.append(el('div', { class: 'escena' + (i === escSel ? ' sel' : '') },
      el('div', { class: 'escena-cab' }, el('div', { class: 'letra' }, 'ABCD'[i]), nombre),
      capas,
      el('div', { class: 'dos-col' },
        el('button', { class: 'btn-rojo', onclick: () => { antes(); P.cancion.push(i); guardarLocal(); renderCancion(); } }, '+ Añadir'),
        el('button', { onclick: () => { escSel = i; cambiarPestana('beat'); } }, 'Editar')),
      i !== escSel ? el('button', { class: 'txt-btn', onclick: () => {
        if (!confirm(`¿Copiar la escena ${'ABCD'[escSel]} encima de la ${'ABCD'[i]}?`)) return;
        antes(); const nom = e.nombre; P.escenas[i] = JSON.parse(JSON.stringify(P.escenas[escSel])); P.escenas[i].nombre = nom; guardarLocal(); renderCancion();
      } }, `Copiar aquí la escena ${'ABCD'[escSel]}`) : el('span', { class: 'pista' }, 'Escena que estás editando')));
  });
  v.append(tarjeta('Escenas', null, el('p', { class: 'pista' }, 'Cada escena dura 4 compases. Enciende o apaga partes para hacer la intro, el estribillo…'), escenas));
  const linea = el('div', { class: 'linea' }); bloquesCancion = [];
  if (!P.cancion.length) linea.append(el('span', { class: 'pista' }, 'Pulsa «＋ Añadir» en las escenas para montar la canción.'));
  P.cancion.forEach((ei, k) => {
    const b = el('button', { class: 'bloque', title: 'Quitar', 'aria-label': `Bloque ${k + 1}: escena ${'ABCD'[ei]} (quitar)`, onclick: () => { antes(); P.cancion.splice(k, 1); guardarLocal(); renderCancion(); } }, 'ABCD'[ei], el('small', {}, String(k + 1)));
    linea.append(b); bloquesCancion.push(b);
  });
  const segundos = Math.round(P.cancion.length * PASOS_ESCENA * durPaso());
  v.append(tarjeta('Orden', P.cancion.length ? el('button', { class: 'txt-btn', onclick: () => { antes(); P.cancion = []; guardarLocal(); renderCancion(); } }, 'Vaciar') : null,
    linea, P.cancion.length ? el('p', { class: 'pista' }, `Duración: ${Math.floor(segundos / 60)}:${String(segundos % 60).padStart(2, '0')} · toca un bloque para quitarlo`) : null));
}

/* =================== Animación =================== */
let marcados = [];
function marcarAhora(pos) {
  for (const b of marcados) b.classList.remove('ahora');
  marcados = [];
  if (!pos) return;
  const add = b => { if (b) { b.classList.add('ahora'); marcados.push(b); } };
  const editando = pos.ei === escSel;
  if (pestana === 'beat' && editando) (celdasBat[pos.s % 16] || []).forEach(add);
  if (pestana === 'mel' && editando) {
    const ms = pos.s % P.escenas[escSel].mel.len;
    if (Math.floor(ms / 16) === melPagina) (celdasMel[ms % 16] || []).forEach(add);
  }
  if (pestana === 'acordes') add(celdasSlot[Math.floor(pos.s / 16) % 4]);
  if (pestana === 'cancion' && pos.bloque >= 0) add(bloquesCancion[pos.bloque]);
}
const bufMed = new Float32Array(512);
function nivel(an) {
  if (!an) return 0;
  const d = bufMed.subarray(0, an.fftSize); an.getFloatTimeDomainData(d);
  let p = 0; for (let i = 0; i < d.length; i++) p = Math.max(p, Math.abs(d[i]));
  return p;
}
const picos = {};
function animar() {
  if (ctx && reloj.sonando) {
    let actual = null;
    while (reloj.cola.length && reloj.cola[0].t <= ctx.currentTime) actual = reloj.cola.shift();
    if (actual) marcarAhora(actual);
  }
  if (G && pestana === 'mezcla') for (const [id, barra] of vumetros) {
    picos[id] = Math.max(nivel(G.bus[id].an), (picos[id] || 0) * 0.9);
    barra.style.width = Math.min(100, picos[id] * 100) + '%';
  }
  requestAnimationFrame(animar);
}

/* =================== Teclado =================== */
document.addEventListener('keydown', e => {
  if (e.target.matches('input:not([type=range]):not([type=checkbox]), textarea') || document.querySelector('.hoja-fondo')) return;
  if (e.code === 'Space') { e.preventDefault(); e.target.blur?.(); if (!e.repeat) play(); return; }
  if (e.ctrlKey || e.metaKey) { if (e.key.toLowerCase() === 'z') { e.preventDefault(); deshacer(); } return; }
  if (e.repeat || e.altKey) return;
  const k = e.key.toLowerCase(), n = escala().i.length;
  if (pestana === 'acordes' && k >= '1' && k <= '7') return probar('acordes', +k - 1);
  const i = 'asdfghjk'.indexOf(k);
  if (i >= 0 && i <= n) probar(pestana === 'acordes' ? 'bajo' : 'mel', n + i);
});

/* =================== Guardado local y arranque =================== */
let tGuardar = 0;
function guardarLocal() {
  clearTimeout(tGuardar);
  tGuardar = setTimeout(() => { try { localStorage.setItem('estudio-ritmo-v2', JSON.stringify(P)); } catch (e) { /* sin almacenamiento */ } }, 400);
}
(function iniciar() {
  try { const g = normalizar(JSON.parse(localStorage.getItem('estudio-ritmo-v2') || 'null')); if (g) P = g; } catch (e) { /* se queda la demo */ }
  document.addEventListener('pointerdown', () => { if (!ctx) asegurarAudio(); }, { once: true });
  render();
  requestAnimationFrame(animar);
})();
