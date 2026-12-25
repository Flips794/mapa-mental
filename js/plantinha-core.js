/* =========================================================
   Plantinha — regras de crescimento (porte do motor.py).
   A planta cresce com as atividades CONCLUÍDAS registradas em
   Estudos (sessões e simulados) e com as metas concluídas.
   Sem tela e sem gravação: só cálculo (testável no Node).
   ========================================================= */
(function(root){
"use strict";

const ESTAGIOS = [
  [0,   'Semente',         'Uma sementinha esperando o primeiro estudo.'],
  [2,   'Germinando',      'A casca rachou! Algo está nascendo.'],
  [6,   'Broto',           'O primeiro broto saiu da terra.'],
  [14,  'Muda',            'Uma muda frágil, precisa de constância.'],
  [26,  'Plantinha',       'Folhas novas a cada semana de foco.'],
  [42,  'Arbusto',         'O caule ficou lenhoso. Raízes firmes!'],
  [62,  'Arvoreta',        'Já dá para chamar de árvore pequena.'],
  [88,  'Árvore jovem',    'Copa crescendo, galhos se abrindo.'],
  [120, 'Árvore',          'Uma árvore de verdade. Começam as flores.'],
  [150, 'Árvore frondosa', 'Copa cheia e florida. Disciplina de aprovado!'],
];
const G_MAX = 160;
const LIMIAR_DIA = 0.35, GANHO_MAX = 1.0, EXP_GANHO = 1.6, SAUDE_INICIAL = 80;

const CONFIG_PADRAO = Object.freeze({
  metas_numericas: false,   // false = modo livre: cresce pelas atividades e matérias do dia
  ref_atividades: 4,
  ref_categorias: 3,
  meta_minutos: 180,
  meta_questoes: 30,
  meta_revisoes: 2,
  dias_folga: [],           // 0 = segunda … 6 = domingo (como na Plantinha original)
  animacao: true,
  lembrete_ativo: true,
  hora_lembrete: 20,
  inicio: null,
});

/* cores e ícones das matérias e atividades (vieram da Plantinha) */
const CATEGORIAS_PADRAO = [
  ['Química Geral', 'Matéria', '#4f8cff', '🧪'], ['Química Orgânica', 'Matéria', '#8e6cf0', '🧬'],
  ['Química Analítica', 'Matéria', '#14b8a6', '⚗️'], ['Físico-Química', 'Matéria', '#ff8a3d', '🌡️'],
  ['Química Inorgânica', 'Matéria', '#38bdf8', '💎'], ['Toxicologia', 'Matéria', '#e2557a', '☣️'],
  ['Criminalística', 'Matéria', '#6366f1', '🔍'], ['Língua Portuguesa', 'Matéria', '#f2a516', '📖'],
  ['Raciocínio Lógico', 'Matéria', '#ec4899', '🧩'], ['Informática', 'Matéria', '#0ea5e9', '💻'],
  ['Direito Constitucional', 'Matéria', '#a855f7', '⚖️'], ['Direito Administrativo', 'Matéria', '#7c83ff', '🏛️'],
  ['Direito Penal', 'Matéria', '#ef4444', '🔒'], ['Direito Processual Penal', 'Matéria', '#fb7f5c', '📜'],
  ['Legislação Especial', 'Matéria', '#b7794a', '📑'],
  ['Simulado', 'Atividade', '#f43f5e', '📝'], ['Videoaula', 'Atividade', '#3b82f6', '🎥'],
  ['Resumo / Mapa mental', 'Atividade', '#10b981', '🗺️'], ['Flashcards', 'Atividade', '#f59e0b', '🃏'],
  ['Leitura de lei seca', 'Atividade', '#5b7cfa', '📘'], ['Discursiva / Redação', 'Atividade', '#c084fc', '✍️'],
  ['Planejamento / Edital', 'Atividade', '#64748b', '🗂️'],
].map(([nome, grupo, cor, icone]) => ({ id: slug(nome), nome, grupo, cor, icone }));

/* o que a Plantinha original tinha guardado (dados/estudos.json, 25/12/2026) */
const MIGRACAO_PLANTINHA = Object.freeze({ inicio: '2026-12-23', ultimo_visto: { g: 0, saude: 48 } });

const FRASES = {
  otimo: ['Raízes fortes! A constância está te levando longe.', 'Hoje a plantinha agradece: meta batida.', 'É assim que se constrói uma aprovação: um dia de cada vez.'],
  bom: ['Bom ritmo! Mais um pouco e a meta de hoje fecha.', 'Cada questão é uma gota d\'água para a sua árvore.', 'Você já começou, agora é só regar mais um pouco.'],
  sede: ['A plantinha está com sede... que tal 25 minutos de estudo?', 'Nenhum registro hoje ainda. Bora começar pelo mais fácil?', 'Um bloco de questões já muda o dia dela.'],
  mal: ['Ela está secando. Volte hoje e ela começa a se recuperar.', 'Recomeçar também é disciplina. Uma revisão curta já ajuda.', 'As folhas caíram, mas as raízes ainda estão aí. Volta!'],
};

/* ---------- utilidades ---------- */
function slug(t){ return String(t).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 30); }
const pad = (n) => String(n).padStart(2, '0');
function fmt(d){ return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
function parse(s){ const [a, m, d] = String(s).split('-').map(Number); return new Date(a, m - 1, d); }
function hoje(){ return fmt(new Date()); }
function addDias(s, n){ const d = parse(s); d.setDate(d.getDate() + n); return fmt(d); }
const diaSemana = (s) => (parse(s).getDay() + 6) % 7;   // 0 = segunda, como no Python
const clamp = (x, a, b) => x < a ? a : x > b ? b : x;

function estagioDe(g){ let idx = 0; ESTAGIOS.forEach(([lim], i) => { if (g >= lim) idx = i; }); return idx; }
function nomeSaude(s){
  if (s >= 75) return ['Saudável', '💚'];
  if (s >= 50) return ['Com sede', '💧'];
  if (s >= 25) return ['Murchando', '🍂'];
  if (s > 5) return ['Secando', '🥀'];
  return ['Seca', '🪵'];
}
function config(salvo){ const c = Object.assign({}, CONFIG_PADRAO, salvo || {}); c.dias_folga = Array.isArray(c.dias_folga) ? c.dias_folga : []; return c; }

/* categoria de cada matéria: pelo nome (sem acento), para pegar a cor da Plantinha */
function categoriaDaMateria(nome, categorias){
  const s = slug(nome || '');
  const lista = categorias && categorias.length ? categorias : CATEGORIAS_PADRAO;
  return lista.find(c => c.id === s) || lista.find(c => s && (s.includes(c.id) || c.id.includes(s))) || null;
}

/* ---------- resumo de cada dia a partir dos registros de Estudos ----------
   fonte = { sessoes: [], simulados: [], metas: [], itemDe: (id) => item } */
function resumirDias(fonte){
  const dias = new Map();
  const dia = (d) => { if (!dias.has(d)) dias.set(d, { itens: 0, minutos: 0, questoes: 0, acertos: 0, revisoes: 0, metas: 0, cats: new Set(), lista: [] }); return dias.get(d); };
  for (const s of fonte.sessoes || []){
    if (!s || !s.data || s.excluida) continue;
    const r = dia(s.data);
    const it = fonte.itemDe ? fonte.itemDe(s.itemId) : null;
    const materia = (it && it.materia) || s.materia || (it && it.texto) || 'Outros';
    r.itens++; r.minutos += s.minutos || 0;
    if (s.questoes){ r.questoes += s.questoes.feitas || 0; r.acertos += s.questoes.acertos || 0; }
    if (s.tipo === 'revisao') r.revisoes++;
    r.cats.add('m:' + slug(materia));
    r.lista.push({ tipo: 'sessao', materia, registro: s });
  }
  for (const s of fonte.simulados || []){
    if (!s || !s.data || s.excluida) continue;
    const r = dia(s.data);
    r.itens++; r.minutos += s.minutos || 0; r.questoes += s.questoes || 0; r.acertos += s.acertos || 0;
    r.cats.add('simulado');
    r.lista.push({ tipo: 'simulado', materia: 'Simulado', registro: s });
  }
  for (const m of fonte.metas || []) if (m && m.concluida_em && !m.excluida) dia(m.concluida_em).metas++;
  for (const r of dias.values()) r.categorias = r.cats.size;
  return dias;
}
const VAZIO = Object.freeze({ itens: 0, minutos: 0, questoes: 0, acertos: 0, revisoes: 0, metas: 0, categorias: 0 });

function componentes(r, cfg){
  const c = config(cfg);
  const itens = c.metas_numericas
    ? [['minutos', r.minutos, c.meta_minutos, 0.45], ['questoes', r.questoes, c.meta_questoes, 0.35], ['revisoes', r.revisoes, c.meta_revisoes, 0.20]]
    : [['atividades', r.itens, Math.max(1, parseInt(c.ref_atividades, 10) || 4), 0.6], ['categorias', r.categorias, Math.max(1, parseInt(c.ref_categorias, 10) || 3), 0.4]];
  return itens.filter(([, , meta]) => meta > 0).map(([nome, valor, meta, peso]) => ({ nome, valor, meta, peso, frac: Math.min(valor / meta, 1.25) }));
}
function pontuacao(r, cfg){
  const comps = componentes(r, cfg);
  let base = 0;
  if (comps.length){ const tot = comps.reduce((t, x) => t + x.peso, 0); base = comps.reduce((t, x) => t + x.peso * x.frac, 0) / tot; }
  return Math.min(1.25, base + 0.25 * (r.metas || 0));
}
function ganho(score, saude){ return score <= 0 ? 0 : GANHO_MAX * Math.pow(score, EXP_GANHO) * (0.5 + 0.5 * saude / 100); }

function frase(score, saude, hojeStr){
  const grupo = score >= 1 ? 'otimo' : score > 0 ? 'bom' : saude >= 40 ? 'sede' : 'mal';
  let h = 0; const k = hojeStr + ':' + Math.floor(score * 10);
  for (let i = 0; i < k.length; i++) h = (h * 31 + k.charCodeAt(i)) >>> 0;
  return FRASES[grupo][h % FRASES[grupo].length];
}

/* dia em que a planta começou: o mais antigo entre o início guardado e a primeira atividade */
function inicioDe(dias, cfg, hojeStr){
  let ini = cfg && cfg.inicio ? cfg.inicio : null;
  for (const d of dias.keys()) if (!ini || d < ini) ini = d;
  return ini && ini <= hojeStr ? ini : hojeStr;
}

/* simula do início até hoje (mesmas regras do motor.py) */
function simular(dias, cfgSalvo, hojeStr){
  const cfg = config(cfgSalvo);
  const h = hojeStr || hoje();
  const folga = new Set(cfg.dias_folga);
  let d = inicioDe(dias, cfg, h);
  let g = 0, s = SAUDE_INICIAL, seq = 0, melhor = 0, fracos = 0;
  const porDia = {};
  let guarda = 0;
  while (d < h && guarda++ < 20000){
    const r = dias.get(d) || VAZIO;
    const sc = pontuacao(r, cfg);
    if (folga.has(diaSemana(d)) && sc < LIMIAR_DIA){
      porDia[d] = { score: sc, status: 'folga' };
    } else if (sc >= LIMIAR_DIA){
      fracos = 0; g += ganho(sc, s); s = Math.min(100, s + 22 * sc); seq++; melhor = Math.max(melhor, seq);
      porDia[d] = { score: sc, status: sc >= 1 ? 'bom' : 'parcial' };
    } else {
      fracos++;
      const fator = 1 - sc / LIMIAR_DIA;
      const perda = Math.min(1.2 + 0.6 * (fracos - 1), 4.0) * fator;
      g = g + ganho(sc, s) - perda;
      s -= Math.min(12 + 8 * (fracos - 1), 40) * fator;
      seq = 0;
      porDia[d] = { score: sc, status: sc > 0 ? 'fraco' : 'vazio' };
    }
    g = clamp(g, 0, G_MAX); s = clamp(s, 0, 100);
    d = addDias(d, 1);
  }
  // hoje conta o ganho em tempo real, sem decaimento
  const rHoje = dias.get(h) || VAZIO;
  const scHoje = pontuacao(rHoje, cfg);
  const gOntem = g, sOntem = s;
  const ganhoHoje = ganho(scHoje, s);
  g = Math.min(G_MAX, g + ganhoHoje);
  if (scHoje >= LIMIAR_DIA){ s = Math.min(100, s + 22 * scHoje); seq++; melhor = Math.max(melhor, seq); }
  porDia[h] = { score: scHoje, status: 'hoje' };

  const idx = estagioDe(g);
  const limAtual = ESTAGIOS[idx][0];
  let prog, falta, proxNome;
  if (idx + 1 < ESTAGIOS.length){ const lp = ESTAGIOS[idx + 1][0]; prog = (g - limAtual) / (lp - limAtual); falta = lp - g; proxNome = ESTAGIOS[idx + 1][1]; }
  else { prog = (g - limAtual) / (G_MAX - limAtual); falta = 0; proxNome = null; }
  return {
    g, saude: s, gOntem, saudeOntem: sOntem,
    estagio: idx, estagioNome: ESTAGIOS[idx][1], estagioDesc: ESTAGIOS[idx][2],
    proxNome, progressoEstagio: clamp(prog, 0, 1), falta: Math.max(0, falta),
    diasParaProx: falta > 0 ? falta / ganho(1, 100) : 0,
    sequencia: seq, melhorSequencia: melhor, diasFracos: fracos,
    hoje: rHoje, scoreHoje: scHoje, ganhoHoje, componentesHoje: componentes(rHoje, cfg),
    porDia, inicio: inicioDe(dias, cfg, h), frase: frase(scHoje, s, h),
  };
}

/* totais e últimos 30 dias (aba Evolução) */
function estatisticas(dias, cfg, hojeStr){
  const h = hojeStr || hoje();
  const tot = { minutos: 0, questoes: 0, acertos: 0, revisoes: 0, itens: 0, dias: 0 };
  for (const r of dias.values()){ if (r.itens) tot.dias++; tot.itens += r.itens; tot.minutos += r.minutos; tot.questoes += r.questoes; tot.acertos += r.acertos; tot.revisoes += r.revisoes; }
  const ultimos = [];
  for (let i = 29; i >= 0; i--){ const d = addDias(h, -i); ultimos.push([d, pontuacao(dias.get(d) || VAZIO, cfg)]); }
  const media7 = ultimos.slice(-7).reduce((t, [, s]) => t + s, 0) / 7;
  return { total: tot, ultimos, media7 };
}

/* metas que começam, vencem ou foram concluídas no dia */
function metasDoDia(metas, d){
  const out = [];
  for (const m of metas || []){
    if (!m || m.excluida) continue;
    const marcas = [];
    if (m.inicio === d) marcas.push('inicio');
    if (m.prazo === d) marcas.push('prazo');
    if (m.concluida_em === d) marcas.push('concluida');
    if (marcas.length) out.push({ meta: m, marcas });
  }
  return out;
}

const API = { ESTAGIOS, G_MAX, LIMIAR_DIA, SAUDE_INICIAL, CONFIG_PADRAO, CATEGORIAS_PADRAO, MIGRACAO_PLANTINHA,
  slug, hoje, addDias, diaSemana, estagioDe, nomeSaude, config, categoriaDaMateria,
  resumirDias, componentes, pontuacao, ganho, simular, estatisticas, metasDoDia, inicioDe };
if (typeof module !== 'undefined' && module.exports) module.exports = API;
root.EstPlanta = API;
})(typeof window !== 'undefined' ? window : globalThis);
