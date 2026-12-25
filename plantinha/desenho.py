# -*- coding: utf-8 -*-
"""
Desenho procedural da árvore (Cairo).

Cena: 400 x 440 unidades. A base do tronco fica na borda de baixo (200, 436).
A árvore nasce de uma semente e cresce de forma contínua: cada galho tem um
"momento de nascer" e vai se alongando; a copa se forma nas pontas e as flores
aparecem aos poucos conforme o crescimento avança. No estágio final a altura
chega a ~380 unidades (metade da tela no widget).
"""
import math
import random

import cairo

from motor import G_MAX

W, H = 620.0, 440.0
BASE_X, BASE_Y = 310.0, 436.0


# ------------------------------------------------------------------ util
def _clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def _suave(x):
    x = _clamp(x)
    return x * x * (3 - 2 * x)


def _interp(pts, x):
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def mix(a, b, t):
    t = _clamp(t)
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def mul(c, k):
    return (_clamp(c[0] * k), _clamp(c[1] * k), _clamp(c[2] * k))


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def _elipse(cr, cx, cy, rx, ry):
    cr.save()
    cr.translate(cx, cy)
    cr.scale(max(rx, 0.01), max(ry, 0.01))
    cr.arc(0, 0, 1, 0, 2 * math.pi)
    cr.restore()


def _ret_arredondado(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


# ------------------------------------------------------------------ cores
_FOLHA = [
    (0.00, (0.50, 0.40, 0.29)),
    (0.25, (0.74, 0.56, 0.22)),
    (0.55, (0.63, 0.73, 0.25)),
    (0.80, (0.36, 0.71, 0.31)),
    (1.00, (0.22, 0.66, 0.33)),
]


def cor_folha(s):
    for i in range(len(_FOLHA) - 1):
        a, ca = _FOLHA[i]
        b, cb = _FOLHA[i + 1]
        if s <= b:
            return mix(ca, cb, (s - a) / (b - a))
    return _FOLHA[-1][1]


def cor_tronco(s):
    return mix((0.53, 0.47, 0.40), (0.40, 0.27, 0.17), s)


_OUTONO = [(0.96, 0.58, 0.15), (0.88, 0.32, 0.17), (0.98, 0.76, 0.24)]


def tom_estacao(cor, s, est, r):
    w = _clamp((s - 0.35) / 0.4)
    if w <= 0:
        return cor
    if est == "outono" and r < 0.55:
        return mix(cor, _OUTONO[int(r * 97) % 3], w * (0.55 + 0.4 * r))
    if est == "inverno":
        return mix(cor, (0.80, 0.74, 0.32), w * (0.18 + 0.25 * r))
    if est == "primavera":
        return mix(cor, (0.45, 0.86, 0.33), w * 0.30)
    if est == "verao":
        return mix(cor, (0.13, 0.56, 0.27), w * 0.22)
    return cor


def cores_flor(est, ipe):
    """(principal, secundária, miolo) — a árvore é um ipê do Cerrado."""
    if ipe:
        return (0.99, 0.80, 0.10), (1.0, 0.90, 0.40), (0.85, 0.45, 0.10)        # ipê-amarelo
    if est == "inverno":
        return (0.86, 0.42, 0.74), (0.95, 0.66, 0.88), (0.99, 0.85, 0.35)       # ipê-roxo
    if est == "primavera":
        return (1.0, 0.95, 0.97), (0.98, 0.70, 0.84), (0.99, 0.85, 0.30)        # ipê-branco
    return (0.98, 0.64, 0.82), (1.0, 0.86, 0.93), (0.99, 0.85, 0.30)            # rosa


def fracao_flores(g, s, ipe=False):
    f = _clamp((g - 52) / 95.0)
    if ipe and g >= 62:
        f = _clamp(f + 0.35)
    return f * _clamp((s - 0.40) / 0.35)


# ------------------------------------------------------------------ formas
def folha(cr, x, y, ang, comp, cor, larg=0.42):
    if comp < 0.8:
        return
    cr.save()
    cr.translate(x, y)
    cr.rotate(ang)
    w = comp * larg
    cr.move_to(0, 0)
    cr.curve_to(comp * 0.22, -w, comp * 0.72, -w * 0.95, comp, 0)
    cr.curve_to(comp * 0.72, w * 0.8, comp * 0.22, w * 0.9, 0, 0)
    gr = cairo.LinearGradient(0, -w, 0, w)
    gr.add_color_stop_rgb(0, *mul(cor, 1.15))
    gr.add_color_stop_rgb(1, *mul(cor, 0.78))
    cr.set_source(gr)
    cr.fill_preserve()
    cr.set_source_rgba(*mul(cor, 0.55), 0.55)
    cr.set_line_width(max(0.45, comp * 0.03))
    cr.stroke()
    cr.move_to(comp * 0.06, 0)
    cr.curve_to(comp * 0.4, -w * 0.1, comp * 0.7, -w * 0.06, comp * 0.9, 0)
    cr.set_source_rgba(*mul(cor, 0.6), 0.65)
    cr.set_line_width(max(0.35, comp * 0.022))
    cr.stroke()
    cr.restore()


def flor(cr, x, y, raio, cor, miolo=(0.99, 0.85, 0.30), rot=0.0):
    cr.save()
    cr.translate(x, y)
    cr.rotate(rot)
    for i in range(5):
        cr.save()
        cr.rotate(i * 2 * math.pi / 5)
        cr.translate(0, -raio * 0.55)
        cr.scale(0.64, 1.0)
        cr.new_sub_path()
        cr.arc(0, 0, raio * 0.55, 0, 2 * math.pi)
        cr.restore()
    cr.set_source_rgb(*cor)
    cr.fill()
    cr.arc(0, 0, raio * 0.55, 0, 2 * math.pi)
    cr.set_source_rgba(*mul(cor, 0.80), 0.55)
    cr.fill()
    cr.arc(0, 0, raio * 0.30, 0, 2 * math.pi)
    cr.set_source_rgb(*miolo)
    cr.fill()
    cr.restore()


def _qbez(x0, y0, cx, cy, x1, y1, u):
    a, b, c = (1 - u) ** 2, 2 * (1 - u) * u, u * u
    return a * x0 + b * cx + c * x1, a * y0 + b * cy + c * y1


def _qbez_tan(x0, y0, cx, cy, x1, y1, u):
    return (2 * (1 - u) * (cx - x0) + 2 * u * (x1 - cx), 2 * (1 - u) * (cy - y0) + 2 * u * (y1 - cy))


# ------------------------------------------------------------------ curvas de crescimento
# (tudo em unidades da cena; a árvore adulta lembra a referência:
#  tronco curto e grosso, galhos em leque e copa larga em domo)
ALT_MUDA = [(6, 24), (14, 55), (26, 100)]
ALT_TOTAL = [(26, 108), (42, 150), (62, 200), (88, 262), (120, 330), (160, 392)]
ALT_TRONCO = [(26, 62), (42, 74), (62, 90), (120, 122), (160, 140)]
LARG_BASE = [(26, 5), (42, 9), (62, 15), (88, 24), (120, 36), (160, 48)]
COPA_W = [(26, 50), (42, 100), (62, 172), (88, 280), (120, 400), (160, 520)]
COPA_H = [(26, 58), (42, 92), (62, 125), (88, 172), (120, 225), (160, 282)]
RAIO_TUFO = [(26, 16), (62, 23), (120, 32), (160, 38)]

_MODELO = None


def _dentro_copa(u, v):
    """Forma da copa em coordenadas unitárias (v para cima): domo com a
    parte de baixo do centro aberta, onde aparecem os galhos."""
    if u * u + v * v > 1.0:
        return False
    return v >= -0.38 + 0.48 * (1 - abs(u)) ** 2


def _modelo():
    global _MODELO
    if _MODELO is not None:
        return _MODELO
    rng = random.Random(1281743)
    tufos = []
    for camada, qtd, rmul in ((0, 36, 1.12), (1, 24, 1.0), (2, 14, 0.86)):
        n = 0
        while n < qtd:
            u = rng.uniform(-0.96, 0.96)
            v = rng.uniform(-0.55, 0.99)
            if not _dentro_copa(u, v):
                continue
            d = u * u + v * v
            if camada == 0 and d < 0.42:
                continue
            if camada == 2 and not (-0.25 < v < 0.45 and abs(u) > 0.12):
                continue
            nasc = 10 + 125 * (abs(u) ** 1.25 * 0.72 + (0.5 - v * 0.5) * 0.08 + rng.random() * 0.20)
            if camada == 2:
                nasc += 14
            bumps = []
            for i in range(7):
                a = -math.pi + i * math.pi / 6 + rng.uniform(-0.15, 0.15)
                bumps.append((a, rng.uniform(0.48, 0.62), rng.uniform(0.42, 0.55)))
            tufos.append({
                "u": u, "v": v, "camada": camada, "rmul": rmul * rng.uniform(0.82, 1.18),
                "nasc": nasc, "rnd": rng.random(), "flor": rng.random(),
                "bumps": bumps,
                "cap": [(-math.pi * 0.95 + i * math.pi * 0.95 / 4 + rng.uniform(-0.1, 0.1),
                         rng.uniform(0.38, 0.5), rng.uniform(0.34, 0.44)) for i in range(5)],
                "flores": [(rng.uniform(-0.6, 0.6), rng.uniform(-0.75, -0.05), rng.uniform(0, 6.3))
                           for _ in range(6)],
                "curvas": [(rng.uniform(-0.45, 0.35), rng.uniform(-0.5, -0.1), rng.uniform(0.12, 0.2))
                           for _ in range(2)],
            })
            n += 1
    tufos.sort(key=lambda t: (t["camada"], -t["v"]))
    galhos = []
    angs = [-0.22, 0.24, -0.62, 0.66, -1.05, 1.08]
    nascs = [24, 24, 34, 38, 52, 58]
    largs = [0.62, 0.60, 0.52, 0.50, 0.44, 0.42]
    for a, na, lg in zip(angs, nascs, largs):
        a += rng.uniform(-0.06, 0.06)
        ue = 0.84 * a / 1.1
        ve = 0.22 + 0.48 * (1 - abs(ue))
        ramos = []
        for j, t in enumerate((0.55, 0.78)):
            du = rng.uniform(0.12, 0.25) * (1 if (j == 0) == (a > 0) else -1)
            ramos.append({"t": t, "u": max(-0.92, min(0.92, ue + du)),
                          "v": min(0.92, ve + rng.uniform(0.12, 0.3)), "nasc": na + 18 + 16 * j,
                          "larg": rng.uniform(0.38, 0.5)})
        galhos.append({"ang": a, "nasc": na, "larg": lg, "u": ue, "v": ve, "ramos": ramos,
                       "curva": rng.uniform(-0.12, 0.12)})
    _MODELO = (tufos, galhos)
    return _MODELO


# ------------------------------------------------------------------ partes
def _chao(cr, g, s, est):
    """Chão de grama clara (como na referência), na borda de baixo."""
    gg = min(g, G_MAX)
    rx = 42 + 1.35 * gg
    ry = 9 + 0.07 * gg
    cy = H + 5
    grama = (0.58, 0.80, 0.34)
    if est == "inverno":
        grama = mix(grama, (0.80, 0.74, 0.42), 0.55)
    elif est == "outono":
        grama = mix(grama, (0.72, 0.72, 0.36), 0.25)
    grama = mix(grama, (0.62, 0.55, 0.36), (1 - s) * 0.7)
    _elipse(cr, BASE_X, cy, rx, ry + 3)
    rg = cairo.RadialGradient(BASE_X, cy - ry, 2, BASE_X, cy, rx)
    rg.add_color_stop_rgb(0, *mix(grama, (1, 1, 0.85), 0.12))
    rg.add_color_stop_rgb(1, *mul(grama, 0.86))
    cr.set_source(rg)
    cr.fill()
    if g < 14:
        _elipse(cr, BASE_X, BASE_Y + 3, 18, 5)
        cr.set_source_rgb(0.40, 0.27, 0.16)
        cr.fill()
    rnd = random.Random(9)
    tufos = int(5 + rx / 22)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    escuro = mul(grama, 0.62)
    for i in range(tufos):
        x = BASE_X + rnd.uniform(-rx * 0.85, rx * 0.85)
        if abs(x - BASE_X) < 14 + 0.25 * gg * 0.3:
            x += 30 if x >= BASE_X else -30
        dx = (x - BASE_X) / rx
        ytopo = cy - (ry + 3) * math.sqrt(max(0.0, 1 - dx * dx)) + 3
        for k in range(3):
            alt = rnd.uniform(6, 11)
            inc = (k - 1) * 0.5 + rnd.uniform(-0.2, 0.2)
            cr.move_to(x + k * 2.2, ytopo)
            cr.curve_to(x + k * 2.2 + inc * 2, ytopo - alt * 0.5, x + k * 2.2 + inc * 4, ytopo - alt * 0.8,
                        x + k * 2.2 + inc * 6, ytopo - alt)
            cr.set_source_rgb(*escuro)
            cr.set_line_width(1.6)
            cr.stroke()
    if s > 0.55 and g >= 14:
        for i in range(int(2 + gg / 30)):
            x = BASE_X + rnd.uniform(-rx * 0.7, rx * 0.7)
            if abs(x - BASE_X) < 30:
                continue
            flor(cr, x, BASE_Y - rnd.uniform(0, 4), 3.0, (1, 1, 1), (0.98, 0.82, 0.25), rnd.uniform(0, 6))


def _folhas_no_chao(cr, qtd, s, est, g, seed=3):
    rnd = random.Random(seed)
    rx = 42 + 1.35 * min(g, G_MAX)
    for i in range(min(qtd, 16)):
        x = BASE_X + rnd.uniform(-rx * 0.75, rx * 0.75)
        y = BASE_Y + rnd.uniform(-3, 2)
        base = (0.55, 0.38, 0.22) if est != "outono" else _OUTONO[i % 3]
        cor = mix(cor_folha(s * 0.5), base, 0.5 + 0.4 * rnd.random())
        folha(cr, x, y, rnd.uniform(-0.4, 0.4) + (math.pi if i % 2 else 0), rnd.uniform(7, 10), cor, 0.36)


def _semente(cr, g, s):
    q = g / 2.0
    cr.save()
    cr.translate(BASE_X, BASE_Y - 3)
    cr.rotate(-0.35)
    _elipse(cr, 0, 0, 10, 6.5)
    rg = cairo.RadialGradient(-3, -2.5, 0.5, 0, 0, 10)
    rg.add_color_stop_rgb(0, 0.86, 0.66, 0.42)
    rg.add_color_stop_rgb(1, 0.50, 0.32, 0.18)
    cr.set_source(rg)
    cr.fill_preserve()
    cr.set_source_rgb(0.32, 0.20, 0.10)
    cr.set_line_width(1.0)
    cr.stroke()
    _elipse(cr, -3, -2.5, 3, 1.4)
    cr.set_source_rgba(1, 1, 1, 0.3)
    cr.fill()
    if q > 0.35:
        cr.move_to(-6, -0.5)
        cr.line_to(-2, 0.7)
        cr.line_to(1.8, -0.9)
        cr.line_to(5.5 * min(1, q), 0.5)
        cr.set_source_rgba(0.30, 0.18, 0.10, 0.85)
        cr.set_line_width(0.9)
        cr.stroke()
    cr.restore()
    if q > 0.7:
        h = 2 + 6 * (q - 0.7) / 0.3
        cr.move_to(BASE_X + 1, BASE_Y - 7)
        cr.curve_to(BASE_X + 1, BASE_Y - 7 - h, BASE_X + 3, BASE_Y - 7 - h * 1.2,
                    BASE_X + 4, BASE_Y - 7 - h * 0.9)
        cr.set_source_rgb(*cor_folha(s))
        cr.set_line_width(2)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.stroke()


def _germinando(cr, g, s):
    p = (g - 2) / 4.0
    cf = cor_folha(s)
    wilt = 1 - s
    for sx, rot in ((-15, -0.9), (14, 0.7)):
        cr.save()
        cr.translate(BASE_X + sx, BASE_Y - 1)
        cr.rotate(rot)
        cr.arc(0, 0, 5, math.pi, 2 * math.pi)
        cr.close_path()
        cr.set_source_rgb(0.62, 0.43, 0.26)
        cr.fill()
        cr.restore()
    h = 10 + 16 * p
    gancho = (1 - p) * 8
    topo = (BASE_X + gancho * 0.6 + wilt * 5, BASE_Y - h + gancho * 0.9 + wilt * 5)
    cr.move_to(BASE_X, BASE_Y)
    cr.curve_to(BASE_X, BASE_Y - h * 0.6, BASE_X + gancho * 0.2, BASE_Y - h * 1.05, *topo)
    cr.set_source_rgb(*mul(cf, 0.85))
    cr.set_line_width(2.0 + p)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.stroke()
    abre = 0.25 + 1.0 * p - wilt * 0.4
    tam = 5 + 7 * p
    for lado in (-1, 1):
        cr.save()
        cr.translate(*topo)
        cr.rotate(-math.pi / 2 + lado * (abre + 0.15) + lado * wilt * 0.8)
        _elipse(cr, tam * 0.55, 0, tam * 0.6, tam * 0.36)
        cr.set_source_rgb(*mul(cf, 1.05))
        cr.fill()
        cr.restore()


_RND_F = [random.Random(77 + i).random() for i in range(64)]


def _muda(cr, g, s, est):
    """Fase de muda: caule verde que vai lenhificando, com folhas alternadas."""
    p = (g - 6) / 20.0
    wilt = 1 - s
    cf = cor_folha(s)
    Hh = _interp(ALT_MUDA, g)
    lean = (wilt ** 1.4) * 0.30 * Hh
    queda = Hh * 0.36 * _clamp((wilt - 0.45) / 0.55)
    P0 = (BASE_X, BASE_Y)
    P1 = (BASE_X, BASE_Y - Hh * 0.45)
    P2 = (BASE_X + lean * 0.35, BASE_Y - Hh * 0.88)
    P3 = (BASE_X + lean, BASE_Y - Hh + queda)

    def bez(u):
        a, b, c, d = (1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u * u, u ** 3
        return (a * P0[0] + b * P1[0] + c * P2[0] + d * P3[0], a * P0[1] + b * P1[1] + c * P2[1] + d * P3[1])

    def tan(u):
        a, b, c = 3 * (1 - u) ** 2, 6 * (1 - u) * u, 3 * u * u
        return (a * (P1[0] - P0[0]) + b * (P2[0] - P1[0]) + c * (P3[0] - P2[0]),
                a * (P1[1] - P0[1]) + b * (P2[1] - P1[1]) + c * (P3[1] - P2[1]))

    caidas = int((2 + p * 12) * _clamp((0.5 - s) * 1.5, 0, 0.75))
    if caidas:
        _folhas_no_chao(cr, caidas, s, est, g)
    base_c = mix(mul(cf, 0.70), (0.45, 0.32, 0.20), 0.2 + 0.6 * p)
    topo_c = mul(cf, 0.82)
    w0 = 2.4 + 3.0 * p
    n_seg = 22
    pts = [bez(i / n_seg) for i in range(n_seg + 1)]
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(n_seg):
        u = i / n_seg
        cr.move_to(*pts[i])
        cr.line_to(*pts[i + 1])
        cr.set_source_rgb(*mix(base_c, topo_c, u))
        cr.set_line_width(w0 * (1 - 0.55 * u))
        cr.stroke()
    nf = 2 + p * 12
    n = int(nf)
    frac = nf - n
    for i in range(n + 1):
        tam = 1.0 if i < n else frac
        if tam < 0.08 or i < caidas:
            continue
        u = 0.22 + 0.72 * (i + 0.5) / (n + 1)
        x, y = bez(u)
        tx, ty = tan(u)
        th = math.atan2(ty, tx)
        lado = 1 if i % 2 == 0 else -1
        r = _RND_F[i]
        ang = th + lado * (0.95 + 0.3 * (r - 0.5) + wilt * 0.85)
        comp = (10 + 20 * p) * (1.0 - 0.40 * i / (n + 1)) * tam * (0.85 + 0.3 * r)
        folha(cr, x, y, ang, comp, tom_estacao(cf, s, est, r))
    tx, ty = tan(1.0)
    th = math.atan2(ty, tx)
    if s > 0.25:
        for lado in (-1, 1):
            folha(cr, P3[0], P3[1], th + lado * (0.45 + wilt * 0.6), 5 + 4 * p, mix(cf, (0.6, 0.9, 0.4), 0.3))
    return (BASE_X - 40 - lean, BASE_Y - Hh - 10, BASE_X + 40 + lean, BASE_Y)


def _forma_galho(cr, P0, P1, P2, P3, w1, w2):
    pe, pd = [], []
    for i in range(11):
        u = i / 10
        a, b, c, d = (1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u * u, u ** 3
        x = a * P0[0] + b * P1[0] + c * P2[0] + d * P3[0]
        y = a * P0[1] + b * P1[1] + c * P2[1] + d * P3[1]
        ta, tb, tc = 3 * (1 - u) ** 2, 6 * (1 - u) * u, 3 * u * u
        tx = ta * (P1[0] - P0[0]) + tb * (P2[0] - P1[0]) + tc * (P3[0] - P2[0])
        ty = ta * (P1[1] - P0[1]) + tb * (P2[1] - P1[1]) + tc * (P3[1] - P2[1])
        tl = math.hypot(tx, ty) or 1
        nx, ny = -ty / tl, tx / tl
        w = (w1 + (w2 - w1) * (u ** 0.8)) / 2
        pe.append((x + nx * w, y + ny * w))
        pd.append((x - nx * w, y - ny * w))
    cr.move_to(*pe[0])
    for q in pe[1:]:
        cr.line_to(*q)
    cr.arc(P3[0], P3[1], w2 / 2, math.atan2(pe[-1][1] - P3[1], pe[-1][0] - P3[0]),
           math.atan2(pd[-1][1] - P3[1], pd[-1][0] - P3[0]))
    for q in reversed(pd):
        cr.line_to(*q)
    cr.close_path()


def _ponto_bez(P0, P1, P2, P3, u):
    a, b, c, d = (1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u * u, u ** 3
    return (a * P0[0] + b * P1[0] + c * P2[0] + d * P3[0], a * P0[1] + b * P1[1] + c * P2[1] + d * P3[1])


def _tronco(cr, Wb, Wt, Ht, ct, contorno):
    yb, yt = BASE_Y, BASE_Y - Ht
    bx = BASE_X
    cr.move_to(bx - Wb * 1.05, yb + 3)
    cr.curve_to(bx - Wb * 0.75, yb - 1, bx - Wb * 0.55, yb - Wb * 0.15, bx - Wb * 0.5, yb - Wb * 0.42)
    cr.curve_to(bx - Wt * 0.42, yb - Ht * 0.45, bx - Wt * 0.62, yt + Ht * 0.18, bx - Wt * 0.5, yt)
    cr.line_to(bx + Wt * 0.5, yt)
    cr.curve_to(bx + Wt * 0.62, yt + Ht * 0.18, bx + Wt * 0.42, yb - Ht * 0.45, bx + Wb * 0.5, yb - Wb * 0.42)
    cr.curve_to(bx + Wb * 0.55, yb - Wb * 0.15, bx + Wb * 0.78, yb - 1, bx + Wb * 1.08, yb + 3)
    cr.close_path()


def _casca(cr, Wb, Wt, Ht, ct):
    """Riscos da casca e brilho lateral (só quando o tronco já é grosso)."""
    if Wb < 9:
        return
    rnd = random.Random(31)
    yb, yt = BASE_Y, BASE_Y - Ht
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(int(3 + Wb / 9)):
        fx = rnd.uniform(-0.32, 0.32)
        y0 = yb - Wb * 0.3 - rnd.uniform(0, Ht * 0.15)
        y1 = yt + Ht * rnd.uniform(0.15, 0.45)
        w = lambda y: Wt + (Wb * 0.62 - Wt) * (y - yt) / (yb - yt)  # noqa: E731
        cr.move_to(BASE_X + fx * w(y0), y0)
        ym = (y0 + y1) / 2
        cr.curve_to(BASE_X + (fx + 0.08) * w(ym), ym, BASE_X + (fx - 0.06) * w(ym), ym - 8,
                    BASE_X + fx * w(y1) * 0.9, y1)
        cr.set_source_rgba(*mul(ct, 0.55), 0.75)
        cr.set_line_width(max(1.0, Wb * 0.035))
        cr.stroke()
    # brilho à esquerda
    cr.move_to(BASE_X - Wb * 0.32, yb - Wb * 0.5)
    cr.curve_to(BASE_X - Wt * 0.3, yb - Ht * 0.45, BASE_X - Wt * 0.42, yt + Ht * 0.2, BASE_X - Wt * 0.33, yt + 4)
    cr.set_source_rgba(1, 0.92, 0.80, 0.16)
    cr.set_line_width(max(1.5, Wb * 0.10))
    cr.stroke()
    # nó
    cr.save()
    cr.translate(BASE_X + Wt * 0.12, yb - Ht * 0.55)
    cr.scale(1, 1.6)
    cr.arc(0, 0, max(1.5, Wb * 0.06), 0, 2 * math.pi)
    cr.restore()
    cr.set_source_rgba(*mul(ct, 0.45), 0.8)
    cr.set_line_width(1.2)
    cr.stroke()


def _tufo(cr, x, y, r, t, cores, flor_info):
    escuro, medio, claro, contorno = cores
    # base escura com contorno (estilo desenho)
    cr.new_path()
    cr.new_sub_path()
    cr.arc(x, y + r * 0.05, r * 0.62, 0, 2 * math.pi)
    for (a, d, rr) in t["bumps"]:
        cr.new_sub_path()
        cr.arc(x + math.cos(a) * r * d, y + math.sin(a) * r * d * 0.85 + r * 0.12, r * rr, 0, 2 * math.pi)
    cr.set_source_rgb(*contorno)
    cr.set_line_width(max(1.2, r * 0.07))
    cr.stroke_preserve()
    cr.set_source_rgb(*escuro)
    cr.fill()
    # topo claro com bolinhas
    cr.new_path()
    for (a, d, rr) in t["cap"]:
        cr.new_sub_path()
        cr.arc(x + math.cos(a) * r * d, y + math.sin(a) * r * d * 0.8 - r * 0.08, r * rr, 0, 2 * math.pi)
    cr.new_sub_path()
    cr.arc(x, y - r * 0.12, r * 0.44, 0, 2 * math.pi)
    cr.set_source_rgb(*medio)
    cr.fill()
    # brilhos
    for (a, d, rr) in t["cap"][:3]:
        cr.arc(x + math.cos(a) * r * d * 0.9 - r * 0.05, y + math.sin(a) * r * d * 0.75 - r * 0.2,
               r * rr * 0.45, 0, 2 * math.pi)
        cr.set_source_rgb(*claro)
        cr.fill()
    # risquinhos (detalhe de desenho)
    cr.set_line_width(max(0.8, r * 0.045))
    cr.set_source_rgba(*escuro, 0.75)
    for (ox, oy, rr) in t["curvas"]:
        cr.arc(x + ox * r, y + oy * r, r * rr, math.pi * 0.15, math.pi * 0.85)
        cr.stroke()
    if flor_info:
        qtd, principal, segunda, miolo, tam = flor_info
        for j, (fx, fy, rot) in enumerate(t["flores"][:qtd]):
            cor = principal if (j + int(t["rnd"] * 10)) % 3 else segunda
            flor(cr, x + fx * r, y + fy * r, tam, cor, miolo, rot)


def _arvore(cr, g, s, est, ipe):
    tufos, galhos = _modelo()
    wilt = 1 - s
    cf = cor_folha(s)
    ct = cor_tronco(s)
    contorno_t = mul(ct, 0.42)
    w_est = _clamp((s - 0.35) / 0.4)

    alt = _interp(ALT_TOTAL, g)
    ht = _interp(ALT_TRONCO, g)
    wb = _interp(LARG_BASE, g)
    wt = wb * 0.58
    cw = _interp(COPA_W, g) * (0.85 + 0.15 * s)
    ch = _interp(COPA_H, g) * (0.85 + 0.15 * s)
    rx, ry = cw / 2, ch / 2
    madura = _clamp((g - 40) / 60.0)
    cy = BASE_Y - alt + ry + ry * 0.45 * (1 - madura)     # copa jovem abraça o topo do caule
    rt = _interp(RAIO_TUFO, g) * (0.6 + 0.4 * s)

    def ponto(u, v):
        return BASE_X + u * rx, cy - v * ry + wilt * 10 * abs(u)

    # caixa e encaixe
    meia = rx + rt * 1.1
    topo = cy - ry - rt * 0.8
    k = min(1.0, (W / 2 - 18) / meia, (BASE_Y - 10) / (BASE_Y - topo))
    caixa = (BASE_X - meia * k, BASE_Y - (BASE_Y - topo) * k, BASE_X + meia * k, BASE_Y)

    caidas = int(14 * _clamp(1 - s * 1.4)) + (5 if est == "outono" and s > 0.4 else 0)
    if caidas:
        _folhas_no_chao(cr, caidas, s, est, g, seed=11)

    cr.save()
    cr.translate(BASE_X, BASE_Y)
    cr.scale(k, k)
    cr.translate(-BASE_X, -BASE_Y)

    # galhos (calculados primeiro para desenhar contorno + preenchimento)
    topo_tronco = (BASE_X, BASE_Y - ht)
    formas = []
    for gl in galhos:
        f = _suave((g - gl["nasc"]) / 22.0)
        if f <= 0:
            continue
        a = gl["ang"] * (1 + 0.15 * wilt)
        alvo = ponto(gl["u"] * (1 + 0.1 * wilt), gl["v"] - 0.25 * wilt)
        p0 = (topo_tronco[0] + math.sin(a) * wt * 0.25, topo_tronco[1] + 2)
        p3 = (p0[0] + (alvo[0] - p0[0]) * f, p0[1] + (alvo[1] - p0[1]) * f)
        dx, dy = p3[0] - p0[0], p3[1] - p0[1]
        p1 = (p0[0] + dx * 0.15, p0[1] + dy * 0.55)
        p2 = (p0[0] + dx * (0.6 + gl["curva"]), p3[1] - dy * 0.12)
        w1 = wt * gl["larg"] * (0.5 + 0.5 * f) * 1.05
        w2 = max(1.0, w1 * 0.30)
        formas.append((p0, p1, p2, p3, w1, w2))
        for rm in gl["ramos"]:
            fr = _suave((g - rm["nasc"]) / 20.0)
            if fr <= 0:
                continue
            q0 = _ponto_bez(p0, p1, p2, p3, rm["t"])
            alvo_r = ponto(rm["u"], rm["v"] - 0.2 * wilt)
            q3 = (q0[0] + (alvo_r[0] - q0[0]) * fr, q0[1] + (alvo_r[1] - q0[1]) * fr)
            ddx, ddy = q3[0] - q0[0], q3[1] - q0[1]
            q1 = (q0[0] + ddx * 0.3, q0[1] + ddy * 0.5)
            q2 = (q0[0] + ddx * 0.7, q3[1] - ddy * 0.1)
            wr = max(1.0, w1 * rm["larg"] * (0.6 + 0.4 * fr))
            formas.append((q0, q1, q2, q3, wr, max(0.8, wr * 0.35)))

    lw = max(1.2, wb * 0.05)
    # 1) contornos
    cr.set_source_rgb(*contorno_t)
    cr.set_line_width(lw * 2)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    for fm in formas:
        _forma_galho(cr, *fm)
        cr.stroke()
    _tronco(cr, wb, wt, ht, ct, contorno_t)
    cr.stroke()
    # 2) preenchimentos
    for fm in formas:
        _forma_galho(cr, *fm)
        lg = cairo.LinearGradient(fm[0][0] - fm[4], 0, fm[0][0] + fm[4], 0)
        lg.add_color_stop_rgb(0, *mul(ct, 1.15))
        lg.add_color_stop_rgb(1, *mul(ct, 0.85))
        cr.set_source(lg)
        cr.fill()
    _tronco(cr, wb, wt, ht, ct, contorno_t)
    lg = cairo.LinearGradient(BASE_X - wb, 0, BASE_X + wb, 0)
    lg.add_color_stop_rgb(0, *mul(ct, 1.30))
    lg.add_color_stop_rgb(0.42, *mul(ct, 1.05))
    lg.add_color_stop_rgb(1, *mul(ct, 0.70))
    cr.set_source(lg)
    cr.fill()
    _casca(cr, wb, wt, ht, ct)

    # copa: tufos nascem, crescem e enchem o domo
    dens = (0.10 + 0.95 * s) * (1 - 0.40 * w_est if est == "inverno" else 1.0)
    if ipe:
        dens *= 0.85
    ff = fracao_flores(g, s, ipe)
    principal, segunda, miolo = cores_flor(est, ipe)
    for t in tufos:
        f = _suave((g - t["nasc"]) / (14.0 if g < 50 else 22.0))
        if f <= 0 or t["rnd"] >= dens:
            continue
        x, y = ponto(t["u"], t["v"])
        r = rt * t["rmul"] * (0.35 + 0.65 * f)
        base = tom_estacao(cf, s, est, t["rnd"])
        fator = (0.86, 1.0, 1.08)[t["camada"]]
        medio = mul(base, 1.08 * fator)
        escuro = mul(base, 0.60 * fator)
        claro = mix(medio, (0.88, 0.97, 0.50), 0.42)
        contorno = mul(base, 0.30)
        info = None
        if ff > 0 and t["flor"] < ff * 1.05 and (t["camada"] > 0 or t["v"] > 0.25):
            qtd = 1 + int(ff * 5 * (0.5 + 0.5 * t["rnd"]))
            info = (qtd, principal, segunda, miolo, (2.6 + 2.2 * ff) * (r / 30.0) ** 0.5 * 1.25)
        _tufo(cr, x, y, r, t, (escuro, medio, claro, contorno), info)

    # folhas no caule enquanto a árvore ainda é jovem (somem aos poucos)
    if g < 46 and s > 0.25:
        manter = _clamp((46 - g) / 20.0)
        for i in range(8):
            rr = _RND_F[i + 20]
            if rr > manter:
                continue
            y = BASE_Y - ht * (0.30 + 0.09 * i)
            lado = 1 if i % 2 == 0 else -1
            folha(cr, BASE_X + lado * wb * 0.3, y, -math.pi / 2 + lado * (1.0 + wilt * 0.8),
                  10 + 4 * rr, tom_estacao(cf, s, est, rr))
    cr.restore()
    return caixa


def desenhar_arvore(cr, g, saude, est="verao", ipe=False):
    """Desenha chão + planta na cena. Devolve a caixa ocupada (unidades)."""
    s = _clamp(saude / 100.0)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    _chao(cr, g, s, est)
    if g < 2:
        _semente(cr, g, s)
        return (BASE_X - 36, BASE_Y - 44, BASE_X + 36, BASE_Y)
    if g < 6:
        _germinando(cr, g, s)
        return (BASE_X - 36, BASE_Y - 52, BASE_X + 36, BASE_Y)
    if g < 26:
        return _muda(cr, g, s, est)
    return _arvore(cr, g, s, est, ipe)


def altura_planta(g):
    if g < 2:
        return 10
    if g < 6:
        return 10 + 16 * (g - 2) / 4
    if g < 26:
        return _interp(ALT_MUDA, g)
    return _interp(ALT_TOTAL, g)


# ------------------------------------------------------------------ cache
class RenderizadorPlanta:
    """Guarda a árvore numa superfície em cache; o balanço é uma inclinação."""

    def __init__(self):
        self._chave = None
        self._sup = None
        self.caixa = (BASE_X - 34, BASE_Y - 44, BASE_X + 34, BASE_Y)

    def _garantir(self, px, g, s, est, ipe):
        ch = (round(px, 3), round(g, 1) if g < 60 else round(g * 5) / 5, int(s / 2), est, ipe)
        if ch == self._chave:
            return False
        w = int(math.ceil(W * px))
        h = int(math.ceil(H * px))
        sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, max(1, w), max(1, h))
        c = cairo.Context(sup)
        c.scale(px, px)
        self.caixa = desenhar_arvore(c, g, s, est, ipe)
        self._sup = sup
        self._chave = ch
        return True

    def desenhar(self, cr, px, g, saude, est, ipe, inclinacao=0.0):
        mudou = self._garantir(px, g, saude, est, ipe)
        cr.save()
        cr.translate(BASE_X, BASE_Y)
        cr.transform(cairo.Matrix(1, 0, -inclinacao, 1, 0, 0))
        cr.translate(-BASE_X, -BASE_Y)
        cr.scale(1 / px, 1 / px)
        cr.set_source_surface(self._sup, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_GOOD)
        cr.paint()
        cr.restore()
        return mudou
