/* =========================================================
   Flashcards — regras (sem tela): texto → cards, árvore de
   categorias/títulos e seleção do que estudar.

   Formato do texto de uma categoria:
     # Título
     ## Subtítulo              (quantos níveis quiser, até ######)
     P: pergunta (frente)      (pode ter várias linhas)
     R: resposta (verso)       (várias linhas, listas, **negrito**…)
     pergunta curta :: resposta curta      (card de uma linha)
   ========================================================= */
(function(root){
"use strict";

const RE_TITULO = /^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$/;
// "P:" e "R:" só valem no começo da linha: "- P: pressão" dentro de uma resposta continua sendo texto
const RE_P = /^\s{0,3}(?:\*\*)?(P|Q|Pergunta|Frente|PERGUNTA|FRENTE|pergunta|frente)(?:\s*\d+)?\s*(?:\*\*)?:(?!:)(?:\*\*)?\s*(.*)$/;
const RE_R = /^\s{0,3}(?:\*\*)?(R|A|Resposta|Verso|RESPOSTA|VERSO|resposta|verso)(?:\s*\d+)?\s*(?:\*\*)?:(?!:)(?:\*\*)?\s*(.*)$/;
const RE_LINHA = /^\s*(?:[-*•]\s+|\d+[.)]\s+)?(.+?)\s+::\s+(.+?)\s*$/;

const semMarcas = (s) => String(s).replace(/\*\*|__|~~|`/g, '').replace(/\s+/g, ' ').trim();
function aparar(linhas){
  const l = linhas.slice();
  while (l.length && !l[0].trim()) l.shift();
  while (l.length && !l[l.length - 1].trim()) l.pop();
  return l.join('\n');
}

function ler(texto){
  const linhas = String(texto || '').replace(/\r\n?/g, '\n').split('\n');
  const cards = [], avisos = [];
  let caminho = [], niveis = [], atual = null, anteriorVazia = true;
  const fechar = () => {
    if (!atual) return;
    const frente = aparar(atual.f), verso = aparar(atual.v);
    if (!frente && !verso){ atual = null; return; }
    if (!frente) avisos.push({ linha: atual.linha, msg: 'card sem pergunta' });
    else if (!verso) avisos.push({ linha: atual.linha, msg: 'card sem resposta (falta a linha "R:")' });
    cards.push({ frente, verso, caminho: atual.caminho, linha: atual.linha });
    atual = null;
  };
  linhas.forEach((ln, i) => {
    const vazia = !ln.trim();
    let m;
    if (/^\s*```/.test(ln)) return;                                   // resposta de IA colada com o bloco ```
    if ((m = RE_TITULO.exec(ln))){
      fechar();
      const n = m[1].length;
      while (niveis.length && niveis[niveis.length - 1] >= n){ niveis.pop(); caminho = caminho.slice(0, -1); }
      niveis.push(n); caminho = caminho.concat(semMarcas(m[2]));
    }
    else if (/^\s*(-{3,}|={3,}|\*{3,})\s*$/.test(ln)) fechar();
    else if ((m = RE_P.exec(ln))){ fechar(); atual = { f: [m[2]], v: [], lado: 'f', q: m[1] === 'Q', caminho, linha: i + 1 }; }
    else if (atual && atual.lado === 'f' && (m = RE_R.exec(ln)) && (m[1] !== 'A' || atual.q)){ atual.lado = 'v'; atual.v.push(m[2]); }
    else if ((!atual || (atual.lado === 'v' && anteriorVazia)) && (m = RE_LINHA.exec(ln))){
      fechar(); cards.push({ frente: m[1], verso: m[2], caminho, linha: i + 1 });
    }
    else if (atual) atual[atual.lado].push(ln);
    else if (!vazia) avisos.push({ linha: i + 1, msg: 'texto fora de um card (comece com "P:")' });
    anteriorVazia = vazia;
  });
  fechar();
  return { cards, avisos };
}

function hash(s){ let a = 5381, b = 52711; for (let i = 0; i < s.length; i++){ const c = s.charCodeAt(i); a = (a * 33) ^ c; b = (b * 31) ^ c; } return (a >>> 0).toString(36) + (b >>> 0).toString(36); }

/* todos os cards de todas as categorias, cada um com uma chave que não muda quando ele troca de lugar no texto */
function indice(decks){
  const out = [];
  for (const d of decks || []){
    const vistos = new Map();
    for (const c of ler(d.text).cards){
      const h = hash(semMarcas(c.frente).toLowerCase()), n = vistos.get(h) || 0; vistos.set(h, n + 1);
      out.push(Object.assign({ chave: d.id + '|' + h + (n ? '~' + n : ''), deck: d.id, tituloDeck: d.title || 'Sem título' }, c));
    }
  }
  return out;
}

/* árvore: categoria → título → subtítulo → cards (na ordem do texto) */
function arvore(decks, cards){
  const novo = (id, nome, tipo) => ({ id, nome, tipo, filhos: [], cards: [], chaves: [] });
  return (decks || []).map(d => {
    const raiz = novo(d.id, d.title || 'Sem título', 'deck');
    for (const c of cards){
      if (c.deck !== d.id) continue;
      let n = raiz; n.chaves.push(c.chave);
      for (const nome of c.caminho){
        const id = n.id + '/' + nome;
        let f = n.filhos.find(x => x.id === id);
        if (!f){ f = novo(id, nome, 'titulo'); n.filhos.push(f); }
        n = f; n.chaves.push(c.chave);
      }
      n.cards.push(c);
    }
    return raiz;
  });
}
function acharNo(raizes, id){ for (const n of raizes){ if (n.id === id) return n; const f = acharNo(n.filhos, id); if (f) return f; } return null; }

/* marcação de cada card. Card novo segue os vizinhos: entra marcado só se alguém do mesmo título
   (ou, na falta, do título de cima… até a categoria) está marcado; categoria nova entra marcada */
function atualizarMarcas(marcas, cards){
  const algum = new Map();
  const prefixos = (c) => { const p = [c.deck]; for (const t of c.caminho) p.push(p[p.length - 1] + '/' + t); return p; };
  for (const c of cards) if (c.chave in marcas) for (const p of prefixos(c)) algum.set(p, algum.get(p) || marcas[c.chave]);
  const out = {};
  for (const c of cards){
    if (c.chave in marcas){ out[c.chave] = marcas[c.chave]; continue; }
    const p = prefixos(c).reverse().find(x => algum.has(x));
    out[c.chave] = p === undefined ? true : algum.get(p);
  }
  return out;
}
function estadoDe(chaves, marcas){
  const n = chaves.filter(k => marcas[k]).length;
  return { n, total: chaves.length, estado: !n ? 'nao' : n === chaves.length ? 'sim' : 'parte' };
}
function embaralhar(lista, sorteio){
  const l = lista.slice(), r = sorteio || Math.random;
  for (let i = l.length - 1; i > 0; i--){ const j = Math.floor(r() * (i + 1)); [l[i], l[j]] = [l[j], l[i]]; }
  return l;
}

const api = { ler, indice, arvore, acharNo, atualizarMarcas, estadoDe, embaralhar, semMarcas };
if (typeof module !== 'undefined' && module.exports) module.exports = api;
else root.FlashCore = api;
})(typeof self !== 'undefined' ? self : this);
