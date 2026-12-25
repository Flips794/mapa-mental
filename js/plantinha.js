/* =========================================================
   Plantinha — telas. A árvore cresce com o que você registra
   em Estudos (um calendário só). Aparece no topo do app, no
   "Hoje", numa aba própria e colore os dias do calendário.
   ========================================================= */
"use strict";

const EP = EstPlanta, PD = PlantaDesenho, PC = PlantaClima;
let plClima = null, plEstado = null, plAnim = null, plQuadro = null, plUltimoT = 0;
const plCenas = new Set();

/* atividades da Plantinha viram formas de estudar no registro */
(function(){
  const extras = [['videoaula', 'Videoaula'], ['resumo', 'Resumo / mapa mental'], ['leiseca', 'Leitura de lei seca'], ['discursiva', 'Discursiva / redação']];
  const i = METODOS.findIndex(([k]) => k === 'outro');
  for (const e of extras) if (!METODOS.some(([k]) => k === e[0])) METODOS.splice(i < 0 ? METODOS.length : METODOS.findIndex(([k]) => k === 'outro'), 0, e);
})();

/* ---------- dados ---------- */
const plCfg = () => EP.config(ED ? ED.plantinha() : null);
function plCategorias(){ const c = ED && ED.plantinha(); return (c && c.categorias && c.categorias.length) ? c.categorias : EP.CATEGORIAS_PADRAO; }
function plDias(){ return EP.resumirDias({ sessoes: ED.todas('sessoes'), simulados: ED.simulados(), metas: ED.metas(), itemDe: (id) => ED.item(id) }); }
async function plMigrar(){
  if (!ED || ED.plantinha()) return;
  // primeira vez: traz o que a Plantinha do Ubuntu tinha (início, ajustes e categorias)
  await ED.salvarPlantinha(Object.assign({}, EP.CONFIG_PADRAO, { inicio: EP.MIGRACAO_PLANTINHA.inicio, categorias: EP.CATEGORIAS_PADRAO, migrado: 'Plantinha de Estudos (Ubuntu), 25/12/2026' }));
}
function plCalcular(){
  if (!ED) return null;
  const dias = plDias();
  const est = EP.simular(dias, plCfg(), EC.hoje());
  est.dias = dias;
  if (plEstado && plClima){
    if (est.g > plEstado.g + 0.0005){ plClima.brilhar(18); if (plAnim) plAnim.agito = 1; }
    else if (est.g < plEstado.g - 0.0005) plClima.soltarFolhas(4);
  }
  plEstado = est;
  plAtualizarBotao();
  return est;
}
function plIcone(g){ return g < 2 ? '🌰' : g < 26 ? '🌱' : g < 62 ? '🪴' : '🌳'; }
function plAtualizarBotao(){
  const b = document.getElementById('plantaBtn'); if (!b || !plEstado) return;
  const [nome, ico] = EP.nomeSaude(plEstado.saude);
  b.querySelector('#plantaIco').textContent = plIcone(plEstado.g);
  b.querySelector('#plantaTxt').textContent = Math.round(Math.min(1, plEstado.scoreHoje) * 100) + '%';
  b.title = 'Plantinha: ' + plEstado.estagioNome + ' · ' + nome + ' ' + ico + ' · hoje ' + Math.round(plEstado.scoreHoje * 100) + '% da meta';
  b.classList.toggle('sede', plEstado.saude < 50);
}

/* ---------- animação (um clima só para todas as cenas) ---------- */
function plGarantirAnim(){
  if (!plClima) plClima = new PC.Clima();
  if (!plAnim){
    let visto = null; try { visto = JSON.parse(localStorage.getItem('pl-visto') || 'null'); } catch (e) {}
    const base = plEstado || { g: 0, saude: EP.SAUDE_INICIAL };
    plAnim = { g: visto ? visto.g : base.g, s: visto ? visto.s : base.saude, agito: 0 };
  }
}
function plInclinacao(toque){
  const a = plAnim, c = plClima, t = c.t;
  const amp = 0.008 + 0.030 * c.cur.vento + 0.030 * a.agito;
  let incl = Math.sin(t * 1.5) * amp + Math.sin(t * 3.7) * amp * 0.25;
  incl += c.dirVento * c.cur.vento * 0.04 + (toque || 0);
  if (a.g < 6) incl *= 0.35;
  return incl;
}
function plPasso(t){
  plQuadro = null;
  const vis = [...plCenas].filter(c => c.canvas.isConnected);
  for (const c of plCenas) if (!c.canvas.isConnected) plCenas.delete(c);
  if (!vis.length || !plEstado) return;
  const dts = plUltimoT ? Math.min(0.2, (t - plUltimoT) / 1000) : 0.016; plUltimoT = t;
  const animar = plCfg().animacao !== false;
  if (animar) plClima.passo(dts);
  const a = plAnim, alvoG = plEstado.g, alvoS = plEstado.saude;
  if (Math.abs(alvoG - a.g) > 0.0005 || Math.abs(alvoS - a.s) > 0.05){
    const k = Math.min(1, dts * 1.4);
    a.g += (alvoG - a.g) * k; a.s += (alvoS - a.s) * k;
    if (Math.abs(alvoG - a.g) < 0.002) a.g = alvoG;
    if (Math.abs(alvoS - a.s) < 0.1){ a.s = alvoS; try { localStorage.setItem('pl-visto', JSON.stringify({ g: a.g, s: a.s })); } catch (e) {} }
  }
  a.agito = Math.max(0, a.agito - dts * 0.6);
  const caixa = vis[0].render.caixa;
  plClima.definirPlanta(a.g, a.s, PD.corFolha(a.s / 100), caixa, PD.coresFlor(plClima.est, plClima.ipe)[0], PD.fracaoFlores(a.g, a.s / 100, plClima.ipe));
  for (const c of vis) c.desenhar();
  if (!document.hidden) plQuadro = requestAnimationFrame(plPasso);
}
function plRodar(){ if (!plQuadro && !document.hidden){ plUltimoT = 0; plQuadro = requestAnimationFrame(plPasso); } }
document.addEventListener('visibilitychange', () => { if (!document.hidden) plRodar(); });

/* uma cena desenhada num <canvas> (cartão do Hoje ou aba Plantinha) */
function plCena(canvas, aoClicar){
  plGarantirAnim();
  const cena = { canvas, render: PD.Renderizador(), mouse: null, hover: false };
  cena.desenhar = function(){
    const cw = canvas.clientWidth, ch = canvas.clientHeight; if (!cw || !ch) return;
    const dpr = window.devicePixelRatio || 1;
    if (canvas.width !== Math.round(cw * dpr) || canvas.height !== Math.round(ch * dpr)){ canvas.width = Math.round(cw * dpr); canvas.height = Math.round(ch * dpr); }
    // planta pequena ganha zoom (a semente não some no canto); a árvore adulta mostra a cena toda
    const k0 = Math.min(cw / PD.W, ch / PD.H);
    const z = Math.max(1, Math.min(2.6, (PD.H * 0.42) / Math.max(PD.alturaPlanta(plAnim.g) + 20, 30)));
    const k = k0 * z, ox = cw / 2 - PD.BASE_X * k, oy = ch - PD.H * k;
    const ctx = canvas.getContext('2d');
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.setTransform(dpr * k, 0, 0, dpr * k, dpr * ox, dpr * oy);
    cena.k = k; cena.ox = ox; cena.oy = oy;
    plClima.desenharFundo(ctx, false);
    cena.render.desenhar(ctx, dpr * k, plAnim.g, plAnim.s, plClima.est, plClima.ipe, plInclinacao(cena.toque()));
    plClima.desenharFrente(ctx);
  };
  const ponto = (e) => { const r = canvas.getBoundingClientRect(); return [(e.clientX - r.left - (cena.ox || 0)) / (cena.k || 1), (e.clientY - r.top - (cena.oy || 0)) / (cena.k || 1)]; };
  cena.toque = function(){
    if (!cena.hover || !cena.mouse) return 0;
    const [cx, cy] = plClima.centroCopa, r = plClima.raioCopa + 30;
    const dx = cena.mouse[0] - cx, dy = cena.mouse[1] - cy, d = Math.hypot(dx, dy);
    return d > r ? 0 : -(dx / r) * 0.035 * (1 - d / r);
  };
  canvas.addEventListener('pointermove', (e) => {
    const [x, y] = ponto(e);
    if (cena.mouse){
      const vel = Math.hypot(x - cena.mouse[0], y - cena.mouse[1]);
      plAnim.agito = Math.min(1, plAnim.agito + vel * 0.008);
      const [cx, cy] = plClima.centroCopa;
      if (vel > 8 && Math.hypot(x - cx, y - cy) < plClima.raioCopa && Math.random() < 0.2) plClima.soltarFolhas(1, x, y);
    }
    cena.mouse = [x, y]; cena.hover = true;
  });
  canvas.addEventListener('pointerleave', () => { cena.hover = false; cena.mouse = null; });
  canvas.addEventListener('click', () => { plClima.soltarFolhas(2); plAnim.agito = 1; if (aoClicar) aoClicar(); });
  plCenas.add(cena); plRodar();
  return cena;
}

/* ---------- pedaços de tela ---------- */
const plPct = (x) => Math.round(Math.max(0, x) * 100);
function plBarra(frac, cls){ return '<div class="pl-barra ' + (cls || '') + '"><i style="width:' + Math.min(100, plPct(frac)) + '%"></i></div>'; }
function plTextoComponentes(e){
  return e.componentesHoje.map(c => ({ atividades: 'atividades', categorias: 'matérias', minutos: 'minutos', questoes: 'questões', revisoes: 'revisões' }[c.nome] + ' ' + (c.nome === 'minutos' ? fmtMin(c.valor) + '/' + fmtMin(c.meta) : c.valor + '/' + c.meta))).join(' · ');
}
function plResumoHtml(e, grande){
  const [nomeS, icoS] = EP.nomeSaude(e.saude);
  const [nomeEst, icoEst] = plClima ? plClima.nomeEstacao() : ['', ''];
  const [nomeCli, icoCli] = plClima ? plClima.nome() : ['', ''];
  return '<div class="pl-titulo">' + plIcone(e.g) + ' <b>' + esc(e.estagioNome) + '</b><span class="pl-saude s-' + (e.saude >= 75 ? 'ok' : e.saude >= 50 ? 'sede' : 'mal') + '">' + icoS + ' ' + nomeS + '</span></div>'
    + (grande ? '<div class="pl-desc">' + esc(e.estagioDesc) + '</div>' : '')
    + '<div class="pl-linha"><span>Hoje</span>' + plBarra(Math.min(1, e.scoreHoje), 'hoje') + '<b>' + plPct(e.scoreHoje) + '%</b></div>'
    + '<div class="pl-sub">' + esc(plTextoComponentes(e)) + (e.hoje.metas ? ' · ' + e.hoje.metas + ' meta(s) concluída(s)' : '') + '</div>'
    + (e.proxNome ? '<div class="pl-linha"><span>Até ' + esc(e.proxNome) + '</span>' + plBarra(e.progressoEstagio, 'estagio') + '<b>~' + Math.ceil(e.diasParaProx) + ' dia' + (Math.ceil(e.diasParaProx) === 1 ? '' : 's') + ' bons</b></div>' : '<div class="pl-sub">Estágio máximo! 🌸</div>')
    + '<div class="pl-frase">“' + esc(e.frase) + '”</div>'
    + '<div class="pl-sub">🔥 Sequência: ' + e.sequencia + ' dia(s) · melhor ' + e.melhorSequencia + (grande && plClima ? ' · ' + icoEst + ' ' + nomeEst + ' · ' + icoCli + ' ' + nomeCli : '') + '</div>';
}

/* ---------- Hoje: cartão com a árvore ---------- */
const plHojeOriginal = EST_VIEWS.hoje;
EST_VIEWS.hoje = function(body){
  plHojeOriginal(body);
  const e = plCalcular(); if (!e) return;
  const sec = document.createElement('section');
  sec.className = 'pl-card';
  sec.innerHTML = '<canvas class="pl-canvas" title="Clique para ver a Plantinha"></canvas><div class="pl-info">' + plResumoHtml(e, false) + '<div class="est-row"><button class="btn-s" data-pl="abrir">🌱 Ver a Plantinha</button></div></div>';
  const alvo = body.querySelector('.est-hoje') || body;
  alvo.insertBefore(sec, alvo.firstChild);
  const abrir = () => { estAba = 'plantinha'; estMateria = null; estRender(); estRenderSidebar(); };
  plCena(sec.querySelector('canvas'), abrir);
  sec.querySelector('[data-pl=abrir]').onclick = abrir;
};

/* ---------- aba Plantinha ---------- */
ABAS.splice(1, 0, ['plantinha', '🌱 Plantinha']);
let plSub = 'evolucao';
EST_VIEWS.plantinha = function(body){
  const e = plCalcular(); if (!e) return;
  body.innerHTML = '<div class="est-hoje pl-aba">'
    + '<section class="pl-card grande"><canvas class="pl-canvas" title="Passe o mouse ou toque na árvore"></canvas><div class="pl-info">' + plResumoHtml(e, true)
    + '<div class="est-row"><button class="btn-s primary" id="plReg">＋ Registrar estudo</button><button class="btn-s" id="plClima">🌦 Mudar o clima</button></div></div></section>'
    + '<div class="est-abas pl-subabas">' + [['evolucao', '📊 Evolução'], ['metas', '🎯 Metas'], ['ajustes', '⚙️ Ajustes da Plantinha']].map(([k, t]) => '<button data-sub="' + k + '" class="' + (k === plSub ? 'on' : '') + '">' + t + '</button>').join('') + '</div>'
    + '<div id="plSubBody"></div></div>';
  plCena(body.querySelector('canvas'));
  body.querySelector('#plReg').onclick = () => estAbrirRegistro({});
  body.querySelector('#plClima').onclick = () => { plClima.trocar(); setTimeout(() => EST_VIEWS.plantinha(body), 50); };
  body.querySelectorAll('.pl-subabas button').forEach(b => b.onclick = () => { plSub = b.dataset.sub; EST_VIEWS.plantinha(body); });
  const sb = body.querySelector('#plSubBody');
  ({ evolucao: plViewEvolucao, metas: plViewMetas, ajustes: plViewAjustes }[plSub] || plViewEvolucao)(sb, e);
};

function plViewEvolucao(sb, e){
  const st = EP.estatisticas(e.dias, plCfg(), EC.hoje());
  const t = st.total;
  const barras = st.ultimos.map(([d, s]) => { const pd = e.porDia[d] || {}; return '<div class="pl-dia st-' + (pd.status || 'vazio') + '" title="' + fmtData(d) + ': ' + plPct(s) + '%"><i style="height:' + Math.max(3, Math.min(100, plPct(s))) + '%"></i></div>'; }).join('');
  const jornada = EP.ESTAGIOS.map(([lim, nome, desc], i) => '<div class="pl-etapa ' + (e.g >= lim ? 'ok' : '') + (i === e.estagio ? ' atual' : '') + '"><b>' + (e.g >= lim ? '✔' : '○') + ' ' + esc(nome) + '</b><span>' + esc(desc) + '</span></div>').join('');
  sb.innerHTML = '<div class="est-cards">'
    + '<div class="est-card"><span>Dias estudados</span><b>' + t.dias + '</b></div>'
    + '<div class="est-card"><span>Atividades concluídas</span><b>' + t.itens + '</b></div>'
    + '<div class="est-card"><span>Tempo</span><b>' + fmtMin(t.minutos) + '</b></div>'
    + '<div class="est-card"><span>Questões</span><b>' + t.questoes + (t.questoes ? ' <small>(' + pct(t.acertos, t.questoes) + '%)</small>' : '') + '</b></div>'
    + '<div class="est-card"><span>Média dos últimos 7 dias</span><b>' + plPct(st.media7) + '%</b></div>'
    + '<div class="est-card"><span>Plantinha desde</span><b>' + fmtData(e.inicio, true) + '</b></div></div>'
    + '<section class="est-sec"><h3>Últimos 30 dias</h3><div class="pl-grafico">' + barras + '</div><div class="pl-legenda"><i class="st-bom"></i>meta batida <i class="st-parcial"></i>parcial <i class="st-fraco"></i>fraco (ela murcha) <i class="st-folga"></i>folga</div></section>'
    + '<section class="est-sec"><h3>Jornada da árvore</h3><div class="pl-jornada">' + jornada + '</div></section>'
    + '<div class="est-vazio pequeno">A árvore só cresce com atividades <b>concluídas</b>: cada estudo, revisão ou simulado registrado em Estudos conta. Dias abaixo de 35% fazem ela murchar, e cada dia seguido parado pesa mais.</div>';
}

function plViewMetas(sb){
  const h = EC.hoje();
  const metas = ED.metas().slice().sort((a, b) => (!!a.concluida_em - !!b.concluida_em) || String(a.prazo || '9').localeCompare(String(b.prazo || '9')));
  const linha = (m) => {
    let tempo = '';
    if (m.inicio && m.prazo){ const tot = Math.max(1, EC.diffDias(m.inicio, m.prazo)), pas = EC.diffDias(m.inicio, h); tempo = plBarra(Math.max(0, Math.min(1, pas / tot)), 'tempo'); }
    const resta = m.prazo && !m.concluida_em ? EC.diffDias(h, m.prazo) : null;
    return '<div class="pl-meta' + (m.concluida_em ? ' feita' : resta != null && resta < 0 ? ' vencida' : '') + '" data-id="' + esc(m.id) + '">'
      + '<button class="pl-chk" data-acao="concluir" title="' + (m.concluida_em ? 'Desmarcar' : 'Concluir (dá bônus de crescimento)') + '">' + (m.concluida_em ? '✔' : '') + '</button>'
      + '<div class="pl-meta-txt"><b></b><span>' + [m.inicio ? '▶ ' + fmtData(m.inicio, true) : '', m.prazo ? '⚑ ' + fmtData(m.prazo, true) + (resta != null ? ' (' + (resta < 0 ? 'venceu há ' + (-resta) + ' dia(s)' : resta === 0 ? 'vence hoje' : 'faltam ' + resta + ' dia(s)') + ')' : '') : '', m.concluida_em ? '✔ concluída em ' + fmtData(m.concluida_em, true) : ''].filter(Boolean).join(' · ') + '</span>' + (m.descricao ? '<small></small>' : '') + tempo + '</div>'
      + '<button class="ib" data-acao="excluir" title="Excluir meta">🗑</button></div>';
  };
  sb.innerHTML = '<section class="est-sec"><h3>Nova meta</h3><div class="est-form pl-form">'
    + '<input id="mTit" placeholder="Ex.: Terminar o edital de Química Orgânica" maxlength="140">'
    + '<textarea id="mDesc" rows="2" placeholder="Detalhes (opcional)"></textarea>'
    + '<div class="est-row"><label>Início <input type="date" id="mIni"></label><label>Prazo <input type="date" id="mPrazo"></label><button class="btn-s primary" id="mAdd">Adicionar</button></div><div class="est-msg" id="mMsg"></div></div></section>'
    + '<section class="est-sec"><h3>Metas (' + metas.length + ')</h3>' + (metas.length ? metas.map(linha).join('') : '<div class="est-vazio pequeno">Nenhuma meta ainda. Metas com prazo aparecem no calendário; concluir uma meta dá bônus de crescimento no dia.</div>') + '</section>';
  sb.querySelectorAll('.pl-meta').forEach(row => {
    const m = metas.find(x => x.id === row.dataset.id);
    row.querySelector('b').textContent = m.titulo;
    if (row.querySelector('small')) row.querySelector('small').textContent = m.descricao;
  });
  sb.querySelector('#mAdd').onclick = async () => {
    const titulo = sb.querySelector('#mTit').value.trim(), msg = sb.querySelector('#mMsg');
    const inicio = sb.querySelector('#mIni').value || null, prazo = sb.querySelector('#mPrazo').value || null;
    if (!titulo){ msg.textContent = 'Escreva a meta.'; msg.className = 'est-msg err'; return; }
    if (inicio && prazo && prazo < inicio){ msg.textContent = 'O prazo vem antes do início.'; msg.className = 'est-msg err'; return; }
    await ED.salvarMeta({ id: ED.novoId(), titulo, descricao: sb.querySelector('#mDesc').value.trim(), inicio, prazo, criada: h, concluida_em: null });
    estRender();
  };
  sb.querySelectorAll('[data-acao]').forEach(b => b.onclick = async () => {
    const id = b.closest('.pl-meta').dataset.id, m = metas.find(x => x.id === id);
    if (b.dataset.acao === 'concluir') await ED.salvarMeta(Object.assign({}, m, { concluida_em: m.concluida_em ? null : h }));
    else if (confirm('Excluir a meta "' + m.titulo + '"?')) await ED.excluirMeta(id);
    estRender();
  });
}

function plViewAjustes(sb){
  const c = plCfg();
  const dias = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo'];
  sb.innerHTML = '<section class="est-sec"><h3>Como a Plantinha mede o seu dia</h3><div class="est-form pl-form">'
    + '<label class="chk"><input type="radio" name="plModo" value="livre"' + (!c.metas_numericas ? ' checked' : '') + '> Modo livre: conta as atividades concluídas e quantas matérias diferentes você estudou</label>'
    + '<div class="est-row pl-livre"><label>Atividades para 100% <input type="number" min="1" max="20" id="aAt" value="' + c.ref_atividades + '"></label><label>Matérias diferentes para 100% <input type="number" min="1" max="10" id="aCat" value="' + c.ref_categorias + '"></label></div>'
    + '<label class="chk"><input type="radio" name="plModo" value="num"' + (c.metas_numericas ? ' checked' : '') + '> Metas numéricas: tempo, questões e revisões por dia</label>'
    + '<div class="est-row pl-num"><label>Tempo <input id="aMin" value="' + fmtMin(c.meta_minutos) + '"></label><label>Questões <input type="number" min="0" id="aQ" value="' + c.meta_questoes + '"></label><label>Revisões <input type="number" min="0" id="aRev" value="' + c.meta_revisoes + '"></label></div>'
    + '<label>Dias de folga (a planta não murcha nesses dias)</label><div class="est-checks">' + dias.map((d, i) => '<label><input type="checkbox" class="aFolga" value="' + i + '"' + (c.dias_folga.includes(i) ? ' checked' : '') + '> ' + d + '</label>').join('') + '</div>'
    + '<label class="chk"><input type="checkbox" id="aAnim"' + (c.animacao !== false ? ' checked' : '') + '> Animações (vento, chuva, folhas caindo)</label>'
    + '<div class="est-row fim"><button class="btn-s primary" id="aSalvar">Salvar</button></div><div class="est-msg" id="aMsg"></div></div></section>';
  sb.querySelector('#aSalvar').onclick = async () => {
    const msg = sb.querySelector('#aMsg');
    const min = EC.parseDuracao(sb.querySelector('#aMin').value || '0');
    if (min == null){ msg.textContent = 'Não entendi o tempo (ex.: 3h ou 2h30).'; msg.className = 'est-msg err'; return; }
    const atual = ED.plantinha() || {};
    await ED.salvarPlantinha(Object.assign({}, atual, {
      metas_numericas: sb.querySelector('input[name=plModo]:checked').value === 'num',
      ref_atividades: Math.max(1, parseInt(sb.querySelector('#aAt').value, 10) || 4),
      ref_categorias: Math.max(1, parseInt(sb.querySelector('#aCat').value, 10) || 3),
      meta_minutos: min, meta_questoes: Math.max(0, parseInt(sb.querySelector('#aQ').value, 10) || 0),
      meta_revisoes: Math.max(0, parseInt(sb.querySelector('#aRev').value, 10) || 0),
      dias_folga: [...sb.querySelectorAll('.aFolga:checked')].map(x => Number(x.value)),
      animacao: sb.querySelector('#aAnim').checked,
    }));
    msg.textContent = 'Salvo ✓ (o histórico é recalculado com as novas regras)'; msg.className = 'est-msg ok';
    setTimeout(() => estRender(), 600);
  };
}

/* ---------- calendário único: dias coloridos pela Plantinha + metas ---------- */
const plCalOriginal = EST_VIEWS.calendario;
EST_VIEWS.calendario = function(body){
  plCalOriginal(body);
  const e = plCalcular(); if (!e) return;
  const metas = ED.metas();
  body.querySelectorAll('.est-cal-dia[data-dia]').forEach(cel => {
    const d = cel.dataset.dia, pd = e.porDia[d];
    if (pd && d >= e.inicio) cel.classList.add('pl-' + pd.status);
    for (const { meta, marcas } of EP.metasDoDia(metas, d)){
      const i = document.createElement('i');
      i.className = 'mk meta' + (marcas.includes('concluida') ? ' feita' : '');
      i.textContent = (marcas.includes('concluida') ? '✔ ' : marcas.includes('prazo') ? '⚑ ' : '▶ ') + meta.titulo;
      i.title = 'Meta: ' + meta.titulo;
      cel.appendChild(i);
    }
  });
  const cal = body.querySelector('.est-cal');
  if (cal) cal.insertAdjacentHTML('afterend', '<div class="pl-legenda cal">🌱 Plantinha: <i class="st-bom"></i>meta do dia batida <i class="st-parcial"></i>parcial <i class="st-fraco"></i>fraco <i class="st-folga"></i>folga · ▶ início e ⚑ prazo de metas</div>');
};
const plAbrirDiaOriginal = estAbrirDia;
estAbrirDia = function(d){
  plAbrirDiaOriginal(d);
  const e = plEstado || plCalcular(); if (!e) return;
  const forms = document.querySelectorAll('.est-modal .est-form'), form = forms[forms.length - 1]; if (!form) return;
  const pd = e.porDia[d], r = e.dias.get(d);
  const txt = { bom: 'meta batida 🌿', parcial: 'parcial', fraco: 'dia fraco (ela murchou)', vazio: 'sem estudo (ela murchou)', folga: 'folga', hoje: 'hoje (ainda contando)' };
  const metas = EP.metasDoDia(ED.metas(), d);
  const div = document.createElement('div'); div.className = 'pl-dia-modal';
  div.innerHTML = '<b>🌱 Plantinha:</b> ' + (pd ? plPct(pd.score) + '% · ' + txt[pd.status] : d > EC.hoje() ? 'dia ainda não chegou' : 'antes da Plantinha começar')
    + (r ? ' · ' + r.itens + ' atividade(s), ' + r.categorias + ' matéria(s)' : '')
    + metas.map(({ meta, marcas }) => '<div class="pl-sub">' + (marcas.includes('concluida') ? '✔ concluída' : marcas.includes('prazo') ? '⚑ prazo' : '▶ início') + ': ' + esc(meta.titulo) + '</div>').join('');
  form.insertBefore(div, form.firstChild);
};

/* ---------- recalcula sempre que a área Estudos redesenha ---------- */
const plRenderOriginal = estRender;
estRender = function(){ if (ED) plCalcular(); return plRenderOriginal(); };

/* ---------- botão no topo (aparece em qualquer modo) ---------- */
async function abrirPlantinha(){
  if (appMode !== 'est') await switchMode('est');
  estAba = 'plantinha'; estMateria = null; estRender(); estRenderSidebar();
}
async function plantaIniciar(){
  const b = document.getElementById('plantaBtn');
  if (b) b.onclick = abrirPlantinha;
  try { await estGarantirDados(); await plMigrar(); plCalcular(); } catch (e) { setTimeout(plantaIniciar, 60000); return; }
  if (b) b.classList.remove('hidden');
  setInterval(() => { if (ED) plCalcular(); }, 60000);       // virada do dia e registros de outros aparelhos
}
