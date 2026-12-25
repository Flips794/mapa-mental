/* =========================================================
   Plantinha — estações (Cerrado goiano) e clima aleatório
   (porte do clima.py, de Cairo para Canvas 2D).
   ========================================================= */
(function(root){
"use strict";
const D = root.PlantaDesenho || (typeof require !== 'undefined' ? require('./plantinha-desenho.js') : null);
const { W, H, BASE_X, BASE_Y, mix, rgb, clamp, arco, preencher, tracar, radial, linear, Aleatorio, alturaPlanta } = D;
const PI = Math.PI;

const ESTACOES = { verao: ['Verão chuvoso', '☀️'], outono: ['Outono', '🍂'], inverno: ['Inverno seco', '🌾'], primavera: ['Primavera', '🌸'] };
const CLIMAS = { sol: ['Ensolarado', '☀️'], nublado: ['Nublado', '☁️'], garoa: ['Garoa', '🌦️'], chuva: ['Chuva', '🌧️'], tempestade: ['Tempestade', '⛈️'], vento: ['Ventania', '🌬️'] };
const PROB = {
  verao:     { sol: .24, nublado: .20, garoa: .10, chuva: .28, tempestade: .14, vento: .04 },
  outono:    { sol: .40, nublado: .24, garoa: .08, chuva: .12, tempestade: .03, vento: .13 },
  inverno:   { sol: .58, nublado: .14, garoa: .04, chuva: .02, tempestade: .00, vento: .22 },
  primavera: { sol: .34, nublado: .20, garoa: .08, chuva: .20, tempestade: .09, vento: .09 },
};
const ALVOS = { sol: [0.15, 0, 0.10, 0, 1], nublado: [0.85, 0, 0.25, 0.18, 0.25], garoa: [0.75, 0.30, 0.15, 0.22, 0.10], chuva: [0.95, 0.75, 0.35, 0.42, 0], tempestade: [1, 1, 0.85, 0.75, 0], vento: [0.35, 0, 1, 0.05, 0.70] };
const CHAVES = ['nuvem', 'chuva', 'vento', 'escuro', 'sol'];
const agoraS = () => Date.now() / 1000;
const alvoDe = (tipo) => Object.fromEntries(CHAVES.map((c, i) => [c, ALVOS[tipo][i]]));

function estacao(d){
  d = d || new Date(); const m = d.getMonth() + 1, dia = d.getDate();
  const md = m * 100 + dia;
  if (md >= 1221 || md < 320) return 'verao';
  if (md < 621) return 'outono';
  if (md < 923) return 'inverno';
  return 'primavera';
}
function epocaIpe(d){ d = d || new Date(); const m = d.getMonth() + 1, dia = d.getDate(); return (m === 7 && dia >= 20) || m === 8 || (m === 9 && dia <= 22); }
function periodo(d){
  d = d || new Date(); const h = d.getHours() + d.getMinutes() / 60;
  if (h >= 5.3 && h < 6.6) return 'amanhecer';
  if (h >= 6.6 && h < 17.6) return 'dia';
  if (h >= 17.6 && h < 18.9) return 'entardecer';
  return 'noite';
}
function borda(x, y, m = 34){ const f = Math.min(Math.min(x, W - x) / m, Math.min(y, H - y) / m); return f <= 0 ? 0 : f >= 1 ? 1 : f; }
function ceu(per, escuro){
  let topo, base;
  if (per === 'noite'){ topo = [0.05, 0.07, 0.20]; base = [0.16, 0.18, 0.38]; }
  else if (per === 'entardecer'){ topo = [0.96, 0.55, 0.38]; base = [1.0, 0.84, 0.60]; }
  else if (per === 'amanhecer'){ topo = [0.97, 0.72, 0.62]; base = [0.90, 0.90, 0.98]; }
  else { topo = [0.50, 0.76, 0.98]; base = [0.86, 0.94, 1.0]; }
  const cinzaT = per !== 'noite' ? [0.30, 0.33, 0.42] : [0.07, 0.08, 0.14];
  const cinzaB = per !== 'noite' ? [0.55, 0.59, 0.66] : [0.16, 0.17, 0.24];
  return [mix(topo, cinzaT, escuro), mix(base, cinzaB, escuro)];
}

function Clima(){
  const c = this;
  c.rng = Aleatorio(null);
  c.t = 0; c.est = estacao(); c.ipe = epocaIpe(); c.per = periodo(); c.relogio = 0;
  c.tipo = c.sortear();
  c.cur = alvoDe(c.tipo);
  c.prox = agoraS() + c.rng.uniform(15 * 60, 45 * 60);
  c.dirVento = c.rng.choice([-1, 1]);
  c.arco = 0; c.arcoAte = 0; c.raio = null; c.flash = 0; c.proxRaio = c.rng.uniform(3, 9);
  c.gotas = []; c.respingos = []; c.folhas = []; c.brilhos = []; c.poeira = []; c.riscos = []; c.petalas = [];
  const r = Aleatorio(42);
  c.nuvens = []; for (let i = 0; i < 6; i++) c.nuvens.push([r.uniform(60, W - 60), r.uniform(30, 105), r.uniform(1.2, 1.9), r.uniform(4, 9), i]);
  c.estrelas = []; for (let i = 0; i < 46; i++) c.estrelas.push([r.uniform(30, W - 30), r.uniform(14, 260), r.uniform(0.7, 1.8), r.uniform(0, 6.3)]);
  c.vagalumes = []; for (let i = 0; i < 10; i++) c.vagalumes.push([r.uniform(W * 0.15, W * 0.85), r.uniform(200, 420), r.uniform(0, 6.3), r.uniform(0.5, 1.2)]);
  c.corFlor = [0.98, 0.64, 0.82]; c.fracFlor = 0;
  c.borboletas = [[0.98, 0.62, 0.20], [0.55, 0.75, 1.0]].map(cor => [r.uniform(0, 6.3), r.uniform(0.25, 0.45), cor]);
  c.topoPlanta = 400; c.centroCopa = [200, 400]; c.raioCopa = 30; c.temFolhas = false; c.corFolha = [0.3, 0.7, 0.3];
}
Clima.prototype.sortear = function(){
  const pr = PROB[this.est]; let x = this.rng.random() * Object.values(pr).reduce((a, b) => a + b, 0);
  for (const [k, v] of Object.entries(pr)){ x -= v; if (x <= 0) return k; }
  return 'sol';
};
Clima.prototype.trocar = function(tipo){
  const anterior = this.tipo; let novo = tipo || this.sortear(), tent = 0;
  while (!tipo && novo === anterior && tent < 4){ novo = this.sortear(); tent++; }
  this.tipo = novo;
  this.prox = agoraS() + this.rng.uniform(15 * 60, 50 * 60);
  this.dirVento = this.rng.choice([-1, 1]);
  if (['chuva', 'garoa', 'tempestade'].includes(anterior) && ['sol', 'nublado', 'vento'].includes(novo) && this.per !== 'noite') this.arcoAte = agoraS() + 240;
};
Clima.prototype.nome = function(){ return CLIMAS[this.tipo]; };
Clima.prototype.nomeEstacao = function(){ return ESTACOES[this.est]; };
Clima.prototype.definirPlanta = function(g, saude, corFolha, caixa, corFlor, fracFlor){
  if (caixa){
    const [x0, y0, x1] = caixa, h = BASE_Y - y0;
    this.topoPlanta = y0;
    if (g >= 40){ this.centroCopa = [(x0 + x1) / 2, y0 + h * 0.30]; this.raioCopa = Math.max(20, (x1 - x0) * 0.40); }
    else { this.centroCopa = [BASE_X, BASE_Y - h * 0.6]; this.raioCopa = Math.max(14, h * 0.35); }
  } else {
    const h = alturaPlanta(g);
    this.topoPlanta = BASE_Y - h; this.centroCopa = [BASE_X, BASE_Y - h * 0.68]; this.raioCopa = Math.max(14, h * 0.42);
  }
  this.temFolhas = g >= 6 && saude > 8;
  if (corFolha) this.corFolha = corFolha;
  if (corFlor) this.corFlor = corFlor;
  this.fracFlor = fracFlor || 0;
};
Clima.prototype.nuvensVisiveis = function(){
  const qtd = this.cur.nuvem * 6, out = [];
  for (const nv of this.nuvens){ const vis = clamp(qtd - nv[4]) * borda(nv[0], nv[1] + 40, 70); if (vis > 0.35) out.push([nv[0], nv[1], nv[2], vis]); }
  return out;
};
Clima.prototype.soltarFolhas = function(n = 3, x, y){
  if (!this.temFolhas) return;
  for (let i = 0; i < n; i++){
    const [cx, cy] = this.centroCopa;
    const px = x != null ? x : cx + this.rng.uniform(-this.raioCopa, this.raioCopa);
    const py = y != null ? y : cy + this.rng.uniform(-this.raioCopa * 0.5, this.raioCopa * 0.4);
    this.folhas.push([px, py, this.rng.uniform(-12, 12), this.rng.uniform(16, 30), this.rng.uniform(0, 6.3), this.rng.uniform(-3, 3), 1.0, this.corFolhaSolta()]);
  }
};
Clima.prototype.corFolhaSolta = function(){
  if (this.est === 'outono') return this.rng.choice([[0.96, 0.58, 0.15], [0.88, 0.32, 0.17], [0.98, 0.76, 0.24]]);
  if (this.est === 'inverno') return mix(this.corFolha, [0.85, 0.72, 0.30], 0.5);
  return this.corFolha;
};
Clima.prototype.brilhar = function(n = 16, cor = [0.55, 0.95, 0.45]){
  const [cx, cy] = this.centroCopa;
  for (let i = 0; i < n; i++) this.brilhos.push([cx + this.rng.uniform(-this.raioCopa, this.raioCopa), cy + this.rng.uniform(-10, this.raioCopa * 0.8), this.rng.uniform(-8, 8), this.rng.uniform(-48, -24), 1.0, this.rng.uniform(3.0, 5.5), cor]);
};
Clima.prototype.passo = function(dts){
  dts = Math.min(dts, 0.2);
  const c = this, rng = c.rng;
  c.t += dts; c.relogio -= dts;
  if (c.relogio <= 0){ c.relogio = 15; c.est = estacao(); c.ipe = epocaIpe(); c.per = periodo(); if (agoraS() >= c.prox) c.trocar(); }
  const alvo = alvoDe(c.tipo), k = Math.min(1, dts * 0.35);
  for (const ch of CHAVES) c.cur[ch] += (alvo[ch] - c.cur[ch]) * k;
  const alvoArco = agoraS() < c.arcoAte && c.per !== 'noite' ? 1 : 0;
  c.arco += (alvoArco - c.arco) * Math.min(1, dts * 0.4);
  const vxVento = c.dirVento * c.cur.vento * 140;
  // chuva
  const taxa = c.cur.chuva * 130;
  const n = Math.floor(taxa * dts) + (rng.random() < (taxa * dts) % 1 ? 1 : 0);
  let fontes = c.nuvensVisiveis();
  for (let i = 0; i < (fontes.length ? n : 0); i++){
    const [nx, ny, nk] = rng.choice(fontes);
    c.gotas.push([nx + rng.uniform(-30, 30) * nk, ny + 12 * nk, rng.uniform(420, 540), rng.uniform(8, 14), rng.random() < 0.5]);
  }
  const vivas = [];
  for (const gt of c.gotas){
    gt[0] += vxVento * dts; gt[1] += gt[2] * dts;
    const chao = H - 5;
    if (gt[1] >= chao){ if (rng.random() < 0.35) c.respingos.push([gt[0], chao, 0]); }
    else if (gt[1] < H) vivas.push(gt);
  }
  c.gotas = vivas.slice(-420);
  for (const rp of c.respingos) rp[2] += dts * 3.5;
  c.respingos = c.respingos.filter(rp => rp[2] < 1);
  // raios
  if (c.tipo === 'tempestade' && c.cur.chuva > 0.6){
    c.proxRaio -= dts;
    if (c.proxRaio <= 0){
      c.proxRaio = rng.uniform(4, 12);
      fontes = c.nuvensVisiveis(); if (!fontes.length) fontes = [[W * 0.2, 60, 1, 1]];
      const [nx, ny] = rng.choice(fontes);
      let x = nx + rng.uniform(-15, 15), y = ny + 14;
      const pts = [[x, y]];
      while (y < 260){ y += rng.uniform(18, 30); x += rng.uniform(-16, 16); pts.push([x, y]); }
      c.raio = [pts, 0.22]; c.flash = 1;
    }
  }
  if (c.raio){ c.raio[1] -= dts; if (c.raio[1] <= 0) c.raio = null; }
  c.flash = Math.max(0, c.flash - dts * 2.2);
  // nuvens
  for (const nv of c.nuvens){ nv[0] += (nv[3] * (1 + c.cur.vento * 3)) * (c.dirVento || 1) * dts; if (nv[0] > W + 60) nv[0] = -60; else if (nv[0] < -60) nv[0] = W + 60; }
  // folhas ao vento / outono
  if (c.temFolhas){ const tf = c.cur.vento * 1.1 + (c.est === 'outono' ? 0.18 : 0); if (rng.random() < tf * dts) c.soltarFolhas(1); }
  for (const f of c.folhas){
    f[2] += (vxVento * 0.6 - f[2]) * Math.min(1, dts);
    f[0] += (f[2] + Math.sin(c.t * 2 + f[4]) * 10) * dts; f[1] += f[3] * dts; f[4] += f[5] * dts;
    if (f[1] > H - 8){ f[1] = H - 8; f[3] = 0; f[2] *= 0.9; f[6] -= dts * 0.5; }
  }
  c.folhas = c.folhas.filter(f => f[6] > 0 && f[0] > -20 && f[0] < W + 20).slice(-40);
  // pétalas
  if (c.fracFlor > 0.05 && rng.random() < c.fracFlor * (0.7 + c.cur.vento * 2) * dts){
    const [cx, cy] = c.centroCopa;
    c.petalas.push([cx + rng.uniform(-c.raioCopa, c.raioCopa), cy + rng.uniform(-c.raioCopa * 0.3, c.raioCopa * 0.5), rng.uniform(-6, 6), rng.uniform(10, 18), rng.uniform(0, 6.3), 1.0]);
  }
  for (const p of c.petalas){
    p[2] += (vxVento * 0.7 - p[2]) * Math.min(1, dts);
    p[0] += (p[2] + Math.sin(c.t * 1.6 + p[4]) * 14) * dts; p[1] += p[3] * dts; p[4] += dts * 2.5;
    if (p[1] > H - 6){ p[1] = H - 6; p[3] = 0; p[5] -= dts * 0.35; }
  }
  c.petalas = c.petalas.filter(p => p[5] > 0 && p[0] > -20 && p[0] < W + 20).slice(-50);
  // poeira (seca)
  if (c.est === 'inverno' && c.cur.vento > 0.4 && rng.random() < c.cur.vento * 6 * dts) c.poeira.push([rng.uniform(W * 0.1, W * 0.9), rng.uniform(300, 430), rng.uniform(0.6, 1.8), 1.0]);
  for (const p of c.poeira){ p[0] += vxVento * 0.9 * dts; p[1] += Math.sin(c.t * 3 + p[2]) * 6 * dts; p[3] -= dts * 0.25; }
  c.poeira = c.poeira.filter(p => p[3] > 0 && p[0] > -5 && p[0] < W + 5).slice(-60);
  // riscos de vento
  if (c.cur.vento > 0.55 && rng.random() < c.cur.vento * 1.4 * dts) c.riscos.push([c.dirVento > 0 ? rng.uniform(W * 0.1, W * 0.6) : rng.uniform(W * 0.4, W * 0.9), rng.uniform(90, 400), rng.uniform(35, 75), 0]);
  for (const r of c.riscos){ r[0] += vxVento * 1.8 * dts; r[3] += dts * 0.9; }
  c.riscos = c.riscos.filter(r => r[3] < 1);
  // brilhos de crescimento
  for (const b of c.brilhos){ b[0] += b[2] * dts; b[1] += b[3] * dts; b[4] -= dts * 0.55; }
  c.brilhos = c.brilhos.filter(b => b[4] > 0);
  // vagalumes
  for (const v of c.vagalumes){
    v[2] += dts * v[3]; v[0] += Math.cos(v[2] * 1.3) * 9 * dts; v[1] += Math.sin(v[2] * 0.9) * 7 * dts;
    v[0] = Math.min(W - 40, Math.max(40, v[0])); v[1] = Math.min(425, Math.max(170, v[1]));
  }
};

/* ---------- desenho ---------- */
Clima.prototype.desenharFundo = function(cr, opaco){
  const c = this, noite = c.per === 'noite', esc = c.cur.escuro;
  const [topo, base] = ceu(c.per, esc);
  cr.beginPath();
  if (opaco){
    cr.rect(0, 0, W, H); preencher(cr, linear(cr, 0, 0, 0, H, [[0, topo], [1, base]]));
    cr.save(); cr.translate(W / 2, H + 40); cr.scale(1, 0.16); arco(cr, 0, 0, W * 0.75, 0, 2 * PI); cr.restore();
    let grama = mix([0.40, 0.70, 0.35], [0.62, 0.62, 0.38], c.est === 'inverno' ? 0.6 : 0);
    if (noite) grama = mix(grama, [0.05, 0.10, 0.12], 0.65);
    preencher(cr, rgb(mix(grama, [0.3, 0.33, 0.36], esc * 0.5)));
  }
  if (c.flash > 0 && c.raio){
    const pts = c.raio[0], [fx, fy] = pts[Math.floor(pts.length / 2)];
    arco(cr, fx, fy, 90, 0, 2 * PI); preencher(cr, radial(cr, fx, fy, 0, fx, fy, 90, [[0, [0.92, 0.94, 1.0], 0.45 * c.flash], [1, [0.92, 0.94, 1.0], 0]]));
  }
  if (noite){
    const vis = 1 - c.cur.nuvem * 0.85;
    for (const [x, y, r, fase] of c.estrelas){
      const d = Math.hypot((x - W / 2) / (W * 0.48), (y - 150) / 160);
      const a = vis * (0.55 + 0.45 * Math.sin(c.t * 1.7 + fase)) * clamp((1.05 - d) * 2.5);
      if (a > 0.02){ arco(cr, x, y, r, 0, 2 * PI); preencher(cr, rgb([1, 1, 0.92], a)); }
    }
  }
  if (noite) c.lua(cr, W - 80, 62, 1 - c.cur.nuvem * 0.6);
  else {
    let sx, sy, cor;
    if (c.per === 'dia'){ sx = W - 80; sy = 66; cor = [1.0, 0.86, 0.30]; }
    else if (c.per === 'entardecer'){ sx = W - 70; sy = 150; cor = [1.0, 0.56, 0.25]; }
    else { sx = 70; sy = 150; cor = [1.0, 0.70, 0.45]; }
    c.sol(cr, sx, sy, cor, Math.max(c.cur.sol, 0.15) * (1 - esc * 0.8));
  }
  if (c.arco > 0.02){
    const cores = [[0.93, 0.27, 0.27], [0.98, 0.58, 0.20], [0.99, 0.87, 0.25], [0.35, 0.78, 0.40], [0.30, 0.60, 0.95], [0.55, 0.40, 0.90]];
    cr.lineWidth = 6; const passos = 36;
    cores.forEach((cor, i) => { for (let j = 0; j < passos; j++){
      const a0 = PI * (1.10 + 0.80 * j / passos), a1 = PI * (1.10 + 0.80 * (j + 1) / passos);
      const fade = Math.pow(Math.sin(PI * (j + 0.5) / passos), 0.8);
      arco(cr, W / 2, 500, 280 - i * 6, a0, a1 + 0.004); tracar(cr, rgb(cor, 0.34 * c.arco * fade));
    } });
  }
  const qtd = c.cur.nuvem * 6;
  for (const nv of c.nuvens){ const vis = clamp(qtd - nv[4]); if (vis > 0.01) c.nuvem(cr, nv[0], nv[1], nv[2], vis * borda(nv[0], nv[1] + 40, 70), noite, esc); }
  c.desenharGotas(cr, false);
};
Clima.prototype.desenharFrente = function(cr){
  const c = this;
  c.desenharGotas(cr, true);
  for (const [x, y, k] of c.respingos){ cr.lineWidth = 0.8; arco(cr, x, y, 1.5 + k * 4.5, PI * 1.1, PI * 1.9); tracar(cr, rgb([0.80, 0.88, 1.0], (1 - k) * 0.6 * borda(x, y - 5, 10))); }
  for (const [x, y, comp, k] of c.riscos){
    const a = Math.sin(k * PI) * 0.45 * borda(x, y); if (a <= 0.01) continue;
    const d = c.dirVento;
    cr.moveTo(x, y); cr.bezierCurveTo(x - d * comp * 0.4, y - 4, x - d * comp * 0.7, y + 3, x - d * comp, y);
    cr.lineWidth = 1.2; tracar(cr, rgb([1, 1, 1], a));
  }
  for (const [x, y, r, a] of c.poeira){ arco(cr, x, y, r, 0, 2 * PI); preencher(cr, rgb([0.86, 0.76, 0.58], a * 0.6 * borda(x, y))); }
  for (const [x, y, , , rot, a] of c.petalas){
    cr.save(); cr.translate(x, y); cr.rotate(rot); cr.scale(1, 0.55 + 0.35 * Math.sin(rot * 1.7)); arco(cr, 0, 0, 3, 0, 2 * PI); cr.restore();
    preencher(cr, rgb(c.corFlor, 0.9 * a * borda(x, y, 12)));
  }
  for (const [x, y, , , rot, , a, cor] of c.folhas){
    cr.save(); cr.translate(x, y); cr.rotate(rot); cr.scale(1, 0.45); arco(cr, 0, 0, 4.2, 0, 2 * PI); cr.restore();
    preencher(cr, rgb(cor, a * borda(x, y, 12)));
  }
  if (c.per === 'dia' && c.cur.chuva < 0.15 && (c.est === 'primavera' || (c.est === 'verao' && c.tipo === 'sol')) && c.temFolhas)
    for (const [fase, vel, cor] of c.borboletas) c.borboleta(cr, fase, vel, cor);
  if (c.per === 'noite' && (c.est === 'verao' || c.est === 'primavera') && c.cur.chuva < 0.3){
    for (const [x, y, fase] of c.vagalumes){
      const a = Math.max(0, Math.sin(c.t * 2.1 + fase * 3)) * 0.9;
      if (a > 0.05){ arco(cr, x, y, 6, 0, 2 * PI); preencher(cr, radial(cr, x, y, 0, x, y, 6, [[0, [1.0, 0.95, 0.45], a], [1, [0.9, 1.0, 0.3], 0]])); }
    }
  }
  for (const [x, y, , , a, r, cor] of c.brilhos) estrelinha(cr, x, y, r, cor, a);
  if (c.raio){
    const [pts, vida] = c.raio;
    for (const [lw, alpha] of [[4.0, 0.25], [1.6, 0.95]]){
      cr.moveTo(pts[0][0], pts[0][1]); for (const p of pts.slice(1)) cr.lineTo(p[0], p[1]);
      cr.lineWidth = lw; tracar(cr, rgb([1.0, 1.0, 0.85], alpha * Math.min(1, vida * 6)));
    }
  }
};
Clima.prototype.desenharGotas = function(cr, frente){
  if (!this.gotas.length) return;
  const vx = this.dirVento * this.cur.vento * 140;
  const cor = this.per !== 'noite' ? [0.75, 0.84, 1.0] : [0.60, 0.68, 0.90];
  cr.lineWidth = frente ? 1.1 : 0.8; cr.lineCap = 'round';
  for (const [x, y, vy, comp, f] of this.gotas){
    if (f !== frente) continue;
    const a = (frente ? 0.65 : 0.4) * borda(x, y); if (a <= 0.02) continue;
    const k = comp / vy;
    cr.moveTo(x, y); cr.lineTo(x - vx * k, y - comp); tracar(cr, rgb(cor, a));
  }
};
Clima.prototype.sol = function(cr, x, y, cor, a){
  if (a <= 0.02) return;
  arco(cr, x, y, 52, 0, 2 * PI); preencher(cr, radial(cr, x, y, 4, x, y, 52, [[0, cor, 0.55 * a], [1, cor, 0]]));
  cr.save(); cr.translate(x, y); cr.rotate(this.t * 0.15);
  for (let i = 0; i < 12; i++){ cr.rotate(PI / 6); cr.moveTo(16, -1.6); cr.lineTo(25 + 3 * Math.sin(this.t * 2 + i), 0); cr.lineTo(16, 1.6); cr.closePath(); preencher(cr, rgb(cor, 0.75 * a)); }
  cr.restore();
  arco(cr, x, y, 13, 0, 2 * PI); preencher(cr, radial(cr, x - 4, y - 4, 1, x, y, 13, [[0, [1, 0.98, 0.85], a], [1, cor, a]]));
};
Clima.prototype.lua = function(cr, x, y, a){
  arco(cr, x, y, 36, 0, 2 * PI); preencher(cr, radial(cr, x, y, 6, x, y, 36, [[0, [0.85, 0.90, 1.0], 0.35 * a], [1, [0.85, 0.90, 1.0], 0]]));
  cr.save(); cr.beginPath(); arco(cr, x, y, 11, 0, 2 * PI); arco(cr, x + 5.5, y - 3.5, 9.5, 0, 2 * PI); cr.clip('evenodd'); cr.beginPath();
  arco(cr, x, y, 11, 0, 2 * PI); preencher(cr, rgb([0.98, 0.96, 0.85], 0.95 * a)); cr.restore();
};
Clima.prototype.nuvem = function(cr, x, y, k, a, noite, esc){
  let cor = mix([1, 1, 1], [0.55, 0.58, 0.66], esc);
  if (noite) cor = mix(cor, [0.25, 0.28, 0.40], 0.6);
  const partes = [[-18, 4, 11], [-5, -4, 14], [10, -1, 12], [22, 5, 9], [2, 7, 12]];
  cr.save(); cr.translate(x, y); cr.scale(k, k);
  for (const [dx, dy, r] of partes) arco(cr, dx + 1.5, dy + 3, r, 0, 2 * PI);
  preencher(cr, rgb(mix(cor, [0.4, 0.45, 0.55], 0.35), 0.45 * a));
  for (const [dx, dy, r] of partes) arco(cr, dx, dy, r, 0, 2 * PI);
  preencher(cr, rgb(cor, 0.92 * a));
  cr.restore();
};
Clima.prototype.borboleta = function(cr, fase, vel, cor){
  const [cx, cy] = this.centroCopa, r = this.raioCopa + 18, ang = this.t * vel + fase;
  const x = cx + Math.cos(ang) * r, y = cy + Math.sin(ang * 1.7) * r * 0.45 - 6;
  const bate = Math.abs(Math.sin(this.t * 11 + fase)), a = borda(x, y);
  cr.save(); cr.translate(x, y); cr.rotate(Math.sin(ang) * 0.3); cr.scale(1.5, 1.5);
  for (const lado of [-1, 1]){
    cr.save(); cr.scale(lado * (0.35 + 0.65 * bate), 1);
    arco(cr, 3.2, -1.5, 3.2, 0, 2 * PI); preencher(cr, rgb(cor, 0.95 * a));
    arco(cr, 2.6, 2.6, 2.1, 0, 2 * PI); preencher(cr, rgb(mix(cor, [1, 1, 1], 0.3), 0.95 * a));
    cr.restore();
  }
  cr.rect(-0.5, -3, 1, 6.5); preencher(cr, rgb([0.2, 0.15, 0.1], a));
  cr.restore();
};
function estrelinha(cr, x, y, r, cor, a){
  cr.save(); cr.translate(x, y); cr.moveTo(0, -r);
  for (let i = 1; i < 8; i++){ const ang = i * PI / 4, rr = i % 2 === 0 ? r : r * 0.35; cr.lineTo(Math.sin(ang) * rr, -Math.cos(ang) * rr); }
  cr.closePath(); preencher(cr, rgb(cor, Math.max(0, a))); cr.restore();
}

const API = { Clima, ESTACOES, CLIMAS, estacao, epocaIpe, periodo };
if (typeof module !== 'undefined' && module.exports) module.exports = API;
root.PlantaClima = API;
})(typeof window !== 'undefined' ? window : globalThis);
