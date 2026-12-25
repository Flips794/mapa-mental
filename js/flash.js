/* =========================================================
   Flashcards — telas. Cada categoria é um texto (como no mapa):
   escreveu na edição, o card aparece. A lista lateral escolhe o
   que estudar; os cards ficam numa lista que rola, e cada um
   vira ao toque, do tamanho que o conteúdo pedir.
   ========================================================= */
"use strict";

const FC = FlashCore, FC_CHAVE = 'flashcards';
let fcDados = null, fcBase = null, fcCarregando = null, fcErro = null;   // fcBase: última versão conhecida do armazenamento
let fcTimer = null, fcCards = [], fcRaizes = [], fcMarcas = {}, fcAvisos = 0;
let fcAba = 'cards', fcEditando = null, fcOrdem = null, fcMostrados = 0, fcObs = null;
const fcVirados = new Set(), fcAbertos = new Set(), FC_LOTE = 60;
const fcClone = (v) => v === undefined ? undefined : JSON.parse(JSON.stringify(v));
const fcGuardar = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} };
const fcLembrar = (k, p) => { try { const v = JSON.parse(localStorage.getItem(k)); return v == null ? p : v; } catch (e) { return p; } };

const FC_EXEMPLO = `# Funções orgânicas
P: O que caracteriza um **álcool**?
R: Uma hidroxila (–OH) ligada a um carbono saturado.
- Primário: carbono ligado a 1 outro carbono
- Secundário: ligado a 2
- Terciário: ligado a 3

Fórmula do metanol :: CH₃OH

# Físico-Química
## Gases
P: Qual é a equação dos gases ideais?
R: **PV = nRT**
P é a pressão, V o volume, n a quantidade de matéria e T a temperatura em kelvin.
`;
const FC_REGRAS = `Formato (texto simples):
- "# " é um título e "## " é um subtítulo. Todo card fica embaixo de um título.
- Cada card tem uma linha que começa com "P: " (a pergunta, frente do card) e outra que começa com "R: " (a resposta, verso).
- A resposta pode ter várias linhas e listas com "- ".
- Card bem curto pode ser uma linha só: pergunta :: resposta
- Pode usar **negrito** e *itálico*. Use símbolos Unicode em fórmulas (H₂O, ΔG, 10⁻³), sem LaTeX.
- Uma ideia por card; perguntas claras, que façam sentido sozinhas.`;

/* ---------- dados ---------- */
function fcNormalizar(v){
  const d = v && typeof v === 'object' ? v : {};
  return { version: 1, deletedIds: Array.isArray(d.deletedIds) ? d.deletedIds : [],
    decks: (Array.isArray(d.decks) ? d.decks : []).filter(x => x && typeof x.id === 'string').map(x => Object.assign({}, x, { title: String(x.title || ''), text: String(x.text || '') })) };
}
async function fcCarregar(){
  if (fcDados) return fcDados;
  if (!fcCarregando) fcCarregando = (async () => {
    try {
      let v = await Store.get(FC_CHAVE);
      fcBase = fcClone(v); fcErro = null;
      let d = fcNormalizar(v);
      // categorias feitas neste navegador antes de conectar ao GitHub sobem uma vez
      if (Store.mode === 'github' && !fcLembrar('mm-fc-junto', false)){
        const l = await Store.local.get(FC_CHAVE);
        if (l && l.decks && l.decks.length){ d = Mescla.mesclarFlash(null, d, fcNormalizar(l)); await Store.set(FC_CHAVE, fcClone(d)); }
        fcGuardar('mm-fc-junto', true);
      }
      fcDados = d;
      fcMarcas = fcLembrar('mm-fc-marcas', {});
      fcLembrar('mm-fc-abertos', []).forEach(x => fcAbertos.add(x));
      fcEditando = fcLembrar('mm-fc-edit', null);
      fcReindexar();
    } catch (e) { fcErro = 'Sem internet, e este aparelho ainda não tem uma cópia dos flashcards.'; }
    finally { fcCarregando = null; }
    return fcDados;
  })();
  return fcCarregando;
}
function fcReindexar(){
  fcCards = FC.indice(fcDados.decks);
  fcRaizes = FC.arvore(fcDados.decks, fcCards);
  fcMarcas = FC.atualizarMarcas(fcMarcas, fcCards);
  fcGuardar('mm-fc-marcas', fcMarcas);
  if (!fcDados.decks.some(d => d.id === fcEditando)) fcEditando = fcDados.decks.length ? fcDados.decks[0].id : null;
}
const fcDeck = (id) => fcDados && fcDados.decks.find(d => d.id === id);

function fcSalvarLogo(){ clearTimeout(fcTimer); fcTimer = setTimeout(fcSalvar, 600); if (Store.mode !== 'github') setStatus('Salvando…'); }
async function fcSalvar(){
  clearTimeout(fcTimer); fcTimer = null;
  if (!fcDados) return;
  if (Store.mode !== 'github'){
    // outra aba ou navegador pode ter gravado: junta antes de salvar (no GitHub quem faz isso é a sincronia)
    let cur; try { cur = await Store.get(FC_CHAVE); } catch (e) { setStatus('⚠ Não salvou'); return; }
    if (cur && !Mescla.igual(cur, fcBase)) fcReceber(Mescla.mesclarFlash(fcBase, fcDados, fcNormalizar(cur)));
  }
  const envio = fcClone(fcDados);
  const ok = await Store.set(FC_CHAVE, envio);
  if (ok !== false) fcBase = envio;
  savedStatus(ok !== false);
}
async function flashFlush(){ if (fcTimer) await fcSalvar(); }
window.addEventListener('pagehide', flashFlush);
document.addEventListener('visibilitychange', () => { if (document.hidden) flashFlush(); });

/* dados que chegaram de outro aparelho/aba. O texto que está sendo digitado não é trocado debaixo do cursor */
function fcReceber(novo){
  const antes = Mescla.estavel(fcDados); fcDados = fcNormalizar(novo);
  if (Mescla.estavel(fcDados) === antes) return;
  fcReindexar();
  if (appMode !== 'flash') return;
  const ta = document.getElementById('fcTexto'), d = fcDeck(fcEditando);
  if (fcAba === 'editar' && ta && d && ta.dataset.deck === d.id && ta.value === d.text){ fcPrevia(); fcRenderSidebar(); }
  else flashRender();
}
function flashAplicarMescla(enviado, final){ if (fcDados){ fcReceber(Mescla.mesclarFlash(enviado, fcDados, final)); fcBase = fcClone(final); } }
async function flashSincronizar(){
  if (!fcDados){ if (appMode === 'flash') flashShown(); return; }
  if (fcTimer) return;
  let v; try { v = await Store.get(FC_CHAVE); } catch (e) { return; }
  if (!v) return;
  const m = Mescla.igual(fcDados, fcBase) ? v : Mescla.mesclarFlash(fcBase, fcDados, v);
  fcBase = fcClone(v); fcReceber(m);
}
async function flashExportar(){ await fcCarregar(); return fcClone(fcDados); }
async function flashImportar(pacote){                       // backup: só acrescenta o que não existe
  await fcCarregar(); if (!fcDados) return 0;
  const tem = new Set(fcDados.decks.map(d => d.id));
  const novos = fcNormalizar(pacote).decks.filter(d => /^[A-Za-z0-9_-]{1,80}$/.test(d.id) && !tem.has(d.id));
  if (!novos.length) return 0;
  const ids = new Set(novos.map(d => d.id));
  fcDados.deletedIds = fcDados.deletedIds.filter(x => !ids.has(x));
  fcDados.decks.push(...novos); fcReindexar(); await fcSalvar(); flashRender();
  return novos.length;
}

/* ---------- categorias ---------- */
function fcNova(texto, titulo){
  const d = { id: genId(), title: titulo || '', text: texto || '', updated: Date.now() };
  fcDados.decks.push(d); fcAbertos.add(d.id); fcReindexar(); fcSalvarLogo();
  fcEditar(d.id);
  const t = document.getElementById('fcTitulo'); if (t && !titulo) t.focus();
}
function fcEditar(id){ fcEditando = id; fcGuardar('mm-fc-edit', id); fcAba = 'editar'; fecharLateralNoCelular(); flashRender(); }
function fcExcluir(id){
  const d = fcDeck(id); if (!d) return;
  if (!confirm('Excluir a categoria "' + (d.title || 'Sem título') + '" e todos os cards dela? Isso não pode ser desfeito.')) return;
  fcDados.decks = fcDados.decks.filter(x => x.id !== id);
  fcDados.deletedIds = fcDados.deletedIds.concat(id).slice(-500);
  fcReindexar(); fcSalvarLogo(); flashRender(); toast('Categoria excluída.');
}
function fcMenu(el, id){
  const d = fcDeck(id), r = el.getBoundingClientRect(); if (!d) return;
  showMenu(r.right - 4, r.bottom + 4, [
    { label: '✏️  Editar os cards', fn: () => fcEditar(id) },
    { label: '🎯  Estudar só esta', fn: () => fcSo(id) },
    { label: '⧉  Duplicar', fn: () => fcNova(d.text, (d.title || 'Sem título') + ' (cópia)') },
    { label: '🗑  Excluir', danger: true, fn: () => fcExcluir(id) },
  ]);
}

/* ---------- escolha do que estudar ---------- */
function fcMarcar(chaves, v){ chaves.forEach(k => { fcMarcas[k] = v; }); fcEscolhaMudou(); }
function fcSo(id){
  const n = FC.acharNo(fcRaizes, id); if (!n) return;
  for (const k in fcMarcas) fcMarcas[k] = false;
  n.chaves.forEach(k => { fcMarcas[k] = true; });
  fcAba = 'cards'; fcEscolhaMudou(); fecharLateralNoCelular();
}
function fcEscolhaMudou(){
  fcGuardar('mm-fc-marcas', fcMarcas);
  if (fcOrdem) fcOrdem = FC.embaralhar(fcCards.filter(c => fcMarcas[c.chave]).map(c => c.chave));
  flashRender();
}

function fcCaixa(st, id, nome){
  return '<button class="fc-cx ' + st.estado + '" role="checkbox" aria-checked="' + ({ sim: 'true', nao: 'false', parte: 'mixed' })[st.estado] + '" data-cx="' + esc(id) + '" aria-label="Estudar ' + esc(nome) + '"><i></i></button>';
}
function fcRenderSidebar(){
  if (appMode !== 'flash') return;
  $('#sbTitle').textContent = 'O que estudar'; $('#sbNew').title = 'Nova categoria';
  if (!fcDados){ sbList.innerHTML = '<div class="sb-empty">' + esc(fcErro || 'Carregando…') + '</div>'; return; }
  if (!fcDados.decks.length){ sbList.innerHTML = '<div class="sb-empty">Nenhuma categoria ainda.<br>Toque em ＋ para criar.</div>'; return; }
  const rol = sbList.scrollTop, todas = fcCards.map(c => c.chave), stT = FC.estadoDe(todas, fcMarcas);
  let h = '<div class="fc-dica">Marque para juntar. Toque no nome para estudar só aquilo.</div>'
    + '<div class="fc-lin todas">' + fcCaixa(stT, '*', 'tudo') + '<button class="fc-nm" data-so="*">Tudo misturado</button><span class="fc-n">' + stT.total + '</span></div>';
  const linha = (n, nivel) => {
    const st = FC.estadoDe(n.chaves, fcMarcas), ab = fcAbertos.has(n.id), tem = n.filhos.length + n.cards.length;
    h += '<div class="fc-lin ' + n.tipo + '" style="--nv:' + Math.min(nivel, 5) + '"><button class="fc-seta' + (ab ? ' ab' : '') + '" data-abre="' + esc(n.id) + '" aria-expanded="' + ab + '" aria-label="Abrir ou fechar ' + esc(n.nome) + '"' + (tem ? '' : ' disabled') + '>›</button>'
      + fcCaixa(st, n.id, n.nome) + '<button class="fc-nm" data-so="' + esc(n.id) + '" title="' + esc(n.nome) + '">' + esc(n.nome) + '</button><span class="fc-n">' + (st.estado === 'parte' ? st.n + '/' : '') + st.total + '</span>'
      + (n.tipo === 'deck' ? '<button class="fc-mais more" data-menu="' + esc(n.id) + '" aria-label="Opções de ' + esc(n.nome) + '">⋯</button>' : '') + '</div>';
    if (!ab) return;
    n.cards.forEach(c => { const m = !!fcMarcas[c.chave], nome = FC.semMarcas(c.frente) || '(sem pergunta)';
      h += '<div class="fc-lin card" style="--nv:' + Math.min(nivel + 1, 6) + '">' + fcCaixa({ estado: m ? 'sim' : 'nao' }, 'c:' + c.chave, nome) + '<button class="fc-nm" data-cx="c:' + esc(c.chave) + '" title="' + esc(nome) + '">' + esc(nome) + '</button></div>'; });
    n.filhos.forEach(f => linha(f, nivel + 1));
  };
  fcRaizes.forEach(n => linha(n, 0));
  h += '<div class="fc-ir"><button class="btn-s primary" data-ir>Estudar ' + stT.n + (stT.n === 1 ? ' card' : ' cards') + '</button></div>';
  sbList.innerHTML = h; sbList.scrollTop = rol;
}
document.getElementById('sbList').addEventListener('click', e => {      // (sbList é declarado depois, em app.js)
  if (appMode !== 'flash') return;
  const b = e.target.closest('button'); if (!b) return;
  const x = b.dataset;
  if (x.abre !== undefined){ fcAbertos.has(x.abre) ? fcAbertos.delete(x.abre) : fcAbertos.add(x.abre); fcGuardar('mm-fc-abertos', [...fcAbertos]); fcRenderSidebar(); }
  else if (x.menu) fcMenu(b, x.menu);
  else if (x.ir !== undefined){ fcAba = 'cards'; fecharLateralNoCelular(); flashRender(); }
  else if (x.so === '*'){ fcAba = 'cards'; fcOrdem = []; fcVirados.clear(); fcMarcar(fcCards.map(c => c.chave), true); fecharLateralNoCelular(); }   // fcEscolhaMudou embaralha
  else if (x.so !== undefined) fcSo(x.so);
  else if (x.cx !== undefined){
    const ks = x.cx === '*' ? fcCards.map(c => c.chave) : x.cx.startsWith('c:') ? [x.cx.slice(2)] : (FC.acharNo(fcRaizes, x.cx) || { chaves: [] }).chaves;
    fcMarcar(ks, FC.estadoDe(ks, fcMarcas).estado !== 'sim');
  }
});

/* ---------- card ---------- */
const fcHtml = (t) => linesToNote(String(t).split('\n'));
function fcFace(c, verso, comCaminho){
  const local = [c.tituloDeck].concat(c.caminho).join(' › ');
  return '<div class="fc-rot"><span>' + (verso ? 'Resposta' : 'Pergunta') + '</span>' + (comCaminho ? '<em>' + esc(local) + '</em>' : '') + '</div>'
    + '<div class="fc-txt">' + (verso ? (c.verso ? fcHtml(c.verso) : '<p class="fc-falta">Este card ainda não tem resposta.</p>') : (c.frente ? fcHtml(c.frente) : '<p class="fc-falta">Card sem pergunta.</p>')) + '</div>';
}
function fcCardEl(c, comCaminho){
  const el = document.createElement('div'), v = fcVirados.has(c.chave);
  el.className = 'fc-card' + (v ? ' verso' : ''); el.tabIndex = 0; el.setAttribute('role', 'button');
  el.setAttribute('aria-label', 'Virar o card'); el.dataset.chave = c.chave;
  el.innerHTML = fcFace(c, v, comCaminho); el._c = c; el._cam = comCaminho;
  return el;
}
/* gira até ficar "de lado", troca o conteúdo e completa o giro: cada face tem a altura do próprio texto */
function fcVirar(el, semGiro){
  const c = el._c; if (!c) return;
  const v = !fcVirados.has(c.chave); v ? fcVirados.add(c.chave) : fcVirados.delete(c.chave);
  const trocar = () => { const agora = fcVirados.has(c.chave); el.classList.toggle('verso', agora); el.innerHTML = fcFace(c, agora, el._cam); };
  if (semGiro || !el.animate || matchMedia('(prefers-reduced-motion: reduce)').matches){ trocar(); return; }
  el.getAnimations().forEach(a => a.cancel());
  const P = 'perspective(1100px) ', s = v ? 1 : -1;
  const a = el.animate([{ transform: P + 'rotateY(0)' }, { transform: P + 'rotateY(' + 90 * s + 'deg)' }], { duration: 150, easing: 'ease-in' });
  a.onfinish = () => { trocar(); el.animate([{ transform: P + 'rotateY(' + -90 * s + 'deg)' }, { transform: P + 'rotateY(0)' }], { duration: 190, easing: 'ease-out' }); };
  a.oncancel = trocar;
}

/* ---------- telas ---------- */
const fcView = document.getElementById('flashView');
async function flashShown(){
  renderSidebar();
  if (!fcDados){ fcView.innerHTML = '<div class="est-carregando">Carregando os flashcards…</div>'; await fcCarregar(); }
  if (appMode === 'flash') flashRender();
}
function flashRender(){
  if (appMode !== 'flash') return;
  if (fcObs){ fcObs.disconnect(); fcObs = null; }
  if (!fcDados){ fcView.innerHTML = '<div class="doc-empty"><h3>Flashcards indisponíveis agora</h3>' + esc(fcErro || '') + '<div class="row"><button class="btn-s primary" data-fc="tentar">Tentar de novo</button></div></div>'; fcRenderSidebar(); return; }
  if (!fcDados.decks.length){
    fcView.innerHTML = '<div class="doc-empty"><h3>Crie sua primeira categoria</h3>Você escreve em texto simples, como no mapa mental,<br>e os cards aparecem prontos, com frente e verso.<div class="row"><button class="btn-s primary" data-fc="nova">＋ Nova categoria</button><button class="btn-s" data-fc="exemplo">Ver um exemplo</button></div></div>';
    fcRenderSidebar(); return;
  }
  const sel = fcCards.filter(c => fcMarcas[c.chave]);
  fcView.innerHTML = '<div class="fc-bar"><div class="fc-abas" role="tablist"><button role="tab" data-fc="cards" aria-selected="' + (fcAba === 'cards') + '">Cards</button><button role="tab" data-fc="editar" aria-selected="' + (fcAba === 'editar') + '">Editar</button></div>'
    + (fcAba === 'cards'
      ? '<button class="btn-s fc-escolher" data-fc="escolher">☰ Escolher <b>' + sel.length + ' de ' + fcCards.length + '</b></button><span class="spacer"></span><div class="fc-acoes"><button class="btn-s' + (fcOrdem ? ' on' : '') + '" data-fc="misturar" aria-pressed="' + !!fcOrdem + '">🔀 ' + (fcOrdem ? 'Misturar de novo' : 'Misturar') + '</button>' + (fcOrdem ? '<button class="btn-s" data-fc="ordem">Pôr em ordem</button>' : '') + '<button class="btn-s" data-fc="frentes">Desvirar todos</button></div>'
      : '') + '</div><div class="fc-corpo ' + fcAba + '"></div>';
  fcAba === 'cards' ? fcRenderCards(sel) : fcRenderEditor();
  fcRenderSidebar();
}

function fcRenderCards(sel){
  const corpo = fcView.querySelector('.fc-corpo');
  if (!sel.length){
    corpo.innerHTML = '<div class="doc-empty"><h3>' + (fcCards.length ? 'Nenhum card escolhido' : 'Ainda não há cards') + '</h3>' + (fcCards.length ? 'Marque uma categoria, um título ou cards soltos.' : 'Escreva o texto na aba Editar e eles aparecem aqui.') + '<div class="row"><button class="btn-s primary" data-fc="' + (fcCards.length ? 'escolher' : 'editar') + '">' + (fcCards.length ? 'Escolher o que estudar' : 'Escrever os cards') + '</button></div></div>';
    return;
  }
  let lista = sel;
  if (fcOrdem){ const por = new Map(sel.map(c => [c.chave, c])); lista = fcOrdem.map(k => por.get(k)).filter(Boolean); sel.forEach(c => { if (!fcOrdem.includes(c.chave)) lista.push(c); }); }
  let grade = null, grupo = null; fcMostrados = 0;
  const fim = document.createElement('div'); fim.className = 'fc-fim';
  const mais = () => {
    lista.slice(fcMostrados, fcMostrados + FC_LOTE).forEach(c => {
      const g = fcOrdem ? '' : c.deck + '/' + c.caminho.join('/');
      if (g !== grupo){
        grupo = g;
        if (!fcOrdem){ const t = document.createElement('h2'); t.className = 'fc-grupo'; t.innerHTML = '<small>' + esc([c.tituloDeck].concat(c.caminho.slice(0, -1)).join(' › ')) + '</small>' + esc(c.caminho.length ? c.caminho[c.caminho.length - 1] : c.tituloDeck); if (!c.caminho.length) t.querySelector('small').remove(); corpo.insertBefore(t, fim); }
        grade = document.createElement('div'); grade.className = 'fc-grade'; corpo.insertBefore(grade, fim);
      }
      grade.appendChild(fcCardEl(c, !!fcOrdem));
    });
    fcMostrados = Math.min(lista.length, fcMostrados + FC_LOTE);
    const acabou = fcMostrados >= lista.length;
    fim.textContent = acabou ? 'Fim · ' + lista.length + (lista.length === 1 ? ' card' : ' cards') : 'Carregando mais…';
    if (acabou && fcObs){ fcObs.disconnect(); fcObs = null; }
  };
  corpo.appendChild(fim);
  if (lista.length > FC_LOTE){ fcObs = new IntersectionObserver(es => { if (es.some(x => x.isIntersecting)) mais(); }, { root: corpo, rootMargin: '900px' }); }
  mais();
  if (fcObs) fcObs.observe(fim);
}

function fcRenderEditor(){
  const corpo = fcView.querySelector('.fc-corpo'), d = fcDeck(fcEditando);
  corpo.innerHTML = '<div class="fc-ed"><div class="fc-ed-top">'
    + (fcDados.decks.length > 1 ? '<select id="fcQual" aria-label="Categoria">' + fcDados.decks.map(x => '<option value="' + esc(x.id) + '"' + (x.id === d.id ? ' selected' : '') + '>' + esc(x.title || 'Sem título') + '</option>').join('') + '</select>' : '')
    + '<input id="fcTitulo" aria-label="Nome da categoria" placeholder="Nome da categoria" autocomplete="off"><button class="ib" data-fc="nova" title="Nova categoria" aria-label="Nova categoria">＋</button><button class="ib more" data-fc="menu" title="Opções" aria-label="Opções da categoria">⋯</button></div>'
    + '<div class="fc-ed-fer"><button class="btn-s" data-fc="+card">＋ Card</button><button class="btn-s" data-fc="+titulo">＋ Título</button><button class="btn-s" data-fc="ia">🤖 IA</button><button class="btn-s" data-fc="formato">? Formato</button></div>'
    + '<div class="pt-help hidden" id="fcAjuda">Escreva ou cole o texto: os cards aparecem sozinhos.<pre># Título\n## Subtítulo\nP: pergunta (frente)\nR: resposta (verso)\n- pode ter listas e várias linhas\n\npergunta curta :: resposta curta</pre><code>**negrito**</code> <code>*itálico*</code> <code>~~tachado~~</code>. Use quantos títulos quiser: cada um pode ser estudado separado.</div>'
    + '<textarea id="fcTexto" spellcheck="false" autocomplete="off" autocapitalize="sentences" aria-label="Texto dos cards"></textarea>'
    + '<div class="fc-ed-pe"><span id="fcConta" role="status"></span><button class="btn-s primary" data-fc="estudar">Ver os cards</button></div></div>'
    + '<div class="fc-previa" id="fcPrevia" aria-label="Prévia dos cards"></div>';
  const t = corpo.querySelector('#fcTitulo'), ta = corpo.querySelector('#fcTexto'), q = corpo.querySelector('#fcQual');
  t.value = d.title; ta.value = d.text; ta.dataset.deck = d.id;
  ta.placeholder = '# Título\nP: pergunta\nR: resposta\n\npergunta curta :: resposta curta';
  t.oninput = () => { d2().title = t.value; mudou(); if (q) q.selectedOptions[0].textContent = t.value || 'Sem título'; };
  t.onkeydown = (e) => { if (e.key === 'Enter'){ e.preventDefault(); ta.focus(); } };
  let espera = null;
  ta.oninput = () => { d2().text = ta.value; mudou(); };
  const d2 = () => fcDeck(ta.dataset.deck) || d;
  const mudou = () => { d2().updated = Date.now(); fcSalvarLogo(); clearTimeout(espera); espera = setTimeout(() => { fcReindexar(); if (ta.isConnected) fcPrevia(); fcRenderSidebar(); }, 180); };
  if (q) q.onchange = () => fcEditar(q.value);
  fcPrevia();
}
function fcPrevia(){
  const d = fcDeck(fcEditando), conta = document.getElementById('fcConta'), pv = document.getElementById('fcPrevia'); if (!d || !conta) return;
  const cs = fcCards.filter(c => c.deck === d.id), av = FC.ler(d.text).avisos;
  conta.className = av.length ? 'alerta' : '';
  conta.textContent = cs.length + (cs.length === 1 ? ' card' : ' cards') + (av.length ? ' · linha ' + av[0].linha + ': ' + av[0].msg + (av.length > 1 ? ' (+' + (av.length - 1) + ')' : '') : cs.length ? ' ✓' : '');
  if (!pv.offsetParent) return;                              // no celular a prévia é a aba Cards
  const rol = pv.scrollTop; pv.innerHTML = '';
  if (!cs.length) pv.innerHTML = '<div class="est-vazio">Os cards aparecem aqui enquanto você escreve.</div>';
  cs.slice(0, 200).forEach(c => pv.appendChild(fcCardEl(c, true)));
  pv.scrollTop = rol;
}
function fcInserir(txt, volta){
  const ta = document.getElementById('fcTexto'); if (!ta) return;
  const p = ta.selectionEnd, antes = ta.value.slice(0, p), fimLinha = ta.value.indexOf('\n', p) < 0 ? ta.value.length : ta.value.indexOf('\n', p);
  const cab = (antes + ta.value.slice(p, fimLinha)).replace(/\s+$/, ''), novo = (cab ? cab + '\n\n' : '') + txt;
  ta.value = novo + ta.value.slice(fimLinha); ta.focus();
  ta.selectionStart = ta.selectionEnd = novo.length - volta;
  ta.dispatchEvent(new Event('input'));
}
function fcJanelaIA(){
  const m = document.createElement('div'); m.className = 'modal';
  m.innerHTML = '<div class="modal-box" role="dialog" aria-label="Criar cards com IA"><div class="modal-head"><b>🤖 Criar cards com Claude / ChatGPT</b><button class="ib" data-x aria-label="Fechar">✕</button></div><div class="modal-sub">Copie o pedido, cole no chat da IA e depois cole a resposta no texto desta categoria.</div>'
    + '<div class="ai-step"><div><label for="fcPede">Sobre o que são os cards?</label><textarea id="fcPede" rows="3" placeholder="Ex.: 20 cards sobre titulação ácido-base, nível de concurso para perito"></textarea><label class="chk"><input type="checkbox" id="fcMapa"> Usar o mapa mental “' + esc(typeof mapTitle === 'function' && M ? mapTitle() : '') + '” como base</label><div class="row"><button class="btn-s primary" data-copia>📋 Copiar pedido</button><a class="btn-s" href="https://claude.ai/new" target="_blank" rel="noopener noreferrer">Abrir Claude ↗</a><a class="btn-s" href="https://chatgpt.com/" target="_blank" rel="noopener noreferrer">Abrir ChatGPT ↗</a></div></div></div></div>';
  document.body.appendChild(m);
  m.addEventListener('click', async e => {
    if (e.target === m || e.target.closest('[data-x]')){ m.remove(); return; }
    if (!e.target.closest('[data-copia]')) return;
    const p = 'Crie flashcards de estudo para mim.\n\n' + FC_REGRAS + '\n\nPedido: ' + (m.querySelector('#fcPede').value.trim() || (m.querySelector('#fcMapa').checked ? 'crie cards que cubram o mapa mental abaixo.' : 'crie 15 cards sobre [TEMA].')) + '\n\n'
      + (m.querySelector('#fcMapa').checked ? 'Mapa mental de base:\n```markdown\n' + mapToText().text + '```\n\n' : '') + 'Responda SOMENTE com os cards dentro de um único bloco ```markdown, sem explicações antes ou depois.';
    const ok = await copyText(p); toast(ok ? 'Pedido copiado! Cole no Claude ou no ChatGPT.' : 'Não foi possível copiar.');
  });
}

fcView.addEventListener('click', e => {
  const card = e.target.closest('.fc-card');
  if (card){ if (!e.target.closest('a') && !String(getSelection())) fcVirar(card); return; }
  const b = e.target.closest('[data-fc]'); if (!b) return;
  const a = b.dataset.fc;
  if (a === 'cards' || a === 'editar'){ fcAba = a; flashRender(); }
  else if (a === 'nova') fcNova();
  else if (a === 'exemplo') fcNova(FC_EXEMPLO, 'Química (exemplo)');
  else if (a === 'tentar') flashShown();
  else if (a === 'menu') fcMenu(b, fcEditando);
  else if (a === 'escolher'){ const v = $('#sidebar').classList.toggle('collapsed'); $('#sbBtn').classList.toggle('on', !v); }
  else if (a === 'misturar'){ fcOrdem = FC.embaralhar(fcCards.filter(c => fcMarcas[c.chave]).map(c => c.chave)); fcVirados.clear(); flashRender(); }
  else if (a === 'ordem'){ fcOrdem = null; flashRender(); }
  else if (a === 'frentes') fcView.querySelectorAll('.fc-card.verso').forEach(x => fcVirar(x)), fcVirados.clear();
  else if (a === 'estudar') fcSo(fcEditando);
  else if (a === '+card') fcInserir('P: \nR: ', 4);
  else if (a === '+titulo') fcInserir('# ', 0);
  else if (a === 'ia') fcJanelaIA();
  else if (a === 'formato') $('#fcAjuda').classList.toggle('hidden');
});
fcView.addEventListener('keydown', e => {
  if (!e.target.classList.contains('fc-card') || (e.key !== ' ' && e.key !== 'Enter')) return;
  e.preventDefault(); fcVirar(e.target);
});
