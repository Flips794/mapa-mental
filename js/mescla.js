/* =========================================================
   Mescla de versões (vários aparelhos com o mesmo token).
   Quando dois aparelhos alteram o mesmo arquivo, junta as
   alterações dos dois a partir da versão comum (base) em vez
   de uma sobrescrever a outra.
   - mapas: tópico a tópico (texto, nota, cor, posição…)
   - lista de arquivos (ws): itens dos dois lados
   - documentos: mantém a versão deste aparelho e pede uma
     cópia da outra (nada se perde)
   ========================================================= */
(function(root){
"use strict";

function estavel(v){
  if (Array.isArray(v)) return '[' + v.map(estavel).join(',') + ']';
  if (v && typeof v === 'object') return '{' + Object.keys(v).sort().filter(k => v[k] !== undefined).map(k => JSON.stringify(k) + ':' + estavel(v[k])).join(',') + '}';
  return JSON.stringify(v === undefined ? null : v);
}
const igual = (a, b) => estavel(a) === estavel(b);
const RAIZ = '\u0000raiz';

/* mapa → tópicos soltos {id: {d (campos sem filhos), pai}} + ordem dos filhos de cada pai */
function achatar(mapa){
  const nos = new Map(), filhos = new Map([[RAIZ, []]]);
  if (!mapa) return { nos, filhos, vazio: true };
  const arvores = Array.isArray(mapa.trees) && mapa.trees.length ? mapa.trees : (mapa.root ? [{ root: mapa.root, x: 0, y: 0 }] : []);
  const andar = (n, pai, extra) => {
    if (!n || typeof n !== 'object' || typeof n.id !== 'string' || nos.has(n.id)) return;
    const d = Object.assign({}, n, extra || {}); delete d.children;
    nos.set(n.id, { d, pai });
    filhos.get(pai).push(n.id);
    filhos.set(n.id, []);
    (Array.isArray(n.children) ? n.children : []).forEach(c => andar(c, n.id));
  };
  arvores.forEach(t => t && andar(t.root, RAIZ, { __x: t.x, __y: t.y }));
  return { nos, filhos, vazio: false };
}

/* campo a campo: quem mudou em relação à base vence; os dois mudaram → vale este aparelho (local) */
function campos3(b, l, r){
  const out = {};
  for (const k of new Set(Object.keys(l).concat(Object.keys(r)))){
    const lv = l[k], rv = r[k];
    if (!b) out[k] = lv !== undefined ? lv : rv;
    else out[k] = igual(lv, b[k]) ? rv : lv;
    if (out[k] === undefined) delete out[k];
  }
  return out;
}
const escolher = (b, l, r, temBase) => !temBase ? l : (l !== b ? l : r);

function ordenar(pai, membros, b, l, r){
  const oL = l.filhos.get(pai) || [], oR = r.filhos.get(pai) || [], oB = b.filhos.get(pai) || [];
  const primLocal = b.vazio || !igual(oL, oB);           // a ordem que mudou em relação à base manda
  const prim = primLocal ? oL : oR, sec = primLocal ? oR : oL;
  const out = prim.filter(id => membros.has(id));
  sec.forEach((id, i) => {
    if (!membros.has(id) || out.includes(id)) return;
    let pos = 0;
    for (let j = i - 1; j >= 0; j--){ const k = out.indexOf(sec[j]); if (k >= 0){ pos = k + 1; break; } }
    out.splice(pos, 0, id);
  });
  for (const id of membros) if (!out.includes(id)) out.push(id);
  return out;
}

function mesclarMapa(base, local, remoto){
  const b = achatar(base), l = achatar(local), r = achatar(remoto);
  const temBase = !b.vazio;
  const final = new Map();
  const ids = new Set([...l.nos.keys(), ...r.nos.keys()]);
  for (const id of ids){
    const nb = b.nos.get(id), nl = l.nos.get(id), nr = r.nos.get(id);
    if (nl && nr){ final.set(id, { d: campos3(nb && nb.d, nl.d, nr.d), pai: escolher(nb && nb.pai, nl.pai, nr.pai, temBase && !!nb) }); continue; }
    const so = nl || nr;
    // só existe de um lado: é novo (fica) ou foi apagado do outro lado (some, a não ser que tenha sido alterado)
    if (!nb || !igual(so.d, nb.d) || so.pai !== nb.pai) final.set(id, { d: so.d, pai: so.pai });
  }
  // um tópico que ficou precisa dos seus "pais": se um lado apagou o ramo e o outro acrescentou algo dentro, o ramo volta
  let mudou = true;
  while (mudou){
    mudou = false;
    for (const [, n] of [...final]){
      if (n.pai === RAIZ || final.has(n.pai)) continue;
      const fonte = l.nos.get(n.pai) || r.nos.get(n.pai) || b.nos.get(n.pai);
      if (fonte){ final.set(n.pai, { d: fonte.d, pai: fonte.pai }); mudou = true; }
      else n.pai = RAIZ;
    }
  }
  // movimentos cruzados podem formar um ciclo: quem fecha o ciclo volta para o lugar do outro aparelho (ou vira árvore)
  for (const [id] of final){
    const vistos = new Set([id]); let p = final.get(id).pai;
    while (p !== RAIZ){
      if (vistos.has(p)){
        const n = final.get(id), alt = r.nos.get(id), alt2 = l.nos.get(id);
        const cand = [alt && alt.pai, alt2 && alt2.pai].find(x => x && x !== n.pai);
        n.pai = cand || RAIZ;
        if (n.pai !== RAIZ){ const v2 = new Set([id]); let q = n.pai, ok = true; while (q !== RAIZ){ if (v2.has(q)){ ok = false; break; } v2.add(q); q = final.get(q).pai; } if (!ok) n.pai = RAIZ; }
        break;
      }
      vistos.add(p); p = final.get(p).pai;
    }
  }
  // reconstrói a árvore
  const porPai = new Map();
  for (const [id, n] of final){ if (!porPai.has(n.pai)) porPai.set(n.pai, new Set()); porPai.get(n.pai).add(id); }
  const montar = (id) => {
    const n = final.get(id), o = Object.assign({}, n.d); delete o.__x; delete o.__y;
    o.children = ordenar(id, porPai.get(id) || new Set(), b, l, r).map(montar);
    return o;
  };
  const raizes = ordenar(RAIZ, porPai.get(RAIZ) || new Set(), b, l, r);
  const trees = raizes.map(id => { const d = final.get(id).d; return { root: montar(id), x: d.__x === undefined ? null : d.__x, y: d.__y === undefined ? null : d.__y }; });
  const lt = (local && local.title), rt = (remoto && remoto.title), bt = (base && base.title);
  return {
    version: 3,
    title: !temBase ? (lt || rt) : (lt !== bt ? lt : rt),
    trees,
    files: Object.assign({}, (remoto && remoto.files) || {}, (local && local.files) || {}),
  };
}

/* lista de mapas e documentos */
function mesclarWs(base, local, remoto){
  const B = base || { items: [] }, L = local || { items: [] }, R = remoto || { items: [] };
  const mortos = new Set([...(L.deletedIds || []), ...(R.deletedIds || [])]);
  const bPor = new Map((B.items || []).map(i => [i.id, i]));
  const lPor = new Map((L.items || []).map(i => [i.id, i]));
  const rPor = new Map((R.items || []).map(i => [i.id, i]));
  const ordem = [...lPor.keys(), ...[...rPor.keys()].filter(id => !lPor.has(id))];
  const items = [];
  for (const id of ordem){
    if (mortos.has(id)) continue;
    const il = lPor.get(id), ir = rPor.get(id), ib = bPor.get(id);
    if (il && ir){ items.push((ir.updated || 0) > (il.updated || 0) ? ir : il); continue; }
    const so = il || ir;
    if (ib && igual(so, ib)) continue;          // apagado do outro lado e não mexido aqui
    items.push(so);
  }
  return Object.assign({}, R, L, { items, deletedIds: [...mortos].slice(-500) });
}

/* flashcards: categoria a categoria (nome e texto). Se os dois aparelhos mudaram o texto da mesma
   categoria, fica o daqui e o outro vira uma cópia ao lado — nada se perde */
function mesclarFlash(base, local, remoto){
  const B = base || {}, L = local || {}, R = remoto || {};
  const por = (x) => new Map((x.decks || []).filter(d => d && typeof d.id === 'string').map(d => [d.id, d]));
  const mortos = new Set([...(L.deletedIds || []), ...(R.deletedIds || [])]);
  const b = por(B), l = por(L), r = por(R), decks = [];
  for (const id of [...l.keys(), ...[...r.keys()].filter(id => !l.has(id))]){
    if (mortos.has(id)) continue;
    const dl = l.get(id), dr = r.get(id), db = b.get(id);
    if (!dl || !dr){ decks.push(dl || dr); continue; }
    const m = Object.assign({}, dr, dl, { updated: Math.max(dl.updated || 0, dr.updated || 0) });
    if (db && dl.title === db.title) m.title = dr.title;
    if (dl.text === dr.text || (db && dr.text === db.text)) m.text = dl.text;
    else if (db && dl.text === db.text) m.text = dr.text;
    else {
      m.text = dl.text;
      const cid = (id + '-c' + (dr.updated || 0).toString(36)).slice(0, 80);
      decks.push(m);
      if (!l.has(cid) && !r.has(cid) && !mortos.has(cid)) decks.push(Object.assign({}, dr, { id: cid, title: (dr.title || 'Categoria') + ' (versão de outro aparelho)' }));
      continue;
    }
    decks.push(m);
  }
  return { version: 1, decks, deletedIds: [...mortos].slice(-500) };
}

/* escolhe o que gravar quando o arquivo mudou no repositório desde a última leitura */
function resolver(chave, base, local, remoto){
  if (remoto === undefined || remoto === null) return { valor: local };
  if (/^pdf:/.test(chave)) return { valor: local };               // PDFs nunca mudam (cada um tem seu id)
  if (igual(local, remoto) || igual(remoto, base)) return { valor: local };
  if (base !== undefined && base !== null && igual(local, base)) return { valor: remoto };
  if (chave === 'ws') return { valor: mesclarWs(base, local, remoto) };
  if (chave === 'flashcards') return { valor: mesclarFlash(base, local, remoto) };
  if (/^map:/.test(chave)) return { valor: mesclarMapa(base, local, remoto) };
  if (/^doc:/.test(chave)) return { valor: local, copiaDoRemoto: remoto };
  return { valor: local };
}

const api = { estavel, igual, mesclarMapa, mesclarWs, mesclarFlash, resolver };
if (typeof module !== 'undefined' && module.exports) module.exports = api;
else root.Mescla = api;
})(typeof self !== 'undefined' ? self : this);
