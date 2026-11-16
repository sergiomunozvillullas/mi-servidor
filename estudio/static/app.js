'use strict';
/* Estudio Ritmo — estudio de música en el navegador (Web Audio, sin dependencias). */

const $ = s => document.querySelector(s);
const SVGNS = 'http://www.w3.org/2000/svg';
const MAX_PASOS = 64;
const NUM_INSERTS = 8;
const PL_PISTAS = 8;
const COLORES = ['#14b8a6', '#f59e0b', '#8b5cf6', '#ec4899', '#22c55e', '#3b82f6', '#ef4444', '#eab308', '#06b6d4', '#a3e635'];
const NOMBRES_NOTA = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
const nombreNota = m => NOMBRES_NOTA[m % 12] + (Math.floor(m / 12) - 1);
const esNegra = m => [1, 3, 6, 8, 10].includes(m % 12);
const mtof = m => 440 * Math.pow(2, (m - 69) / 12);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
let sigId = 1;
const nuevoId = () => 'c' + Date.now().toString(36) + (sigId++);

/* ---------- Instrumentos disponibles ---------- */
const INSTRUMENTOS = {
  kick:   { nombre: 'Bombo', tipo: 'bateria', color: '#ef4444' },
  snare:  { nombre: 'Caja', tipo: 'bateria', color: '#f97316' },
  clap:   { nombre: 'Palmas', tipo: 'bateria', color: '#f59e0b' },
  hat:    { nombre: 'Charles', tipo: 'bateria', color: '#eab308' },
  ohat:   { nombre: 'Charles abierto', tipo: 'bateria', color: '#a3e635' },
  tom:    { nombre: 'Tom', tipo: 'bateria', color: '#22c55e' },
  perc:   { nombre: 'Cencerro', tipo: 'bateria', color: '#06b6d4' },
  bajo:   { nombre: 'Bajo', tipo: 'synth', color: '#3b82f6', p: { onda: 'sawtooth', oct: -1, att: 0.005, dec: 0.25, sus: 0.6, rel: 0.12, cut: 700, res: 6, env: 1.2, det: 6 } },
  lead:   { nombre: 'Lead', tipo: 'synth', color: '#8b5cf6', p: { onda: 'square', oct: 0, att: 0.01, dec: 0.2, sus: 0.5, rel: 0.2, cut: 2400, res: 3, env: 0.8, det: 10 } },
  pluck:  { nombre: 'Pluck', tipo: 'synth', color: '#ec4899', p: { onda: 'sawtooth', oct: 0, att: 0.002, dec: 0.18, sus: 0.0, rel: 0.15, cut: 900, res: 4, env: 3, det: 8 } },
  pad:    { nombre: 'Pad', tipo: 'synth', color: '#14b8a6', p: { onda: 'sawtooth', oct: 0, att: 0.4, dec: 0.6, sus: 0.7, rel: 0.9, cut: 1400, res: 1, env: 0.4, det: 18 } },
  piano:  { nombre: 'Piano eléctrico', tipo: 'synth', color: '#60a5fa', p: { onda: 'triangle', oct: 0, att: 0.003, dec: 0.6, sus: 0.25, rel: 0.4, cut: 3200, res: 1, env: 0.6, det: 4 } },
  sub:    { nombre: 'Sub 808', tipo: 'synth', color: '#dc2626', p: { onda: 'sine', oct: -1, att: 0.003, dec: 0.9, sus: 0.3, rel: 0.3, cut: 1200, res: 0, env: 0, det: 0 } },
};
const P_BATERIA = { tono: 0, dec: 1, color: 0.5 };

function nuevoCanal(clave, extra = {}) {
  const inst = INSTRUMENTOS[clave] || INSTRUMENTOS.lead;
  return Object.assign({
    id: nuevoId(), clave, nombre: inst.nombre, tipo: inst.tipo, color: inst.color,
    vol: 0.8, pan: 0, mute: false, solo: false, ins: 1, raiz: 60,
    p: Object.assign({}, inst.tipo === 'bateria' ? P_BATERIA : inst.p),
  }, extra);
}

function nuevoPatron(n) {
  return { id: nuevoId(), nombre: 'Patrón ' + n, color: COLORES[(n - 1) % COLORES.length], len: 16, pasos: {}, notas: {} };
}

/* ---------- Proyecto de ejemplo ---------- */
function proyectoDemo() {
  const ch = {
    kick: nuevoCanal('kick', { ins: 1, vol: 0.9 }), clap: nuevoCanal('clap', { ins: 2, vol: 0.7 }),
    hat: nuevoCanal('hat', { ins: 3, vol: 0.45 }), ohat: nuevoCanal('ohat', { ins: 3, vol: 0.4 }),
    bajo: nuevoCanal('bajo', { ins: 4, vol: 0.7 }), pluck: nuevoCanal('pluck', { ins: 5, vol: 0.55 }),
    pad: nuevoCanal('pad', { ins: 6, vol: 0.38 }),
  };
  const p1 = nuevoPatron(1); p1.nombre = 'Ritmo';
  const pon = (pat, c, lista) => { pat.pasos[c.id] = Array(MAX_PASOS).fill(0); lista.forEach(i => pat.pasos[c.id][i] = 1); };
  pon(p1, ch.kick, [0, 4, 8, 12]); pon(p1, ch.clap, [4, 12]);
  pon(p1, ch.hat, [1, 3, 5, 7, 9, 11, 13, 15]); pon(p1, ch.ohat, [2, 6, 10, 14]);
  const p2 = nuevoPatron(2); p2.nombre = 'Acordes'; p2.len = 32;
  const acordes = [[57, 60, 64], [53, 57, 60], [55, 60, 64], [55, 59, 62]];
  const bajos = [45, 41, 48, 43];
  p2.notas[ch.pad.id] = []; p2.notas[ch.bajo.id] = []; p2.notas[ch.pluck.id] = [];
  acordes.forEach((a, i) => {
    a.forEach(n => p2.notas[ch.pad.id].push({ s: i * 8, n, l: 8, v: 0.8 }));
    [0, 2, 3, 6].forEach(o => p2.notas[ch.bajo.id].push({ s: i * 8 + o, n: bajos[i], l: o === 3 ? 3 : 1, v: 0.9 }));
    [0, 2, 4, 6].forEach((o, k) => p2.notas[ch.pluck.id].push({ s: i * 8 + o, n: a[[0, 2, 1, 2][k]] + 12, l: 2, v: 0.75 }));
  });
  const clips = [];
  for (let b = 0; b < 16; b++) clips.push({ t: 0, b, p: p1.id });
  for (let b = 4; b < 16; b += 2) clips.push({ t: 1, b, p: p2.id });
  clips.push({ t: 1, b: 0, p: p2.id }, { t: 1, b: 2, p: p2.id });
  return {
    version: 1, nombre: 'Mi canción', bpm: 124, swing: 0, melodia: melodiaDemo(),
    canales: Object.values(ch), patrones: [p1, p2],
    playlist: { compases: 16, clips },
    mixer: mixerInicial(['Bombo', 'Palmas', 'Charles', 'Bajo', 'Pluck', 'Pad', 'Pista 7', 'Pista 8'], { 6: { rev: 0.45 }, 5: { eco: 0.3, rev: 0.2 } }),
  };
}

function mixerInicial(nombres = [], extra = {}) {
  const m = [{ nombre: 'Master', vol: 0.85, pan: 0, mute: false, low: 0, high: 0, eco: 0, rev: 0 }];
  for (let i = 1; i <= NUM_INSERTS; i++) m.push(Object.assign({ nombre: nombres[i - 1] || 'Pista ' + i, vol: 0.8, pan: 0, mute: false, low: 0, high: 0, eco: 0, rev: 0 }, extra[i] || {}));
  return m;
}

function proyectoVacio() {
  const k = nuevoCanal('kick', { ins: 1 }), c = nuevoCanal('clap', { ins: 2 }), h = nuevoCanal('hat', { ins: 3 }), s = nuevoCanal('lead', { ins: 4 });
  return { version: 1, nombre: 'Nuevo proyecto', bpm: 128, swing: 0, canales: [k, c, h, s], patrones: [nuevoPatron(1)],
    playlist: { compases: 16, clips: [] }, mixer: mixerInicial() };
}

/* ---------- Estado ---------- */
let P = null;                // proyecto
let patSel = null;           // id del patrón elegido
let canalSel = null;         // id del canal elegido (para el teclado)
let modo = 'pat';            // 'pat' | 'song'
const muestras = new Map();  // url -> AudioBuffer

const patActual = () => P.patrones.find(p => p.id === patSel) || P.patrones[0];
const canalPorId = id => P.canales.find(c => c.id === id);
const pasosDe = (pat, id) => (pat.pasos[id] ||= Array(MAX_PASOS).fill(0));
const notasDe = (pat, id) => (pat.notas[id] ||= []);
const compasesPat = pat => Math.max(1, Math.ceil(pat.len / 16));
const durPaso = () => 60 / P.bpm / 4;

function normalizar(p) {
  p.canales ||= []; p.patrones ||= [nuevoPatron(1)]; p.playlist ||= { compases: 16, clips: [] };
  p.mixer = (p.mixer && p.mixer.length === NUM_INSERTS + 1) ? p.mixer : mixerInicial();
  p.bpm = clamp(+p.bpm || 128, 40, 240); p.swing = clamp(+p.swing || 0, 0, 60);
  p.canales.forEach(c => { c.p ||= {}; c.ins = clamp(c.ins | 0, 0, NUM_INSERTS); c.raiz ??= 60; });
  p.patrones.forEach(pt => { pt.pasos ||= {}; pt.notas ||= {}; pt.len ||= 16; });
  p.melodia = Object.assign(melodiaInicial(), p.melodia || {});
  p.melodia.synth = Object.assign({}, PRESETS_MEL.Piano, p.melodia.synth || {});
  return p;
}

/* ---------- Audio: grafo (sirve para tiempo real y para exportar) ---------- */
let ctx = null, G = null;

function crearRuido(c) {
  const b = c.createBuffer(1, c.sampleRate, c.sampleRate), d = b.getChannelData(0);
  for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  return b;
}
function crearImpulso(c, seg = 2.6) {
  const n = Math.floor(c.sampleRate * seg), b = c.createBuffer(2, n, c.sampleRate);
  for (let ch = 0; ch < 2; ch++) {
    const d = b.getChannelData(ch);
    for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / n, 3.2);
  }
  return b;
}

function crearGrafo(c, medir) {
  const g = { c, ruido: crearRuido(c), ins: [], canales: new Map(), ohat: new Map() };
  const m = { entrada: c.createGain(), vol: c.createGain(), comp: c.createDynamicsCompressor() };
  m.comp.threshold.value = -6; m.comp.ratio.value = 8; m.comp.attack.value = 0.003; m.comp.release.value = 0.15;
  m.entrada.connect(m.vol).connect(m.comp);
  if (medir) { m.an = c.createAnalyser(); m.an.fftSize = 512; m.comp.connect(m.an); }
  m.comp.connect(c.destination);
  g.ins[0] = m;
  // envíos: eco y reverb
  g.eco = { entrada: c.createGain(), delay: c.createDelay(2), fb: c.createGain(), filtro: c.createBiquadFilter() };
  g.eco.filtro.type = 'lowpass'; g.eco.filtro.frequency.value = 3500; g.eco.fb.gain.value = 0.38;
  g.eco.entrada.connect(g.eco.delay); g.eco.delay.connect(g.eco.filtro).connect(g.eco.fb).connect(g.eco.delay);
  g.eco.filtro.connect(m.entrada);
  g.rev = { entrada: c.createGain(), conv: c.createConvolver() };
  g.rev.conv.buffer = crearImpulso(c);
  g.rev.entrada.connect(g.rev.conv).connect(m.entrada);
  for (let i = 1; i <= NUM_INSERTS; i++) {
    const s = { entrada: c.createGain(), low: c.createBiquadFilter(), high: c.createBiquadFilter(), vol: c.createGain(),
      pan: c.createStereoPanner(), eco: c.createGain(), rev: c.createGain() };
    s.low.type = 'lowshelf'; s.low.frequency.value = 220; s.high.type = 'highshelf'; s.high.frequency.value = 4000;
    s.entrada.connect(s.low).connect(s.high).connect(s.vol).connect(s.pan).connect(m.entrada);
    s.pan.connect(s.eco).connect(g.eco.entrada); s.pan.connect(s.rev).connect(g.rev.entrada);
    if (medir) { s.an = c.createAnalyser(); s.an.fftSize = 256; s.pan.connect(s.an); }
    g.ins[i] = s;
  }
  aplicarMezcla(g);
  return g;
}

function nodoCanal(g, ch) {
  let n = g.canales.get(ch.id);
  if (!n) {
    n = { vol: g.c.createGain(), pan: g.c.createStereoPanner(), ins: -1 };
    n.vol.connect(n.pan);
    g.canales.set(ch.id, n);
  }
  if (n.ins !== ch.ins) {
    try { n.pan.disconnect(); } catch (e) { /* nada conectado */ }
    n.pan.connect(g.ins[ch.ins]?.entrada || g.ins[0].entrada);
    n.ins = ch.ins;
  }
  return n;
}

function nodoMelodia(g) {
  if (!g.mel) {
    const c = g.c, n = { vol: c.createGain(), eco: c.createGain(), rev: c.createGain() };
    n.vol.connect(g.ins[0].entrada); n.vol.connect(n.eco).connect(g.eco.entrada); n.vol.connect(n.rev).connect(g.rev.entrada);
    g.mel = n;
  }
  return g.mel;
}
function tocarMelodia(g, t, nota, dur, vel = 0.8) { tocarSynth(g, { p: P.melodia.synth }, nodoMelodia(g).vol, t, nota, dur, vel); }

function aplicarMezcla(g) {
  if (!g || !P) return;
  const t = g.c.currentTime, offline = typeof OfflineAudioContext !== 'undefined' && g.c instanceof OfflineAudioContext;
  const fija = offline ? (param, v) => { param.value = v; } : (param, v) => param.setTargetAtTime(v, t, 0.015);
  const hayMaster = P.mixer[0];
  fija(g.ins[0].vol.gain, hayMaster.mute ? 0 : hayMaster.vol * hayMaster.vol * 1.4);
  fija(g.eco.delay.delayTime, durPaso() * 3);
  for (let i = 1; i <= NUM_INSERTS; i++) {
    const s = g.ins[i], x = P.mixer[i];
    fija(s.vol.gain, x.mute ? 0 : x.vol * x.vol * 1.4); fija(s.pan.pan, x.pan);
    fija(s.low.gain, x.low); fija(s.high.gain, x.high); fija(s.eco.gain, x.eco); fija(s.rev.gain, x.rev * 0.8);
  }
  const mel = P.melodia, nm = nodoMelodia(g);
  fija(nm.vol.gain, mel.synth.vol * mel.synth.vol); fija(nm.eco.gain, mel.synth.eco); fija(nm.rev.gain, mel.synth.rev * 0.8);
  const haySolo = P.canales.some(c => c.solo);
  for (const ch of P.canales) {
    const n = nodoCanal(g, ch);
    const v = (ch.mute || (haySolo && !ch.solo)) ? 0 : ch.vol * ch.vol;
    fija(n.vol.gain, v); fija(n.pan.pan, ch.pan);
  }
  for (const [id, n] of g.canales) if (!canalPorId(id)) { try { n.pan.disconnect(); } catch (e) { /* ya */ } g.canales.delete(id); }
}

/* ---------- Voces ---------- */
function envolvente(gn, t, vel, ataque, caida) {
  gn.gain.setValueAtTime(0.0001, t);
  gn.gain.exponentialRampToValueAtTime(Math.max(vel, 0.001), t + ataque);
  gn.gain.exponentialRampToValueAtTime(0.0001, t + ataque + caida);
}

function tocarBateria(g, ch, salida, t, vel, semis) {
  const c = g.c, p = ch.p, dec = p.dec ?? 1, tono = Math.pow(2, ((p.tono || 0) + semis) / 12), col = p.color ?? 0.5;
  const ruido = (desde = 0) => { const r = c.createBufferSource(); r.buffer = g.ruido; r.start(t, desde); return r; };
  switch (ch.clave) {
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
      const abierto = ch.clave === 'ohat';
      const r = ruido(Math.random() * 0.5), hp = c.createBiquadFilter(), pk = c.createBiquadFilter(), gn = c.createGain();
      hp.type = 'highpass'; hp.frequency.value = 6500 * tono; pk.type = 'peaking'; pk.frequency.value = 10000; pk.gain.value = 6 * col;
      const largo = (abierto ? 0.32 : 0.045) * dec;
      envolvente(gn, t, vel * 0.6, 0.001, largo);
      r.connect(hp).connect(pk).connect(gn).connect(salida); r.stop(t + largo + 0.05);
      if (abierto) g.ohat.set(ch.id, gn);
      else for (const og of g.ohat.values()) { og.gain.cancelScheduledValues(t); og.gain.setTargetAtTime(0.0001, t, 0.008); }
      break;
    }
    case 'tom': {
      const o = c.createOscillator(), gn = c.createGain();
      o.frequency.setValueAtTime(150 * tono, t); o.frequency.exponentialRampToValueAtTime(85 * tono, t + 0.3 * dec);
      envolvente(gn, t, vel, 0.003, 0.35 * dec); o.connect(gn).connect(salida); o.start(t); o.stop(t + 0.45 * dec + 0.05);
      break;
    }
    default: { // cencerro
      const gn = c.createGain(), bp = c.createBiquadFilter();
      bp.type = 'bandpass'; bp.frequency.value = 800 * tono; bp.Q.value = 1 + 3 * col;
      [540, 800].forEach(f => { const o = c.createOscillator(); o.type = 'square'; o.frequency.value = f * tono; o.connect(bp); o.start(t); o.stop(t + 0.4 * dec + 0.05); });
      envolvente(gn, t, vel * 0.5, 0.002, 0.28 * dec); bp.connect(gn).connect(salida);
    }
  }
}

function tocarSynth(g, ch, salida, t, nota, dur, vel) {
  const c = g.c, p = ch.p, f = mtof(nota + 12 * (p.oct || 0));
  const att = Math.max(0.002, p.att ?? 0.01), dec = Math.max(0.01, p.dec ?? 0.2), sus = clamp(p.sus ?? 0.5, 0, 1), rel = Math.max(0.01, p.rel ?? 0.2);
  const fil = c.createBiquadFilter(), amp = c.createGain();
  fil.type = 'lowpass'; fil.Q.value = p.res ?? 2;
  const corte = clamp(p.cut ?? 2000, 40, 18000);
  fil.frequency.setValueAtTime(clamp(corte * (1 + (p.env ?? 1) * 4), 40, 18000), t);
  fil.frequency.setTargetAtTime(corte, t + 0.003, (att + dec) / 3 + 0.01);
  const fin = t + Math.max(dur, att);
  amp.gain.setValueAtTime(0, t);
  amp.gain.linearRampToValueAtTime(vel * 0.32, t + att);
  amp.gain.setTargetAtTime(vel * 0.32 * sus, t + att, dec / 3);
  amp.gain.setTargetAtTime(0, fin, rel / 4);
  const supersierra = p.onda === 'supersaw';
  const voces = supersierra ? [-1, -0.4, 0, 0.4, 1] : (p.det || 0) > 0 ? [-1, 1] : [0];
  let lfo = null;
  if ((p.vib || 0) > 0) {
    lfo = c.createOscillator(); const prof = c.createGain();
    lfo.frequency.value = 5.5; prof.gain.setValueAtTime(0, t); prof.gain.linearRampToValueAtTime(p.vib, t + 0.25);
    lfo.connect(prof); lfo.start(t); lfo.stop(fin + rel + 0.1); lfo = prof;
  }
  voces.forEach(d => {
    const o = c.createOscillator(); o.type = supersierra ? 'sawtooth' : (p.onda || 'sawtooth');
    o.frequency.value = f; o.detune.value = d * Math.max(p.det || 0, supersierra ? 12 : 0);
    if (lfo) lfo.connect(o.detune);
    o.connect(fil); o.start(t); o.stop(fin + rel + 0.1);
  });
  const vg = voces.length > 2 ? 0.55 : 1;
  if (vg !== 1) { const comp = c.createGain(); comp.gain.value = vg; fil.connect(comp).connect(amp); } else fil.connect(amp);
  amp.connect(salida);
}

function tocarMuestra(g, ch, salida, t, nota, dur, vel) {
  const buf = muestras.get(ch.muestra?.url);
  if (!buf) return;
  const c = g.c, src = c.createBufferSource(), amp = c.createGain();
  src.buffer = buf; src.playbackRate.value = Math.pow(2, (nota - 60 + (ch.p.tono || 0)) / 12);
  amp.gain.setValueAtTime(vel, t);
  src.connect(amp).connect(salida); src.start(t);
  if (ch.p.corte) { amp.gain.setTargetAtTime(0, t + dur, 0.03); src.stop(t + dur + 0.2); }
}

function tocar(g, ch, t, nota, dur, vel = 0.85) {
  const salida = nodoCanal(g, ch).vol;
  if (ch.tipo === 'bateria') tocarBateria(g, ch, salida, t, vel, nota - 60);
  else if (ch.tipo === 'muestra') tocarMuestra(g, ch, salida, t, nota, dur, vel);
  else tocarSynth(g, ch, salida, t, nota, dur, vel);
}

function clicMetronomo(g, t, fuerte) {
  const o = g.c.createOscillator(), gn = g.c.createGain(); o.type = 'square';
  o.frequency.value = fuerte ? 1600 : 1000; envolvente(gn, t, 0.15, 0.001, 0.04);
  o.connect(gn).connect(g.ins[0].entrada); o.start(t); o.stop(t + 0.06);
}

/* ---------- Secuenciación ---------- */
function tocarPasoPatron(g, pat, s, t, dp) {
  for (const ch of P.canales) {
    const v = pat.pasos[ch.id]?.[s];
    if (v) tocar(g, ch, t, ch.raiz ?? 60, dp, typeof v === 'number' ? Math.min(1, v) * 0.85 : 0.85);
    const ns = pat.notas[ch.id];
    if (ns) for (const n of ns) if (n.s === s) tocar(g, ch, t, n.n, n.l * dp, n.v ?? 0.8);
  }
}

function pasosCancion() { return P.playlist.compases * 16; }

function tocarPasoGlobal(g, paso, t, modoX, metro) {
  const dp = durPaso();
  if (modoX === 'mel') {
    const m = P.melodia, s = paso % m.len;
    for (const n of m.notas) if (n.s === s) tocarMelodia(g, t, gradoAMidi(n.g), n.l * dp, n.v ?? 0.8);
    if ($('#mel-ritmo').checked) { const pat = patActual(); tocarPasoPatron(g, pat, s % pat.len, t, dp); }
    if (metro && s % 4 === 0) clicMetronomo(g, t, s % 16 === 0);
    return s;
  }
  if (modoX === 'pat') {
    const pat = patActual(), s = paso % pat.len;
    tocarPasoPatron(g, pat, s, t, dp);
    if (metro && s % 4 === 0) clicMetronomo(g, t, s % 16 === 0);
    return s;
  }
  const s = paso % pasosCancion(), compas = Math.floor(s / 16);
  for (const cl of P.playlist.clips) {
    const pat = P.patrones.find(p => p.id === cl.p);
    if (!pat || compas < cl.b || compas >= cl.b + compasesPat(pat)) continue;
    const ps = s - cl.b * 16;
    if (ps < pat.len) tocarPasoPatron(g, pat, ps, t, dp);
  }
  if (metro && s % 4 === 0) clicMetronomo(g, t, s % 16 === 0);
  return s;
}

const reloj = { sonando: false, paso: 0, siguiente: 0, timer: 0, cola: [], inicioCancion: 0 };

function desfaseSwing(paso) { return (paso % 2) ? durPaso() * (P.swing / 100) * 0.66 : 0; }

function programar() {
  const dp = durPaso();
  while (reloj.siguiente < ctx.currentTime + 0.12) {
    const t = reloj.siguiente + desfaseSwing(reloj.paso);
    const m = modoEfectivo(), s = tocarPasoGlobal(G, reloj.paso, t, m, $('#metro').checked);
    reloj.cola.push({ s, t, modo: m });
    reloj.paso++; reloj.siguiente += dp;
  }
}

async function asegurarAudio() {
  if (!ctx) {
    ctx = new (window.AudioContext || window.webkitAudioContext)({ latencyHint: 'interactive' });
    G = crearGrafo(ctx, true);
    await cargarMuestras();
  }
  if (ctx.state !== 'running') await ctx.resume();
}

async function play() {
  await asegurarAudio();
  if (reloj.sonando) return pausa();
  reloj.sonando = true; reloj.cola = [];
  reloj.paso = modoEfectivo() === 'song' ? reloj.inicioCancion * 16 : 0;
  reloj.siguiente = ctx.currentTime + 0.06;
  aplicarMezcla(G);
  programar();
  reloj.timer = setInterval(programar, 25);
  for (const b of ['#b-play', '#mel-play']) { $(b).classList.add('on'); $(b).textContent = '❚❚'; }
}
function pausa() {
  reloj.sonando = false; clearInterval(reloj.timer);
  for (const b of ['#b-play', '#mel-play']) { $(b).classList.remove('on'); $(b).textContent = '▶'; }
  marcarMel(-1);
}
function stop() { pausa(); reloj.cola = []; marcarPaso(-1); pintarCabeza(modoEfectivo() === 'song' ? reloj.inicioCancion * 16 : -1); $('#lcd').textContent = '1.1.1'; }

/* ---------- Exportar WAV ---------- */
async function exportarWav() {
  await asegurarAudio();
  const dp = durPaso();
  const me = modoEfectivo();
  const total = me === 'song' ? pasosCancion() : me === 'mel' ? P.melodia.len * 2 : patActual().len * 2;
  const sr = 44100, seg = total * dp + 2.5;
  aviso('Exportando…');
  const off = new OfflineAudioContext(2, Math.ceil(sr * seg), sr);
  const g = crearGrafo(off, false);
  for (let i = 0; i < total; i++) tocarPasoGlobal(g, i, 0.02 + i * dp + desfaseSwing(i), me, false);
  const buf = await off.startRendering();
  const blob = aWav(buf);
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = (P.nombre || 'cancion') + (me === 'mel' ? ' - melodia' : '') + '.wav';
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  aviso('WAV exportado ✔');
}
function aWav(buf) {
  const n = buf.length, canales = 2, datos = new DataView(new ArrayBuffer(44 + n * canales * 2));
  const esc = (o, s) => { for (let i = 0; i < s.length; i++) datos.setUint8(o + i, s.charCodeAt(i)); };
  esc(0, 'RIFF'); datos.setUint32(4, 36 + n * 4, true); esc(8, 'WAVE'); esc(12, 'fmt ');
  datos.setUint32(16, 16, true); datos.setUint16(20, 1, true); datos.setUint16(22, canales, true);
  datos.setUint32(24, buf.sampleRate, true); datos.setUint32(28, buf.sampleRate * 4, true);
  datos.setUint16(32, 4, true); datos.setUint16(34, 16, true); esc(36, 'data'); datos.setUint32(40, n * 4, true);
  const L = buf.getChannelData(0), R = buf.getChannelData(buf.numberOfChannels > 1 ? 1 : 0);
  let o = 44;
  for (let i = 0; i < n; i++) {
    datos.setInt16(o, clamp(L[i], -1, 1) * 32767, true); datos.setInt16(o + 2, clamp(R[i], -1, 1) * 32767, true); o += 4;
  }
  return new Blob([datos], { type: 'audio/wav' });
}

/* ---------- Muestras ---------- */
async function cargarMuestra(url) {
  if (muestras.has(url) || !ctx) return;
  const r = await fetch(url);
  if (!r.ok) throw new Error('No se pudo descargar la muestra');
  muestras.set(url, await ctx.decodeAudioData(await r.arrayBuffer()));
}
async function cargarMuestras() {
  for (const ch of P.canales) if (ch.tipo === 'muestra' && ch.muestra?.url) {
    try { await cargarMuestra(ch.muestra.url); } catch (e) { aviso('No se pudo cargar ' + ch.muestra.nombre); }
  }
}
async function subirMuestra(archivo, canalExistente) {
  if (!archivo) return;
  aviso('Subiendo ' + archivo.name + '…');
  try {
    const r = await fetch('api/muestras', { method: 'POST', headers: { 'X-Nombre': encodeURIComponent(archivo.name) }, body: archivo });
    const j = await respuestaJson(r);
    await asegurarAudio();
    await cargarMuestra(j.url);
    const ch = canalExistente || nuevoCanal('lead', { tipo: 'muestra', clave: 'muestra', color: '#94a3b8', ins: 7, p: { tono: 0, corte: false } });
    ch.nombre = archivo.name.replace(/\.[^.]+$/, '').slice(0, 24);
    ch.muestra = { url: j.url, nombre: archivo.name };
    if (!canalExistente) P.canales.push(ch);
    canalSel = ch.id; cambio(true);
    aviso('Muestra añadida ✔');
  } catch (e) { aviso('❌ ' + e.message); }
}

/* ---------- Perillas ---------- */
function perilla({ min = 0, max = 1, valor = 0, defecto = valor, titulo = '', fmt = v => v.toFixed(2), cambia, bipolar = false, log = false }) {
  const el = document.createElementNS(SVGNS, 'svg');
  el.setAttribute('viewBox', '0 0 40 40'); el.classList.add('perilla');
  el.innerHTML = '<circle cx="20" cy="20" r="12" fill="var(--panel2)" stroke="var(--borde)" stroke-width="2"/>' +
    '<path class="pista" fill="none" stroke="var(--rejilla2)" stroke-width="3.5" stroke-linecap="round"/>' +
    '<path class="arco" fill="none" stroke="var(--acento)" stroke-width="3.5" stroke-linecap="round"/>' +
    '<line x1="20" y1="20" x2="20" y2="10" stroke="var(--texto)" stroke-width="2.5" stroke-linecap="round"/>';
  const tit = document.createElementNS(SVGNS, 'title'); el.appendChild(tit);
  const aF = v => log ? Math.log(v / min) / Math.log(max / min) : (v - min) / (max - min);
  const deF = f => log ? min * Math.pow(max / min, f) : min + f * (max - min);
  let v = valor;
  const punto = a => { const r = a * Math.PI / 180; return `${(20 + 16 * Math.sin(r)).toFixed(2)} ${(20 - 16 * Math.cos(r)).toFixed(2)}`; };
  const arco = (a0, a1) => a1 - a0 < 0.5 ? '' : `M ${punto(a0)} A 16 16 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${punto(a1)}`;
  function dibujar() {
    const a = -135 + 270 * clamp(aF(v), 0, 1), cero = bipolar ? 0 : -135;
    el.querySelector('line').setAttribute('transform', `rotate(${a} 20 20)`);
    el.querySelector('.pista').setAttribute('d', arco(-135, 135));
    el.querySelector('.arco').setAttribute('d', arco(Math.min(cero, a), Math.max(cero, a)));
    tit.textContent = `${titulo}: ${fmt(v)}`;
  }
  const poner = (nv, avisar = true) => { v = deF(clamp(aF(nv), 0, 1)); if (!log) v = clamp(nv, min, max); dibujar(); if (avisar) cambia?.(v); };
  let y0 = 0, f0 = 0;
  el.addEventListener('pointerdown', e => { e.preventDefault(); el.setPointerCapture(e.pointerId); y0 = e.clientY; f0 = aF(v); });
  el.addEventListener('pointermove', e => {
    if (!el.hasPointerCapture(e.pointerId)) return;
    const f = clamp(f0 + (y0 - e.clientY) / (e.shiftKey ? 600 : 150), 0, 1);
    poner(deF(f));
  });
  el.addEventListener('wheel', e => { e.preventDefault(); poner(deF(clamp(aF(v) - Math.sign(e.deltaY) * 0.04, 0, 1))); }, { passive: false });
  el.addEventListener('dblclick', () => poner(defecto));
  el.poner = nv => poner(nv, false);
  dibujar();
  return el;
}
const pct = v => Math.round(v * 100) + '%';
const panTxt = v => Math.abs(v) < 0.01 ? 'Centro' : (v < 0 ? 'Izq ' : 'Der ') + Math.round(Math.abs(v) * 100);

/* ---------- Secuenciador de canales ---------- */
let celdasPaso = [];   // [fila][paso] -> botón
let pasoMarcado = -1;

function pintarRack() {
  const pat = patActual(), rack = $('#rack');
  rack.innerHTML = ''; celdasPaso = [];
  $('#sel-pasos').value = String(pat.len);
  $('#rack-info').textContent = `${pat.nombre} · ${pat.len} pasos`;
  P.canales.forEach(ch => {
    const fila = document.createElement('div');
    fila.className = 'fila-canal' + (ch.id === canalSel ? ' sel' : '');
    const led = document.createElement('button');
    led.className = 'c-led' + (ch.mute ? ' off' : '') + (ch.solo ? ' solo' : '');
    led.title = 'Clic: silenciar · Clic derecho o Ctrl+clic: solo';
    led.onclick = e => { if (e.ctrlKey || e.metaKey) ch.solo = !ch.solo; else ch.mute = !ch.mute; cambio(true); };
    led.oncontextmenu = e => { e.preventDefault(); ch.solo = !ch.solo; cambio(true); };
    const kp = perilla({ min: -1, max: 1, valor: ch.pan, defecto: 0, titulo: 'Panorama', fmt: panTxt, bipolar: true, cambia: v => { ch.pan = v; cambio(); } });
    const kv = perilla({ min: 0, max: 1.25, valor: ch.vol, defecto: 0.8, titulo: 'Volumen', fmt: pct, cambia: v => { ch.vol = v; cambio(); } });
    const nombre = document.createElement('button');
    nombre.className = 'c-nombre'; nombre.textContent = ch.nombre; nombre.style.borderLeft = `4px solid ${ch.color}`;
    nombre.title = 'Clic: elegir (el teclado toca este canal) · Doble clic: ajustes';
    nombre.onclick = async () => { canalSel = ch.id; pintarRack(); await asegurarAudio(); tocar(G, ch, ctx.currentTime + 0.01, ch.raiz ?? 60, 0.3); };
    nombre.ondblclick = () => abrirCanal(ch);
    const ins = document.createElement('select');
    ins.className = 'c-ins'; ins.title = 'Pista del mezclador';
    for (let i = 0; i <= NUM_INSERTS; i++) ins.add(new Option(i === 0 ? 'M' : String(i), i));
    ins.value = ch.ins; ins.onchange = () => { ch.ins = +ins.value; cambio(); };
    const bPiano = document.createElement('button'); bPiano.className = 'c-btn'; bPiano.textContent = '🎹'; bPiano.title = 'Piano roll';
    bPiano.onclick = () => abrirPiano(ch);
    const bAj = document.createElement('button'); bAj.className = 'c-btn'; bAj.textContent = '⚙'; bAj.title = 'Ajustes del instrumento';
    bAj.onclick = () => abrirCanal(ch);
    fila.append(led, kp, kv, nombre, ins, bPiano, bAj);

    const notas = pat.notas[ch.id];
    if (notas && notas.length) {
      const cv = document.createElement('canvas');
      cv.className = 'mini-roll'; cv.width = pat.len * 27; cv.height = 30; cv.style.width = cv.width + 'px';
      cv.title = 'Notas del piano roll (clic para editar)'; cv.onclick = () => abrirPiano(ch);
      dibujarMiniRoll(cv, notas, pat.len, ch.color);
      fila.appendChild(cv); celdasPaso.push(null);
    } else {
      const pasos = document.createElement('div'); pasos.className = 'pasos';
      const arr = pasosDe(pat, ch.id), celdas = [];
      for (let s = 0; s < pat.len; s++) {
        const b = document.createElement('button');
        b.className = 'paso' + (Math.floor(s / 4) % 2 ? ' grupo' : '') + (arr[s] ? ' on' : '');
        b.setAttribute('aria-label', `Paso ${s + 1}`);
        b.onpointerdown = e => {
          e.preventDefault();
          arr[s] = arr[s] ? 0 : 1; b.classList.toggle('on', !!arr[s]);
          if (arr[s] && !reloj.sonando) asegurarAudio().then(() => tocar(G, ch, ctx.currentTime + 0.01, ch.raiz ?? 60, durPaso()));
          pintarRegla = true; cambio(false, false);
        };
        b.oncontextmenu = e => e.preventDefault();
        pasos.appendChild(b); celdas.push(b);
      }
      fila.appendChild(pasos); celdasPaso.push(celdas);
    }
    const bX = document.createElement('button'); bX.className = 'c-btn'; bX.textContent = '✕'; bX.title = 'Quitar canal';
    bX.onclick = () => { if (confirm(`¿Quitar el canal «${ch.nombre}»?`)) { P.canales = P.canales.filter(c => c !== ch); P.patrones.forEach(p => { delete p.pasos[ch.id]; delete p.notas[ch.id]; }); cambio(true); } };
    fila.appendChild(bX);
    rack.appendChild(fila);
  });
  pasoMarcado = -1;
}
let pintarRegla = false;

function dibujarMiniRoll(cv, notas, len, color) {
  const x = cv.getContext('2d'), w = cv.width / len;
  const ns = notas.map(n => n.n), lo = Math.min(...ns), hi = Math.max(...ns), rango = Math.max(hi - lo, 6);
  x.clearRect(0, 0, cv.width, cv.height);
  x.fillStyle = color;
  for (const n of notas) {
    const y = 26 - ((n.n - lo) / rango) * 22;
    x.fillRect(n.s * w + 1, y - 2, Math.max(n.l * w - 2, 2), 3);
  }
}

function marcarPaso(s) {
  if (pasoMarcado === s) return;
  for (const fila of celdasPaso) if (fila) { fila[pasoMarcado]?.classList.remove('actual'); fila[s]?.classList.add('actual'); }
  pasoMarcado = s;
}

/* ---------- Patrones ---------- */
function pintarPatrones() {
  const sel = $('#sel-pat'); sel.innerHTML = '';
  P.patrones.forEach(p => sel.add(new Option(p.nombre, p.id)));
  sel.value = patActual().id;
}

/* ---------- Playlist ---------- */
const ANCHO_COMPAS = 44;
function pintarPlaylist() {
  const pl = $('#playlist'), comp = P.playlist.compases;
  pl.innerHTML = '';
  const regla = document.createElement('div'); regla.className = 'pl-regla';
  regla.innerHTML = '<div class="pl-cab">Compás</div>';
  for (let b = 0; b < comp; b++) {
    const c = document.createElement('div'); c.className = 'pl-celda c4' + (b === reloj.inicioCancion ? ' loop' : ''); c.textContent = b + 1;
    c.title = 'Empezar la canción aquí';
    c.onclick = () => { reloj.inicioCancion = b; if (reloj.sonando && modo === 'song') { reloj.paso = b * 16; reloj.siguiente = ctx.currentTime + 0.05; } pintarPlaylist(); };
    regla.appendChild(c);
  }
  pl.appendChild(regla);
  for (let t = 0; t < PL_PISTAS; t++) {
    const fila = document.createElement('div'); fila.className = 'pl-pista';
    fila.innerHTML = `<div class="pl-cab">Pista ${t + 1}</div>`;
    const celdas = [];
    for (let b = 0; b < comp; b++) {
      const c = document.createElement('div'); c.className = 'pl-celda' + (b % 4 === 0 ? ' c4' : '');
      c.onclick = () => clicPlaylist(t, b, false);
      c.oncontextmenu = e => { e.preventDefault(); clicPlaylist(t, b, true); };
      pulsacionLarga(c, () => clicPlaylist(t, b, true));
      fila.appendChild(c); celdas.push(c);
    }
    for (const cl of P.playlist.clips.filter(c => c.t === t)) {
      const pat = P.patrones.find(p => p.id === cl.p);
      if (!pat || cl.b >= comp) continue;
      const d = document.createElement('div'); d.className = 'pl-clip';
      d.style.width = (compasesPat(pat) * ANCHO_COMPAS - 2) + 'px'; d.style.background = pat.color; d.textContent = pat.nombre;
      celdas[cl.b].appendChild(d);
    }
    pl.appendChild(fila);
  }
  const cab = document.createElement('div'); cab.className = 'pl-cabeza'; cab.id = 'pl-cabeza'; cab.style.display = 'none';
  pl.appendChild(cab);
}

function clipEn(t, b) {
  return P.playlist.clips.find(cl => {
    const pat = P.patrones.find(p => p.id === cl.p);
    return cl.t === t && pat && b >= cl.b && b < cl.b + compasesPat(pat);
  });
}
function clicPlaylist(t, b, borrar) {
  const existe = clipEn(t, b);
  if (borrar) { if (existe) { P.playlist.clips = P.playlist.clips.filter(c => c !== existe); cambio(true); } return; }
  if (existe) { patSel = existe.p; cambio(true); return; }
  const pat = patActual(), largo = compasesPat(pat);
  P.playlist.clips = P.playlist.clips.filter(cl => {
    if (cl.t !== t) return true;
    const pc = P.patrones.find(p => p.id === cl.p); const fin = cl.b + (pc ? compasesPat(pc) : 1);
    return fin <= b || cl.b >= b + largo;
  });
  P.playlist.clips.push({ t, b, p: pat.id });
  cambio(true);
}
function pintarCabeza(paso) {
  const cab = $('#pl-cabeza'); if (!cab) return;
  if (paso < 0) { cab.style.display = 'none'; return; }
  cab.style.display = 'block'; cab.style.left = (110 + (paso / 16) * ANCHO_COMPAS) + 'px';
}

function pulsacionLarga(el, fn) {
  let timer = 0;
  el.addEventListener('touchstart', () => { timer = setTimeout(() => { timer = -1; fn(); }, 550); }, { passive: true });
  const cancelar = e => { if (timer === -1 && e.type === 'touchend') e.preventDefault(); clearTimeout(timer); timer = 0; };
  el.addEventListener('touchend', cancelar); el.addEventListener('touchmove', cancelar, { passive: true });
}

/* ---------- Mezclador ---------- */
let vumetros = [];
function pintarMixer() {
  const mx = $('#mixer'); mx.innerHTML = ''; vumetros = [];
  P.mixer.forEach((x, i) => {
    const t = document.createElement('div'); t.className = 'tira' + (i === 0 ? ' master' : '');
    const nom = document.createElement('input'); nom.className = 't-nombre'; nom.value = x.nombre; nom.maxLength = 14;
    nom.onchange = () => { x.nombre = nom.value || (i ? 'Pista ' + i : 'Master'); cambio(); };
    t.appendChild(nom);
    const per = document.createElement('div'); per.className = 'perillas';
    const et = (k, txt) => { const d = document.createElement('div'); d.append(k, txt); per.appendChild(d); };
    if (i > 0) {
      et(perilla({ min: -12, max: 12, valor: x.low, defecto: 0, bipolar: true, titulo: 'Graves', fmt: v => v.toFixed(1) + ' dB', cambia: v => { x.low = v; cambio(); } }), 'Graves');
      et(perilla({ min: -12, max: 12, valor: x.high, defecto: 0, bipolar: true, titulo: 'Agudos', fmt: v => v.toFixed(1) + ' dB', cambia: v => { x.high = v; cambio(); } }), 'Agudos');
      et(perilla({ min: 0, max: 1, valor: x.eco, defecto: 0, titulo: 'Eco', fmt: pct, cambia: v => { x.eco = v; cambio(); } }), 'Eco');
      et(perilla({ min: 0, max: 1, valor: x.rev, defecto: 0, titulo: 'Reverb', fmt: pct, cambia: v => { x.rev = v; cambio(); } }), 'Reverb');
      et(perilla({ min: -1, max: 1, valor: x.pan, defecto: 0, bipolar: true, titulo: 'Panorama', fmt: panTxt, cambia: v => { x.pan = v; cambio(); } }), 'Pan');
    }
    t.appendChild(per);
    const fz = document.createElement('div'); fz.className = 'fader-zona';
    const f = document.createElement('input'); f.type = 'range'; f.className = 'fader'; f.min = 0; f.max = 1.25; f.step = 0.01; f.value = x.vol;
    f.title = 'Volumen'; f.oninput = () => { x.vol = +f.value; cambio(); }; f.ondblclick = () => { x.vol = i ? 0.8 : 0.85; f.value = x.vol; cambio(); };
    const vu = document.createElement('canvas'); vu.className = 'vu'; vu.width = 10; vu.height = 130;
    fz.append(f, vu); t.appendChild(fz); vumetros[i] = { cv: vu, pico: 0 };
    const m = document.createElement('button'); m.className = 't-mute' + (x.mute ? ' on' : ''); m.textContent = 'MUTE';
    m.onclick = () => { x.mute = !x.mute; m.classList.toggle('on', x.mute); cambio(); };
    t.appendChild(m);
    mx.appendChild(t);
  });
}

const bufMed = new Float32Array(512);
function nivel(an) {
  if (!an) return 0;
  const d = bufMed.subarray(0, an.fftSize); an.getFloatTimeDomainData(d);
  let p = 0; for (let i = 0; i < d.length; i++) p = Math.max(p, Math.abs(d[i]));
  return p;
}
function pintarVu(cv, v, horizontal) {
  const x = cv.getContext('2d'), w = cv.width, h = cv.height;
  x.clearRect(0, 0, w, h);
  const f = clamp(v, 0, 1.1) / 1.1;
  const grad = horizontal ? x.createLinearGradient(0, 0, w, 0) : x.createLinearGradient(0, h, 0, 0);
  grad.addColorStop(0, '#14b8a6'); grad.addColorStop(0.7, '#eab308'); grad.addColorStop(0.95, '#ef4444');
  x.fillStyle = grad;
  if (horizontal) x.fillRect(0, 0, w * f, h); else x.fillRect(0, h * (1 - f), w, h * f);
}

/* ---------- Piano roll ---------- */
const PR = { ch: null, fila: 14, col: 24, bajo: 24, alto: 96, arr: null };
function abrirPiano(ch) {
  PR.ch = ch; canalSel = ch.id;
  $('#piano-titulo').textContent = `Piano roll · ${ch.nombre} · ${patActual().nombre}`;
  $('#ventana-piano').hidden = false;
  const teclas = $('#piano-teclas'); teclas.innerHTML = '';
  for (let m = PR.alto - 1; m >= PR.bajo; m--) {
    const t = document.createElement('div'); t.className = 'tecla' + (esNegra(m) ? ' negra' : '');
    t.textContent = m % 12 === 0 ? nombreNota(m) : '';
    t.onpointerdown = async () => { await asegurarAudio(); tocar(G, ch, ctx.currentTime + 0.01, m, 0.4); };
    teclas.appendChild(t);
  }
  dibujarPiano();
  const sc = $('#piano-scroll');
  const notas = notasDe(patActual(), ch.id);
  const centro = notas.length ? notas.reduce((a, n) => a + n.n, 0) / notas.length : 64;
  sc.scrollTop = (PR.alto - centro) * PR.fila - sc.clientHeight / 2;
}
function cerrarPiano() { $('#ventana-piano').hidden = true; PR.ch = null; cambio(true); }

function dibujarPiano() {
  if (!PR.ch) return;
  const pat = patActual(), cv = $('#piano-canvas'), filas = PR.alto - PR.bajo;
  PR.col = Math.max(24, Math.floor(($('#piano-scroll').clientWidth - 58) / pat.len));
  const w = pat.len * PR.col, h = filas * PR.fila, dpr = window.devicePixelRatio || 1;
  if (cv.width !== w * dpr || cv.height !== h * dpr) { cv.width = w * dpr; cv.height = h * dpr; cv.style.width = w + 'px'; cv.style.height = h + 'px'; }
  const x = cv.getContext('2d'); x.setTransform(dpr, 0, 0, dpr, 0, 0);
  const css = getComputedStyle(document.documentElement), v = n => css.getPropertyValue(n).trim();
  x.fillStyle = v('--panel'); x.fillRect(0, 0, w, h);
  for (let m = PR.bajo; m < PR.alto; m++) {
    const y = (PR.alto - 1 - m) * PR.fila;
    if (esNegra(m)) { x.fillStyle = v('--fondo'); x.fillRect(0, y, w, PR.fila); }
    x.fillStyle = m % 12 === 0 ? v('--rejilla2') : v('--rejilla'); x.fillRect(0, y + PR.fila - 1, w, 1);
  }
  for (let s = 0; s <= pat.len; s++) {
    x.fillStyle = s % 16 === 0 ? v('--acento') : s % 4 === 0 ? v('--rejilla2') : v('--rejilla');
    x.globalAlpha = s % 16 === 0 ? 0.6 : 1; x.fillRect(s * PR.col, 0, 1, h); x.globalAlpha = 1;
  }
  // fantasmas de otros canales
  for (const ch of P.canales) {
    if (ch.id === PR.ch.id) continue;
    x.fillStyle = ch.color; x.globalAlpha = 0.18;
    for (const n of pat.notas[ch.id] || []) x.fillRect(n.s * PR.col + 1, (PR.alto - 1 - n.n) * PR.fila + 1, n.l * PR.col - 2, PR.fila - 2);
  }
  x.globalAlpha = 1;
  for (const n of notasDe(pat, PR.ch.id)) {
    const nx = n.s * PR.col, ny = (PR.alto - 1 - n.n) * PR.fila, nw = n.l * PR.col;
    x.fillStyle = PR.ch.color; x.globalAlpha = 0.45 + 0.55 * (n.v ?? 0.8);
    x.fillRect(nx + 1, ny + 1, nw - 2, PR.fila - 2); x.globalAlpha = 1;
    x.strokeStyle = 'rgba(0,0,0,.45)'; x.strokeRect(nx + 1.5, ny + 1.5, nw - 3, PR.fila - 3);
    if (nw > 30) { x.fillStyle = '#0b1220'; x.font = '9px system-ui'; x.fillText(nombreNota(n.n), nx + 4, ny + PR.fila - 4); }
  }
  if (reloj.sonando && PR.marca >= 0) { x.fillStyle = v('--acento2'); x.fillRect(PR.marca * PR.col, 0, 2, h); }
}

(function interaccionPiano() {
  const cv = $('#piano-canvas');
  let arrastre = null, largo = 0;
  const pos = e => { const r = cv.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
  const notaEn = (p, notas) => {
    const m = PR.alto - 1 - Math.floor(p.y / PR.fila), s = p.x / PR.col;
    return notas.find(n => n.n === m && s >= n.s && s < n.s + n.l);
  };
  cv.addEventListener('contextmenu', e => e.preventDefault());
  cv.addEventListener('pointerdown', async e => {
    if (!PR.ch) return;
    e.preventDefault();
    const pat = patActual(), notas = notasDe(pat, PR.ch.id), p = pos(e), n = notaEn(p, notas);
    if (e.button === 2) { if (n) notas.splice(notas.indexOf(n), 1); dibujarPiano(); return; }
    cv.setPointerCapture(e.pointerId);
    const rej = +$('#piano-rejilla').value;
    if (n) {
      const borde = (n.s + n.l) * PR.col - p.x < 7;
      arrastre = { n, tipo: borde ? 'largo' : 'mover', dx: p.x / PR.col - n.s, x0: p.x, y0: p.y };
    } else {
      const s = Math.floor(p.x / PR.col / rej) * rej, m = PR.alto - 1 - Math.floor(p.y / PR.fila);
      if (s >= pat.len || m < PR.bajo || m >= PR.alto) return;
      const nueva = { s, n: m, l: Math.min(+$('#piano-dur').value, pat.len - s), v: 0.8 };
      notas.push(nueva);
      arrastre = { n: nueva, tipo: 'mover', dx: p.x / PR.col - s, x0: p.x, y0: p.y, nueva: true };
    }
    if (e.pointerType === 'touch') {
      clearTimeout(largo);
      largo = setTimeout(() => { if (arrastre && !arrastre.movida && !arrastre.nueva) { notas.splice(notas.indexOf(arrastre.n), 1); arrastre = null; dibujarPiano(); } }, 550);
    }
    await asegurarAudio(); tocar(G, PR.ch, ctx.currentTime + 0.01, arrastre?.n.n ?? 60, 0.25);
    dibujarPiano();
  });
  cv.addEventListener('pointermove', e => {
    const p = pos(e);
    if (!arrastre) { const pat = PR.ch && patActual(); const n = pat && notaEn(p, notasDe(pat, PR.ch.id)); cv.style.cursor = n && (n.s + n.l) * PR.col - p.x < 7 ? 'ew-resize' : n ? 'move' : 'crosshair'; return; }
    if (Math.abs(p.x - arrastre.x0) + Math.abs(p.y - arrastre.y0) > 4) arrastre.movida = true;
    const pat = patActual(), rej = +$('#piano-rejilla').value, n = arrastre.n;
    if (arrastre.tipo === 'largo') {
      n.l = clamp(Math.round((p.x / PR.col - n.s) / rej) * rej, rej, pat.len - n.s);
    } else {
      const s = clamp(Math.round((p.x / PR.col - arrastre.dx) / rej) * rej, 0, pat.len - n.l);
      const m = clamp(PR.alto - 1 - Math.floor(p.y / PR.fila), PR.bajo, PR.alto - 1);
      if (m !== n.n && ctx) tocar(G, PR.ch, ctx.currentTime + 0.01, m, 0.15);
      n.s = s; n.n = m;
    }
    dibujarPiano();
  });
  const fin = () => { clearTimeout(largo); if (arrastre) { arrastre = null; guardarLocal(); } };
  cv.addEventListener('pointerup', fin); cv.addEventListener('pointercancel', fin);
})();

/* ---------- Ajustes de canal ---------- */
function abrirCanal(ch) {
  $('#canal-titulo').textContent = 'Ajustes · ' + ch.nombre;
  const cuerpo = $('#canal-cuerpo'); cuerpo.innerHTML = '';
  const nombre = document.createElement('input'); nombre.value = ch.nombre; nombre.className = 'grande'; nombre.maxLength = 24;
  nombre.oninput = () => { ch.nombre = nombre.value || 'Canal'; $('#canal-titulo').textContent = 'Ajustes · ' + ch.nombre; };
  cuerpo.appendChild(nombre);
  const k = (txt, opts) => { const d = document.createElement('div'); d.className = 'perilla-et'; d.append(perilla(opts), txt); cuerpo.appendChild(d); };
  const p = ch.p, tocaPrueba = () => { if (ctx) tocar(G, ch, ctx.currentTime + 0.01, ch.raiz ?? 60, 0.35); };
  let pruebaT = 0; const prueba = () => { clearTimeout(pruebaT); pruebaT = setTimeout(tocaPrueba, 120); };
  if (ch.tipo === 'bateria') {
    k('Tono', { min: -12, max: 12, valor: p.tono ?? 0, defecto: 0, bipolar: true, titulo: 'Tono', fmt: v => v.toFixed(1) + ' st', cambia: v => { p.tono = v; prueba(); } });
    k('Duración', { min: 0.3, max: 2.5, valor: p.dec ?? 1, defecto: 1, titulo: 'Duración', fmt: v => '×' + v.toFixed(2), cambia: v => { p.dec = v; prueba(); } });
    k('Color', { min: 0, max: 1, valor: p.color ?? 0.5, defecto: 0.5, titulo: 'Color', fmt: pct, cambia: v => { p.color = v; prueba(); } });
  } else if (ch.tipo === 'muestra') {
    k('Tono', { min: -24, max: 24, valor: p.tono ?? 0, defecto: 0, bipolar: true, titulo: 'Tono', fmt: v => v.toFixed(1) + ' st', cambia: v => { p.tono = v; prueba(); } });
    const lab = document.createElement('label'); lab.className = 'grande';
    const cb = document.createElement('input'); cb.type = 'checkbox'; cb.checked = !!p.corte; cb.onchange = () => { p.corte = cb.checked; };
    lab.append(cb, ' Cortar al acabar la nota (si no, suena entera)'); cuerpo.appendChild(lab);
    const sub = document.createElement('label'); sub.className = 'subir grande'; sub.textContent = '🔁 Cambiar muestra (' + (ch.muestra?.nombre || '—') + ')';
    const fi = document.createElement('input'); fi.type = 'file'; fi.accept = 'audio/*'; fi.hidden = true;
    fi.onchange = () => { subirMuestra(fi.files[0], ch); cerrarVentanaCanal(); };
    sub.appendChild(fi); cuerpo.appendChild(sub);
  } else {
    const ondas = document.createElement('select'); ondas.className = 'grande';
    [['sawtooth', 'Onda: diente de sierra'], ['supersaw', 'Onda: supersierra (gorda)'], ['square', 'Onda: cuadrada'], ['triangle', 'Onda: triangular'], ['sine', 'Onda: senoidal']].forEach(([v, t]) => ondas.add(new Option(t, v)));
    ondas.value = p.onda || 'sawtooth'; ondas.onchange = () => { p.onda = ondas.value; prueba(); };
    cuerpo.appendChild(ondas);
    k('Octava', { min: -2, max: 2, valor: p.oct ?? 0, defecto: 0, bipolar: true, titulo: 'Octava', fmt: v => String(Math.round(v)), cambia: v => { p.oct = Math.round(v); prueba(); } });
    k('Desafinar', { min: 0, max: 40, valor: p.det ?? 8, defecto: 8, titulo: 'Desafinar', fmt: v => v.toFixed(0) + ' cent', cambia: v => { p.det = v; prueba(); } });
    k('Corte', { min: 60, max: 16000, log: true, valor: p.cut ?? 2000, defecto: 2000, titulo: 'Corte del filtro', fmt: v => Math.round(v) + ' Hz', cambia: v => { p.cut = v; prueba(); } });
    k('Resonancia', { min: 0, max: 18, valor: p.res ?? 2, defecto: 2, titulo: 'Resonancia', fmt: v => v.toFixed(1), cambia: v => { p.res = v; prueba(); } });
    k('Ataque', { min: 0.002, max: 2, log: true, valor: p.att ?? 0.01, defecto: 0.01, titulo: 'Ataque', fmt: v => (v * 1000).toFixed(0) + ' ms', cambia: v => { p.att = v; prueba(); } });
    k('Caída', { min: 0.01, max: 2, log: true, valor: p.dec ?? 0.2, defecto: 0.2, titulo: 'Caída', fmt: v => (v * 1000).toFixed(0) + ' ms', cambia: v => { p.dec = v; prueba(); } });
    k('Sostenido', { min: 0, max: 1, valor: p.sus ?? 0.5, defecto: 0.5, titulo: 'Sostenido', fmt: pct, cambia: v => { p.sus = v; prueba(); } });
    k('Relajación', { min: 0.01, max: 3, log: true, valor: p.rel ?? 0.2, defecto: 0.2, titulo: 'Relajación', fmt: v => (v * 1000).toFixed(0) + ' ms', cambia: v => { p.rel = v; prueba(); } });
    k('Env. filtro', { min: 0, max: 4, valor: p.env ?? 1, defecto: 1, titulo: 'Envolvente del filtro', fmt: v => v.toFixed(2), cambia: v => { p.env = v; prueba(); } });
  }
  const raiz = document.createElement('label'); raiz.className = 'grande campo';
  const sr = document.createElement('select');
  for (let m = 36; m <= 84; m++) sr.add(new Option(nombreNota(m), m));
  sr.value = ch.raiz ?? 60; sr.onchange = () => { ch.raiz = +sr.value; prueba(); };
  raiz.append('Nota de los pasos del secuenciador: ', sr); cuerpo.appendChild(raiz);
  $('#ventana-canal').hidden = false;
}
function cerrarVentanaCanal() { $('#ventana-canal').hidden = true; cambio(true); }

/* ---------- Teclado del ordenador ---------- */
const TECLAS = { z: 0, s: 1, x: 2, d: 3, c: 4, v: 5, g: 6, b: 7, h: 8, n: 9, j: 10, m: 11, ',': 12,
  q: 12, 2: 13, w: 14, 3: 15, e: 16, r: 17, 5: 18, t: 19, 6: 20, y: 21, 7: 22, u: 23, i: 24 };
document.addEventListener('keydown', async e => {
  if (e.target.matches('input:not([type=range]):not([type=checkbox]), select, textarea')) return;
  if (e.code === 'Space') { e.preventDefault(); if (e.target.blur) e.target.blur(); if (!e.repeat) play(); return; }
  if (e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
  if (e.key === 'Escape' && pestana === 'estudio') { if (!$('#ventana-piano').hidden) cerrarPiano(); else if (!$('#ventana-canal').hidden) cerrarVentanaCanal(); $('#ventana-abrir').hidden = true; return; }
  if (pestana === 'mel') return teclaMelodia(e);
  const semi = TECLAS[e.key.toLowerCase()];
  if (semi === undefined) return;
  const ch = canalPorId(canalSel) || P.canales[0];
  if (!ch) return;
  await asegurarAudio();
  const nota = 48 + semi + (ch.tipo === 'bateria' ? 12 : 0);
  tocar(G, ch, ctx.currentTime + 0.005, nota, 0.3);
  if ($('#b-rec').classList.contains('on') && reloj.sonando && modo === 'pat' && ultimoPaso >= 0) {
    const pat = patActual();
    if (ch.tipo === 'bateria') pasosDe(pat, ch.id)[ultimoPaso] = 1;
    else notasDe(pat, ch.id).push({ s: ultimoPaso, n: nota, l: 2, v: 0.8 });
    pintarRack(); if (PR.ch) dibujarPiano(); guardarLocal();
  }
});

/* ---------- Bucle visual ---------- */
let ultimoPaso = -1;
function animar() {
  if (ctx && reloj.sonando) {
    const ahora = ctx.currentTime;
    let actual = null;
    while (reloj.cola.length && reloj.cola[0].t <= ahora) actual = reloj.cola.shift();
    if (actual) {
      ultimoPaso = actual.s;
      if (actual.modo === 'mel') marcarMel(actual.s);
      else if (actual.modo === 'pat') { marcarPaso(actual.s); PR.marca = actual.s; if (PR.ch) dibujarPiano(); pintarCabeza(-1); }
      else { marcarPaso(-1); pintarCabeza(actual.s); }
      const c = Math.floor(actual.s / 16) + 1, tiempo = Math.floor((actual.s % 16) / 4) + 1, sub = (actual.s % 4) + 1;
      $('#lcd').textContent = `${c}.${tiempo}.${sub}`;
    }
  }
  if (G) {
    pintarVu($('#vu-master'), nivel(G.ins[0].an), true);
    vumetros.forEach((vm, i) => {
      if (!vm) return;
      vm.pico = Math.max(nivel(G.ins[i].an), vm.pico * 0.92);
      pintarVu(vm.cv, vm.pico, false);
    });
  }
  requestAnimationFrame(animar);
}

/* ---------- Guardar / abrir ---------- */
let tGuardar = 0;
function guardarLocal() {
  clearTimeout(tGuardar);
  tGuardar = setTimeout(() => { try { localStorage.setItem('estudio-ritmo', JSON.stringify(P)); } catch (e) { /* sin almacenamiento */ } }, 400);
}
function cambio(repintar = false, mezcla = true) {
  if (mezcla) aplicarMezcla(G);
  if (repintar) { pintarPatrones(); pintarRack(); pintarPlaylist(); pintarMixer(); if (PR.ch) dibujarPiano(); }
  guardarLocal();
}
async function respuestaJson(r) {
  const tipo = r.headers.get('Content-Type') || '';
  if (!tipo.includes('json')) throw new Error(r.redirected || r.status === 200 ? 'Tu sesión ha caducado: recarga la página e inicia sesión' : 'Error del servidor (' + r.status + ')');
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || 'Error ' + r.status);
  return j;
}
async function guardarServidor() {
  const nombre = $('#nombre-proy').value.trim() || 'Mi canción';
  P.nombre = nombre;
  try {
    await respuestaJson(await fetch('api/proyectos/' + encodeURIComponent(nombre), { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(P) }));
    aviso('Guardado en el servidor ✔');
  } catch (e) { aviso('❌ ' + e.message); }
}
async function listaProyectos() {
  const caja = $('#lista-proy'); caja.textContent = 'Cargando…';
  $('#ventana-abrir').hidden = false;
  try {
    const lista = await respuestaJson(await fetch('api/proyectos'));
    caja.innerHTML = '';
    if (!lista.length) caja.innerHTML = '<p class="muted">Aún no has guardado ningún proyecto.</p>';
    for (const it of lista) {
      const fila = document.createElement('div'); fila.className = 'proy';
      const b = document.createElement('button');
      b.textContent = `${it.nombre}  ·  ${new Date(it.modificado * 1000).toLocaleString()}`;
      b.onclick = () => abrirProyecto(it.nombre);
      const x = document.createElement('button'); x.textContent = '🗑'; x.title = 'Borrar';
      x.onclick = async () => {
        if (!confirm(`¿Borrar el proyecto «${it.nombre}»?`)) return;
        try { await respuestaJson(await fetch('api/proyectos/' + encodeURIComponent(it.nombre), { method: 'DELETE' })); listaProyectos(); } catch (e) { aviso('❌ ' + e.message); }
      };
      fila.append(b, x); caja.appendChild(fila);
    }
  } catch (e) { caja.textContent = '❌ ' + e.message; }
}
async function abrirProyecto(nombre) {
  try {
    const p = await respuestaJson(await fetch('api/proyectos/' + encodeURIComponent(nombre)));
    cargarProyecto(normalizar(p));
    $('#ventana-abrir').hidden = true; aviso('Abierto «' + nombre + '»');
  } catch (e) { aviso('❌ ' + e.message); }
}
function cargarProyecto(p) {
  stop();
  P = p; patSel = P.patrones[0].id; canalSel = P.canales[0]?.id; reloj.inicioCancion = 0;
  $('#bpm').value = P.bpm; $('#swing').value = P.swing; $('#nombre-proy').value = P.nombre || '';
  $('#sel-compases').value = String(P.playlist.compases);
  if (G) { for (const n of G.canales.values()) try { n.pan.disconnect(); } catch (e) { /* ya */ } G.canales.clear(); cargarMuestras(); }
  cambio(true);
  pintarMelodia();
}

let tAviso = 0;
function aviso(txt) { const a = $('#aviso'); a.textContent = txt; a.hidden = false; clearTimeout(tAviso); tAviso = setTimeout(() => a.hidden = true, 2600); }

/* ---------- Controles ---------- */
function iniciarControles() {
  $('#b-play').onclick = play; $('#b-stop').onclick = stop;
  $('#b-rec').onclick = () => $('#b-rec').classList.toggle('on');
  const ponModo = m => {
    modo = m; $('#m-pat').classList.toggle('on', m === 'pat'); $('#m-song').classList.toggle('on', m === 'song');
    if (reloj.sonando) { pausa(); play(); }
  };
  $('#m-pat').onclick = () => ponModo('pat'); $('#m-song').onclick = () => ponModo('song');
  $('#bpm').onchange = () => { P.bpm = clamp(+$('#bpm').value || 120, 40, 240); $('#bpm').value = P.bpm; cambio(); };
  $('#swing').oninput = () => { P.swing = +$('#swing').value; guardarLocal(); };
  $('#sel-pat').onchange = () => { patSel = $('#sel-pat').value; cambio(true); };
  $('#sel-pat').ondblclick = () => {
    const pat = patActual(), n = prompt('Nombre del patrón', pat.nombre);
    if (n) { pat.nombre = n.slice(0, 24); cambio(true); }
  };
  $('#b-nuevo-pat').onclick = () => { const p = nuevoPatron(P.patrones.length + 1); P.patrones.push(p); patSel = p.id; cambio(true); };
  $('#b-clonar-pat').onclick = () => {
    const o = patActual(), p = JSON.parse(JSON.stringify(o));
    p.id = nuevoId(); p.nombre = o.nombre + ' (copia)'; p.color = COLORES[P.patrones.length % COLORES.length];
    P.patrones.push(p); patSel = p.id; cambio(true);
  };
  $('#sel-pasos').onchange = () => { patActual().len = +$('#sel-pasos').value; cambio(true); };
  $('#sel-compases').onchange = () => { P.playlist.compases = +$('#sel-compases').value; reloj.inicioCancion = 0; cambio(true); };
  $('#b-limpiar').onclick = () => { if (confirm('¿Vaciar todos los pasos y notas de este patrón?')) { const p = patActual(); p.pasos = {}; p.notas = {}; cambio(true); } };
  $('#b-guardar').onclick = guardarServidor;
  $('#b-abrir').onclick = listaProyectos;
  $('#abrir-cerrar').onclick = () => $('#ventana-abrir').hidden = true;
  $('#b-nuevo').onclick = () => { if (confirm('¿Empezar un proyecto nuevo? (guarda antes el actual si lo quieres)')) cargarProyecto(proyectoVacio()); };
  $('#b-wav').onclick = () => exportarWav().catch(e => aviso('❌ ' + e.message));
  $('#nombre-proy').onchange = () => { P.nombre = $('#nombre-proy').value; guardarLocal(); };
  $('#piano-cerrar').onclick = cerrarPiano;
  $('#piano-limpiar').onclick = () => { if (PR.ch && confirm('¿Borrar todas las notas de este canal en el patrón?')) { patActual().notas[PR.ch.id] = []; dibujarPiano(); } };
  $('#canal-cerrar').onclick = cerrarVentanaCanal;
  for (const v of ['#ventana-piano', '#ventana-canal', '#ventana-abrir']) {
    $(v).addEventListener('pointerdown', e => { if (e.target === $(v)) { if (v === '#ventana-piano') cerrarPiano(); else if (v === '#ventana-canal') cerrarVentanaCanal(); else $(v).hidden = true; } });
  }
  $('#subir-muestra').onchange = e => { subirMuestra(e.target.files[0]); e.target.value = ''; };
  const lista = $('#lista-inst');
  for (const [clave, inst] of Object.entries(INSTRUMENTOS)) {
    const b = document.createElement('button'); b.textContent = inst.nombre; b.style.borderLeft = `3px solid ${inst.color}`;
    b.onclick = () => {
      const libre = (P.canales.length % NUM_INSERTS) + 1;
      const ch = nuevoCanal(clave, { ins: libre }); P.canales.push(ch); canalSel = ch.id; cambio(true);
      aviso(inst.nombre + ' añadido');
    };
    lista.appendChild(b);
  }
  document.addEventListener('pointerdown', () => { if (!ctx) asegurarAudio(); }, { once: true });
}

/* ---------- Melodías en tonalidad ---------- */
const ESCALAS = {
  mayor:      { nombre: 'Mayor (alegre)', i: [0, 2, 4, 5, 7, 9, 11] },
  menor:      { nombre: 'Menor (triste)', i: [0, 2, 3, 5, 7, 8, 10] },
  pentaMayor: { nombre: 'Pentatónica mayor (fácil, pop)', i: [0, 2, 4, 7, 9] },
  pentaMenor: { nombre: 'Pentatónica menor (rap, rock)', i: [0, 3, 5, 7, 10] },
  blues:      { nombre: 'Blues', i: [0, 3, 5, 6, 7, 10] },
  armonica:   { nombre: 'Menor armónica (oriental)', i: [0, 2, 3, 5, 7, 8, 11] },
  dorica:     { nombre: 'Dórica (lo-fi, funk)', i: [0, 2, 3, 5, 7, 9, 10] },
  frigia:     { nombre: 'Frigia (oscura, trap)', i: [0, 1, 3, 5, 7, 8, 10] },
  lidia:      { nombre: 'Lidia (de película)', i: [0, 2, 4, 6, 7, 9, 11] },
  mixolidia:  { nombre: 'Mixolidia (rock)', i: [0, 2, 4, 5, 7, 9, 10] },
};
const NOTAS_ES = ['Do', 'Do#', 'Re', 'Re#', 'Mi', 'Fa', 'Fa#', 'Sol', 'Sol#', 'La', 'La#', 'Si'];
const BASE_SYNTH = { onda: 'triangle', oct: 0, cut: 3000, res: 1, env: 0.6, att: 0.005, dec: 0.4, sus: 0.4, rel: 0.3, det: 6, vib: 0, eco: 0.15, rev: 0.25, vol: 0.8 };
const PRESETS_MEL = {
  Piano:     { ...BASE_SYNTH, onda: 'triangle', att: 0.003, dec: 0.6, sus: 0.25, rel: 0.4, cut: 3200, det: 4 },
  Pluck:     { ...BASE_SYNTH, onda: 'sawtooth', att: 0.002, dec: 0.2, sus: 0, rel: 0.2, cut: 900, res: 4, env: 3, det: 8, eco: 0.3 },
  Lead:      { ...BASE_SYNTH, onda: 'square', att: 0.01, dec: 0.2, sus: 0.6, rel: 0.15, cut: 2600, res: 3, env: 0.8, det: 10, vib: 12 },
  Supersaw:  { ...BASE_SYNTH, onda: 'supersaw', att: 0.01, dec: 0.3, sus: 0.7, rel: 0.3, cut: 4500, res: 1, env: 0.5, det: 22, rev: 0.35, vol: 0.7 },
  Pad:       { ...BASE_SYNTH, onda: 'sawtooth', att: 0.5, dec: 0.8, sus: 0.7, rel: 1.2, cut: 1300, res: 1, env: 0.3, det: 18, rev: 0.5, vol: 0.7 },
  Campana:   { ...BASE_SYNTH, onda: 'sine', oct: 1, att: 0.002, dec: 0.9, sus: 0, rel: 1.2, cut: 8000, env: 0, det: 3, eco: 0.3, rev: 0.4 },
  Flauta:    { ...BASE_SYNTH, onda: 'sine', att: 0.08, dec: 0.3, sus: 0.85, rel: 0.25, cut: 5000, env: 0, det: 0, vib: 18, rev: 0.35 },
  'Chip 8-bit': { ...BASE_SYNTH, onda: 'square', att: 0.002, dec: 0.1, sus: 0.7, rel: 0.05, cut: 16000, res: 0, env: 0, det: 0, eco: 0.2, rev: 0.1, vol: 0.6 },
  Bajo:      { ...BASE_SYNTH, onda: 'sawtooth', oct: -1, att: 0.004, dec: 0.25, sus: 0.6, rel: 0.12, cut: 650, res: 6, env: 1.2, det: 6, eco: 0, rev: 0.05 },
};
function melodiaInicial() { return { tono: 0, escala: 'mayor', oct: 4, len: 32, notas: [], preset: 'Piano', synth: { ...PRESETS_MEL.Piano } }; }
function melodiaDemo() {
  const notas = [[0, 4, 2], [2, 2, 2], [4, 4, 2], [6, 7, 2], [8, 5, 4], [12, 4, 2], [14, 2, 2],
    [16, 6, 4], [20, 4, 2], [22, 2, 2], [24, 6, 2], [26, 8, 2], [28, 7, 4]].map(([s, g, l]) => ({ s, g, l, v: 0.8 }));
  return { tono: 9, escala: 'menor', oct: 4, len: 32, notas, preset: 'Pluck', synth: { ...PRESETS_MEL.Pluck } };
}

let pestana = 'estudio';
const modoEfectivo = () => pestana === 'mel' ? 'mel' : modo;
const escalaMel = () => (ESCALAS[P.melodia.escala] || ESCALAS.mayor).i;
const filasMel = () => escalaMel().length * 2 + 1;
function gradoAMidi(g) {
  const m = P.melodia, iv = escalaMel(), n = iv.length;
  return 12 * (m.oct + 1) + m.tono + 12 * Math.floor(g / n) + iv[g % n];
}
const nombreEs = midi => NOTAS_ES[midi % 12] + ' ' + (Math.floor(midi / 12) - 1);

function cambiarPestana(t) {
  if (t === pestana) return;
  if (reloj.sonando) stop();
  pestana = t;
  $('#vista-estudio').hidden = t !== 'estudio'; $('#vista-mel').hidden = t !== 'mel';
  for (const [id, v] of [['#tab-estudio', 'estudio'], ['#tab-mel', 'mel']]) { $(id).classList.toggle('on', t === v); $(id).setAttribute('aria-selected', t === v); }
  if (t === 'mel') pintarMelodia(); else cambio(true);
}

async function probarMel(midi, dur = 0.35) {
  await asegurarAudio(); aplicarMezcla(G);
  tocarMelodia(G, ctx.currentTime + 0.01, midi, dur);
}

function pintarMelodia() { pintarTono(); pintarRejillaMel(); pintarSynthMel(); }

function pintarTono() {
  const m = P.melodia;
  [...$('#mel-notas').children].forEach((b, i) => b.classList.toggle('on', i === m.tono));
  $('#mel-escala').value = m.escala; $('#mel-oct').value = String(m.oct); $('#mel-pasos').value = String(m.len);
  const iv = escalaMel(), enEscala = iv.map(i => (m.tono + i) % 12);
  const tec = $('#mel-teclado'); tec.innerHTML = '';
  const blancas = [0, 2, 4, 5, 7, 9, 11];
  for (let k = 0; k < 12; k++) {
    const d = document.createElement('div'), negra = !blancas.includes(k), en = enEscala.includes(k);
    d.className = 'mt' + (negra ? ' negra' : '') + (en ? ' en' : '') + (k === m.tono ? ' tonica' : '');
    d.textContent = NOTAS_ES[k].replace('#', '♯');
    d.title = en ? NOTAS_ES[k] + ': entra en la escala' : NOTAS_ES[k] + ': no entra en la escala';
    if (negra) d.style.left = `calc(${(blancas.filter(b => b < k).length) * (100 / 7)}% - 3.5%)`;
    if (en) d.onpointerdown = () => probarMel(12 * (m.oct + 1) + k + (k < m.tono ? 12 : 0));
    tec.appendChild(d);
  }
  $('#mel-desc').innerHTML = `Escala de <b>${NOTAS_ES[m.tono]} ${ESCALAS[m.escala].nombre.split(' (')[0].toLowerCase()}</b>: ` +
    enEscala.map(k => NOTAS_ES[k]).join(' · ') + '. Las notas grises no se pueden usar.';
}

let melCeldas = [], melMarca = -1;
function pintarRejillaMel() {
  const m = P.melodia, filas = filasMel(), n = escalaMel().length, rej = $('#mel-rejilla');
  m.notas = m.notas.filter(x => x.g < filas && x.s < m.len);
  rej.innerHTML = ''; rej.style.gridTemplateColumns = `auto repeat(${m.len}, 26px)`;
  melCeldas = Array.from({ length: m.len }, () => []); melMarca = -1;
  rej.appendChild(document.createElement('div'));
  for (let s = 0; s < m.len; s++) {
    const c = document.createElement('div'); c.className = 'mr-cab';
    if (s % 16 === 0) c.innerHTML = '<b>' + (s / 16 + 1) + '</b>'; else if (s % 4 === 0) c.textContent = '·';
    rej.appendChild(c);
  }
  const ocupa = Array.from({ length: filas }, () => Array(m.len).fill(null));
  for (const x of m.notas) for (let k = 0; k < x.l && x.s + k < m.len; k++) ocupa[x.g][x.s + k] = x;
  for (let g = filas - 1; g >= 0; g--) {
    const midi = gradoAMidi(g), ton = g % n === 0;
    const et = document.createElement('div'); et.className = 'mr-et' + (ton ? ' tonica' : '');
    et.innerHTML = `<span class="grado">${(g % n) + 1}</span><b>${nombreEs(midi)}</b>`;
    et.title = ton ? 'Tónica (la nota "de casa" de la escala)' : 'Grado ' + ((g % n) + 1) + ' de la escala';
    et.onpointerdown = () => probarMel(midi);
    rej.appendChild(et);
    for (let s = 0; s < m.len; s++) {
      const b = document.createElement('button'), x = ocupa[g][s];
      let cl = 'mr' + (ton ? ' fila-ton' : '') + (s % 16 === 0 && s ? ' compas' : '');
      if (x) cl += (x.s === s ? ' ini' : ' cont') + (s === x.s + x.l - 1 || s === m.len - 1 ? ' fin' : '');
      b.className = cl; b.setAttribute('aria-label', `${nombreEs(midi)}, paso ${s + 1}`);
      b.onpointerdown = e => { e.preventDefault(); clicMel(g, s, x); };
      rej.appendChild(b); melCeldas[s].push(b);
    }
  }
}

function ponerNotaMel(g, s, l) {
  const m = P.melodia;
  const siguiente = m.notas.filter(x => x.g === g && x.s > s).reduce((a, x) => Math.min(a, x.s), m.len);
  m.notas = m.notas.filter(x => !(x.g === g && x.s <= s && s < x.s + x.l));
  m.notas.push({ s, g, l: Math.max(1, Math.min(l, siguiente - s, m.len - s)), v: 0.8 });
}
function clicMel(g, s, existente) {
  const m = P.melodia;
  if (existente) m.notas = m.notas.filter(x => x !== existente);
  else { ponerNotaMel(g, s, +$('#mel-dur').value); if (!reloj.sonando) probarMel(gradoAMidi(g), +$('#mel-dur').value * durPaso()); }
  pintarRejillaMel(); guardarLocal();
}
function marcarMel(s) {
  if (melMarca === s) return;
  melCeldas[melMarca]?.forEach(b => b.classList.remove('actual'));
  melCeldas[s]?.forEach(b => b.classList.add('actual'));
  melMarca = s;
}

function teclaMelodia(e) {
  const k = e.key.toLowerCase(), abajo = 'asdfghjklñ', arriba = 'qwertyuiop', n = escalaMel().length;
  let g = abajo.indexOf(k);
  if (g < 0) { g = arriba.indexOf(k); if (g >= 0) g += n; }
  if (g < 0 || g >= filasMel()) return;
  e.preventDefault();
  probarMel(gradoAMidi(g), 0.3);
  if ($('#b-rec').classList.contains('on') && reloj.sonando && ultimoPaso >= 0) {
    ponerNotaMel(g, ultimoPaso, +$('#mel-dur').value); pintarRejillaMel(); guardarLocal();
  }
}

function ideaMelodia() {
  const m = P.melodia, n = escalaMel().length, filas = filasMel(), mitad = Math.max(8, m.len / 2), azar = a => a[Math.floor(Math.random() * a.length)];
  const motivo = []; let s = 0, g = n + azar([0, 2, 4].filter(x => x < n));
  while (s < mitad) {
    const l = azar([1, 2, 2, 2, 3, 4]);
    if (Math.random() < 0.82) motivo.push({ s, g, l: Math.min(l, mitad - s), v: 0.8 });
    s += l; g = clamp(g + azar([-2, -1, -1, 0, 1, 1, 2, 3, -3]), 0, filas - 1);
  }
  const notas = [...motivo];
  for (let r = 1; r * mitad < m.len; r++) {
    motivo.forEach((x, i) => {
      const ultimas = i >= motivo.length - 2;
      notas.push({ ...x, s: x.s + r * mitad, g: ultimas ? clamp(x.g + azar([-2, -1, 1, 2]), 0, filas - 1) : x.g });
    });
  }
  const fin = notas.reduce((a, x) => x.s > a.s ? x : a, notas[0]);
  if (fin) fin.g = Math.round(fin.g / n) * n > filas - 1 ? n : Math.round(fin.g / n) * n;  // termina en la tónica
  m.notas = notas.filter(x => x.s < m.len);
  pintarRejillaMel(); guardarLocal();
  if (!reloj.sonando) play();
}

function enviarAlEstudio() {
  const m = P.melodia;
  if (!m.notas.length) return aviso('Escribe primero alguna nota');
  let ch = canalPorId(m.canalId);
  if (!ch) { ch = nuevoCanal('lead', { ins: NUM_INSERTS }); P.canales.push(ch); m.canalId = ch.id; }
  Object.assign(ch, { nombre: 'Melodía', tipo: 'synth', clave: 'lead', color: '#f472b6', vol: m.synth.vol, p: { ...m.synth } });
  Object.assign(P.mixer[NUM_INSERTS], { nombre: 'Melodía', eco: m.synth.eco, rev: m.synth.rev });
  let pat = P.patrones.find(p => p.id === m.patronId);
  if (!pat) { pat = nuevoPatron(P.patrones.length + 1); pat.nombre = 'Melodía'; pat.color = '#f472b6'; P.patrones.push(pat); m.patronId = pat.id; }
  pat.len = m.len;
  pat.notas[ch.id] = m.notas.map(x => ({ s: x.s, n: gradoAMidi(x.g), l: x.l, v: x.v ?? 0.8 }));
  patSel = pat.id; canalSel = ch.id;
  cambiarPestana('estudio'); cambio(true);
  aviso('Melodía en el estudio ✔ (patrón «Melodía»: colócalo en la playlist)');
}

const ICONOS_ONDA = { sine: 'M1 7 Q7 -4 14 7 T27 7', triangle: 'M1 11 L7 3 L14 11 L21 3 L27 11', square: 'M1 11 V3 H8 V11 H15 V3 H22 V11 H27',
  sawtooth: 'M1 11 L10 3 V11 L19 3 V11 L27 3', supersaw: 'M1 11 L10 3 V11 L19 3 V11 L27 3 M1 9 L9 2 M12 10 L20 4' };
const NOMBRE_ONDA = { sine: 'Suave', triangle: 'Dulce', square: 'Hueca', sawtooth: 'Brillante', supersaw: 'Gorda' };

function pintarSynthMel() {
  const m = P.melodia, p = m.synth, caja = $('#mel-synth');
  [...$('#mel-presets').children].forEach(b => b.classList.toggle('on', b.dataset.p === m.preset));
  caja.innerHTML = '';
  const grupo = t => { const d = document.createElement('div'); d.className = 'sg'; d.innerHTML = `<h4>${t}</h4>`; caja.appendChild(d); return d; };
  let tPrueba = 0;
  const tocado = clave => {
    m.preset = ''; [...$('#mel-presets').children].forEach(b => b.classList.remove('on'));
    if (['vol', 'eco', 'rev'].includes(clave)) aplicarMezcla(G);
    dibujarAdsr(); guardarLocal();
    clearTimeout(tPrueba);
    if (!reloj.sonando) tPrueba = setTimeout(() => probarMel(gradoAMidi(escalaMel().length), 0.45), 160);
  };
  const desl = (g, et, clave, min, max, fmt, log = false, paso = 0) => {
    const fila = document.createElement('label'); fila.className = 'desl';
    const r = document.createElement('input'); r.type = 'range'; r.min = 0; r.max = 1000;
    const aR = v => log ? Math.log(v / min) / Math.log(max / min) * 1000 : (v - min) / (max - min) * 1000;
    const deR = x => { let v = log ? min * Math.pow(max / min, x / 1000) : min + (max - min) * x / 1000; return paso ? Math.round(v / paso) * paso : v; };
    r.value = aR(p[clave]);
    const out = document.createElement('output'); out.textContent = fmt(p[clave]);
    r.oninput = () => { p[clave] = deR(+r.value); out.textContent = fmt(p[clave]); tocado(clave); };
    r.ondblclick = () => { p[clave] = BASE_SYNTH[clave]; r.value = aR(p[clave]); out.textContent = fmt(p[clave]); tocado(clave); };
    fila.append(et, r, out); g.appendChild(fila);
  };
  const ms = v => v < 1 ? Math.round(v * 1000) + ' ms' : v.toFixed(2) + ' s';

  const g1 = grupo('Tipo de onda');
  const ondas = document.createElement('div'); ondas.className = 'ondas';
  for (const o of Object.keys(ICONOS_ONDA)) {
    const b = document.createElement('button'); b.className = p.onda === o ? 'on' : ''; b.title = NOMBRE_ONDA[o];
    b.innerHTML = `<svg viewBox="0 0 28 14"><path d="${ICONOS_ONDA[o]}" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>${NOMBRE_ONDA[o]}`;
    b.onclick = () => { p.onda = o; [...ondas.children].forEach(x => x.classList.toggle('on', x === b)); tocado('onda'); };
    ondas.appendChild(b);
  }
  g1.appendChild(ondas);
  desl(g1, 'Octava', 'oct', -2, 2, v => (v > 0 ? '+' : '') + v, false, 1);
  desl(g1, 'Grosor', 'det', 0, 40, v => Math.round(v) + ' cent');

  const g2 = grupo('Brillo (filtro)');
  desl(g2, 'Brillo', 'cut', 100, 14000, v => v >= 1000 ? (v / 1000).toFixed(1) + ' kHz' : Math.round(v) + ' Hz', true);
  desl(g2, 'Resonancia', 'res', 0, 18, v => v.toFixed(1));
  desl(g2, 'Golpe', 'env', 0, 4, v => v.toFixed(2));

  const g3 = grupo('Forma del sonido');
  const cv = document.createElement('canvas'); cv.id = 'mel-adsr'; cv.width = 300; cv.height = 46; g3.appendChild(cv);
  desl(g3, 'Entrada', 'att', 0.002, 2, ms, true);
  desl(g3, 'Caída', 'dec', 0.02, 2, ms, true);
  desl(g3, 'Mantener', 'sus', 0, 1, pct);
  desl(g3, 'Cola', 'rel', 0.02, 3, ms, true);

  const g4 = grupo('Efectos y volumen');
  desl(g4, 'Vibrato', 'vib', 0, 60, v => Math.round(v) + ' cent');
  desl(g4, 'Eco', 'eco', 0, 1, pct);
  desl(g4, 'Reverb', 'rev', 0, 1, pct);
  desl(g4, 'Volumen', 'vol', 0, 1.25, pct);
  dibujarAdsr();
}

function dibujarAdsr() {
  const cv = $('#mel-adsr'); if (!cv) return;
  const p = P.melodia.synth, x = cv.getContext('2d'), w = cv.width, h = cv.height;
  const total = p.att + p.dec + 0.4 + p.rel, ax = p.att / total * w, dx = ax + p.dec / total * w, sx = dx + 0.4 / total * w;
  x.clearRect(0, 0, w, h);
  x.beginPath(); x.moveTo(0, h - 3); x.lineTo(ax, 4); x.lineTo(dx, h - 3 - (h - 7) * p.sus); x.lineTo(sx, h - 3 - (h - 7) * p.sus); x.lineTo(w, h - 3);
  x.strokeStyle = getComputedStyle(document.documentElement).getPropertyValue('--acento'); x.lineWidth = 2; x.stroke();
  x.lineTo(0, h - 3); x.globalAlpha = 0.15; x.fillStyle = x.strokeStyle; x.fill(); x.globalAlpha = 1;
}

function iniciarMelodia() {
  $('#tab-estudio').onclick = () => cambiarPestana('estudio');
  $('#tab-mel').onclick = () => cambiarPestana('mel');
  const notas = $('#mel-notas');
  NOTAS_ES.forEach((nm, i) => {
    const b = document.createElement('button'); b.innerHTML = `${nm}<br><small class="muted">${NOMBRES_NOTA[i]}</small>`;
    b.onclick = () => { P.melodia.tono = i; pintarTono(); pintarRejillaMel(); guardarLocal(); probarMel(gradoAMidi(0)); };
    notas.appendChild(b);
  });
  for (const [k, e] of Object.entries(ESCALAS)) $('#mel-escala').add(new Option(e.nombre, k));
  $('#mel-escala').onchange = () => {
    const m = P.melodia, nAntes = escalaMel().length;
    m.escala = $('#mel-escala').value;
    const n = escalaMel().length;
    if (n !== nAntes) m.notas.forEach(x => { x.g = Math.round(x.g / nAntes * n); });  // conserva la altura aproximada
    pintarTono(); pintarRejillaMel(); guardarLocal();
  };
  $('#mel-oct').onchange = () => { P.melodia.oct = +$('#mel-oct').value; pintarRejillaMel(); guardarLocal(); };
  $('#mel-pasos').onchange = () => { P.melodia.len = +$('#mel-pasos').value; pintarRejillaMel(); guardarLocal(); };
  $('#mel-play').onclick = play;
  $('#mel-idea').onclick = ideaMelodia;
  $('#mel-vaciar').onclick = () => { if (confirm('¿Borrar todas las notas de la melodía?')) { P.melodia.notas = []; pintarRejillaMel(); guardarLocal(); } };
  $('#mel-enviar').onclick = enviarAlEstudio;
  for (const nombre of Object.keys(PRESETS_MEL)) {
    const b = document.createElement('button'); b.textContent = nombre; b.dataset.p = nombre;
    b.onclick = () => {
      P.melodia.synth = { ...PRESETS_MEL[nombre] }; P.melodia.preset = nombre;
      aplicarMezcla(G); pintarSynthMel(); guardarLocal();
      if (!reloj.sonando) [0, 2, 4].forEach((d, i) => setTimeout(() => probarMel(gradoAMidi(escalaMel().length + d), 0.3), i * 160));
    };
    $('#mel-presets').appendChild(b);
  }
}

/* ---------- Arranque ---------- */
(function iniciar() {
  let guardado = null;
  try { guardado = JSON.parse(localStorage.getItem('estudio-ritmo') || 'null'); } catch (e) { guardado = null; }
  iniciarControles();
  iniciarMelodia();
  cargarProyecto(normalizar(guardado && guardado.canales ? guardado : proyectoDemo()));
  requestAnimationFrame(animar);
})();
