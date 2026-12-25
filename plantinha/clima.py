# -*- coding: utf-8 -*-
"""
Estações (hemisfério sul / Cerrado goiano) e clima aleatório.

Tudo acontece numa cena de 240 x 300 unidades em volta da planta:
o vaso fica embaixo, com a base do caule em (120, 238).
"""
import datetime as dt
import math
import random
import time

import cairo

from desenho import altura_planta, mix, W, H, BASE_X, BASE_Y

BASE = (BASE_X, BASE_Y)

ESTACOES = {
    "verao":     ("Verão chuvoso", "☀️"),
    "outono":    ("Outono", "🍂"),
    "inverno":   ("Inverno seco", "🌾"),
    "primavera": ("Primavera", "🌸"),
}

CLIMAS = {
    "sol":        ("Ensolarado", "☀️"),
    "nublado":    ("Nublado", "☁️"),
    "garoa":      ("Garoa", "🌦️"),
    "chuva":      ("Chuva", "🌧️"),
    "tempestade": ("Tempestade", "⛈️"),
    "vento":      ("Ventania", "🌬️"),
}

# probabilidades típicas de Anápolis/GO em cada estação
PROB = {
    "verao":     {"sol": .24, "nublado": .20, "garoa": .10, "chuva": .28, "tempestade": .14, "vento": .04},
    "outono":    {"sol": .40, "nublado": .24, "garoa": .08, "chuva": .12, "tempestade": .03, "vento": .13},
    "inverno":   {"sol": .58, "nublado": .14, "garoa": .04, "chuva": .02, "tempestade": .00, "vento": .22},
    "primavera": {"sol": .34, "nublado": .20, "garoa": .08, "chuva": .20, "tempestade": .09, "vento": .09},
}

ALVOS = {  # nuvem, chuva, vento, escuro, sol
    "sol":        (0.15, 0.00, 0.10, 0.00, 1.00),
    "nublado":    (0.85, 0.00, 0.25, 0.18, 0.25),
    "garoa":      (0.75, 0.30, 0.15, 0.22, 0.10),
    "chuva":      (0.95, 0.75, 0.35, 0.42, 0.00),
    "tempestade": (1.00, 1.00, 0.85, 0.75, 0.00),
    "vento":      (0.35, 0.00, 1.00, 0.05, 0.70),
}
CHAVES = ("nuvem", "chuva", "vento", "escuro", "sol")


def estacao(d=None):
    d = d or dt.date.today()
    md = (d.month, d.day)
    if md >= (12, 21) or md < (3, 20):
        return "verao"
    if md < (6, 21):
        return "outono"
    if md < (9, 23):
        return "inverno"
    return "primavera"


def epoca_ipe(d=None):
    d = d or dt.date.today()
    return (d.month == 7 and d.day >= 20) or d.month == 8 or (d.month == 9 and d.day <= 22)


def periodo(agora=None):
    agora = agora or dt.datetime.now()
    h = agora.hour + agora.minute / 60.0
    if 5.3 <= h < 6.6:
        return "amanhecer"
    if 6.6 <= h < 17.6:
        return "dia"
    if 17.6 <= h < 18.9:
        return "entardecer"
    return "noite"


def _borda(x, y, m=34.0):
    fx = min(x, W - x) / m
    fy = min(y, H - y) / m
    f = min(fx, fy)
    return 0.0 if f <= 0 else (1.0 if f >= 1 else f)


def _ceu(per, escuro):
    if per == "noite":
        topo, base = (0.05, 0.07, 0.20), (0.16, 0.18, 0.38)
    elif per == "entardecer":
        topo, base = (0.96, 0.55, 0.38), (1.0, 0.84, 0.60)
    elif per == "amanhecer":
        topo, base = (0.97, 0.72, 0.62), (0.90, 0.90, 0.98)
    else:
        topo, base = (0.50, 0.76, 0.98), (0.86, 0.94, 1.0)
    cinza_t = (0.30, 0.33, 0.42) if per != "noite" else (0.07, 0.08, 0.14)
    cinza_b = (0.55, 0.59, 0.66) if per != "noite" else (0.16, 0.17, 0.24)
    return mix(topo, cinza_t, escuro), mix(base, cinza_b, escuro)


class Clima:
    def __init__(self):
        self.rng = random.Random()
        self.t = 0.0
        self.est = estacao()
        self.ipe = epoca_ipe()
        self.per = periodo()
        self._relogio = 0.0
        self.tipo = self._sortear()
        self.cur = dict(zip(CHAVES, ALVOS[self.tipo]))
        self.prox = time.time() + self.rng.uniform(15 * 60, 45 * 60)
        self.dir_vento = self.rng.choice((-1, 1))
        self.arco = 0.0
        self.arco_ate = 0.0
        self.raio = None
        self.flash = 0.0
        self.prox_raio = self.rng.uniform(3, 9)
        self.gotas, self.respingos, self.folhas = [], [], []
        self.brilhos, self.poeira, self.riscos = [], [], []
        r = random.Random(42)
        self.nuvens = [[r.uniform(60, W - 60), r.uniform(30, 105), r.uniform(1.2, 1.9), r.uniform(4, 9), i]
                       for i in range(6)]
        self.estrelas = [(r.uniform(30, W - 30), r.uniform(14, 260), r.uniform(0.7, 1.8), r.uniform(0, 6.3))
                         for _ in range(46)]
        self.vagalumes = [[r.uniform(W * 0.15, W * 0.85), r.uniform(200, 420), r.uniform(0, 6.3), r.uniform(0.5, 1.2)]
                          for _ in range(10)]
        self.petalas = []
        self.cor_flor = (0.98, 0.64, 0.82)
        self.frac_flor = 0.0
        self.borboletas = [(r.uniform(0, 6.3), r.uniform(0.25, 0.45), c)
                           for c in ((0.98, 0.62, 0.20), (0.55, 0.75, 1.0))]
        self.topo_planta = 400.0
        self.centro_copa = (200.0, 400.0)
        self.raio_copa = 30.0
        self.tem_folhas = False
        self.cor_folha = (0.3, 0.7, 0.3)

    # ------------------------------------------------------------ controle
    def _sortear(self):
        pr = PROB[self.est]
        x = self.rng.random() * sum(pr.values())
        for k, v in pr.items():
            x -= v
            if x <= 0:
                return k
        return "sol"

    def trocar(self, tipo=None):
        anterior = self.tipo
        novo = tipo or self._sortear()
        tentativas = 0
        while tipo is None and novo == anterior and tentativas < 4:
            novo = self._sortear()
            tentativas += 1
        self.tipo = novo
        self.prox = time.time() + self.rng.uniform(15 * 60, 50 * 60)
        self.dir_vento = self.rng.choice((-1, 1))
        if anterior in ("chuva", "garoa", "tempestade") and novo in ("sol", "nublado", "vento") \
                and self.per in ("dia", "amanhecer", "entardecer"):
            self.arco_ate = time.time() + 240

    def nome(self):
        return CLIMAS[self.tipo]

    def nome_estacao(self):
        return ESTACOES[self.est]

    @property
    def vento(self):
        return self.cur["vento"]

    def definir_planta(self, g, saude, cor_folha=None, caixa=None, cor_flor=None, frac_flor=0.0):
        if caixa:
            x0, y0, x1, _y1 = caixa
            h = BASE[1] - y0
            self.topo_planta = y0
            if g >= 40:
                self.centro_copa = ((x0 + x1) / 2, y0 + h * 0.30)
                self.raio_copa = max(20.0, (x1 - x0) * 0.40)
            else:
                self.centro_copa = (BASE[0], BASE[1] - h * 0.6)
                self.raio_copa = max(14.0, h * 0.35)
        else:
            h = altura_planta(g)
            self.topo_planta = BASE[1] - h
            self.centro_copa = (BASE[0], BASE[1] - h * 0.68)
            self.raio_copa = max(14.0, h * 0.42)
        self.tem_folhas = g >= 6 and saude > 8
        if cor_folha:
            self.cor_folha = cor_folha
        if cor_flor:
            self.cor_flor = cor_flor
        self.frac_flor = frac_flor

    def _nuvens_visiveis(self):
        qtd = self.cur["nuvem"] * 6.0
        out = []
        for nv in self.nuvens:
            vis = max(0.0, min(1.0, qtd - nv[4])) * _borda(nv[0], nv[1] + 40, 70)
            if vis > 0.35:
                out.append((nv[0], nv[1], nv[2], vis))
        return out

    # ------------------------------------------------------------ eventos
    def soltar_folhas(self, n=3, x=None, y=None):
        if not self.tem_folhas:
            return
        for _ in range(n):
            cx, cy = self.centro_copa
            px = x if x is not None else cx + self.rng.uniform(-self.raio_copa, self.raio_copa)
            py = y if y is not None else cy + self.rng.uniform(-self.raio_copa * 0.5, self.raio_copa * 0.4)
            self.folhas.append([px, py, self.rng.uniform(-12, 12), self.rng.uniform(16, 30),
                                self.rng.uniform(0, 6.3), self.rng.uniform(-3, 3), 1.0, self._cor_folha_solta()])

    def _cor_folha_solta(self):
        if self.est == "outono":
            return self.rng.choice([(0.96, 0.58, 0.15), (0.88, 0.32, 0.17), (0.98, 0.76, 0.24)])
        if self.est == "inverno":
            return mix(self.cor_folha, (0.85, 0.72, 0.30), 0.5)
        return self.cor_folha

    def brilhar(self, n=16, cor=(0.55, 0.95, 0.45)):
        cx, cy = self.centro_copa
        for _ in range(n):
            self.brilhos.append([cx + self.rng.uniform(-self.raio_copa, self.raio_copa),
                                 cy + self.rng.uniform(-10, self.raio_copa * 0.8),
                                 self.rng.uniform(-8, 8), self.rng.uniform(-48, -24),
                                 1.0, self.rng.uniform(3.0, 5.5), cor])

    # ------------------------------------------------------------ passo
    def passo(self, dts):
        dts = min(dts, 0.2)
        self.t += dts
        self._relogio -= dts
        if self._relogio <= 0:
            self._relogio = 15.0
            self.est = estacao()
            self.ipe = epoca_ipe()
            self.per = periodo()
            if time.time() >= self.prox:
                self.trocar()
        alvo = dict(zip(CHAVES, ALVOS[self.tipo]))
        k = min(1.0, dts * 0.35)
        for c in CHAVES:
            self.cur[c] += (alvo[c] - self.cur[c]) * k
        alvo_arco = 1.0 if time.time() < self.arco_ate and self.per != "noite" else 0.0
        self.arco += (alvo_arco - self.arco) * min(1.0, dts * 0.4)

        rng = self.rng
        vx_vento = self.dir_vento * self.cur["vento"] * 140
        # chuva
        taxa = self.cur["chuva"] * 130
        n = int(taxa * dts) + (1 if rng.random() < (taxa * dts) % 1 else 0)
        fontes = self._nuvens_visiveis()
        for _ in range(n if fontes else 0):
            nx, ny, nk, a = rng.choice(fontes)
            self.gotas.append([nx + rng.uniform(-30, 30) * nk, ny + 12 * nk, rng.uniform(420, 540),
                               rng.uniform(8, 14), rng.random() < 0.5])
        vivas = []
        for gt in self.gotas:
            gt[0] += vx_vento * dts
            gt[1] += gt[2] * dts
            chao = H - 5
            if gt[1] >= chao:
                if rng.random() < 0.35:
                    self.respingos.append([gt[0], chao, 0.0])
            elif gt[1] < H:
                vivas.append(gt)
        self.gotas = vivas[-420:]
        for rp in self.respingos:
            rp[2] += dts * 3.5
        self.respingos = [rp for rp in self.respingos if rp[2] < 1.0]

        # raios
        if self.tipo == "tempestade" and self.cur["chuva"] > 0.6:
            self.prox_raio -= dts
            if self.prox_raio <= 0:
                self.prox_raio = rng.uniform(4, 12)
                fontes = self._nuvens_visiveis()
                if not fontes:
                    fontes = [(W * 0.2, 60, 1, 1)]
                nx, ny, nk, _a = rng.choice(fontes)
                x = nx + rng.uniform(-15, 15)
                pts, y = [(x, ny + 14.0)], ny + 14.0
                while y < 260:
                    y += rng.uniform(18, 30)
                    x += rng.uniform(-16, 16)
                    pts.append((x, y))
                self.raio = [pts, 0.22]
                self.flash = 1.0
        if self.raio:
            self.raio[1] -= dts
            if self.raio[1] <= 0:
                self.raio = None
        self.flash = max(0.0, self.flash - dts * 2.2)

        # nuvens
        for nv in self.nuvens:
            nv[0] += (nv[3] * (1 + self.cur["vento"] * 3)) * (self.dir_vento or 1) * dts
            if nv[0] > W + 60:
                nv[0] = -60
            elif nv[0] < -60:
                nv[0] = W + 60

        # folhas ao vento / outono
        if self.tem_folhas:
            taxa_f = self.cur["vento"] * 1.1 + (0.18 if self.est == "outono" else 0.0)
            if rng.random() < taxa_f * dts:
                self.soltar_folhas(1)
        for f in self.folhas:
            f[2] += (vx_vento * 0.6 - f[2]) * min(1, dts)
            f[0] += (f[2] + math.sin(self.t * 2 + f[4]) * 10) * dts
            f[1] += f[3] * dts
            f[4] += f[5] * dts
            if f[1] > H - 8:
                f[1] = H - 8
                f[3] = 0
                f[2] *= 0.9
                f[6] -= dts * 0.5
        self.folhas = [f for f in self.folhas if f[6] > 0 and -20 < f[0] < W + 20][-40:]

        # pétalas caindo da copa florida
        if self.frac_flor > 0.05 and rng.random() < self.frac_flor * (0.7 + self.cur["vento"] * 2) * dts:
            cx, cy = self.centro_copa
            self.petalas.append([cx + rng.uniform(-self.raio_copa, self.raio_copa),
                                 cy + rng.uniform(-self.raio_copa * 0.3, self.raio_copa * 0.5),
                                 rng.uniform(-6, 6), rng.uniform(10, 18), rng.uniform(0, 6.3), 1.0])
        for p in self.petalas:
            p[2] += (vx_vento * 0.7 - p[2]) * min(1, dts)
            p[0] += (p[2] + math.sin(self.t * 1.6 + p[4]) * 14) * dts
            p[1] += p[3] * dts
            p[4] += dts * 2.5
            if p[1] > H - 6:
                p[1] = H - 6
                p[3] = 0
                p[5] -= dts * 0.35
        self.petalas = [p for p in self.petalas if p[5] > 0 and -20 < p[0] < W + 20][-50:]

        # poeira (seca)
        if self.est == "inverno" and self.cur["vento"] > 0.4 and rng.random() < self.cur["vento"] * 6 * dts:
            self.poeira.append([rng.uniform(W * 0.1, W * 0.9), rng.uniform(300, 430),
                                rng.uniform(0.6, 1.8), 1.0])
        for p in self.poeira:
            p[0] += vx_vento * 0.9 * dts
            p[1] += math.sin(self.t * 3 + p[2]) * 6 * dts
            p[3] -= dts * 0.25
        self.poeira = [p for p in self.poeira if p[3] > 0 and -5 < p[0] < W + 5][-60:]

        # riscos de vento
        if self.cur["vento"] > 0.55 and rng.random() < self.cur["vento"] * 1.4 * dts:
            self.riscos.append([rng.uniform(W * 0.1, W * 0.6) if self.dir_vento > 0 else rng.uniform(W * 0.4, W * 0.9),
                                rng.uniform(90, 400), rng.uniform(35, 75), 0.0])
        for r_ in self.riscos:
            r_[0] += vx_vento * 1.8 * dts
            r_[3] += dts * 0.9
        self.riscos = [r_ for r_ in self.riscos if r_[3] < 1.0]

        # brilhos de crescimento
        for b in self.brilhos:
            b[0] += b[2] * dts
            b[1] += b[3] * dts
            b[4] -= dts * 0.55
        self.brilhos = [b for b in self.brilhos if b[4] > 0]

        # vagalumes
        for v in self.vagalumes:
            v[2] += dts * v[3]
            v[0] += math.cos(v[2] * 1.3) * 9 * dts
            v[1] += math.sin(v[2] * 0.9) * 7 * dts
            v[0] = min(W - 40, max(40, v[0]))
            v[1] = min(425, max(170, v[1]))

    # ------------------------------------------------------------ desenho
    def desenhar_fundo(self, cr, opaco=False):
        noite = self.per == "noite"
        esc = self.cur["escuro"]
        topo, base = _ceu(self.per, esc)
        if opaco:
            lg = cairo.LinearGradient(0, 0, 0, H)
            lg.add_color_stop_rgb(0, *topo)
            lg.add_color_stop_rgb(1, *base)
            cr.rectangle(0, 0, W, H)
            cr.set_source(lg)
            cr.fill()
            # morrinho de grama
            cr.save()
            cr.translate(W / 2, H + 40)
            cr.scale(1.0, 0.16)
            cr.arc(0, 0, W * 0.75, 0, 2 * math.pi)
            cr.restore()
            grama = mix((0.40, 0.70, 0.35), (0.62, 0.62, 0.38), 0.6 if self.est == "inverno" else 0.0)
            if noite:
                grama = mix(grama, (0.05, 0.10, 0.12), 0.65)
            cr.set_source_rgb(*mix(grama, (0.3, 0.33, 0.36), esc * 0.5))
            cr.fill()
        # no widget não há fundo: nuvens, sol e chuva são objetos soltos na área de trabalho

        if self.flash > 0 and self.raio:
            pts = self.raio[0]
            fx, fy = pts[len(pts) // 2]
            rg = cairo.RadialGradient(fx, fy, 0, fx, fy, 90)
            rg.add_color_stop_rgba(0, 0.92, 0.94, 1.0, 0.45 * self.flash)
            rg.add_color_stop_rgba(1, 0.92, 0.94, 1.0, 0)
            cr.arc(fx, fy, 90, 0, 2 * math.pi)
            cr.set_source(rg)
            cr.fill()

        # estrelas
        if noite:
            vis = 1.0 - self.cur["nuvem"] * 0.85
            for (x, y, r, fase) in self.estrelas:
                d = math.hypot((x - W / 2) / (W * 0.48), (y - 150) / 160)
                a = vis * (0.55 + 0.45 * math.sin(self.t * 1.7 + fase)) * max(0.0, min(1.0, (1.05 - d) * 2.5))
                if a > 0.02:
                    cr.arc(x, y, r, 0, 2 * math.pi)
                    cr.set_source_rgba(1, 1, 0.92, a)
                    cr.fill()

        # sol / lua
        if noite:
            self._lua(cr, W - 80, 62, 1.0 - self.cur["nuvem"] * 0.6)
        else:
            if self.per == "dia":
                sx, sy, cor = W - 80, 66, (1.0, 0.86, 0.30)
            elif self.per == "entardecer":
                sx, sy, cor = W - 70, 150, (1.0, 0.56, 0.25)
            else:
                sx, sy, cor = 70, 150, (1.0, 0.70, 0.45)
            self._sol(cr, sx, sy, cor, max(self.cur["sol"], 0.15) * (1 - esc * 0.8))

        # arco-íris
        if self.arco > 0.02:
            cores = [(0.93, 0.27, 0.27), (0.98, 0.58, 0.20), (0.99, 0.87, 0.25),
                     (0.35, 0.78, 0.40), (0.30, 0.60, 0.95), (0.55, 0.40, 0.90)]
            cr.set_line_width(6.0)
            passos = 36
            for i, c in enumerate(cores):
                for j in range(passos):
                    a0 = math.pi * (1.10 + 0.80 * j / passos)
                    a1 = math.pi * (1.10 + 0.80 * (j + 1) / passos)
                    fade = math.sin(math.pi * (j + 0.5) / passos) ** 0.8
                    cr.arc(W / 2, 500, 280 - i * 6.0, a0, a1 + 0.004)
                    cr.set_source_rgba(*c, 0.34 * self.arco * fade)
                    cr.stroke()

        # nuvens
        qtd = self.cur["nuvem"] * 6.0
        for nv in self.nuvens:
            vis = max(0.0, min(1.0, qtd - nv[4]))
            if vis > 0.01:
                self._nuvem(cr, nv[0], nv[1], nv[2], vis * _borda(nv[0], nv[1] + 40, 70), noite, esc)

        self._gotas(cr, False)

    def desenhar_frente(self, cr):
        self._gotas(cr, True)
        for (x, y, k) in self.respingos:
            a = (1 - k) * 0.6 * _borda(x, y - 5, 10)
            cr.set_source_rgba(0.80, 0.88, 1.0, a)
            cr.set_line_width(0.8)
            cr.arc(x, y, 1.5 + k * 4.5, math.pi * 1.1, math.pi * 1.9)
            cr.stroke()
        # riscos de vento
        for (x, y, comp, k) in self.riscos:
            a = math.sin(k * math.pi) * 0.45 * _borda(x, y)
            if a <= 0.01:
                continue
            d = self.dir_vento
            cr.move_to(x, y)
            cr.curve_to(x - d * comp * 0.4, y - 4, x - d * comp * 0.7, y + 3, x - d * comp, y)
            cr.set_source_rgba(1, 1, 1, a)
            cr.set_line_width(1.2)
            cr.stroke()
        # poeira
        for (x, y, r, a) in self.poeira:
            cr.arc(x, y, r, 0, 2 * math.pi)
            cr.set_source_rgba(0.86, 0.76, 0.58, a * 0.6 * _borda(x, y))
            cr.fill()
        # pétalas
        for (x, y, _vx, _vy, rot, a) in self.petalas:
            cr.save()
            cr.translate(x, y)
            cr.rotate(rot)
            cr.scale(1.0, 0.55 + 0.35 * math.sin(rot * 1.7))
            cr.arc(0, 0, 3.0, 0, 2 * math.pi)
            cr.restore()
            cr.set_source_rgba(*self.cor_flor, 0.9 * a * _borda(x, y, 12))
            cr.fill()
        # folhas soltas
        for (x, y, _vx, _vy, rot, _vr, a, cor) in self.folhas:
            cr.save()
            cr.translate(x, y)
            cr.rotate(rot)
            cr.scale(1.0, 0.45)
            cr.arc(0, 0, 4.2, 0, 2 * math.pi)
            cr.restore()
            cr.set_source_rgba(*cor, a * _borda(x, y, 12))
            cr.fill()
        # borboletas
        if self.per == "dia" and self.cur["chuva"] < 0.15 and \
                (self.est == "primavera" or (self.est == "verao" and self.tipo == "sol")) and self.tem_folhas:
            for (fase, vel, cor) in self.borboletas:
                self._borboleta(cr, fase, vel, cor)
        # vagalumes
        if self.per == "noite" and self.est in ("verao", "primavera") and self.cur["chuva"] < 0.3:
            for (x, y, fase, _v) in self.vagalumes:
                a = max(0.0, math.sin(self.t * 2.1 + fase * 3)) * 0.9
                if a > 0.05:
                    rg = cairo.RadialGradient(x, y, 0, x, y, 6)
                    rg.add_color_stop_rgba(0, 1.0, 0.95, 0.45, a)
                    rg.add_color_stop_rgba(1, 0.9, 1.0, 0.3, 0)
                    cr.arc(x, y, 6, 0, 2 * math.pi)
                    cr.set_source(rg)
                    cr.fill()
        # brilhos (crescimento)
        for (x, y, _vx, _vy, a, r, cor) in self.brilhos:
            self._estrelinha(cr, x, y, r, cor, a)
        # raio
        if self.raio:
            pts, vida = self.raio
            for lw, alpha in ((4.0, 0.25), (1.6, 0.95)):
                cr.move_to(*pts[0])
                for p in pts[1:]:
                    cr.line_to(*p)
                cr.set_source_rgba(1.0, 1.0, 0.85, alpha * min(1, vida * 6))
                cr.set_line_width(lw)
                cr.stroke()

    # ------------------------------------------------------------ peças
    def _gotas(self, cr, frente):
        if not self.gotas:
            return
        vx = self.dir_vento * self.cur["vento"] * 140
        noite = self.per == "noite"
        cor = (0.75, 0.84, 1.0) if not noite else (0.60, 0.68, 0.90)
        cr.set_line_width(1.1 if frente else 0.8)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for (x, y, vy, comp, f) in self.gotas:
            if f != frente:
                continue
            a = (0.65 if frente else 0.4) * _borda(x, y)
            if a <= 0.02:
                continue
            k = comp / vy
            cr.move_to(x, y)
            cr.line_to(x - vx * k, y - comp)
            cr.set_source_rgba(*cor, a)
            cr.stroke()

    def _sol(self, cr, x, y, cor, a):
        if a <= 0.02:
            return
        rg = cairo.RadialGradient(x, y, 4, x, y, 52)
        rg.add_color_stop_rgba(0, *cor, 0.55 * a)
        rg.add_color_stop_rgba(1, *cor, 0)
        cr.arc(x, y, 52, 0, 2 * math.pi)
        cr.set_source(rg)
        cr.fill()
        cr.save()
        cr.translate(x, y)
        cr.rotate(self.t * 0.15)
        for i in range(12):
            cr.rotate(math.pi / 6)
            cr.move_to(16, -1.6)
            cr.line_to(25 + 3 * math.sin(self.t * 2 + i), 0)
            cr.line_to(16, 1.6)
            cr.close_path()
            cr.set_source_rgba(*cor, 0.75 * a)
            cr.fill()
        cr.restore()
        rg2 = cairo.RadialGradient(x - 4, y - 4, 1, x, y, 13)
        rg2.add_color_stop_rgba(0, 1, 0.98, 0.85, a)
        rg2.add_color_stop_rgba(1, *cor, a)
        cr.arc(x, y, 13, 0, 2 * math.pi)
        cr.set_source(rg2)
        cr.fill()

    def _lua(self, cr, x, y, a):
        rg = cairo.RadialGradient(x, y, 6, x, y, 36)
        rg.add_color_stop_rgba(0, 0.85, 0.90, 1.0, 0.35 * a)
        rg.add_color_stop_rgba(1, 0.85, 0.90, 1.0, 0)
        cr.arc(x, y, 36, 0, 2 * math.pi)
        cr.set_source(rg)
        cr.fill()
        cr.save()
        cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        cr.arc(x, y, 11, 0, 2 * math.pi)
        cr.new_sub_path()
        cr.arc(x + 5.5, y - 3.5, 9.5, 0, 2 * math.pi)
        cr.clip()
        cr.arc(x, y, 11, 0, 2 * math.pi)
        cr.set_source_rgba(0.98, 0.96, 0.85, 0.95 * a)
        cr.fill()
        cr.restore()

    def _nuvem(self, cr, x, y, k, a, noite, esc):
        cor = mix((1, 1, 1), (0.55, 0.58, 0.66), esc)
        if noite:
            cor = mix(cor, (0.25, 0.28, 0.40), 0.6)
        partes = ((-18, 4, 11), (-5, -4, 14), (10, -1, 12), (22, 5, 9), (2, 7, 12))
        cr.save()
        cr.translate(x, y)
        cr.scale(k, k)
        for (dx, dy, r) in partes:
            cr.new_sub_path()
            cr.arc(dx + 1.5, dy + 3, r, 0, 2 * math.pi)
        cr.set_source_rgba(*mix(cor, (0.4, 0.45, 0.55), 0.35), 0.45 * a)
        cr.fill()
        for (dx, dy, r) in partes:
            cr.new_sub_path()
            cr.arc(dx, dy, r, 0, 2 * math.pi)
        cr.set_source_rgba(*cor, 0.92 * a)
        cr.fill()
        cr.restore()

    def _borboleta(self, cr, fase, vel, cor):
        cx, cy = self.centro_copa
        r = self.raio_copa + 18
        ang = self.t * vel + fase
        x = cx + math.cos(ang) * r
        y = cy + math.sin(ang * 1.7) * r * 0.45 - 6
        bate = abs(math.sin(self.t * 11 + fase))
        a = _borda(x, y)
        cr.save()
        cr.translate(x, y)
        cr.rotate(math.sin(ang) * 0.3)
        cr.scale(1.5, 1.5)
        for lado in (-1, 1):
            cr.save()
            cr.scale(lado * (0.35 + 0.65 * bate), 1)
            cr.arc(3.2, -1.5, 3.2, 0, 2 * math.pi)
            cr.set_source_rgba(*cor, 0.95 * a)
            cr.fill()
            cr.arc(2.6, 2.6, 2.1, 0, 2 * math.pi)
            cr.set_source_rgba(*mix(cor, (1, 1, 1), 0.3), 0.95 * a)
            cr.fill()
            cr.restore()
        cr.rectangle(-0.5, -3, 1, 6.5)
        cr.set_source_rgba(0.2, 0.15, 0.1, a)
        cr.fill()
        cr.restore()

    @staticmethod
    def _estrelinha(cr, x, y, r, cor, a):
        cr.save()
        cr.translate(x, y)
        cr.move_to(0, -r)
        for i in range(1, 8):
            ang = i * math.pi / 4
            rr = r if i % 2 == 0 else r * 0.35
            cr.line_to(math.sin(ang) * rr, -math.cos(ang) * rr)
        cr.close_path()
        cr.set_source_rgba(*cor, max(0.0, a))
        cr.fill()
        cr.restore()
