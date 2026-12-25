'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const F = require('../js/flash-core.js');
const M = require('../js/mescla.js');

const TXT = `# Orgânica
## Funções
P: O que é um álcool?
R: Composto com **-OH** em carbono saturado.
- primário
- P: pressão continua sendo texto

ainda a resposta

Fórmula do metanol :: CH3OH
## Isomeria
P: Pergunta
em duas linhas
R: ok
# Inorgânica
P: E o pH?
R: -log[H+]
R: constante dos gases`;

test('texto vira cards com frente, verso e caminho', () => {
  const { cards, avisos } = F.ler(TXT);
  assert.equal(cards.length, 4); assert.equal(avisos.length, 0);
  assert.deepEqual(cards.map(c => c.caminho.join('>')), ['Orgânica>Funções', 'Orgânica>Funções', 'Orgânica>Isomeria', 'Inorgânica']);
  assert.match(cards[0].verso, /- P: pressão continua sendo texto\n\nainda a resposta$/);
  assert.equal(cards[1].verso, 'CH3OH');
  assert.equal(cards[2].frente, 'Pergunta\nem duas linhas');
  assert.equal(cards[3].verso, '-log[H+]\nR: constante dos gases');
});
test('aceita Pergunta/Resposta, Q/A, bloco ``` e Windows (CRLF)', () => {
  const { cards } = F.ler('```markdown\r\n**Pergunta 1:** a\r\n**Resposta:** b\r\nQ: c\r\nA: d\r\n```');
  assert.deepEqual(cards.map(c => [c.frente, c.verso]), [['a', 'b'], ['c', 'd']]);
});
test('card de uma linha que começa com a palavra "pergunta" ou "P" não é confundido com "P:"', () => {
  assert.deepEqual(F.ler('pergunta 1 :: resposta 1\nP :: fósforo\nR :: constante').cards.map(c => [c.frente, c.verso]), [['pergunta 1', 'resposta 1'], ['P', 'fósforo'], ['R', 'constante']]);
});
test('avisa card sem resposta e texto solto, sem perder o card', () => {
  const r = F.ler('solto\nP: a\n\nP: b\nR: c');
  assert.equal(r.cards.length, 2);
  assert.deepEqual(r.avisos.map(a => a.linha), [1, 2]);
});
test('árvore conta os cards e as chaves são únicas mesmo com perguntas repetidas', () => {
  const decks = [{ id: 'a', title: 'Química', text: TXT + '\nP: E o pH?\nR: outra' }];
  const cs = F.indice(decks), t = F.arvore(decks, cs);
  assert.equal(new Set(cs.map(c => c.chave)).size, 5);
  assert.equal(t[0].chaves.length, 5); assert.equal(F.acharNo(t, 'a/Orgânica').chaves.length, 3);
});
test('card novo segue a seleção dos vizinhos; categoria nova entra marcada', () => {
  const d1 = [{ id: 'a', title: 'A', text: '# X\na :: 1\n# Y\nb :: 2' }];
  const m = F.atualizarMarcas({}, F.indice(d1)), ks = Object.keys(m); m[ks[0]] = false;
  const d2 = [{ id: 'a', title: 'A', text: '# X\na :: 1\nnovo x :: 1\n# Y\nb :: 2\nnovo y :: 2' }, { id: 'b', title: 'B', text: 'z :: 9' }];
  assert.deepEqual(Object.values(F.atualizarMarcas(m, F.indice(d2))), [false, false, true, true, true]);
});
test('embaralhar mantém todos os cards', () => {
  assert.deepEqual(F.embaralhar([1, 2, 3, 4, 5]).sort(), [1, 2, 3, 4, 5]);
});
const D = (id, text, u, title) => ({ id, title: title || id, text, updated: u || 1 });
test('mescla: cada aparelho muda uma categoria, e os dois criam outras', () => {
  const base = { decks: [D('a', '1'), D('b', '1')] };
  const r = M.resolver('flashcards', base, { decks: [D('a', '2'), D('b', '1'), D('c', 'x')] }, { decks: [D('a', '1'), D('b', '3', 2), D('d', 'y')] }).valor;
  assert.deepEqual(r.decks.map(d => d.id + d.text), ['a2', 'b3', 'cx', 'dy']);
});
test('mescla: mesma categoria alterada nos dois vira cópia; excluída não volta', () => {
  const base = { decks: [D('a', '1'), D('b', '1')] };
  const r = M.mesclarFlash(base, { decks: [D('a', 'meu')], deletedIds: ['b'] }, { decks: [D('a', 'outro', 5), D('b', '1')] });
  assert.deepEqual(r.decks.map(d => d.text), ['meu', 'outro']);
  assert.match(r.decks[1].title, /outro aparelho/);
});
