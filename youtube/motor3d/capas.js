// Capas HTML encima del 3D: tarjetas, ficha de día/hora, cuadro de diálogo PS2, sección y rótulos.
// Todo se calcula a partir de T (sin transiciones CSS), para que cada fotograma salga siempre igual.
const C = JSON.parse(document.getElementById('config').textContent);
const E = C.estilo;
const $ = (id) => document.getElementById(id);
const clamp01 = (u) => Math.max(0, Math.min(1, u));
const rebote = (u) => { const c = 1.70158, v = u - 1; return 1 + (c + 1) * v * v * v + c * v * v; };
const esc = (t) => String(t == null ? '' : t).replace(/&/g, '&amp;').replace(/</g, '&lt;');

const tinte = $('tinte'), capa = $('capa'), ficha = $('ficha'), dialogo = $('dialogo'), rotulos = $('rotulos'), seccion = $('seccion'), hud = $('hud');
if (C.insignia && E === 'plano') { ficha.style.display = 'block'; ficha.querySelector('.banda').textContent = C.insignia; }
if (C.marca) { $('marca').style.display = 'block'; $('marca').textContent = C.marca; }

function construir(tj) {
  const t = tj.tipo;
  if (t === 'problema') return `<div class="tarjeta"><div class="cab rojo anton">${esc(tj.cabecera || 'PROBLEMA #' + tj.n)}</div><div class="tit anton">${esc(tj.titulo)}</div><div class="ico">${esc(tj.icono || '')}</div></div>`;
  if (t === 'regla') return `<div class="tarjeta"><div class="papel"><div class="etiq anton">${esc(tj.cabecera || 'REGLA #' + tj.n)}</div><div class="mano">${esc(tj.texto)}</div></div></div>`;
  if (t === 'lista') {
    const col2 = tj.color === 'azul' ? '#2f7fe0' : '#f2b31c';
    return `<div class="tarjeta"><div class="cab anton ${tj.color === 'azul' ? 'azul' : 'rojo'}" style="font-size:58px">${esc(tj.titulo)}</div><div class="items">` +
      (tj.items || []).map((it, k) => `<div class="item aparece" data-t="${it.t}"><span class="num anton" style="background:${col2}">${k + 1}</span><span>${esc(it.texto)}</span>${it.valor ? `<span class="val">${esc(it.valor)}</span>` : ''}</div>`).join('') + '</div></div>';
  }
  if (t === 'dato') {
    let h = '<div class="tarjeta"><div class="dato">';
    if (tj.comparar) h += `<div class="vs"><span>${esc(tj.comparar.izq)}</span><b class="anton">VS</b><span>${esc(tj.comparar.der)}</span></div>`;
    else if (tj.icono) h += `<div class="ico" style="padding:0">${esc(tj.icono)}</div>`;
    return h + `<div class="aparece" data-t="${tj.t}"><div class="grande anton">${esc(tj.grande)}</div>${tj.pequeno ? `<div class="peq">${esc(tj.pequeno)}</div>` : ''}</div></div></div>`;
  }
  if (t === 'final') return `<div class="final"><div class="t1 anton">${esc(tj.titulo)}</div><hr><div class="t2 anton">${esc(tj.pregunta)}</div><div class="t3">${esc(tj.aviso || ('NO TE PIERDAS EL ' + tj.titulo))}</div></div>`;
  if (t === 'portada') return `<div class="portada"><span class="k anton">${esc(tj.antetitulo || '')}</span><div class="t1 anton">${esc(tj.titulo)}</div><div class="t2">${esc(tj.subtitulo || '')}</div></div>`;
  if (t === 'consejo') return `<div class="carga"><div class="ct">${esc(tj.cabecera || 'CONSEJO')}</div><div class="cx">${esc(tj.texto)}</div><div class="cb"><i></i></div><div class="cl">CARGANDO</div></div>`;
  if (t === 'capitulo') return `<div class="capitulo"><div class="c1">${esc(tj.antetitulo || '')}</div><div class="c2">${esc(tj.titulo)}</div></div>`;
  return '';
}
const fondoCapa = { edificio: 'oscura', final: 'negra', portada: 'titulo', consejo: 'negra', capitulo: 'negra' };


// ---------- estilo juguete: titular arriba, chat del móvil, opciones A/B/C y cuenta atrás ----------
const COLOR_LETRA = { A: '#22c55e', B: '#ff3b6b', C: '#3b82f6', D: '#f59e0b' };
let jugI = -1;
function capasJuguete(T, i, u) {
  const sc = C.escenas[i], tit = $('titular'), chat = $('chat'), op = $('opciones'), cu = $('cuenta'), pa = $('parte');
  const pop = (t0, dur) => clamp01((u - t0) * sc.duracion / (dur || 0.3));
  if (jugI !== i) {
    jugI = i;
    const tl = sc.titular || ['', ''];
    tit.querySelector('.l1').textContent = tl[0] || ''; tit.querySelector('.l2').textContent = tl[1] || '';
    tit.querySelector('.l2').style.color = sc.colorTitular || '#ffd84a';
    chat.innerHTML = (sc.chat || []).map((m) => `<div class="burbuja ${m.lado === 'der' ? 'der' : 'izq'}">${m.quien ? `<span class="quien">${esc(m.quien)}</span>` : ''}${esc(m.texto)}<small>${esc(m.hora || '21:04')} ✓✓</small></div>`).join('');
    op.innerHTML = (sc.opciones || []).map((o) => `<div class="opcion"><span class="le" style="background:${COLOR_LETRA[o.letra] || '#999'}">${esc(o.letra)}</span><span>${esc(o.texto)}</span></div>`).join('');
    pa.textContent = C.parte || ''; pa.style.display = C.parte ? 'block' : 'none';
  }
  tit.style.display = sc.titular ? 'block' : 'none';
  if (sc.titular) { const w = pop(sc.titularT || 0, 0.35); tit.style.opacity = w; tit.style.transform = `scale(${0.8 + 0.2 * rebote(w)})`; }
  (sc.chat || []).forEach((m, k) => { const e = chat.children[k]; if (!e) return; const w = m.visto ? 1 : pop(m.t || 0, 0.28); e.style.opacity = w; e.style.transform = `translateY(${(1 - w) * 30}px) scale(${0.85 + 0.15 * rebote(w)})`; });
  (sc.opciones || []).forEach((o, k) => {
    const e = op.children[k]; if (!e) return; const w = o.visto ? 1 : pop(o.t || 0, 0.3);
    let s = 0.8 + 0.2 * rebote(w), op2 = w;
    if (sc.elegida) { const el = pop(sc.elegidaT || 0, 0.3); if (o.letra === sc.elegida) s *= 1 + 0.08 * el; else op2 *= 1 - 0.6 * el; }
    e.style.opacity = op2; e.style.transform = `scale(${s})`;
  });
  if (sc.cuenta) { const restante = Math.ceil(sc.cuenta * (1 - u)); cu.style.display = restante > 0 ? 'block' : 'none'; cu.textContent = restante; }
  else cu.style.display = 'none';
}

let escenaCapa = -1;
window.capas = function (T, i, u) {
  const sc = C.escenas[i], tj = sc.tarjeta;
  if (E === 'juguete') capasJuguete(T, i, u);
  if (sc.tinte) { tinte.style.display = 'block'; tinte.style.background = sc.tinte; } else tinte.style.display = 'none';
  // ficha DÍA / hora (serie en vector plano)
  if (E === 'plano' && C.insignia) {
    ficha.querySelector('.dia').textContent = sc.dia || '';
    const h = ficha.querySelector('.hora'); h.textContent = sc.hora || ''; h.style.display = sc.hora ? 'inline-block' : 'none';
    ficha.style.display = tj && tj.tipo === 'final' ? 'none' : 'block';
  }
  // tarjeta que tapa el 3D
  if (!tj || tj.encima) { if (!tj) { capa.style.display = 'none'; escenaCapa = -1; } }
  if (tj) {
    if (escenaCapa !== i) {
      escenaCapa = i;
      capa.className = tj.encima ? '' : (fondoCapa[tj.tipo] || (E === 'explicativo' ? '' : 'beige'));
      capa.innerHTML = construir(tj);
    }
    capa.style.display = 'block';
    const w = clamp01((T - sc.inicio) / 0.3), el = capa.firstChild;
    if (el && el.classList) { el.style.opacity = w; if (el.classList.contains('tarjeta')) el.style.transform = `scale(${0.86 + 0.14 * rebote(w)})`; }
    capa.querySelectorAll('.aparece').forEach((e) => { const v = clamp01((T - parseFloat(e.dataset.t)) / 0.22); e.style.opacity = v; e.style.transform = `scale(${0.8 + 0.2 * rebote(v)})`; });
    const barra = capa.querySelector('.cb i'); if (barra) barra.style.width = (clamp01(u) * 100).toFixed(1) + '%';
  }
  // PS2: cuadro de diálogo que se escribe palabra a palabra con la voz
  if (E === 'ps2') {
    const tapa = tj && !tj.encima;
    hud.style.display = tapa ? 'none' : 'block'; hud.querySelector('.cap').textContent = sc.hud || C.hud || '';
    if (tapa || !sc.fichas || !sc.fichas.length) dialogo.style.display = 'none';
    else {
      dialogo.style.display = 'block';
      dialogo.querySelector('.nombre').textContent = sc.hablante || 'NARRADOR';
      const vistos = sc.fichas.filter((f) => f.ini <= T);
      dialogo.querySelector('.texto').innerHTML = vistos.map((f) => f.color === 'amarillo' ? `<span class="am">${esc(f.texto)}</span>` : f.color === 'rojo' ? `<span class="ro">${esc(f.texto)}</span>` : esc(f.texto)).join(' ');
      const fl = dialogo.querySelector('.flecha'); fl.style.visibility = vistos.length === sc.fichas.length && Math.floor(T * 2.5) % 2 === 0 ? 'visible' : 'hidden';
    }
  }
  // explicativo: sección arriba a la izquierda
  if (sc.seccion && !(tj && !tj.encima)) { seccion.style.display = 'flex'; seccion.querySelector('.n').textContent = sc.seccion.n ?? ''; seccion.querySelector('.t').textContent = sc.seccion.t || ''; }
  else seccion.style.display = 'none';
  // rótulos de pantalla
  if (rotulos.dataset.i !== String(i)) {
    rotulos.dataset.i = String(i);
    rotulos.innerHTML = (sc.rotulos || []).map((r) => `<div class="rotulo ${r.clase || ''}" style="left:${r.x * 100}%;top:${r.y * 100}%;font-size:${r.tam || 80}px;color:${r.color || '#fff'};${r.fondo ? `background:${r.fondo};padding:10px 30px;border-radius:20px;` : ''}font-family:${r.fuente === 'inter' ? 'InterX' : 'Anton'},sans-serif;text-shadow:${r.fondo ? 'none' : '0 6px 24px rgba(0,0,0,.35)'}">${esc(r.texto)}</div>`).join('');
  }
  (sc.rotulos || []).forEach((r, k) => {
    const e = rotulos.children[k]; if (!e) return;
    const v = clamp01((u - (r.t ?? 0)) * sc.duracion / 0.35) * (u < (r.hasta ?? 2) ? 1 : 1 - clamp01((u - r.hasta) * sc.duracion / 0.3));
    e.style.opacity = v; e.style.transform = `translate(-50%,-50%) scale(${0.85 + 0.15 * rebote(v)})`;
  });
};
