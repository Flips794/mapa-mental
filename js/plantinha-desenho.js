/* =========================================================
   Plantinha — desenho procedural da árvore (porte do desenho.py,
   de Cairo para Canvas 2D). Cena de 620 x 440 unidades; a base
   do tronco fica em (310, 436). Usa o mesmo gerador aleatório do
   Python (Mersenne Twister), então a árvore é idêntica à original.
   ========================================================= */
(function(root){
"use strict";
const P = root.EstPlanta || (typeof require !== 'undefined' ? require('./plantinha-core.js') : null);
const G_MAX = P ? P.G_MAX : 160;
const W = 620, H = 440, BASE_X = 310, BASE_Y = 436;
const PI = Math.PI;

/* ---------- random.Random(seed) do Python ---------- */
function Aleatorio(seed){
  const mt = new Uint32Array(624); let mti = 625;
  const init = (s) => { mt[0] = s >>> 0; for (mti = 1; mti < 624; mti++){ const p = mt[mti - 1] ^ (mt[mti - 1] >>> 30); mt[mti] = (Math.imul(1812433253, p) + mti) >>> 0; } };
  const porVetor = (key) => {
    init(19650218); let i = 1, j = 0;
    for (let k = Math.max(624, key.length); k; k--){
      const p = mt[i - 1] ^ (mt[i - 1] >>> 30);
      mt[i] = (((mt[i] ^ Math.imul(p, 1664525)) >>> 0) + key[j] + j) >>> 0;
      i++; j++; if (i >= 624){ mt[0] = mt[623]; i = 1; } if (j >= key.length) j = 0;
    }
    for (let k = 623; k; k--){
      const p = mt[i - 1] ^ (mt[i - 1] >>> 30);
      mt[i] = (((mt[i] ^ Math.imul(p, 1566083941)) >>> 0) - i) >>> 0;
      i++; if (i >= 624){ mt[0] = mt[623]; i = 1; }
    }
    mt[0] = 0x80000000;
  };
  const prox = () => {
    if (mti >= 624){
      for (let kk = 0; kk < 624; kk++){
        const y = (mt[kk] & 0x80000000) | (mt[(kk + 1) % 624] & 0x7fffffff);
        mt[kk] = mt[(kk + 397) % 624] ^ (y >>> 1) ^ ((y & 1) ? 0x9908b0df : 0);
      }
      mti = 0;
    }
    let y = mt[mti++];
    y ^= y >>> 11; y ^= (y << 7) & 0x9d2c5680; y ^= (y << 15) & 0xefc60000; y ^= y >>> 18;
    return y >>> 0;
  };
  if (seed == null) seed = Math.floor(Math.random() * 4294967296);
  porVetor([seed >>> 0]);
  const r = {
    random(){ const a = prox() >>> 5, b = prox() >>> 6; return (a * 67108864 + b) / 9007199254740992; },
    uniform(a, b){ return a + (b - a) * r.random(); },
    bits(k){ return k >= 32 ? prox() : prox() >>> (32 - k); },
    choice(arr){ const n = arr.length, k = n.toString(2).length; let x = r.bits(k); while (x >= n) x = r.bits(k); return arr[x]; },
  };
  return r;
}

/* ---------- utilidades ---------- */
const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x;
const suave = (x) => { x = clamp(x); return x * x * (3 - 2 * x); };
function interp(pts, x){
  if (x <= pts[0][0]) return pts[0][1];
  for (let i = 0; i < pts.length - 1; i++){ const [x0, y0] = pts[i], [x1, y1] = pts[i + 1]; if (x <= x1) return y0 + (y1 - y0) * (x - x0) / (x1 - x0); }
  return pts[pts.length - 1][1];
}
const mix = (a, b, t) => { t = clamp(t); return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]; };
const mul = (c, k) => [clamp(c[0] * k), clamp(c[1] * k), clamp(c[2] * k)];
const rgb = (c, a) => a == null ? 'rgb(' + Math.round(c[0] * 255) + ',' + Math.round(c[1] * 255) + ',' + Math.round(c[2] * 255) + ')' : 'rgba(' + Math.round(c[0] * 255) + ',' + Math.round(c[1] * 255) + ',' + Math.round(c[2] * 255) + ',' + clamp(a) + ')';
const hexRgb = (h) => { h = h.replace('#', ''); return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16) / 255); };
/* no Cairo, fill/stroke limpam o caminho; no Canvas não: */
const preencher = (cr, cor) => { if (cor) cr.fillStyle = cor; cr.fill(); cr.beginPath(); };
const tracar = (cr, cor) => { if (cor) cr.strokeStyle = cor; cr.stroke(); cr.beginPath(); };
const arco = (cr, x, y, r, a0, a1) => { r = Math.max(r, 0.001); cr.moveTo(x + r * Math.cos(a0), y + r * Math.sin(a0)); cr.arc(x, y, r, a0, a1); };
function elipse(cr, cx, cy, rx, ry){ cr.save(); cr.translate(cx, cy); cr.scale(Math.max(rx, 0.01), Math.max(ry, 0.01)); arco(cr, 0, 0, 1, 0, 2 * PI); cr.restore(); }
function retArredondado(cr, x, y, w, h, r){
  cr.moveTo(x + w - r, y); cr.arc(x + w - r, y + r, r, -PI / 2, 0); cr.arc(x + w - r, y + h - r, r, 0, PI / 2);
  cr.arc(x + r, y + h - r, r, PI / 2, PI); cr.arc(x + r, y + r, r, PI, 1.5 * PI); cr.closePath();
}
function linear(cr, x0, y0, x1, y1, paradas){ const g = cr.createLinearGradient(x0, y0, x1, y1); paradas.forEach(([o, c, a]) => g.addColorStop(o, rgb(c, a))); return g; }
function radial(cr, x0, y0, r0, x1, y1, r1, paradas){ const g = cr.createRadialGradient(x0, y0, r0, x1, y1, r1); paradas.forEach(([o, c, a]) => g.addColorStop(o, rgb(c, a))); return g; }

/* ---------- cores ---------- */
const FOLHA = [[0.00, [0.50, 0.40, 0.29]], [0.25, [0.74, 0.56, 0.22]], [0.55, [0.63, 0.73, 0.25]], [0.80, [0.36, 0.71, 0.31]], [1.00, [0.22, 0.66, 0.33]]];
function corFolha(s){ for (let i = 0; i < FOLHA.length - 1; i++){ const [a, ca] = FOLHA[i], [b, cb] = FOLHA[i + 1]; if (s <= b) return mix(ca, cb, (s - a) / (b - a)); } return FOLHA[FOLHA.length - 1][1]; }
const corTronco = (s) => mix([0.53, 0.47, 0.40], [0.40, 0.27, 0.17], s);
const OUTONO = [[0.96, 0.58, 0.15], [0.88, 0.32, 0.17], [0.98, 0.76, 0.24]];
function tomEstacao(cor, s, est, r){
  const w = clamp((s - 0.35) / 0.4);
  if (w <= 0) return cor;
  if (est === 'outono' && r < 0.55) return mix(cor, OUTONO[Math.floor(r * 97) % 3], w * (0.55 + 0.4 * r));
  if (est === 'inverno') return mix(cor, [0.80, 0.74, 0.32], w * (0.18 + 0.25 * r));
  if (est === 'primavera') return mix(cor, [0.45, 0.86, 0.33], w * 0.30);
  if (est === 'verao') return mix(cor, [0.13, 0.56, 0.27], w * 0.22);
  return cor;
}
function coresFlor(est, ipe){
  if (ipe) return [[0.99, 0.80, 0.10], [1.0, 0.90, 0.40], [0.85, 0.45, 0.10]];
  if (est === 'inverno') return [[0.86, 0.42, 0.74], [0.95, 0.66, 0.88], [0.99, 0.85, 0.35]];
  if (est === 'primavera') return [[1.0, 0.95, 0.97], [0.98, 0.70, 0.84], [0.99, 0.85, 0.30]];
  return [[0.98, 0.64, 0.82], [1.0, 0.86, 0.93], [0.99, 0.85, 0.30]];
}
function fracaoFlores(g, s, ipe){ let f = clamp((g - 52) / 95); if (ipe && g >= 62) f = clamp(f + 0.35); return f * clamp((s - 0.40) / 0.35); }

/* ---------- formas ---------- */
function folha(cr, x, y, ang, comp, cor, larg = 0.42){
  if (comp < 0.8) return;
  cr.save(); cr.translate(x, y); cr.rotate(ang);
  const w = comp * larg;
  cr.beginPath(); cr.moveTo(0, 0);
  cr.bezierCurveTo(comp * 0.22, -w, comp * 0.72, -w * 0.95, comp, 0);
  cr.bezierCurveTo(comp * 0.72, w * 0.8, comp * 0.22, w * 0.9, 0, 0);
  cr.fillStyle = linear(cr, 0, -w, 0, w, [[0, mul(cor, 1.15)], [1, mul(cor, 0.78)]]); cr.fill();
  cr.lineWidth = Math.max(0.45, comp * 0.03); tracar(cr, rgb(mul(cor, 0.55), 0.55));
  cr.moveTo(comp * 0.06, 0); cr.bezierCurveTo(comp * 0.4, -w * 0.1, comp * 0.7, -w * 0.06, comp * 0.9, 0);
  cr.lineWidth = Math.max(0.35, comp * 0.022); tracar(cr, rgb(mul(cor, 0.6), 0.65));
  cr.restore();
}
function flor(cr, x, y, raio, cor, miolo = [0.99, 0.85, 0.30], rot = 0){
  cr.save(); cr.translate(x, y); cr.rotate(rot); cr.beginPath();
  for (let i = 0; i < 5; i++){ cr.save(); cr.rotate(i * 2 * PI / 5); cr.translate(0, -raio * 0.55); cr.scale(0.64, 1); arco(cr, 0, 0, raio * 0.55, 0, 2 * PI); cr.restore(); }
  preencher(cr, rgb(cor));
  arco(cr, 0, 0, raio * 0.55, 0, 2 * PI); preencher(cr, rgb(mul(cor, 0.80), 0.55));
  arco(cr, 0, 0, raio * 0.30, 0, 2 * PI); preencher(cr, rgb(miolo));
  cr.restore();
}

/* ---------- curvas de crescimento ---------- */
const ALT_MUDA = [[6, 24], [14, 55], [26, 100]];
const ALT_TOTAL = [[26, 108], [42, 150], [62, 200], [88, 262], [120, 330], [160, 392]];
const ALT_TRONCO = [[26, 62], [42, 74], [62, 90], [120, 122], [160, 140]];
const LARG_BASE = [[26, 5], [42, 9], [62, 15], [88, 24], [120, 36], [160, 48]];
const COPA_W = [[26, 50], [42, 100], [62, 172], [88, 280], [120, 400], [160, 520]];
const COPA_H = [[26, 58], [42, 92], [62, 125], [88, 172], [120, 225], [160, 282]];
const RAIO_TUFO = [[26, 16], [62, 23], [120, 32], [160, 38]];

const dentroCopa = (u, v) => u * u + v * v <= 1 && v >= -0.38 + 0.48 * Math.pow(1 - Math.abs(u), 2);
let MODELO = null;
function modelo(){
  if (MODELO) return MODELO;
  const rng = Aleatorio(1281743);
  const tufos = [];
  for (const [camada, qtd, rmul] of [[0, 36, 1.12], [1, 24, 1.0], [2, 14, 0.86]]){
    let n = 0;
    while (n < qtd){
      const u = rng.uniform(-0.96, 0.96), v = rng.uniform(-0.55, 0.99);
      if (!dentroCopa(u, v)) continue;
      const d = u * u + v * v;
      if (camada === 0 && d < 0.42) continue;
      if (camada === 2 && !(-0.25 < v && v < 0.45 && Math.abs(u) > 0.12)) continue;
      let nasc = 10 + 125 * (Math.pow(Math.abs(u), 1.25) * 0.72 + (0.5 - v * 0.5) * 0.08 + rng.random() * 0.20);
      if (camada === 2) nasc += 14;
      const bumps = [];
      for (let i = 0; i < 7; i++){ const a = -PI + i * PI / 6 + rng.uniform(-0.15, 0.15); bumps.push([a, rng.uniform(0.48, 0.62), rng.uniform(0.42, 0.55)]); }
      const t = { u, v, camada, rmul: rmul * rng.uniform(0.82, 1.18), nasc, rnd: rng.random(), flor: rng.random(), bumps };
      t.cap = []; for (let i = 0; i < 5; i++) t.cap.push([-PI * 0.95 + i * PI * 0.95 / 4 + rng.uniform(-0.1, 0.1), rng.uniform(0.38, 0.5), rng.uniform(0.34, 0.44)]);
      t.flores = []; for (let i = 0; i < 6; i++) t.flores.push([rng.uniform(-0.6, 0.6), rng.uniform(-0.75, -0.05), rng.uniform(0, 6.3)]);
      t.curvas = []; for (let i = 0; i < 2; i++) t.curvas.push([rng.uniform(-0.45, 0.35), rng.uniform(-0.5, -0.1), rng.uniform(0.12, 0.2)]);
      tufos.push(t); n++;
    }
  }
  tufos.sort((a, b) => a.camada - b.camada || b.v - a.v);
  const galhos = [];
  const angs = [-0.22, 0.24, -0.62, 0.66, -1.05, 1.08], nascs = [24, 24, 34, 38, 52, 58], largs = [0.62, 0.60, 0.52, 0.50, 0.44, 0.42];
  for (let k = 0; k < 6; k++){
    const a = angs[k] + rng.uniform(-0.06, 0.06);
    const ue = 0.84 * a / 1.1, ve = 0.22 + 0.48 * (1 - Math.abs(ue));
    const ramos = [];
    [0.55, 0.78].forEach((t, j) => {
      const du = rng.uniform(0.12, 0.25) * ((j === 0) === (a > 0) ? 1 : -1);
      ramos.push({ t, u: Math.max(-0.92, Math.min(0.92, ue + du)), v: Math.min(0.92, ve + rng.uniform(0.12, 0.3)), nasc: nascs[k] + 18 + 16 * j, larg: rng.uniform(0.38, 0.5) });
    });
    galhos.push({ ang: a, nasc: nascs[k], larg: largs[k], u: ue, v: ve, ramos, curva: rng.uniform(-0.12, 0.12) });
  }
  MODELO = [tufos, galhos];
  return MODELO;
}

/* ---------- partes ---------- */
function chao(cr, g, s, est){
  const gg = Math.min(g, G_MAX);
  const rx = 42 + 1.35 * gg, ry = 9 + 0.07 * gg, cy = H + 5;
  let grama = [0.58, 0.80, 0.34];
  if (est === 'inverno') grama = mix(grama, [0.80, 0.74, 0.42], 0.55);
  else if (est === 'outono') grama = mix(grama, [0.72, 0.72, 0.36], 0.25);
  grama = mix(grama, [0.62, 0.55, 0.36], (1 - s) * 0.7);
  cr.beginPath(); elipse(cr, BASE_X, cy, rx, ry + 3);
  preencher(cr, radial(cr, BASE_X, cy - ry, 2, BASE_X, cy, rx, [[0, mix(grama, [1, 1, 0.85], 0.12)], [1, mul(grama, 0.86)]]));
  if (g < 14){ elipse(cr, BASE_X, BASE_Y + 3, 18, 5); preencher(cr, rgb([0.40, 0.27, 0.16])); }
  const rnd = Aleatorio(9);
  const tufos = Math.floor(5 + rx / 22);
  cr.lineCap = 'round';
  const escuro = rgb(mul(grama, 0.62));
  for (let i = 0; i < tufos; i++){
    let x = BASE_X + rnd.uniform(-rx * 0.85, rx * 0.85);
    if (Math.abs(x - BASE_X) < 14 + 0.25 * gg * 0.3) x += x >= BASE_X ? 30 : -30;
    const dx = (x - BASE_X) / rx;
    const ytopo = cy - (ry + 3) * Math.sqrt(Math.max(0, 1 - dx * dx)) + 3;
    for (let k = 0; k < 3; k++){
      const alt = rnd.uniform(6, 11), inc = (k - 1) * 0.5 + rnd.uniform(-0.2, 0.2);
      cr.moveTo(x + k * 2.2, ytopo);
      cr.bezierCurveTo(x + k * 2.2 + inc * 2, ytopo - alt * 0.5, x + k * 2.2 + inc * 4, ytopo - alt * 0.8, x + k * 2.2 + inc * 6, ytopo - alt);
      cr.lineWidth = 1.6; tracar(cr, escuro);
    }
  }
  if (s > 0.55 && g >= 14){
    const n = Math.floor(2 + gg / 30);
    for (let i = 0; i < n; i++){
      const x = BASE_X + rnd.uniform(-rx * 0.7, rx * 0.7);
      if (Math.abs(x - BASE_X) < 30) continue;
      flor(cr, x, BASE_Y - rnd.uniform(0, 4), 3.0, [1, 1, 1], [0.98, 0.82, 0.25], rnd.uniform(0, 6));
    }
  }
}
function folhasNoChao(cr, qtd, s, est, g, seed = 3){
  const rnd = Aleatorio(seed);
  const rx = 42 + 1.35 * Math.min(g, G_MAX);
  for (let i = 0; i < Math.min(qtd, 16); i++){
    const x = BASE_X + rnd.uniform(-rx * 0.75, rx * 0.75), y = BASE_Y + rnd.uniform(-3, 2);
    const base = est !== 'outono' ? [0.55, 0.38, 0.22] : OUTONO[i % 3];
    const cor = mix(corFolha(s * 0.5), base, 0.5 + 0.4 * rnd.random());
    folha(cr, x, y, rnd.uniform(-0.4, 0.4) + (i % 2 ? PI : 0), rnd.uniform(7, 10), cor, 0.36);
  }
}
function semente(cr, g, s){
  const q = g / 2;
  cr.save(); cr.translate(BASE_X, BASE_Y - 3); cr.rotate(-0.35);
  cr.beginPath(); elipse(cr, 0, 0, 10, 6.5);
  cr.fillStyle = radial(cr, -3, -2.5, 0.5, 0, 0, 10, [[0, [0.86, 0.66, 0.42]], [1, [0.50, 0.32, 0.18]]]); cr.fill();
  cr.lineWidth = 1; tracar(cr, rgb([0.32, 0.20, 0.10]));
  elipse(cr, -3, -2.5, 3, 1.4); preencher(cr, 'rgba(255,255,255,0.3)');
  if (q > 0.35){ cr.moveTo(-6, -0.5); cr.lineTo(-2, 0.7); cr.lineTo(1.8, -0.9); cr.lineTo(5.5 * Math.min(1, q), 0.5); cr.lineWidth = 0.9; tracar(cr, rgb([0.30, 0.18, 0.10], 0.85)); }
  cr.restore();
  if (q > 0.7){
    const h = 2 + 6 * (q - 0.7) / 0.3;
    cr.moveTo(BASE_X + 1, BASE_Y - 7);
    cr.bezierCurveTo(BASE_X + 1, BASE_Y - 7 - h, BASE_X + 3, BASE_Y - 7 - h * 1.2, BASE_X + 4, BASE_Y - 7 - h * 0.9);
    cr.lineWidth = 2; cr.lineCap = 'round'; tracar(cr, rgb(corFolha(s)));
  }
}
function germinando(cr, g, s){
  const p = (g - 2) / 4, cf = corFolha(s), wilt = 1 - s;
  for (const [sx, rot] of [[-15, -0.9], [14, 0.7]]){
    cr.save(); cr.translate(BASE_X + sx, BASE_Y - 1); cr.rotate(rot);
    cr.beginPath(); cr.arc(0, 0, 5, PI, 2 * PI); cr.closePath(); preencher(cr, rgb([0.62, 0.43, 0.26])); cr.restore();
  }
  const h = 10 + 16 * p, gancho = (1 - p) * 8;
  const topo = [BASE_X + gancho * 0.6 + wilt * 5, BASE_Y - h + gancho * 0.9 + wilt * 5];
  cr.moveTo(BASE_X, BASE_Y); cr.bezierCurveTo(BASE_X, BASE_Y - h * 0.6, BASE_X + gancho * 0.2, BASE_Y - h * 1.05, topo[0], topo[1]);
  cr.lineWidth = 2 + p; cr.lineCap = 'round'; tracar(cr, rgb(mul(cf, 0.85)));
  const abre = 0.25 + p - wilt * 0.4, tam = 5 + 7 * p;
  for (const lado of [-1, 1]){
    cr.save(); cr.translate(topo[0], topo[1]); cr.rotate(-PI / 2 + lado * (abre + 0.15) + lado * wilt * 0.8);
    cr.beginPath(); elipse(cr, tam * 0.55, 0, tam * 0.6, tam * 0.36); preencher(cr, rgb(mul(cf, 1.05))); cr.restore();
  }
}
const RND_F = Array.from({ length: 64 }, (_, i) => Aleatorio(77 + i).random());

function muda(cr, g, s, est){
  const p = (g - 6) / 20, wilt = 1 - s, cf = corFolha(s);
  const Hh = interp(ALT_MUDA, g);
  const lean = Math.pow(wilt, 1.4) * 0.30 * Hh;
  const queda = Hh * 0.36 * clamp((wilt - 0.45) / 0.55);
  const P0 = [BASE_X, BASE_Y], P1 = [BASE_X, BASE_Y - Hh * 0.45], P2 = [BASE_X + lean * 0.35, BASE_Y - Hh * 0.88], P3 = [BASE_X + lean, BASE_Y - Hh + queda];
  const bez = (u) => { const a = (1 - u) ** 3, b = 3 * (1 - u) ** 2 * u, c = 3 * (1 - u) * u * u, d = u ** 3; return [a * P0[0] + b * P1[0] + c * P2[0] + d * P3[0], a * P0[1] + b * P1[1] + c * P2[1] + d * P3[1]]; };
  const tan = (u) => { const a = 3 * (1 - u) ** 2, b = 6 * (1 - u) * u, c = 3 * u * u; return [a * (P1[0] - P0[0]) + b * (P2[0] - P1[0]) + c * (P3[0] - P2[0]), a * (P1[1] - P0[1]) + b * (P2[1] - P1[1]) + c * (P3[1] - P2[1])]; };
  const caidas = Math.floor((2 + p * 12) * clamp((0.5 - s) * 1.5, 0, 0.75));
  if (caidas) folhasNoChao(cr, caidas, s, est, g);
  const baseC = mix(mul(cf, 0.70), [0.45, 0.32, 0.20], 0.2 + 0.6 * p), topoC = mul(cf, 0.82);
  const w0 = 2.4 + 3.0 * p, nSeg = 22;
  const pts = []; for (let i = 0; i <= nSeg; i++) pts.push(bez(i / nSeg));
  cr.lineCap = 'round';
  for (let i = 0; i < nSeg; i++){
    const u = i / nSeg;
    cr.moveTo(pts[i][0], pts[i][1]); cr.lineTo(pts[i + 1][0], pts[i + 1][1]);
    cr.lineWidth = w0 * (1 - 0.55 * u); tracar(cr, rgb(mix(baseC, topoC, u)));
  }
  const nf = 2 + p * 12, n = Math.floor(nf), frac = nf - n;
  for (let i = 0; i <= n; i++){
    const tam = i < n ? 1 : frac;
    if (tam < 0.08 || i < caidas) continue;
    const u = 0.22 + 0.72 * (i + 0.5) / (n + 1);
    const [x, y] = bez(u), [tx, ty] = tan(u);
    const th = Math.atan2(ty, tx), lado = i % 2 === 0 ? 1 : -1, r = RND_F[i];
    const ang = th + lado * (0.95 + 0.3 * (r - 0.5) + wilt * 0.85);
    const comp = (10 + 20 * p) * (1 - 0.40 * i / (n + 1)) * tam * (0.85 + 0.3 * r);
    folha(cr, x, y, ang, comp, tomEstacao(cf, s, est, r));
  }
  const [tx, ty] = tan(1), th = Math.atan2(ty, tx);
  if (s > 0.25) for (const lado of [-1, 1]) folha(cr, P3[0], P3[1], th + lado * (0.45 + wilt * 0.6), 5 + 4 * p, mix(cf, [0.6, 0.9, 0.4], 0.3));
  return [BASE_X - 40 - lean, BASE_Y - Hh - 10, BASE_X + 40 + lean, BASE_Y];
}
function formaGalho(cr, P0, P1, P2, P3, w1, w2){
  const pe = [], pd = [];
  for (let i = 0; i <= 10; i++){
    const u = i / 10;
    const a = (1 - u) ** 3, b = 3 * (1 - u) ** 2 * u, c = 3 * (1 - u) * u * u, d = u ** 3;
    const x = a * P0[0] + b * P1[0] + c * P2[0] + d * P3[0], y = a * P0[1] + b * P1[1] + c * P2[1] + d * P3[1];
    const ta = 3 * (1 - u) ** 2, tb = 6 * (1 - u) * u, tc = 3 * u * u;
    const tx = ta * (P1[0] - P0[0]) + tb * (P2[0] - P1[0]) + tc * (P3[0] - P2[0]);
    const ty = ta * (P1[1] - P0[1]) + tb * (P2[1] - P1[1]) + tc * (P3[1] - P2[1]);
    const tl = Math.hypot(tx, ty) || 1, nx = -ty / tl, ny = tx / tl;
    const w = (w1 + (w2 - w1) * Math.pow(u, 0.8)) / 2;
    pe.push([x + nx * w, y + ny * w]); pd.push([x - nx * w, y - ny * w]);
  }
  cr.moveTo(pe[0][0], pe[0][1]);
  for (const q of pe.slice(1)) cr.lineTo(q[0], q[1]);
  const ul = pe[pe.length - 1], ur = pd[pd.length - 1];
  cr.arc(P3[0], P3[1], w2 / 2, Math.atan2(ul[1] - P3[1], ul[0] - P3[0]), Math.atan2(ur[1] - P3[1], ur[0] - P3[0]));
  for (const q of pd.slice().reverse()) cr.lineTo(q[0], q[1]);
  cr.closePath();
}
function pontoBez(P0, P1, P2, P3, u){ const a = (1 - u) ** 3, b = 3 * (1 - u) ** 2 * u, c = 3 * (1 - u) * u * u, d = u ** 3; return [a * P0[0] + b * P1[0] + c * P2[0] + d * P3[0], a * P0[1] + b * P1[1] + c * P2[1] + d * P3[1]]; }
function tronco(cr, Wb, Wt, Ht){
  const yb = BASE_Y, yt = BASE_Y - Ht, bx = BASE_X;
  cr.moveTo(bx - Wb * 1.05, yb + 3);
  cr.bezierCurveTo(bx - Wb * 0.75, yb - 1, bx - Wb * 0.55, yb - Wb * 0.15, bx - Wb * 0.5, yb - Wb * 0.42);
  cr.bezierCurveTo(bx - Wt * 0.42, yb - Ht * 0.45, bx - Wt * 0.62, yt + Ht * 0.18, bx - Wt * 0.5, yt);
  cr.lineTo(bx + Wt * 0.5, yt);
  cr.bezierCurveTo(bx + Wt * 0.62, yt + Ht * 0.18, bx + Wt * 0.42, yb - Ht * 0.45, bx + Wb * 0.5, yb - Wb * 0.42);
  cr.bezierCurveTo(bx + Wb * 0.55, yb - Wb * 0.15, bx + Wb * 0.78, yb - 1, bx + Wb * 1.08, yb + 3);
  cr.closePath();
}
function casca(cr, Wb, Wt, Ht, ct){
  if (Wb < 9) return;
  const rnd = Aleatorio(31), yb = BASE_Y, yt = BASE_Y - Ht;
  cr.lineCap = 'round';
  const w = (y) => Wt + (Wb * 0.62 - Wt) * (y - yt) / (yb - yt);
  for (let i = 0; i < Math.floor(3 + Wb / 9); i++){
    const fx = rnd.uniform(-0.32, 0.32);
    const y0 = yb - Wb * 0.3 - rnd.uniform(0, Ht * 0.15), y1 = yt + Ht * rnd.uniform(0.15, 0.45);
    cr.moveTo(BASE_X + fx * w(y0), y0);
    const ym = (y0 + y1) / 2;
    cr.bezierCurveTo(BASE_X + (fx + 0.08) * w(ym), ym, BASE_X + (fx - 0.06) * w(ym), ym - 8, BASE_X + fx * w(y1) * 0.9, y1);
    cr.lineWidth = Math.max(1, Wb * 0.035); tracar(cr, rgb(mul(ct, 0.55), 0.75));
  }
  cr.moveTo(BASE_X - Wb * 0.32, yb - Wb * 0.5);
  cr.bezierCurveTo(BASE_X - Wt * 0.3, yb - Ht * 0.45, BASE_X - Wt * 0.42, yt + Ht * 0.2, BASE_X - Wt * 0.33, yt + 4);
  cr.lineWidth = Math.max(1.5, Wb * 0.10); tracar(cr, 'rgba(255,235,204,0.16)');
  cr.save(); cr.translate(BASE_X + Wt * 0.12, yb - Ht * 0.55); cr.scale(1, 1.6); arco(cr, 0, 0, Math.max(1.5, Wb * 0.06), 0, 2 * PI); cr.restore();
  cr.lineWidth = 1.2; tracar(cr, rgb(mul(ct, 0.45), 0.8));
}
function tufo(cr, x, y, r, t, cores, florInfo){
  const [escuro, medio, claro, contorno] = cores;
  cr.beginPath();
  arco(cr, x, y + r * 0.05, r * 0.62, 0, 2 * PI);
  for (const [a, d, rr] of t.bumps) arco(cr, x + Math.cos(a) * r * d, y + Math.sin(a) * r * d * 0.85 + r * 0.12, r * rr, 0, 2 * PI);
  cr.strokeStyle = rgb(contorno); cr.lineWidth = Math.max(1.2, r * 0.07); cr.stroke();
  preencher(cr, rgb(escuro));
  for (const [a, d, rr] of t.cap) arco(cr, x + Math.cos(a) * r * d, y + Math.sin(a) * r * d * 0.8 - r * 0.08, r * rr, 0, 2 * PI);
  arco(cr, x, y - r * 0.12, r * 0.44, 0, 2 * PI);
  preencher(cr, rgb(medio));
  for (const [a, d, rr] of t.cap.slice(0, 3)){ arco(cr, x + Math.cos(a) * r * d * 0.9 - r * 0.05, y + Math.sin(a) * r * d * 0.75 - r * 0.2, r * rr * 0.45, 0, 2 * PI); preencher(cr, rgb(claro)); }
  cr.lineWidth = Math.max(0.8, r * 0.045);
  for (const [ox, oy, rr] of t.curvas){ arco(cr, x + ox * r, y + oy * r, r * rr, PI * 0.15, PI * 0.85); tracar(cr, rgb(escuro, 0.75)); }
  if (florInfo){
    const [qtd, principal, segunda, miolo, tam] = florInfo;
    t.flores.slice(0, qtd).forEach(([fx, fy, rot], j) => flor(cr, x + fx * r, y + fy * r, tam, (j + Math.floor(t.rnd * 10)) % 3 ? principal : segunda, miolo, rot));
  }
}
function arvore(cr, g, s, est, ipe){
  const [tufos, galhos] = modelo();
  const wilt = 1 - s, cf = corFolha(s), ct = corTronco(s), contornoT = mul(ct, 0.42);
  const wEst = clamp((s - 0.35) / 0.4);
  const alt = interp(ALT_TOTAL, g), ht = interp(ALT_TRONCO, g), wb = interp(LARG_BASE, g), wt = wb * 0.58;
  const cw = interp(COPA_W, g) * (0.85 + 0.15 * s), ch = interp(COPA_H, g) * (0.85 + 0.15 * s);
  const rx = cw / 2, ry = ch / 2, madura = clamp((g - 40) / 60);
  const cy = BASE_Y - alt + ry + ry * 0.45 * (1 - madura);
  const rt = interp(RAIO_TUFO, g) * (0.6 + 0.4 * s);
  const ponto = (u, v) => [BASE_X + u * rx, cy - v * ry + wilt * 10 * Math.abs(u)];
  const meia = rx + rt * 1.1, topo = cy - ry - rt * 0.8;
  const k = Math.min(1, (W / 2 - 18) / meia, (BASE_Y - 10) / (BASE_Y - topo));
  const caixa = [BASE_X - meia * k, BASE_Y - (BASE_Y - topo) * k, BASE_X + meia * k, BASE_Y];
  const caidas = Math.floor(14 * clamp(1 - s * 1.4)) + (est === 'outono' && s > 0.4 ? 5 : 0);
  if (caidas) folhasNoChao(cr, caidas, s, est, g, 11);
  cr.save(); cr.translate(BASE_X, BASE_Y); cr.scale(k, k); cr.translate(-BASE_X, -BASE_Y);
  const topoTronco = [BASE_X, BASE_Y - ht];
  const formas = [];
  for (const gl of galhos){
    const f = suave((g - gl.nasc) / 22);
    if (f <= 0) continue;
    const a = gl.ang * (1 + 0.15 * wilt);
    const alvo = ponto(gl.u * (1 + 0.1 * wilt), gl.v - 0.25 * wilt);
    const p0 = [topoTronco[0] + Math.sin(a) * wt * 0.25, topoTronco[1] + 2];
    const p3 = [p0[0] + (alvo[0] - p0[0]) * f, p0[1] + (alvo[1] - p0[1]) * f];
    const dx = p3[0] - p0[0], dy = p3[1] - p0[1];
    const p1 = [p0[0] + dx * 0.15, p0[1] + dy * 0.55], p2 = [p0[0] + dx * (0.6 + gl.curva), p3[1] - dy * 0.12];
    const w1 = wt * gl.larg * (0.5 + 0.5 * f) * 1.05, w2 = Math.max(1, w1 * 0.30);
    formas.push([p0, p1, p2, p3, w1, w2]);
    for (const rm of gl.ramos){
      const fr = suave((g - rm.nasc) / 20);
      if (fr <= 0) continue;
      const q0 = pontoBez(p0, p1, p2, p3, rm.t), alvoR = ponto(rm.u, rm.v - 0.2 * wilt);
      const q3 = [q0[0] + (alvoR[0] - q0[0]) * fr, q0[1] + (alvoR[1] - q0[1]) * fr];
      const ddx = q3[0] - q0[0], ddy = q3[1] - q0[1];
      const q1 = [q0[0] + ddx * 0.3, q0[1] + ddy * 0.5], q2 = [q0[0] + ddx * 0.7, q3[1] - ddy * 0.1];
      const wr = Math.max(1, w1 * rm.larg * (0.6 + 0.4 * fr));
      formas.push([q0, q1, q2, q3, wr, Math.max(0.8, wr * 0.35)]);
    }
  }
  const lw = Math.max(1.2, wb * 0.05);
  cr.lineWidth = lw * 2; cr.lineJoin = 'round';
  for (const fm of formas){ formaGalho(cr, ...fm); tracar(cr, rgb(contornoT)); }
  tronco(cr, wb, wt, ht); tracar(cr, rgb(contornoT));
  for (const fm of formas){ formaGalho(cr, ...fm); preencher(cr, linear(cr, fm[0][0] - fm[4], 0, fm[0][0] + fm[4], 0, [[0, mul(ct, 1.15)], [1, mul(ct, 0.85)]])); }
  tronco(cr, wb, wt, ht);
  preencher(cr, linear(cr, BASE_X - wb, 0, BASE_X + wb, 0, [[0, mul(ct, 1.30)], [0.42, mul(ct, 1.05)], [1, mul(ct, 0.70)]]));
  casca(cr, wb, wt, ht, ct);
  let dens = (0.10 + 0.95 * s) * (est === 'inverno' ? 1 - 0.40 * wEst : 1);
  if (ipe) dens *= 0.85;
  const ff = fracaoFlores(g, s, ipe);
  const [principal, segunda, miolo] = coresFlor(est, ipe);
  for (const t of tufos){
    const f = suave((g - t.nasc) / (g < 50 ? 14 : 22));
    if (f <= 0 || t.rnd >= dens) continue;
    const [x, y] = ponto(t.u, t.v);
    const r = rt * t.rmul * (0.35 + 0.65 * f);
    const base = tomEstacao(cf, s, est, t.rnd);
    const fator = [0.86, 1.0, 1.08][t.camada];
    const medio = mul(base, 1.08 * fator), escuro = mul(base, 0.60 * fator), claro = mix(medio, [0.88, 0.97, 0.50], 0.42), contorno = mul(base, 0.30);
    let info = null;
    if (ff > 0 && t.flor < ff * 1.05 && (t.camada > 0 || t.v > 0.25)){
      const qtd = 1 + Math.floor(ff * 5 * (0.5 + 0.5 * t.rnd));
      info = [qtd, principal, segunda, miolo, (2.6 + 2.2 * ff) * Math.sqrt(r / 30) * 1.25];
    }
    tufo(cr, x, y, r, t, [escuro, medio, claro, contorno], info);
  }
  if (g < 46 && s > 0.25){
    const manter = clamp((46 - g) / 20);
    for (let i = 0; i < 8; i++){
      const rr = RND_F[i + 20];
      if (rr > manter) continue;
      const y = BASE_Y - ht * (0.30 + 0.09 * i), lado = i % 2 === 0 ? 1 : -1;
      folha(cr, BASE_X + lado * wb * 0.3, y, -PI / 2 + lado * (1.0 + wilt * 0.8), 10 + 4 * rr, tomEstacao(cf, s, est, rr));
    }
  }
  cr.restore();
  return caixa;
}

/* desenha chão + planta; devolve a caixa ocupada (unidades da cena) */
function desenharArvore(cr, g, saude, est = 'verao', ipe = false){
  const s = clamp(saude / 100);
  cr.lineJoin = 'round'; cr.beginPath();
  chao(cr, g, s, est);
  if (g < 2){ semente(cr, g, s); return [BASE_X - 36, BASE_Y - 44, BASE_X + 36, BASE_Y]; }
  if (g < 6){ germinando(cr, g, s); return [BASE_X - 36, BASE_Y - 52, BASE_X + 36, BASE_Y]; }
  if (g < 26) return muda(cr, g, s, est);
  return arvore(cr, g, s, est, ipe);
}
function alturaPlanta(g){ if (g < 2) return 10; if (g < 6) return 10 + 16 * (g - 2) / 4; if (g < 26) return interp(ALT_MUDA, g); return interp(ALT_TOTAL, g); }

/* guarda a árvore numa tela em cache; o balanço é uma inclinação */
function Renderizador(){
  let chave = null, tela = null;
  const self = { caixa: [BASE_X - 34, BASE_Y - 44, BASE_X + 34, BASE_Y] };
  function garantir(px, g, s, est, ipe){
    const ch = [Math.round(px * 1000), g < 60 ? Math.round(g * 10) : Math.round(g * 5), Math.floor(s / 2), est, ipe].join('|');
    if (ch === chave) return false;
    if (!tela) tela = document.createElement('canvas');
    tela.width = Math.max(1, Math.ceil(W * px)); tela.height = Math.max(1, Math.ceil(H * px));
    const c = tela.getContext('2d'); c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, tela.width, tela.height); c.scale(px, px);
    self.caixa = desenharArvore(c, g, s, est, ipe);
    chave = ch; return true;
  }
  self.desenhar = function(cr, px, g, saude, est, ipe, inclinacao = 0){
    const mudou = garantir(px, g, saude, est, ipe);
    cr.save(); cr.translate(BASE_X, BASE_Y); cr.transform(1, 0, -inclinacao, 1, 0, 0); cr.translate(-BASE_X, -BASE_Y);
    cr.scale(1 / px, 1 / px); cr.imageSmoothingQuality = 'high'; cr.drawImage(tela, 0, 0); cr.restore();
    return mudou;
  };
  return self;
}

const API = { W, H, BASE_X, BASE_Y, Aleatorio, mix, mul, rgb, hexRgb, clamp, interp, corFolha, coresFlor, fracaoFlores, folha, flor,
  elipse, arco, preencher, tracar, linear, radial, retArredondado, desenharArvore, alturaPlanta, Renderizador };
if (typeof module !== 'undefined' && module.exports) module.exports = API;
root.PlantaDesenho = API;
})(typeof window !== 'undefined' ? window : globalThis);
