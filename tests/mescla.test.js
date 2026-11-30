'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const X = require('../js/mescla.js');

const no = (id, html, filhos, extra) => Object.assign({ id, html: html || id, note: '', color: 'slate', collapsed: false, attachments: [], links: [], children: filhos || [] }, extra || {});
const mapa = (raiz, extra) => Object.assign({ version: 3, title: 'Mapa', trees: [{ root: raiz, x: 0, y: 0 }], files: {} }, extra || {});
const clone = (v) => JSON.parse(JSON.stringify(v));
const ids = (n) => [n.id].concat(...n.children.map(ids));
const achar = (n, id) => n.id === id ? n : n.children.map(c => achar(c, id)).find(Boolean) || null;
const base = () => mapa(no('r', 'Raiz', [no('a', 'A', [no('a1', 'A1')]), no('b', 'B')]));

test('cada aparelho acrescenta um tópico diferente: os dois ficam', () => {
  const B = base(), L = clone(B), R = clone(B);
  achar(L.trees[0].root, 'a').children.push(no('novoL', 'do celular'));
  achar(R.trees[0].root, 'b').children.push(no('novoR', 'do computador'));
  const m = X.mesclarMapa(B, L, R);
  assert.deepEqual(achar(m.trees[0].root, 'a').children.map(c => c.id), ['a1', 'novoL']);
  assert.deepEqual(achar(m.trees[0].root, 'b').children.map(c => c.id), ['novoR']);
});

test('editar textos diferentes: as duas edições ficam; mesmo campo: vale a deste aparelho', () => {
  const B = base(), L = clone(B), R = clone(B);
  achar(L.trees[0].root, 'a').html = 'A editado aqui';
  achar(R.trees[0].root, 'b').html = 'B editado lá';
  achar(R.trees[0].root, 'b').note = 'nota de lá';
  achar(L.trees[0].root, 'b').color = 'blue';
  const m = X.mesclarMapa(B, L, R);
  const r = m.trees[0].root;
  assert.equal(achar(r, 'a').html, 'A editado aqui');
  assert.equal(achar(r, 'b').html, 'B editado lá');
  assert.equal(achar(r, 'b').note, 'nota de lá');
  assert.equal(achar(r, 'b').color, 'blue');
  const L2 = clone(B), R2 = clone(B);
  achar(L2.trees[0].root, 'a').html = 'meu'; achar(R2.trees[0].root, 'a').html = 'dele';
  assert.equal(achar(X.mesclarMapa(B, L2, R2).trees[0].root, 'a').html, 'meu');
});

test('apagar um tópico que o outro não mexeu: some; apagar o que o outro editou: fica', () => {
  const B = base(), L = clone(B), R = clone(B);
  achar(L.trees[0].root, 'r').children = [achar(L.trees[0].root, 'a')];      // L apaga b
  let m = X.mesclarMapa(B, L, R);
  assert.equal(achar(m.trees[0].root, 'b'), null);
  achar(R.trees[0].root, 'b').html = 'B mudou lá';
  m = X.mesclarMapa(B, L, R);
  assert.equal(achar(m.trees[0].root, 'b').html, 'B mudou lá');
});

test('apagar um ramo onde o outro acrescentou um filho: o ramo volta com o filho novo', () => {
  const B = base(), L = clone(B), R = clone(B);
  achar(L.trees[0].root, 'r').children = [achar(L.trees[0].root, 'b')];      // L apaga a (e a1)
  achar(R.trees[0].root, 'a1').children.push(no('neto', 'novo lá'));
  const m = X.mesclarMapa(B, L, R);
  const r = m.trees[0].root;
  assert.ok(achar(r, 'neto'));
  assert.ok(achar(r, 'a1') && achar(r, 'a'));
  assert.equal(new Set(ids(r)).size, ids(r).length);                         // sem duplicar
});

test('mover um tópico aqui e editar o texto lá: fica no novo lugar com o texto novo', () => {
  const B = base(), L = clone(B), R = clone(B);
  const a1 = achar(L.trees[0].root, 'a1'); achar(L.trees[0].root, 'a').children = []; achar(L.trees[0].root, 'b').children.push(a1);
  achar(R.trees[0].root, 'a1').html = 'A1 novo';
  const m = X.mesclarMapa(B, L, R);
  assert.deepEqual(achar(m.trees[0].root, 'b').children.map(c => c.id), ['a1']);
  assert.equal(achar(m.trees[0].root, 'a1').html, 'A1 novo');
  assert.deepEqual(achar(m.trees[0].root, 'a').children, []);
});

test('movimentos cruzados (cada um põe um dentro do outro) não criam ciclo nem perdem tópico', () => {
  const B = mapa(no('r', 'R', [no('x', 'X'), no('y', 'Y')])), L = clone(B), R = clone(B);
  { const r = L.trees[0].root, y = achar(r, 'y'); r.children = [achar(r, 'x')]; achar(r, 'x').children.push(y); }
  { const r = R.trees[0].root, x = achar(r, 'x'); r.children = [achar(r, 'y')]; achar(r, 'y').children.push(x); }
  const m = X.mesclarMapa(B, L, R);
  const todos = ids(m.trees[0].root);
  assert.deepEqual(todos.slice().sort(), ['r', 'x', 'y']);
});

test('árvores novas, título e anexos dos dois lados são mantidos', () => {
  const B = base(), L = clone(B), R = clone(B);
  L.trees.push({ root: no('t2', 'Árvore daqui'), x: 500, y: 0 });
  R.title = 'Título novo';
  R.files = { f1: { kind: 'file', name: 'a.pdf', size: 1, mime: '', dataUrl: 'data:,' } };
  achar(R.trees[0].root, 'b').attachments = ['f1'];
  const m = X.mesclarMapa(B, L, R);
  assert.deepEqual(m.trees.map(t => t.root.id), ['r', 't2']);
  assert.equal(m.title, 'Título novo');
  assert.ok(m.files.f1);
  assert.deepEqual(achar(m.trees[0].root, 'b').attachments, ['f1']);
});

test('sem versão base (primeiro envio): junta sem apagar nada', () => {
  const L = base(), R = base();
  achar(R.trees[0].root, 'b').children.push(no('soLa', 'só lá'));
  const m = X.mesclarMapa(null, L, R);
  assert.ok(achar(m.trees[0].root, 'soLa'));
  assert.ok(achar(m.trees[0].root, 'a1'));
});

test('lista de arquivos (ws): itens novos dos dois lados, exclusões respeitadas, mais recente vence', () => {
  const B = { version: 3, mode: 'map', items: [{ id: 'm1', type: 'map', title: 'Um', updated: 1 }, { id: 'm2', type: 'map', title: 'Dois', updated: 1 }], current: { map: 'm1' }, deletedIds: [] };
  const L = clone(B), R = clone(B);
  L.items.push({ id: 'm3', type: 'map', title: 'Três', updated: 5 });
  L.items[0].title = 'Um (renomeado aqui)'; L.items[0].updated = 9;
  R.items.push({ id: 'm4', type: 'map', title: 'Quatro', updated: 6 });
  R.items = R.items.filter(i => i.id !== 'm2'); R.deletedIds = ['m2'];
  R.mode = 'doc';
  const m = X.mesclarWs(B, L, R);
  assert.deepEqual(m.items.map(i => i.id).sort(), ['m1', 'm3', 'm4']);
  assert.equal(m.items.find(i => i.id === 'm1').title, 'Um (renomeado aqui)');
  assert.deepEqual(m.deletedIds, ['m2']);
  assert.equal(m.mode, 'map');          // preferência de tela é deste aparelho
});

test('resolver: se só um lado mudou, vale esse lado sem mesclar', () => {
  const B = base(), L = clone(B), R = clone(B);
  achar(R.trees[0].root, 'a').html = 'só lá';
  assert.equal(achar(X.resolver('map:x', B, L, R).valor.trees[0].root, 'a').html, 'só lá');
  achar(L.trees[0].root, 'b').html = 'só aqui'; const R2 = clone(B);
  assert.equal(achar(X.resolver('map:x', B, L, R2).valor.trees[0].root, 'b').html, 'só aqui');
  // documento editado nos dois: mantém o daqui e pede cópia do outro
  const r = X.resolver('doc:d', { pages: [1] }, { pages: [2] }, { pages: [3] });
  assert.deepEqual(r.valor, { pages: [2] });
  assert.deepEqual(r.copiaDoRemoto, { pages: [3] });
});
