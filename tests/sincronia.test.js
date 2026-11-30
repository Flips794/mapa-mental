'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { CriarSincronia } = require('../js/sincronia.js');
const Mescla = require('../js/mescla.js');

const clone = (v) => v === undefined ? undefined : JSON.parse(JSON.stringify(v));
/* GitHub falso: guarda {valor, sha}; recusa gravação com sha velho (como a API de verdade) */
function githubFalso(){
  let n = 0;
  const arq = new Map();
  return {
    arq, semRede: false, gravacoes: 0,
    async ler(k){ if (this.semRede) throw Object.assign(new Error('sem rede'), { rede: true }); const a = arq.get(k); return a ? { valor: clone(a.valor), sha: a.sha } : undefined; },
    async gravar(k, valor, sha){
      if (this.semRede) throw Object.assign(new Error('sem rede'), { rede: true });
      const a = arq.get(k);
      if ((a && a.sha !== sha) || (!a && sha)) return { conflito: true };
      const novo = 's' + (++n); arq.set(k, { valor: clone(valor), sha: novo }); this.gravacoes++;
      return { ok: true, sha: novo };
    },
    async apagar(k){ if (this.semRede) throw Object.assign(new Error('sem rede'), { rede: true }); arq.delete(k); return true; },
    // outro aparelho grava direto
    externo(k, valor){ const novo = 's' + (++n); arq.set(k, { valor: clone(valor), sha: novo }); },
  };
}
function localFalso(){ const m = new Map(); return { m, async get(k){ return clone(m.get(k)); }, async set(k, v){ m.set(k, clone(v)); return true; }, async del(k){ m.delete(k); } }; }
const criar = (gh, local, extra) => CriarSincronia(Object.assign({ remoto: gh, local, escopo: 'gh:teste', resolver: Mescla.resolver, atraso: 0, idAba: 'aba1' }, extra || {}));
const mapa = (filhos) => ({ version: 3, title: 'M', trees: [{ root: { id: 'r', html: 'R', children: filhos.map(id => ({ id, html: id, children: [] })) }, x: 0, y: 0 }], files: {} });
const filhos = (m) => m.trees[0].root.children.map(c => c.id);

test('com internet: grava no aparelho e sobe sozinho para o GitHub', async () => {
  const gh = githubFalso(), s = criar(gh, localFalso());
  await s.gravar('map:a', mapa(['x']));
  await s.enviar();
  assert.deepEqual(filhos(gh.arq.get('map:a').valor), ['x']);
  assert.equal(s.estado().pendentes, 0);
});

test('sem internet: abre com a cópia do aparelho, salva, e sobe quando a internet volta (mesmo depois de fechar a aba)', async () => {
  const gh = githubFalso(), local = localFalso();
  gh.externo('map:a', mapa(['x']));
  const s1 = criar(gh, local);
  assert.deepEqual(filhos(await s1.ler('map:a')), ['x']);      // com internet: guarda cópia
  gh.semRede = true;
  assert.deepEqual(filhos(await s1.ler('map:a')), ['x']);      // sem internet: usa a cópia
  await s1.gravar('map:a', mapa(['x', 'offline']));
  await s1.enviar();
  assert.equal(s1.estado().offline, true);
  assert.equal(s1.estado().pendentes, 1);
  assert.deepEqual(filhos(gh.arq.get('map:a').valor), ['x']);
  // aba fechada; abre de novo, ainda sem internet: a alteração está lá
  const s2 = criar(gh, local, { idAba: 'aba2' });
  assert.deepEqual(filhos(await s2.ler('map:a')), ['x', 'offline']);
  gh.semRede = false;
  await s2.enviar();
  assert.deepEqual(filhos(gh.arq.get('map:a').valor), ['x', 'offline']);
  assert.equal(s2.estado().pendentes, 0);
  assert.equal(s2.estado().offline, false);
});

test('outro aparelho alterou o mesmo mapa enquanto este estava sem internet: junta os dois', async () => {
  const gh = githubFalso(), local = localFalso();
  gh.externo('map:a', mapa(['x']));
  const mesclados = [];
  const s = criar(gh, local, { aoMesclar: (k, enviado, final) => mesclados.push([k, filhos(enviado), filhos(final)]) });
  await s.ler('map:a');
  gh.semRede = true;
  await s.gravar('map:a', mapa(['x', 'celular']));
  gh.semRede = false;
  gh.externo('map:a', mapa(['x', 'computador']));
  await s.enviar();
  assert.deepEqual(filhos(gh.arq.get('map:a').valor).sort(), ['celular', 'computador', 'x']);
  assert.deepEqual(filhos(await s.ler('map:a')).sort(), ['celular', 'computador', 'x']);
  assert.equal(mesclados.length, 1);                            // avisa o app para atualizar o que está na tela
});

test('alteração feita durante o envio não se perde e sobe depois', async () => {
  const gh = githubFalso(), local = localFalso();
  const orig = gh.gravar.bind(gh); let liberar, primeira = true; const portao = new Promise(r => { liberar = r; });
  gh.gravar = async (...a) => { if (primeira){ primeira = false; await portao; } return orig(...a); };
  const s = criar(gh, local);
  await s.gravar('map:a', mapa(['x']));
  const envio = s.enviar();
  await new Promise(r => setTimeout(r, 5));
  await s.gravar('map:a', mapa(['x', 'y']));
  liberar(); await envio; await s.enviar();
  assert.deepEqual(filhos(gh.arq.get('map:a').valor), ['x', 'y']);
  assert.equal(s.estado().pendentes, 0);
});

test('documento editado nos dois aparelhos: fica a versão daqui e a do outro vira cópia', async () => {
  const gh = githubFalso(), local = localFalso();
  gh.externo('doc:d', { title: 'Doc', pages: ['v1'] });
  const copias = [];
  const s = criar(gh, local, { aoCopiar: async (k, v) => copias.push([k, v.pages]) });
  await s.ler('doc:d');
  await s.gravar('doc:d', { title: 'Doc', pages: ['daqui'] });
  gh.externo('doc:d', { title: 'Doc', pages: ['de lá'] });
  await s.enviar();
  assert.deepEqual(gh.arq.get('doc:d').valor.pages, ['daqui']);
  assert.deepEqual(copias, [['doc:d', ['de lá']]]);
});

test('duas abas sem internet editando: a segunda junta com a pendência da primeira', async () => {
  const gh = githubFalso(), local = localFalso();
  gh.externo('map:a', mapa(['x']));
  const a = criar(gh, local, { idAba: 'A' }), b = criar(gh, local, { idAba: 'B' });
  await a.ler('map:a'); await b.ler('map:a');
  gh.semRede = true;
  await a.gravar('map:a', mapa(['x', 'daA']));
  await b.gravar('map:a', mapa(['x', 'daB']));
  gh.semRede = false;
  await b.enviar();
  assert.deepEqual(filhos(gh.arq.get('map:a').valor).sort(), ['daA', 'daB', 'x']);
});

test('sem internet e sem cópia no aparelho: avisa (não inventa dados vazios)', async () => {
  const gh = githubFalso(); gh.semRede = true;
  const s = criar(gh, localFalso());
  await assert.rejects(() => s.ler('ws'), (e) => e.rede === true);
});

test('excluir sem internet: some do aparelho e é apagado no GitHub quando conectar', async () => {
  const gh = githubFalso(), local = localFalso();
  gh.externo('map:a', mapa(['x']));
  const s = criar(gh, local);
  await s.ler('map:a');
  gh.semRede = true;
  await s.apagar('map:a');
  assert.equal(await s.ler('map:a'), undefined);
  gh.semRede = false;
  await s.enviar();
  assert.equal(gh.arq.has('map:a'), false);
});

test('ler com internet não apaga uma alteração ainda não enviada', async () => {
  const gh = githubFalso(), local = localFalso();
  gh.externo('map:a', mapa(['x']));
  const s = criar(gh, local, { atraso: 100000 });
  await s.ler('map:a');
  await s.gravar('map:a', mapa(['x', 'meu']));
  assert.deepEqual(filhos(await s.ler('map:a')), ['x', 'meu']);
});

test('estado avisa a tela: pendentes, sem internet, enviado', async () => {
  const gh = githubFalso(), estados = [];
  const s = criar(gh, localFalso(), { aoEstado: (e) => estados.push(Object.assign({}, e)) });
  gh.semRede = true;
  await s.gravar('map:a', mapa(['x'])); await s.enviar();
  assert.ok(estados.some(e => e.offline && e.pendentes === 1));
  gh.semRede = false; await s.enviar();
  assert.deepEqual([estados[estados.length - 1].offline, estados[estados.length - 1].pendentes], [false, 0]);
});

test('atualizado: diz se a cópia do aparelho já está em dia (para baixar só o que mudou)', async () => {
  const gh = githubFalso(), s = criar(gh, localFalso());
  gh.externo('map:a', mapa(['x']));
  assert.equal(await s.atualizado('map:a', Date.now()), false);    // nunca baixado
  const antes = Date.now() - 1000;
  await s.ler('map:a');
  assert.equal(await s.atualizado('map:a', antes), true);
  assert.equal(await s.atualizado('map:a', Date.now() + 60000), false);   // mudou depois de baixar
  assert.equal(await s.atualizado('map:a'), true);                  // sem data (PDF): basta ter cópia
});

test('digitando sem parar: espera uma pausa e envia uma vez só (com limite máximo de espera)', async () => {
  const gh = githubFalso(), s = criar(gh, localFalso(), { atraso: 60, maxEspera: 400 });
  for (let i = 0; i < 5; i++){ await s.gravar('map:a', mapa(['x' + i])); await new Promise(r => setTimeout(r, 20)); }
  assert.equal(gh.gravacoes, 0);                         // ainda digitando: nada enviado
  await new Promise(r => setTimeout(r, 150));
  assert.equal(gh.gravacoes, 1);                         // parou: um envio, com a versão final
  assert.deepEqual(filhos(gh.arq.get('map:a').valor), ['x4']);
  // digitação que nunca para: o limite máximo garante o envio
  const gh2 = githubFalso(), s2 = criar(gh2, localFalso(), { atraso: 60, maxEspera: 150 });
  for (let i = 0; i < 12; i++){ await s2.gravar('map:a', mapa(['y' + i])); await new Promise(r => setTimeout(r, 25)); }
  assert.ok(gh2.gravacoes >= 1);
});

test('shaEmCache: versão do repositório guardada no aparelho (para baixar só o que mudou)', async () => {
  const gh = githubFalso(), s = criar(gh, localFalso());
  gh.externo('map:a', mapa(['x']));
  assert.equal(await s.shaEmCache('map:a'), null);
  await s.ler('map:a');
  assert.equal(await s.shaEmCache('map:a'), gh.arq.get('map:a').sha);
  await s.gravar('map:a', mapa(['x', 'y']));
  assert.equal(await s.shaEmCache('map:a'), null);       // alteração ainda não enviada
  await s.enviar();
  assert.equal(await s.shaEmCache('map:a'), gh.arq.get('map:a').sha);
});
