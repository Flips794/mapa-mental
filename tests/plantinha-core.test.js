const test = require('node:test');
const assert = require('node:assert');
const P = require('../js/plantinha-core.js');

const H = '2026-12-25';
function cenario(){
  const sessoes = [];
  const itens = { a: { materia: 'Química Geral' }, b: { materia: 'Direito Penal' }, c: { materia: 'Informática' } };
  const add = (data, n, cats) => { for (let i = 0; i < n; i++) sessoes.push({ id: data + i, data, itemId: cats[i % cats.length], tipo: 'estudo', minutos: 30 }); };
  for (let i = 1; i <= 10; i++) add('2026-12-' + String(i).padStart(2, '0'), 4, ['a', 'b', 'c']);
  for (let i = 15; i <= 20; i++) add('2026-12-' + i, 2, ['a']);
  add(H, 1, ['a']);
  return P.resumirDias({ sessoes, simulados: [], metas: [], itemDe: (id) => itens[id] });
}

test('sem estudos desde o início guardado, a saúde cai como na Plantinha original', () => {
  const r = P.simular(new Map(), { inicio: '2026-12-23' }, H);
  assert.strictEqual(r.g, 0);
  assert.ok(Math.abs(r.saude - 48) < 1e-9, 'saúde ' + r.saude);
});

test('mesmo resultado do motor.py num cenário com dias bons, parados e parciais', () => {
  const r = P.simular(cenario(), { inicio: '2026-12-01' }, H);
  // valores calculados pelo motor.py original com o mesmo cenário
  const esperado = require('./plantinha-esperado.json');
  assert.ok(Math.abs(r.g - esperado.g) < 1e-9, 'g ' + r.g + ' vs ' + esperado.g);
  assert.ok(Math.abs(r.saude - esperado.saude) < 1e-9, 'saúde ' + r.saude + ' vs ' + esperado.saude);
  assert.strictEqual(r.sequencia, esperado.seq);
  assert.strictEqual(r.melhorSequencia, esperado.melhor);
  assert.ok(Math.abs(r.scoreHoje - esperado.score) < 1e-9);
  assert.strictEqual(r.estagioNome, esperado.est);
});

test('simulados contam como atividade e meta concluída dá bônus', () => {
  const dias = P.resumirDias({ sessoes: [], simulados: [{ data: H, questoes: 50, acertos: 30, minutos: 180 }], metas: [{ titulo: 'x', concluida_em: H }] });
  const r = dias.get(H);
  assert.strictEqual(r.itens, 1); assert.strictEqual(r.categorias, 1); assert.strictEqual(r.metas, 1);
  assert.ok(P.pontuacao(r, {}) > P.pontuacao(Object.assign({}, r, { metas: 0 }), {}));
});

test('dia de folga não faz a planta murchar', () => {
  // 2026-12-27 é domingo (6)
  const a = P.simular(new Map(), { inicio: '2026-12-27' }, '2026-12-28');
  const b = P.simular(new Map(), { inicio: '2026-12-27', dias_folga: [6] }, '2026-12-28');
  assert.ok(b.saude > a.saude);
  assert.strictEqual(b.porDia['2026-12-27'].status, 'folga');
});

test('cor da matéria vem da categoria da Plantinha pelo nome', () => {
  assert.strictEqual(P.categoriaDaMateria('Química Orgânica').cor, '#8e6cf0');
  assert.strictEqual(P.categoriaDaMateria('quimica organica').icone, '🧬');
  assert.strictEqual(P.categoriaDaMateria('Assunto desconhecido'), null);
});
