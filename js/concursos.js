/* =========================================================
   Concursos — lista de concursos da área de Química, atualizada
   todo dia na nuvem (GitHub Actions roda o monitor_concursos.py
   e grava concursos/dados.json junto com o app).
   ========================================================= */
"use strict";

let concDados = null, concErro = null, concCarregando = null;
const concFiltro = { status: new Set(['encerrada']), soQuimica: false, busca: '', uf: '' };
const CONC_STATUS = [['aberta', 'Inscrições abertas'], ['edital', 'Edital publicado'], ['banca', 'Banca definida'], ['autorizado', 'Autorizado / previsto'], ['sem_info', 'Sem informação clara'], ['encerrada', 'Inscrições encerradas']];

async function concCarregar(forcar){
  if (concDados && !forcar) return concDados;
  if (!concCarregando){
    concCarregando = (async () => {
      try {
        const r = await fetch('concursos/dados.json?t=' + Date.now(), { cache: 'no-store' });
        if (!r.ok) throw new Error('HTTP ' + r.status);
        concDados = await r.json(); concErro = null;
      } catch (e) {
        // sem internet: o service worker devolve a última cópia guardada
        try { const r2 = await fetch('concursos/dados.json'); if (r2.ok){ concDados = await r2.json(); concErro = null; } else throw e; }
        catch (e2) { concErro = 'Não foi possível carregar a lista de concursos agora.'; }
      } finally { concCarregando = null; }
      return concDados;
    })();
  }
  return concCarregando;
}

const concDia = (s) => s ? fmtData(s, true) : '—';
function concBadgeInsc(it, h){
  if (!it.insc_fim) return '';
  const n = EC.diffDias(h, it.insc_fim);
  if (n < 0) return '<span class="cc-bd mut">encerrou</span>';
  if (n === 0) return '<span class="cc-bd urg">último dia!</span>';
  if (n <= 3) return '<span class="cc-bd urg">faltam ' + n + ' dia' + (n > 1 ? 's' : '') + '</span>';
  if (n <= 10) return '<span class="cc-bd warn">faltam ' + n + ' dias</span>';
  return '<span class="cc-bd ok">faltam ' + n + ' dias</span>';
}
function concBadgeProva(it, h){
  if (!it.prova_data) return '';
  const n = EC.diffDias(h, it.prova_data);
  return n < 0 ? '<span class="cc-bd mut">já foi</span>' : '<span class="cc-bd ' + (n <= 30 ? 'warn' : 'mut') + '">em ' + n + ' dia' + (n === 1 ? '' : 's') + '</span>';
}
function concInsc(it){
  if (it.insc_ini && it.insc_fim) return fmtData(it.insc_ini) + ' a ' + fmtData(it.insc_fim, true);
  if (it.insc_fim) return 'até ' + fmtData(it.insc_fim, true);
  if (it.insc_ini) return 'a partir de ' + fmtData(it.insc_ini, true);
  return '—';
}
function concTags(it){
  return (it.quimica_industrial ? '<span class="cc-bd qi">Química Industrial</span>' : it.abrange_quimica ? '<span class="cc-bd qs">cita Química</span>' : '')
    + (it.perito ? '<span class="cc-bd qs">perito</span>' : '') + (it.novo ? '<span class="cc-bd novo">novo</span>' : '');
}
function concVisivel(it){
  const f = concFiltro;
  if (f.status.has(it.status)) return false;
  if (f.soQuimica && !(it.abrange_quimica || it.quimica_industrial)) return false;
  if (f.uf && (it.uf || '') !== f.uf) return false;
  if (f.busca && !semAcento(it.titulo).includes(semAcento(f.busca))) return false;
  return true;
}
function concCard(it, h){
  return '<article class="cc-card s-' + it.status + '">'
    + '<div class="cc-top"><span class="cc-pill">' + esc(it.status_rotulo) + '</span>' + (it.uf ? '<span class="cc-uf">' + esc(it.uf) + '</span>' : '') + concTags(it) + '</div>'
    + '<h3><a href="' + esc(it.link) + '" target="_blank" rel="noopener">' + esc(it.titulo) + '</a>' + (it.extras && it.extras.length ? ' <small class="cc-mut">+' + it.extras.length + ' notícia(s)</small>' : '') + '</h3>'
    + '<div class="cc-sal">' + (it.remuneracao && it.remuneracao.length ? esc(it.remuneracao[0]) + (it.remuneracao.length > 1 ? ' <small>(' + esc(it.remuneracao.slice(1).join(' · ')) + ')</small>' : '') : '<span class="cc-mut">remuneração não informada</span>') + '</div>'
    + '<dl><dt>Inscrição</dt><dd>' + esc(concInsc(it)) + ' ' + concBadgeInsc(it, h) + '</dd><dt>Prova</dt><dd>' + esc(concDia(it.prova_data)) + ' ' + concBadgeProva(it, h) + '</dd>'
    + (it.noticia ? '<dt>Notícia</dt><dd class="cc-mut">' + fmtData(it.noticia, true) + '</dd>' : '') + '</dl>'
    + (it.insc_fim && EC.diffDias(h, it.insc_fim) >= 0 ? '<button class="btn-s cc-meta" data-titulo="' + esc(it.titulo) + '" data-prazo="' + esc(it.insc_fim) + '">🎯 Virar meta com prazo</button>' : '')
    + '</article>';
}

function concShown(){ concRender(); concRenderSidebar(); }
async function concRender(){
  const v = document.getElementById('concView');
  if (!concDados && !concErro) v.innerHTML = '<div class="est-carregando">Carregando concursos…</div>';
  await concCarregar();
  if (!concDados){ v.innerHTML = '<div class="est-carregando">' + esc(concErro || 'Sem dados.') + ' <button class="btn-s" id="ccTentar">Tentar de novo</button></div>'; v.querySelector('#ccTentar').onclick = () => { concErro = null; concCarregar(true).then(concRender); }; return; }
  const d = concDados, h = EC.hoje();
  const ufs = [...new Set(d.grupos.flatMap(g => g.itens.map(i => i.uf)).filter(Boolean))].sort();
  const abertos = d.abertos.filter(concVisivel);
  const cont = d.contagem || {};
  const quando = d.atualizado ? new Date(d.atualizado) : null;
  v.innerHTML = '<div class="cc">'
    + (d.demo ? '<div class="cc-demo">Dados de EXEMPLO (fictícios). A lista real aparece depois da primeira atualização automática.</div>' : '')
    + '<div class="cc-head"><div><h1>Concursos · área de Química</h1><div class="cc-mut">Atualizado ' + (quando ? quando.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '—') + ' · todo dia, sozinho · dados tirados de notícias: confirme sempre no edital oficial</div></div><button class="btn-s" id="ccAtualizar" title="Recarregar a lista">↻</button></div>'
    + '<div class="cc-stats">' + [['aberta', 'Inscrições abertas'], ['edital', 'Edital publicado'], ['autorizado', 'Autorizado / previsto'], ['encerrada', 'Encerradas']].map(([k, t]) => '<div class="cc-stat s-' + k + '"><b>' + ((cont[k] || 0) + (k === 'autorizado' ? cont.banca || 0 : 0)) + '</b>' + t + '</div>').join('') + '</div>'
    + '<div class="cc-filtros"><input id="ccBusca" placeholder="Buscar concurso…" value="' + esc(concFiltro.busca) + '"><select id="ccUf"><option value="">Todos os estados</option>' + ufs.map(u => '<option' + (u === concFiltro.uf ? ' selected' : '') + '>' + esc(u) + '</option>').join('') + '</select>'
    + CONC_STATUS.map(([k, t]) => '<span class="cc-chip s-' + k + (concFiltro.status.has(k) ? ' off' : '') + '" data-f="' + k + '">' + t + ' (' + (cont[k] || 0) + ')</span>').join('')
    + '<span class="cc-chip' + (concFiltro.soQuimica ? '' : ' off') + '" id="ccQ">Só os que citam química</span></div>'
    + '<h2 id="cc-abertos">Em aberto agora <small>(' + abertos.length + ' · inscrições abertas ou edital publicado, ordenado pelo prazo)</small></h2>'
    + (abertos.length ? '<div class="cc-grid">' + abertos.map(i => concCard(i, h)).join('') + '</div>' : '<div class="est-vazio">Nenhum concurso em aberto com esses filtros.</div>')
    + d.grupos.map((g, gi) => { const itens = g.itens.filter(concVisivel); return '<section class="cc-grupo" id="cc-g' + gi + '"><h2>' + esc(g.nome) + (g.site_oficial ? ' <small><a href="' + esc(g.site_oficial) + '" target="_blank" rel="noopener">site oficial ↗</a></small>' : '') + ' <small>(' + itens.length + ')</small></h2>' + (itens.length ? '<div class="cc-grid">' + itens.map(i => concCard(i, h)).join('') + '</div>' : '<div class="est-vazio pequeno">Nada com esses filtros.</div>') + '</section>'; }).join('')
    + '</div>';
  concRenderSidebar();
  v.querySelector('#ccAtualizar').onclick = () => concCarregar(true).then(() => { concRender(); concRenderSidebar(); });
  v.querySelectorAll('.cc-chip[data-f]').forEach(c => c.onclick = () => { const f = c.dataset.f; concFiltro.status.has(f) ? concFiltro.status.delete(f) : concFiltro.status.add(f); concRender(); });
  v.querySelector('#ccQ').onclick = () => { concFiltro.soQuimica = !concFiltro.soQuimica; concRender(); };
  v.querySelector('#ccUf').onchange = (e) => { concFiltro.uf = e.target.value; concRender(); };
  const busca = v.querySelector('#ccBusca');
  busca.oninput = () => { concFiltro.busca = busca.value; clearTimeout(busca._t); busca._t = setTimeout(() => { concRender().then(() => { const b = document.getElementById('ccBusca'); if (b){ b.focus(); b.setSelectionRange(b.value.length, b.value.length); } }); }, 300); };
  v.querySelectorAll('.cc-meta').forEach(b => b.onclick = async () => {
    b.disabled = true;
    try {
      await estGarantirDados();
      await ED.salvarMeta({ id: ED.novoId(), titulo: 'Inscrição: ' + b.dataset.titulo.slice(0, 120), descricao: 'Criada a partir da aba Concursos.', inicio: EC.hoje(), prazo: b.dataset.prazo, criada: EC.hoje(), concluida_em: null });
      b.textContent = '✔ Meta criada (aparece no calendário)';
      if (typeof plCalcular === 'function') plCalcular();
    } catch (e) { b.disabled = false; b.textContent = 'Não deu para criar a meta agora'; }
  });
}
function concRenderSidebar(){
  if (appMode !== 'conc') return;
  document.getElementById('sbTitle').textContent = 'Concursos';
  const list = document.getElementById('sbList');
  if (!concDados){ list.innerHTML = '<div class="sb-empty">Carregando…</div>'; return; }
  const linhas = [['cc-abertos', '🟢 Em aberto agora', concDados.abertos.length]].concat(concDados.grupos.map((g, i) => ['cc-g' + i, g.nome, g.itens.length]));
  list.innerHTML = '';
  for (const [alvo, nome, n] of linhas){
    const row = document.createElement('div'); row.className = 'sb-item';
    row.innerHTML = '<span class="nm"></span><span class="sb-n">' + n + '</span>';
    row.querySelector('.nm').textContent = nome;
    row.onclick = () => { const el = document.getElementById(alvo); if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' }); if (ehCelular && ehCelular()) document.getElementById('sidebar').classList.add('collapsed'); };
    list.appendChild(row);
  }
}
