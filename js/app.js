/* =========================================================
   Área de trabalho: lista de arquivos, modos e inicialização
   ========================================================= */
"use strict";

// ws e appMode são declarados em util.js (precisam existir antes dos outros scripts)

async function wsSave(){ if(ws) await Store.set('ws',ws); }
function wsItem(id){ return ws.items.find(i=>i.id===id); }

/* ---------- Modos (Mapas / Documentos) ---------- */
async function switchMode(m,opts){
  opts=opts||{};
  if(m===appMode) return;
  if(appMode==='map'){ if(editingId) endInlineEdit(); await mapFlush(); }
  else if(appMode==='doc') await docFlush();
  else if(appMode==='flash') await flashFlush();
  appMode=m; ws.mode=m; try{ localStorage.setItem('mm-modo',m); }catch(e){}   // aba aberta é deste aparelho: não envia nada
  document.body.classList.toggle('mode-map',m==='map');
  document.body.classList.toggle('mode-doc',m==='doc');
  document.body.classList.toggle('mode-est',m==='est');
  document.body.classList.toggle('mode-conc',m==='conc');
  document.body.classList.toggle('mode-flash',m==='flash');
  document.querySelectorAll('.seg button').forEach(b=>b.classList.toggle('on',b.dataset.mode===m));
  if(m==='map'){ mapShown(); }
  else if(m==='est'){ await estShown(); return; }
  else if(m==='conc'){ concShown(); return; }
  else if(m==='flash'){ await flashShown(); return; }
  else if(!opts.noAutoOpen && !D){
    const docs=ws.items.filter(i=>i.type==='doc');
    const target = docs.find(d=>d.id===ws.current.doc) || docs[0];
    if(target) await docOpen(target.id); else updateDocEmpty();
  }
  renderSidebar();
}
document.querySelectorAll('.seg button').forEach(b=>b.addEventListener('click',()=>switchMode(b.dataset.mode)));

/* ---------- Barra lateral ---------- */
const sbList=$('#sbList');
function renderSidebar(){
  if(!ws) return;
  if(appMode==='est'){ estRenderSidebar(); return; }
  if(appMode==='conc'){ concRenderSidebar(); return; }
  if(appMode==='flash'){ fcRenderSidebar(); return; }
  const type=appMode;
  $('#sbTitle').textContent = type==='map' ? 'Mapas mentais' : 'Documentos';
  $('#sbNew').title = type==='map' ? 'Novo mapa mental' : 'Novo documento';
  const items=ws.items.filter(i=>i.type===type);
  const active = type==='map' ? curMapId : curDocId;
  sbList.innerHTML='';
  if(!items.length){
    sbList.innerHTML='<div class="sb-empty">'+(type==='map' ? 'Nenhum mapa ainda.' : 'Nenhum documento ainda.<br>Crie um novo ou abra um PDF.')+'</div>';
    return;
  }
  items.forEach(it=>{
    const row=document.createElement('div'); row.className='sb-item'+(it.id===active?' on':''); row.dataset.id=it.id;
    const isPdf = it.type==='doc' && it.pdfs && it.pdfs.length;
    row.innerHTML='<span class="ico '+it.type+'">'+(it.type==='map'?'◉':(isPdf?'PDF':'¶'))+'</span><span class="nm"></span><button class="more" title="Opções">⋯</button>';
    row.querySelector('.nm').textContent=it.title||'Sem título';
    row.title=it.title||'';
    sbList.appendChild(row);
  });
}
sbList.addEventListener('click',async e=>{
  const row=e.target.closest('.sb-item'); if(!row) return;
  const id=row.dataset.id, it=wsItem(id); if(!it) return;
  if(e.target.closest('.more')){
    const r=e.target.getBoundingClientRect();
    showMenu(r.right-4, r.bottom+4, [
      {label:'✏️  Renomear', fn:()=>renameItem(it)},
      {label:'⧉  Duplicar', fn:()=>duplicateItem(it)},
      {label:'🗑  Excluir', danger:true, fn:()=>deleteItem(it)},
    ]);
    return;
  }
  if(it.type==='map'){ if(id!==curMapId){ await mapOpen(id); renderSidebar(); } }
  else await docOpen(id);
});
sbList.addEventListener('dblclick',e=>{ const row=e.target.closest('.sb-item'); if(row && !e.target.closest('.more')) renameItem(wsItem(row.dataset.id)); });

$('#sbNew').addEventListener('click',()=>{ if(appMode==='map') newMap(); else if(appMode==='est') estAbrirRegistro({}); else if(appMode==='conc') return; else if(appMode==='flash'){ if(fcDados) fcNova(); } else newDocument(); });
$('#sbPdf').addEventListener('click',()=>pickPdf('new'));
$('#sbBtn').addEventListener('click',()=>{ $('#sidebar').classList.toggle('collapsed'); $('#sbBtn').classList.toggle('on',!$('#sidebar').classList.contains('collapsed')); if(appMode==='map') scheduleLayout(); });

async function newMap(){
  const name=prompt('Nome do novo mapa:','Novo mapa'); if(name===null) return;
  const title=name.trim()||'Novo mapa';
  await mapFlush();
  const id=genId(), data=blankMap(title);
  await Store.set('map:'+id,data);
  ws.items.push({id,type:'map',title,updated:Date.now()});
  await wsSave();
  await mapOpen(id); renderSidebar();
  showPanel(true);
  if(panelTab==='text') selectNodeTitleInText(M.root.id); else { rteText.focus(); selectAllIn(rteText); }
  toast('Mapa criado · o tópico central pode ter outro nome, é só editar');
}

async function renameItem(it){
  if(!it) return;
  const name=prompt('Novo nome:', it.title||''); if(name==null) return;
  const t=name.trim(); if(!t) return;
  if(it.type==='map'){
    // só o nome do mapa muda; o texto das árvores fica como está
    if(it.id===curMapId){ M.title=t; await saveNow(); }
    else { const d=await Store.get('map:'+it.id); if(d&&(d.root||d.trees)){ const n=normalizeMap(d); await Store.set('map:'+it.id,{version:3,title:t,trees:n.trees,files:n.files}); } it.title=t; await wsSave(); }
    if(Store.remote){ const d=it.id===curMapId?M:normalizeMap(await Store.get('map:'+it.id)); Store.setText(it.id,t,mapToText(d).text); }
  } else {
    if(it.id===curDocId){ docTitleEl.value=t; await docSaveNow(); }
    else { const d=await Store.get('doc:'+it.id); if(d){ d.title=t; await Store.set('doc:'+it.id,d); } it.title=t; await wsSave(); }
  }
  renderSidebar();
}

async function duplicateItem(it){
  if(it.type==='map'){ await mapFlush(); } else await docFlush();
  const key=it.type+':'+it.id, data=await Store.get(key); if(!data) return;
  const copy=JSON.parse(JSON.stringify(data)), id=genId();
  const title=(it.title||'Sem título')+' (cópia)';
  copy.title=title;
  await Store.set(it.type+':'+id, copy);
  const meta=Object.assign({},it,{id,title,updated:Date.now()});
  ws.items.splice(ws.items.indexOf(it)+1,0,meta);
  await wsSave(); renderSidebar();
  toast('Cópia criada.');
}

async function deleteItem(it){
  if(!confirm('Excluir "'+(it.title||'Sem título')+'"? Isso não pode ser desfeito.')) return;
  ws.items.splice(ws.items.indexOf(it),1);
  ws.deletedIds=(ws.deletedIds||[]).concat(it.id).slice(-500);   // outros aparelhos não trazem de volta
  if(it.type==='map'){
    if(it.id===curMapId){ clearTimeout(saveTimer); saveTimer=null; M=null; curMapId=null; }
    await Store.del('map:'+it.id);
    let next=ws.items.find(i=>i.type==='map');
    if(!next){ const id=genId(); await Store.set('map:'+id, defaultMap()); next={id,type:'map',title:'Meu Mapa Mental',updated:Date.now()}; ws.items.unshift(next); }
    await wsSave();
    if(!M) await mapOpen(next.id);
  } else {
    if(it.id===curDocId){ clearTimeout(docSaveTimer); docSaveTimer=null; docClose(); }
    await Store.del('doc:'+it.id);
    // apaga os PDFs que nenhum outro documento usa
    const still=new Set(); ws.items.filter(i=>i.type==='doc').forEach(i=>(i.pdfs||[]).forEach(p=>still.add(p)));
    for(const p of (it.pdfs||[])){ if(!still.has(p)){ await Store.del('pdf:'+p); pdfCache.delete(p); } }
    await wsSave();
    if(!D && appMode==='doc'){ const d=ws.items.find(i=>i.type==='doc'); if(d) await docOpen(d.id); }
  }
  renderSidebar(); if(appMode==='map') render();
  toast('Excluído.');
}

/* ---------- Inicialização (com migração das versões anteriores) ---------- */
(async function init(){
  await Store.ready;
  if(Store.mode==='local' && /github\.io$/i.test(location.hostname)) showOnlineBanner();
  if(Store.mode==='github'){
    try{ await mergeLocalIntoGithub(); }
    catch(err){ if(err && err.auth){ githubAuthProblem(); return; } }
  }
  if(Store.mode==='github'){ ligarSincronia(); document.body.classList.add('modo-github'); }
  if(ehCelular()){ $('#sidebar').classList.add('collapsed'); $('#sbBtn').classList.remove('on'); showPanel(false); }
  try{ ws=await Store.get('ws'); }
  catch(err){
    if(err && err.auth){ githubAuthProblem(); return; }
    fatal(Store.mode==='github' ? 'Sem internet, e este aparelho ainda não tem uma cópia dos seus mapas. Conecte-se uma vez para baixá-los — depois eles abrem mesmo sem internet.' : 'Não foi possível ler os dados do servidor local. Verifique se ele está rodando e recarregue a página.');
    return;
  }
  if(!ws || !Array.isArray(ws.items)){
    const legacy=await Store.get('doc');            // mapa único das versões anteriores
    const id=genId();
    const data = legacy && legacy.root ? normalizeMap(legacy) : defaultMap();
    await Store.set('map:'+id, data);
    ws={version:3, mode:'map', items:[{id,type:'map',title:mapTitle(data),updated:Date.now()}], current:{map:id,doc:null}};
    await wsSave();
  }
  ws.items=ws.items.filter(i=>i && typeof i.id==='string' && (i.type==='map'||i.type==='doc'));
  ws.current=ws.current||{};
  try{ Object.assign(ws.current, JSON.parse(localStorage.getItem('mm-atual')||'{}')); }catch(e){}   // último mapa/documento aberto neste aparelho
  if(!ws.items.some(i=>i.type==='map')){
    const id=genId(); await Store.set('map:'+id, defaultMap());
    ws.items.unshift({id,type:'map',title:'Meu Mapa Mental',updated:Date.now()});
  }
  let modoLocal=null; try{ modoLocal=localStorage.getItem('mm-modo'); }catch(e){}
  const modo=modoLocal||ws.mode;
  appMode = modo==='doc' ? 'doc' : modo==='est' ? 'est' : modo==='conc' ? 'conc' : modo==='flash' ? 'flash' : 'map';
  document.body.classList.add('mode-'+appMode);
  document.querySelectorAll('.seg button').forEach(b=>b.classList.toggle('on',b.dataset.mode===appMode));

  const cm=wsItem(ws.current.map);
  await mapOpen(cm && cm.type==='map' ? cm.id : ws.items.find(i=>i.type==='map').id);
  if(appMode==='doc'){
    const cd=wsItem(ws.current.doc), docs=ws.items.filter(i=>i.type==='doc');
    const t=(cd && cd.type==='doc') ? cd : docs[0];
    if(t) await docOpen(t.id); else updateDocEmpty();
  } else updateDocEmpty();
  renderSidebar();
  if(appMode==='est') estShown();
  else if(appMode==='conc') concShown();
  else if(appMode==='flash') flashShown();
  if(appMode!=='flash') fcCarregar();   // em segundo plano: deixa os cards prontos para abrir sem internet
  plantaIniciar();                 // Plantinha no topo: carrega os estudos em segundo plano
  const gh=Store.github;
  setStatus({server:'Pronto ✓', github:'GitHub ✓', local:'Pronto (só neste navegador)'}[Store.mode]);
  if(Store.mode==='github') mostrarEstadoSync();
  $('#status').title = {
    server:'Tudo é salvo no servidor local (pasta dados/ do projeto) — igual em qualquer navegador deste computador',
    github: gh ? 'Tudo é salvo no repositório privado '+gh.cfg.owner+'/'+gh.cfg.repo+' — igual em qualquer aparelho. Clique para opções.' : '',
    local:'Os dados ficam só neste navegador'}[Store.mode];
  if(Store.mode==='github'){
    $('#status').style.cursor='pointer';
    $('#status').addEventListener('click',e=>{
      const r=e.currentTarget.getBoundingClientRect();
      showMenu(r.right-220, r.bottom+4, [
        {label:'↗  Abrir o repositório no GitHub', fn:()=>window.open('https://github.com/'+gh.cfg.owner+'/'+gh.cfg.repo,'_blank','noopener')},
        {label:'⏏  Desconectar este aparelho', danger:true, fn:()=>{ if(confirm('Desconectar este aparelho do GitHub? Seus mapas continuam no repositório; aqui será pedida a chave de novo.')) githubDisconnect(); }},
      ]);
    });
    // o que já foi salvo fica no aparelho e sobe depois; só avisa se ainda há digitação não salva
    window.addEventListener('beforeunload',e=>{ if(saveTimer || docSaveTimer || fcTimer){ e.preventDefault(); e.returnValue=''; } });
    precarregarParaOffline();
  }
  if(Store.remote){
    buildMissingMirrors();
    window.addEventListener('focus',syncFromServer);
    document.addEventListener('visibilitychange',()=>{ if(!document.hidden) syncFromServer(); });
  }
})();

/* ---------- Erro grave: não escreve nada, só avisa ---------- */
function fatal(msg){
  setStatus('⚠ Sem servidor');
  const d=document.createElement('div'); d.className='modal';
  d.innerHTML='<div class="modal-box" style="padding:22px;max-width:460px"><b style="font-size:15px">⚠ Servidor indisponível</b><p style="color:var(--muted);line-height:1.55">'+esc(msg)+'</p><button class="btn-s primary" onclick="location.reload()">Tentar de novo</button></div>';
  document.body.appendChild(d);
}

/* ---------- Aviso na versão do GitHub ---------- */
/* ---------- GitHub: mapas que só existem neste navegador sobem para o repositório (nada é sobrescrito) ---------- */
async function mergeLocalIntoGithub(){
  const gh=Store.github, flag='mm-gh-merged:'+gh.cfg.owner+'/'+gh.cfg.repo;
  if(localStorage.getItem(flag)) return;
  const localWs=await Store.local.get('ws');
  const localItems=(localWs && Array.isArray(localWs.items)) ? localWs.items.filter(i=>i && /^[A-Za-z0-9_-]{1,80}$/.test(i.id) && (i.type==='map'||i.type==='doc')) : [];
  if(!localItems.length){ localStorage.setItem(flag,'1'); return; }
  const remoteWs=await Store.get('ws');
  const have=new Set(remoteWs && Array.isArray(remoteWs.items) ? remoteWs.items.map(i=>i.id) : []);
  const toAdd=localItems.filter(i=>!have.has(i.id));
  if(toAdd.length){
    setStatus('Enviando '+toAdd.length+' item(ns) deste navegador para o GitHub…');
    const added=[];
    for(const it of toAdd){
      const k=(it.type==='map'?'map:':'doc:')+it.id, data=await Store.local.get(k);
      if(!data) continue;
      if(it.type==='doc') for(const p of (it.pdfs||[])){ const b=await Store.local.get('pdf:'+p); if(b) await Store.set('pdf:'+p,b); }
      if(await Store.set(k,data)) added.push(it);
    }
    const merged = remoteWs && Array.isArray(remoteWs.items) ? remoteWs : {version:3, mode:'map', items:[], current:{}};
    merged.items=merged.items.concat(added);
    if(!merged.current || !merged.current.map) merged.current=Object.assign({}, merged.current, localWs.current||{});
    if(!await Store.set('ws',merged)) return;   // tenta de novo na próxima abertura
    toast(added.length+' item(ns) deste navegador enviados para o GitHub');
  }
  localStorage.setItem(flag,'1');
}
function githubAuthProblem(){
  setStatus('⚠ Chave do GitHub');
  const d=document.createElement('div'); d.className='modal';
  d.innerHTML='<div class="modal-box" style="padding:22px;max-width:460px"><b style="font-size:15px">⚠ A chave do GitHub não funcionou</b><p style="color:var(--muted);line-height:1.55">Ela pode ter vencido ou sido apagada. Seus mapas continuam no repositório — é só conectar de novo com uma chave nova.</p><button class="btn-s primary" id="ghRe">Conectar de novo</button></div>';
  document.body.appendChild(d);
  d.querySelector('#ghRe').onclick=githubDisconnect;
}

function showOnlineBanner(){
  if(sessionStorage.getItem('mm-banner-off')) return;
  const b=document.createElement('div'); b.className='online-banner';
  b.innerHTML='Modo só neste navegador: os mapas daqui não aparecem em outros aparelhos. <a href="#" id="ghConnectLink">Conectar ao GitHub</a> para guardar tudo online no seu repositório privado. <button title="Fechar">✕</button>';
  b.querySelector('#ghConnectLink').onclick=e=>{ e.preventDefault(); sessionStorage.removeItem('mm-local-only'); location.reload(); };
  b.querySelector('button').onclick=()=>{ b.remove(); sessionStorage.setItem('mm-banner-off','1'); };
  document.body.insertBefore(b,document.body.firstChild);
}

/* ---------- GitHub: salvar no aparelho, enviar quando houver internet, juntar com outros aparelhos ---------- */
/* ---------- App instalável (PC e celular) ---------- */
if('serviceWorker' in navigator && (location.protocol==='https:' || /^(localhost|127\.0\.0\.1)$/.test(location.hostname))){
  window.addEventListener('load',()=>{ navigator.serviceWorker.register('sw.js').catch(()=>{}); });
}
const appInstalado=()=> matchMedia('(display-mode: standalone)').matches || navigator.standalone===true;
const ehIOS=()=> /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform==='MacIntel' && navigator.maxTouchPoints>1);
let pedidoInstalar=null;
function mostrarBotaoInstalar(v){ $('#instalarBtn').classList.toggle('hidden', !v || appInstalado()); }
window.addEventListener('beforeinstallprompt',e=>{ e.preventDefault(); pedidoInstalar=e; mostrarBotaoInstalar(true); });
window.addEventListener('appinstalled',()=>{ pedidoInstalar=null; mostrarBotaoInstalar(false); toast('Mapa Mental instalado! Abra pelo ícone na tela inicial ou na área de trabalho.'); });
if(ehIOS() && !appInstalado()) mostrarBotaoInstalar(true);     // iPhone/iPad: não há pedido automático; mostra como fazer
$('#instalarBtn').addEventListener('click',async()=>{
  if(pedidoInstalar){ pedidoInstalar.prompt(); const r=await pedidoInstalar.userChoice.catch(()=>null); if(r && r.outcome==='accepted') mostrarBotaoInstalar(false); pedidoInstalar=null; return; }
  const d=document.createElement('div'); d.className='modal';
  const passos = ehIOS()
    ? '<ol class="instalar-passos"><li>Abra este site no <b>Safari</b></li><li>Toque em <b>Compartilhar</b> (quadrado com a seta ↑)</li><li>Escolha <b>Adicionar à Tela de Início</b> e confirme</li></ol>'
    : '<ol class="instalar-passos"><li><b>PC:</b> no Chrome ou Edge, clique no ícone <b>Instalar</b> na barra de endereço (ou menu ⋮ → <b>Instalar Mapa Mental</b>)</li><li><b>Android:</b> no Chrome, menu ⋮ → <b>Instalar app</b> / <b>Adicionar à tela inicial</b></li></ol>';
  d.innerHTML='<div class="modal-box" style="padding:22px;max-width:440px"><b style="font-size:15px">📲 Instalar o Mapa Mental</b><p style="color:var(--muted);line-height:1.55;margin:8px 0 0">Vira um aplicativo com ícone próprio, abre em tela cheia e funciona sem internet. Na primeira vez você cola a chave do GitHub; depois ele já abre conectado.</p>'+passos+'<div style="text-align:right;margin-top:14px"><button class="btn-s primary" data-ok>Entendi</button></div></div>';
  document.body.appendChild(d);
  d.addEventListener('click',e=>{ if(e.target===d || e.target.closest('[data-ok]')) d.remove(); });
});

/* tela pequena (celular) */
function ehCelular(){ return matchMedia('(max-width:760px),(max-height:480px) and (pointer:coarse)').matches; }
function fecharLateralNoCelular(){ if(ehCelular() && !$('#sidebar').classList.contains('collapsed')){ $('#sidebar').classList.add('collapsed'); $('#sbBtn').classList.remove('on'); } }
// tocar fora da lista (no celular) fecha a lista
document.addEventListener('pointerdown',e=>{ if(ehCelular() && !e.target.closest('#sidebar,#sbBtn,.menu')) fecharLateralNoCelular(); });
$('#syncIco').addEventListener('click',()=>toast($('#status').textContent));
sbList.addEventListener('click',e=>{ if(e.target.closest('.sb-item') && !e.target.closest('.more')) setTimeout(fecharLateralNoCelular,60); });
function ligarSincronia(){
  Store.aoSync=e=>{ mostrarEstadoSync(); if(e.erroChave && !document.querySelector('#ghRe')) githubAuthProblem(); };
  Store.aoMesclar=(k,enviado,final)=>{
    if(k==='ws' && ws){
      const m=Mescla.mesclarWs(enviado, ws, final);
      ws.items=m.items; ws.deletedIds=m.deletedIds;
      renderSidebar();
    } else if(k==='map:'+curMapId && M){
      mesclaMapaPendente={id:curMapId, enviado, final};
      aplicarMesclaMapa();
    } else if(k==='flashcards') flashAplicarMescla(enviado, final);
  };
  // documento alterado em dois aparelhos ao mesmo tempo: fica o daqui e o outro vira uma cópia
  Store.aoCopiar=async(k,remoto)=>{
    const m=/^doc:(.+)$/.exec(k); if(!m || !remoto || !ws) return;
    const orig=ws.items.find(i=>i.id===m[1]);
    const titulo=(remoto.title||(orig && orig.title)||'Documento')+' (versão de outro aparelho)';
    const copia=Object.assign({}, remoto, {title:titulo}), id=genId();
    await Store.set('doc:'+id, copia);
    ws.items.push(Object.assign({id, type:'doc', title:titulo, updated:Date.now()}, Array.isArray(copia.pages) ? docMeta(copia) : {}));
    await wsSave(); renderSidebar();
    toast('Este documento também foi alterado em outro aparelho. A outra versão foi guardada como "'+titulo+'".');
  };
  window.addEventListener('online',()=>{ Store.enviarAgora().then(()=>syncFromServer()); precarregarParaOffline(); });
  window.addEventListener('offline',mostrarEstadoSync);
  // celular: ao trocar de app ou bloquear a tela, salva e envia na hora
  document.addEventListener('visibilitychange',()=>{ if(document.hidden){ Promise.all([mapFlush(), docFlush(), flashFlush()]).then(()=>Store.enviarAgora()); } });
  window.addEventListener('pagehide',()=>{ Store.enviarAgora(); });
  setInterval(()=>{ const e=Store.estadoSync(); if(e && e.pendentes && navigator.onLine !== false) Store.enviarAgora(); }, 30000);
}
/* último mapa/documento aberto: lembrado neste aparelho (não vai para o GitHub) */
function lembrarAtual(){ try{ localStorage.setItem('mm-atual', JSON.stringify((ws && ws.current) || {})); }catch(e){} }
/* outro aparelho mudou o mapa/documento aberto? (compara o conteúdo, sem contar recolher/expandir) */
async function mudouNoRepositorio(k){
  if(await Store.sync.temPendente(k)) return false;
  const remoto=await Store.get(k); if(!remoto) return false;
  if(/^map:/.test(k)){
    const sem=m=>{ const c=normalizeMap(JSON.parse(JSON.stringify(m))); const w=n=>{ delete n.collapsed; n.children.forEach(w); }; c.trees.forEach(t=>w(t.root)); return {title:c.title, trees:c.trees, files:c.files}; };
    return !Mescla.igual(sem(remoto), sem(persistable()));
  }
  const atual=docSerialize();
  return !Mescla.igual({title:remoto.title, pages:remoto.pages}, {title:atual.title, pages:atual.pages});
}
/* baixa todos os mapas e documentos para abrirem sem internet (só o que mudou: compara a versão de cada arquivo) */
let precarregando=false;
async function precarregarParaOffline(){
  if(precarregando || Store.mode!=='github' || !ws || navigator.onLine===false) return;
  precarregando=true;
  try{
    const versoes={};
    for(const dir of ['mapas','documentos']){
      try{ versoes[dir]=await Store.github.listarShas(dir); }catch(e){ if(e && e.rede) return; versoes[dir]=new Map(); }
    }
    for(const it of ws.items.slice()){
      if(it.type!=='map' && it.type!=='doc') continue;
      const k=it.type+':'+it.id, sha=versoes[it.type==='map'?'mapas':'documentos'].get(it.id+'.json');
      if(!sha || await Store.sync.shaEmCache(k)===sha || await Store.sync.temPendente(k)) continue;
      try{ await Store.get(k); }catch(e){ if(e && e.rede) break; }
      if(it.type==='doc') for(const p of (it.pdfs||[])){ if(await Store.sync.atualizado('pdf:'+p)) continue; try{ await Store.get('pdf:'+p); }catch(e){ if(e && e.rede) break; } }
    }
  } finally { precarregando=false; }
}

/* ---------- Cópias .md que ainda não existem em dados/texto ---------- */
async function buildMissingMirrors(){
  if(Store.mode==='github' && navigator.onLine===false) return;
  const have=new Set(await Store.textIds());
  for(const it of ws.items.filter(i=>i.type==='map' && !have.has(i.id))){
    try{ const d=await Store.get('map:'+it.id); if(d && (d.root||d.trees)){ const m=normalizeMap(d); await Store.setText(it.id, mapTitle(m), mapToText(m).text); } }catch(e){}
  }
}

/* ---------- Voltar para a janela: pega o que outro navegador salvou ---------- */
let syncing=false;
async function syncFromServer(){
  if(syncing || !Store.remote || document.hidden || !ws) return;
  if(saveTimer || docSaveTimer || editingId || textTimer) return;
  const a=document.activeElement;
  if(a && (a.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName))) return;
  syncing=true;
  try{
    const remote=await Store.get('ws');
    if(!remote || !Array.isArray(remote.items)) return;
    const newer=(id)=>{ const r=remote.items.find(i=>i.id===id), l=ws.items.find(i=>i.id===id); return r && l && (r.updated||0)>(l.updated||0); };
    // GitHub: confere o próprio arquivo aberto (a lista não é mais regravada a cada edição)
    const mapChanged = Store.mode==='github' ? !!(curMapId && M && await mudouNoRepositorio('map:'+curMapId)) : (curMapId && newer(curMapId));
    const docChanged = Store.mode==='github' ? !!(curDocId && D && await mudouNoRepositorio('doc:'+curDocId)) : (curDocId && newer(curDocId));
    const listChanged=JSON.stringify(remote.items)!==JSON.stringify(ws.items);
    remote.mode=ws.mode; remote.current=ws.current;
    ws=remote;
    if(curMapId && !ws.items.some(i=>i.id===curMapId)){ M=null; curMapId=null; const f=ws.items.find(i=>i.type==='map'); if(f) await mapOpen(f.id); }
    else if(mapChanged){ const id=curMapId; curMapId=null; await mapOpen(id); }
    if(curDocId && (!ws.items.some(i=>i.id===curDocId) || docChanged)){ const id=curDocId; docClose(); if(ws.items.some(i=>i.id===id)) await docOpen(id); }
    if(listChanged || mapChanged) renderSidebar();
    await flashSincronizar();
  }catch(e){ /* servidor fora do ar: tenta na próxima vez */ }
  finally{ syncing=false; }
}

/* ---------- iPhone / celular: teclado e zoom ---------- */
// o Safari amplia a página ao focar um campo com letra pequena; no iPhone o gesto de pinça continua funcionando
if(ehIOS()) document.querySelector('meta[name=viewport]').content+=', maximum-scale=1';
/* no iPhone o teclado cobre a página em vez de encolhê-la: ajusta a altura do app ao que está visível */
if(window.visualViewport){
  const vv=visualViewport;
  const ajustar=()=>{
    const a=document.activeElement, digitando=!!a && (a.isContentEditable || /^(INPUT|TEXTAREA)$/.test(a.tagName));
    const aberto=ehCelular() && digitando && vv.scale<1.05 && document.documentElement.clientHeight-vv.height>120;
    document.body.classList.toggle('teclado',aberto);
    document.body.style.height=aberto ? vv.height+'px' : '';
    if(aberto && (vv.offsetTop || scrollY)) scrollTo(0,0);
  };
  vv.addEventListener('resize',ajustar); vv.addEventListener('scroll',ajustar);
  document.addEventListener('focusout',()=>setTimeout(ajustar,60));
}
