# -*- coding: utf-8 -*-
"""
Plantinha de Estudos — versão para a área de trabalho do Windows.

A árvore fica fixa na borda de baixo da tela, por trás das outras janelas,
com o mesmo desenho, estações e clima da Plantinha original (desenho.py e
clima.py). Ela cresce com o que você registra em Estudos no Mapa Mental:
os dados vêm do repositório de dados no GitHub (os mesmos do PC e do celular).

  Clique na árvore ........ abre o Mapa Mental
  Botão direito ........... menu (atualizar, clima, tamanho, opacidade, iniciar com o Windows, sair)
  Ctrl + rodinha .......... deixa a planta mais clara ou mais forte (opacidade de 5 em 5%)

Uso:
  pythonw plantinha_windows.py              abre a árvore
  python  plantinha_windows.py --instalar   atalhos no menu Iniciar e na inicialização
  python  plantinha_windows.py --desinstalar
"""
import base64
import ctypes
import ctypes.wintypes as wt
import datetime as dt
import json
import math
import os
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.request
import webbrowser

PASTA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # mapa-mental\plantinha
sys.path.insert(0, PASTA)

import cairo  # noqa: E402

import clima as clima_mod  # noqa: E402
import motor  # noqa: E402
from desenho import RenderizadorPlanta, cor_folha, cores_flor, fracao_flores, _ret_arredondado, W as W_CENA, H as H_CENA  # noqa: E402

APP_URL = "https://flips794.github.io/mapa-mental/"
REPO = "Flips794/mapa-mental-dados"
LOCAL = os.path.join(os.environ.get("LOCALAPPDATA", PASTA), "PlantinhaEstudos")
ARQ_CACHE = os.path.join(LOCAL, "cache-estudos.json")
ARQ_CONFIG = os.path.join(LOCAL, "config-windows.json")
ALTURA_ARVORE = 392.0
PLACA = (95.0, 372.0, 112.0, 42.0)
os.makedirs(LOCAL, exist_ok=True)

# ====================================================================== Win32
user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)

WS_POPUP = 0x80000000
WS_EX_LAYERED, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x00080000, 0x00000080, 0x08000000
WM_DESTROY, WM_TIMER, WM_MOUSEMOVE, WM_LBUTTONUP, WM_RBUTTONUP = 0x0002, 0x0113, 0x0200, 0x0202, 0x0205
WM_MOUSELEAVE, WM_WINDOWPOSCHANGING, WM_DISPLAYCHANGE, WM_SETTINGCHANGE = 0x02A3, 0x0046, 0x007E, 0x001A
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010
HWND_BOTTOM = 1
ULW_ALPHA, AC_SRC_OVER, AC_SRC_ALPHA = 2, 0, 1
MF_STRING, MF_SEPARATOR, MF_CHECKED, MF_GRAYED = 0x0, 0x800, 0x8, 0x1
TPM_RETURNCMD, TPM_RIGHTBUTTON = 0x0100, 0x0002
MF_POPUP, WM_MOUSEWHEEL, MK_CONTROL = 0x10, 0x020A, 0x0008
OPACIDADES = (1.0, 0.85, 0.7, 0.55, 0.4, 0.25)      # opções do menu "Opacidade"
TME_LEAVE = 0x00000002


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("style", wt.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON), ("hCursor", wt.HANDLE),
                ("hbrBackground", wt.HBRUSH), ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR), ("hIconSm", wt.HICON)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
                ("biBitCount", wt.WORD), ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte), ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]


class WINDOWPOS(ctypes.Structure):
    _fields_ = [("hwnd", wt.HWND), ("hwndInsertAfter", wt.HWND), ("x", ctypes.c_int), ("y", ctypes.c_int),
                ("cx", ctypes.c_int), ("cy", ctypes.c_int), ("flags", wt.UINT)]


class TRACKMOUSEEVENT(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("dwFlags", wt.DWORD), ("hwndTrack", wt.HWND), ("dwHoverTime", wt.DWORD)]


class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]
user32.CreateWindowExW.restype = wt.HWND
user32.UpdateLayeredWindow.argtypes = [wt.HWND, wt.HDC, ctypes.POINTER(wt.POINT), ctypes.POINTER(wt.SIZE), wt.HDC,
                                       ctypes.POINTER(wt.POINT), wt.COLORREF, ctypes.POINTER(BLENDFUNCTION), wt.DWORD]
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]
user32.TrackPopupMenu.argtypes = [wt.HMENU, wt.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HWND, wt.LPVOID]
user32.AppendMenuW.argtypes = [wt.HMENU, wt.UINT, ctypes.c_size_t, wt.LPCWSTR]
user32.CreatePopupMenu.restype = wt.HMENU
user32.LoadCursorW.argtypes = [wt.HINSTANCE, ctypes.c_void_p]
user32.LoadCursorW.restype = wt.HANDLE
user32.GetDC.restype = wt.HDC
gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
gdi32.CreateCompatibleDC.restype = wt.HDC
gdi32.CreateDIBSection.argtypes = [wt.HDC, ctypes.c_void_p, wt.UINT, ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD]
gdi32.CreateDIBSection.restype = wt.HBITMAP
gdi32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
gdi32.SelectObject.restype = wt.HGDIOBJ
gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]
kernel32.LocalFree.argtypes = [ctypes.c_void_p]
kernel32.GetModuleHandleW.restype = wt.HMODULE


def _dpi():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


# ====================================================================== chave do GitHub (guardada com DPAPI)
def _dpapi(dados, cifrar):
    buf = ctypes.create_string_buffer(dados, len(dados))
    ent = DATA_BLOB(len(dados), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    sai = DATA_BLOB()
    fn = crypt32.CryptProtectData if cifrar else crypt32.CryptUnprotectData
    if not fn(ctypes.byref(ent), None, None, None, None, 0, ctypes.byref(sai)):
        return None
    try:
        return ctypes.string_at(sai.pbData, sai.cbData)
    finally:
        kernel32.LocalFree(sai.pbData)


def ler_config():
    try:
        with open(ARQ_CONFIG, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def gravar_config(c):
    tmp = ARQ_CONFIG + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ARQ_CONFIG)


def obter_token():
    c = ler_config()
    if c.get("token"):
        t = _dpapi(base64.b64decode(c["token"]), False)
        if t:
            return t.decode("utf-8")
    try:     # quem já entrou no GitHub CLI neste PC não precisa colar chave
        r = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=10, creationflags=0x08000000)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def pedir_token():
    """Janela simples para colar a chave (o texto não aparece na tela)."""
    import tkinter as tk
    from tkinter import simpledialog
    raiz = tk.Tk()
    raiz.withdraw()
    raiz.attributes("-topmost", True)
    t = simpledialog.askstring(
        "Plantinha de Estudos",
        "Cole a chave (token) do GitHub com acesso ao repositório\n" + REPO + "\n(a mesma que você usa no Mapa Mental):",
        show="*", parent=raiz)
    raiz.destroy()
    if t and t.strip():
        c = ler_config()
        c["token"] = base64.b64encode(_dpapi(t.strip().encode("utf-8"), True)).decode("ascii")
        gravar_config(c)
        return True
    return False


# ====================================================================== dados (repositório do Mapa Mental)
def _api(caminho, token, raw=True):
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/contents/{caminho}",
        headers={"Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json",
                 "Authorization": "Bearer " + token, "User-Agent": "plantinha-windows",
                 "X-GitHub-Api-Version": "2022-11-28"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def baixar_estudos(token):
    bruto = {"quando": dt.datetime.now().isoformat(timespec="seconds")}
    for nome in ("plantinha", "itens", "simulados", "metas"):
        bruto[nome] = _api(f"estudos/{nome}.json", token)
    meses = _api("estudos/sessoes", token, raw=False) or []
    bruto["sessoes"] = [_api("estudos/sessoes/" + m["name"], token) for m in meses
                        if isinstance(m, dict) and m.get("name", "").endswith(".json")]
    tmp = ARQ_CACHE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(bruto, f, ensure_ascii=False)
    os.replace(tmp, ARQ_CACHE)
    return bruto


def ler_cache():
    try:
        with open(ARQ_CACHE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _ativos(col):
    return [r for r in ((col or {}).get("registros") or {}).values() if isinstance(r, dict) and not r.get("excluida")]


def _slug(t):
    t = unicodedata.normalize("NFD", t or "").encode("ascii", "ignore").decode().lower()
    return "-".join("".join(c if c.isalnum() else " " for c in t).split())[:30]


def calcular(bruto):
    """Mesmas regras do app (plantinha-core.js = motor.py): monta os dias e simula."""
    d = motor.Dados(os.path.join(LOCAL, "estado-motor.json"))
    cfg_reg = next((r for r in _ativos((bruto or {}).get("plantinha")) if r.get("id") == "config"), {}) or {}
    for k in motor.CONFIG_PADRAO:
        if k in cfg_reg:
            d.d["config"][k] = cfg_reg[k]
    itens = {r.get("id"): r for r in _ativos((bruto or {}).get("itens"))}
    dias = {}

    def dia(k):
        return dias.setdefault(k, {"concluido": [], "agenda": [], "nota": ""})
    for col in (bruto or {}).get("sessoes") or []:
        for s in _ativos(col):
            if not s.get("data"):
                continue
            it = itens.get(s.get("itemId")) or {}
            materia = it.get("materia") or s.get("materia") or it.get("texto") or "Outros"
            q = s.get("questoes") or {}
            dia(s["data"])["concluido"].append({
                "categoria": "m:" + _slug(materia), "tipo": "revisao" if s.get("tipo") == "revisao" else "estudo",
                "minutos": s.get("minutos") or 0, "questoes": q.get("feitas") or 0, "acertos": q.get("acertos") or 0})
    for s in _ativos((bruto or {}).get("simulados")):
        if s.get("tipoRegistro") == "criterio" or not s.get("data"):
            continue
        dia(s["data"])["concluido"].append({"categoria": "simulado", "tipo": "questoes", "minutos": s.get("minutos") or 0,
                                             "questoes": s.get("questoes") or 0, "acertos": s.get("acertos") or 0})
    d.d["dias"] = dias
    d.d["metas"] = _ativos((bruto or {}).get("metas"))
    hoje = motor.chave(motor.hoje())
    ini = cfg_reg.get("inicio")
    for k in dias:
        if not ini or k < ini:
            ini = k
    d.d["inicio"] = ini if ini and ini <= hoje else hoje
    return d.simular()


# ====================================================================== a janela
class Plantinha:
    def __init__(self):
        self.cfg = ler_config()
        self.lock = threading.Lock()
        self.clima = clima_mod.Clima()
        self.render = RenderizadorPlanta()
        bruto = ler_cache()
        self.estado = calcular(bruto)
        self.erro = None
        self._atualizar_ja = False
        uv = self.cfg.get("ultimo_visto") or {}
        self.anim = {"g": float(uv.get("g", self.estado["g"])), "s": float(uv.get("s", self.estado["saude"])), "agito": 0.0}
        self.hover = False
        self.mouse = None
        self.t_ant = time.monotonic()
        self.quadro = 0
        self.hbmp = None
        self._criar_janela()
        self._ajustar()
        user32.ShowWindow(self.hwnd, 4)          # SW_SHOWNOACTIVATE
        user32.SetTimer(self.hwnd, 1, 50, None)  # ~20 quadros por segundo
        threading.Thread(target=self._laco_dados, daemon=True).start()

    # ---------- janela
    def _criar_janela(self):
        self._proc = WNDPROC(self._wndproc)
        hinst = kernel32.GetModuleHandleW(None)
        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self._proc
        wc.hInstance = hinst
        wc.hCursor = user32.LoadCursorW(None, ctypes.c_void_p(32649))      # mãozinha
        wc.lpszClassName = "PlantinhaEstudosWindows"
        user32.RegisterClassExW(ctypes.byref(wc))
        self.hwnd = user32.CreateWindowExW(WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE, wc.lpszClassName,
                                           "Plantinha de Estudos", WS_POPUP, 0, 0, 10, 10, None, None, hinst, None)
        self.hdc_tela = user32.GetDC(None)
        self.hdc_mem = gdi32.CreateCompatibleDC(self.hdc_tela)

    def _ajustar(self):
        rc = wt.RECT()
        user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rc), 0)       # área de trabalho (sem a barra de tarefas)
        alt_tela = user32.GetSystemMetrics(1)
        fator = max(0.6, min(1.4, float(self.cfg.get("tamanho", 1.0))))
        self.k = (alt_tela * 0.5 / ALTURA_ARVORE) * fator
        self.w, self.h = int(W_CENA * self.k), int(H_CENA * self.k)
        x = self.cfg.get("x")
        if x is None:
            x = rc.right - self.w - 10
        self.x = int(max(rc.left - self.w // 3, min(int(x), rc.right - (2 * self.w) // 3)))
        self.y = rc.bottom - self.h
        if self.hbmp:
            gdi32.DeleteObject(self.hbmp)
        bmi = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), self.w, -self.h, 1, 32, 0, 0, 0, 0, 0, 0)
        bits = ctypes.c_void_p()
        self.hbmp = gdi32.CreateDIBSection(self.hdc_mem, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
        gdi32.SelectObject(self.hdc_mem, self.hbmp)
        stride = self.w * 4
        self._mem = (ctypes.c_ubyte * (stride * self.h)).from_address(bits.value)
        self.sup = cairo.ImageSurface.create_for_data(self._mem, cairo.FORMAT_ARGB32, self.w, self.h, stride)
        self.render = RenderizadorPlanta()
        user32.SetWindowPos(self.hwnd, HWND_BOTTOM, self.x, self.y, self.w, self.h, SWP_NOACTIVATE)

    # ---------- dados em segundo plano
    def _laco_dados(self):
        while True:
            self.atualizar_dados()
            for _ in range(300):        # a cada 5 minutos
                time.sleep(1)
                if self._atualizar_ja:
                    self._atualizar_ja = False
                    break

    def atualizar_dados(self):
        token = obter_token()
        if not token:
            self.erro = "sem chave"
            return
        try:
            bruto = baixar_estudos(token)
            est = calcular(bruto)
            with self.lock:
                antigo = self.estado
                self.estado, self.erro = est, None
            if est["g"] > antigo["g"] + 0.0005:
                self.clima.brilhar(18)
                self.anim["agito"] = 1.0
            elif est["g"] < antigo["g"] - 0.0005:
                self.clima.soltar_folhas(4)
        except Exception as e:     # sem internet: continua com a última cópia
            self.erro = str(e)[:80]

    # ---------- desenho
    def _inclinacao(self):
        a, c = self.anim, self.clima
        amp = 0.008 + 0.030 * c.vento + 0.030 * a["agito"]
        incl = math.sin(c.t * 1.5) * amp + math.sin(c.t * 3.7) * amp * 0.25 + c.dir_vento * c.vento * 0.04
        if self.hover and self.mouse:
            cx, cy = c.centro_copa
            r = c.raio_copa + 30
            dx, dy = self.mouse[0] - cx, self.mouse[1] - cy
            dd = math.hypot(dx, dy)
            if dd <= r:
                incl += -(dx / r) * 0.035 * (1 - dd / r)
        return incl * (0.35 if a["g"] < 6 else 1.0)

    def desenhar(self, dts):
        self.quadro += 1
        with self.lock:
            est = self.estado
        self.clima.passo(dts)
        a = self.anim
        if abs(est["g"] - a["g"]) > 0.0005 or abs(est["saude"] - a["s"]) > 0.05:
            k = min(1.0, dts * 1.4)
            a["g"] += (est["g"] - a["g"]) * k
            a["s"] += (est["saude"] - a["s"]) * k
            if abs(est["g"] - a["g"]) < 0.002 and abs(est["saude"] - a["s"]) < 0.1:
                a["g"], a["s"] = est["g"], est["saude"]
                self.cfg["ultimo_visto"] = {"g": a["g"], "s": a["s"]}
                gravar_config(self.cfg)
        a["agito"] = max(0.0, a["agito"] - dts * 0.6)
        c = self.clima
        c.definir_planta(a["g"], a["s"], cor_folha(a["s"] / 100.0), self.render.caixa,
                         cores_flor(c.est, c.ipe)[0], fracao_flores(a["g"], a["s"] / 100.0, c.ipe))
        cr = cairo.Context(self.sup)
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.scale(self.k, self.k)
        c.desenhar_fundo(cr, opaco=False)
        self.render.desenhar(cr, self.k, a["g"], a["s"], c.est, c.ipe, self._inclinacao())
        c.desenhar_frente(cr)
        self._placa(cr, est)
        self.sup.flush()
        del cr

    def opacidade(self):
        try:
            return max(0.15, min(1.0, float(self.cfg.get("opacidade", 1.0))))
        except (TypeError, ValueError):
            return 1.0

    def mudar_opacidade(self, valor):
        self.cfg["opacidade"] = round(max(0.15, min(1.0, valor)), 2)
        gravar_config(self.cfg)

    def _quadro(self):
        agora = time.monotonic()
        dts, self.t_ant = agora - self.t_ant, agora
        self.desenhar(dts)
        dst, tam, src = wt.POINT(self.x, self.y), wt.SIZE(self.w, self.h), wt.POINT(0, 0)
        bl = BLENDFUNCTION(AC_SRC_OVER, 0, int(round(255 * self.opacidade())), AC_SRC_ALPHA)
        user32.UpdateLayeredWindow(self.hwnd, self.hdc_tela, ctypes.byref(dst), ctypes.byref(tam), self.hdc_mem,
                                   ctypes.byref(src), 0, ctypes.byref(bl), ULW_ALPHA)
        if self.quadro % 100 == 0:
            user32.SetWindowPos(self.hwnd, HWND_BOTTOM, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

    def _texto(self, cr, txt, x, y, w, tam):
        cr.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(tam)
        while cr.text_extents(txt).width > w and len(txt) > 3:
            txt = txt[:-2] + "…"
        ext = cr.text_extents(txt)
        cr.move_to(x + (w - ext.width) / 2 - ext.x_bearing, y - ext.y_bearing)
        cr.show_text(txt)

    def _placa(self, cr, est):
        x, y, w, h = PLACA
        cr.rectangle(x + w / 2 - 3, y + h - 2, 6, H_CENA - (y + h) + 4)
        cr.set_source_rgb(0.42, 0.27, 0.15)
        cr.fill()
        _ret_arredondado(cr, x + 2, y + 3, w, h, 6)
        cr.set_source_rgba(0, 0, 0, 0.25)
        cr.fill()
        _ret_arredondado(cr, x, y, w, h, 6)
        lg = cairo.LinearGradient(0, y, 0, y + h)
        lg.add_color_stop_rgb(0, 0.74, 0.52, 0.31)
        lg.add_color_stop_rgb(1, 0.56, 0.37, 0.21)
        cr.set_source(lg)
        cr.fill_preserve()
        cr.set_source_rgba(0.30, 0.18, 0.09, 0.8)
        cr.set_line_width(1.2)
        cr.stroke()
        cr.set_source_rgb(1.0, 0.97, 0.90)
        if self.hover:
            self._texto(cr, "clique para", x + 5, y + 9, w - 10, 8.5)
            self._texto(cr, "abrir o app", x + 5, y + 23, w - 10, 8.5)
            return
        nome_s, _ico = motor.nome_saude(self.anim["s"])
        self._texto(cr, est["estagio_nome"] + " · " + nome_s, x + 5, y + 7, w - 10, 7.5)
        sc = est["score_hoje"]
        bx, by, bw, bh = x + 9, y + 25, w - 44, 6
        _ret_arredondado(cr, bx, by, bw, bh, 3)
        cr.set_source_rgba(0.20, 0.10, 0.05, 0.45)
        cr.fill()
        f = max(0.0, min(1.0, sc))
        if f > 0:
            _ret_arredondado(cr, bx, by, max(bh, bw * f), bh, 3)
            lg = cairo.LinearGradient(bx, 0, bx + bw, 0)
            lg.add_color_stop_rgb(0, 0.40, 0.85, 0.45)
            lg.add_color_stop_rgb(1, 0.75, 0.95, 0.40)
            cr.set_source(lg)
            cr.fill()
        cr.set_source_rgb(1.0, 0.97, 0.90)
        self._texto(cr, f"{int(round(sc * 100))}%", bx + bw + 2, by - 2, 30, 7.5)

    # ---------- eventos
    def _cena(self, lparam):
        x = ctypes.c_short(lparam & 0xFFFF).value
        y = ctypes.c_short((lparam >> 16) & 0xFFFF).value
        return x / self.k, y / self.k

    def _wndproc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_TIMER:
                self._quadro()
                return 0
            if msg == WM_MOUSEMOVE:
                x, y = self._cena(lparam)
                if not self.hover:
                    tme = TRACKMOUSEEVENT(ctypes.sizeof(TRACKMOUSEEVENT), TME_LEAVE, hwnd, 0)
                    user32.TrackMouseEvent(ctypes.byref(tme))
                if self.mouse:
                    vel = math.hypot(x - self.mouse[0], y - self.mouse[1])
                    self.anim["agito"] = min(1.0, self.anim["agito"] + vel * 0.008)
                    cx, cy = self.clima.centro_copa
                    if vel > 8 and math.hypot(x - cx, y - cy) < self.clima.raio_copa and self.clima.rng.random() < 0.2:
                        self.clima.soltar_folhas(1, x, y)
                self.mouse, self.hover = (x, y), True
                return 0
            if msg == WM_MOUSELEAVE:
                self.hover, self.mouse = False, None
                return 0
            if msg == WM_LBUTTONUP:
                self.clima.soltar_folhas(2)
                self.anim["agito"] = 1.0
                abrir_app()
                return 0
            if msg == WM_RBUTTONUP:
                self._menu()
                return 0
            if msg == WM_MOUSEWHEEL and (wparam & MK_CONTROL):     # Ctrl + rodinha: opacidade de 5 em 5%
                delta = ctypes.c_short((wparam >> 16) & 0xFFFF).value
                self.mudar_opacidade(self.opacidade() + (0.05 if delta > 0 else -0.05))
                return 0
            if msg == WM_WINDOWPOSCHANGING:
                wp = WINDOWPOS.from_address(lparam)
                wp.hwndInsertAfter = HWND_BOTTOM
                return 0
            if msg in (WM_DISPLAYCHANGE, WM_SETTINGCHANGE):
                self._ajustar()
                return 0
            if msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
        except Exception as e:     # nunca derruba a janela por um erro de desenho
            self.erro = repr(e)[:120]
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _menu(self):
        m = user32.CreatePopupMenu()
        est = self.estado
        nome_s, _ = motor.nome_saude(est["saude"])
        user32.AppendMenuW(m, MF_STRING | MF_GRAYED, 0, f"{est['estagio_nome']} · {nome_s} · hoje {int(round(est['score_hoje'] * 100))}%")
        if self.erro:
            user32.AppendMenuW(m, MF_STRING | MF_GRAYED, 0, "Conecte ao GitHub para atualizar" if self.erro == "sem chave" else "Sem conexão: usando a última cópia")
        user32.AppendMenuW(m, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(m, MF_STRING, 1, "Abrir o Mapa Mental")
        user32.AppendMenuW(m, MF_STRING, 2, "Atualizar agora")
        user32.AppendMenuW(m, MF_STRING, 3, "Mudar o clima")
        user32.AppendMenuW(m, MF_SEPARATOR, 0, None)
        atual = float(self.cfg.get("tamanho", 1.0))
        for i, (nome, v) in enumerate((("Menor", 0.75), ("Metade da tela", 1.0), ("Maior", 1.2))):
            user32.AppendMenuW(m, MF_STRING | (MF_CHECKED if abs(atual - v) < 0.01 else 0), 10 + i, "Tamanho: " + nome)
        sub = user32.CreatePopupMenu()
        op = self.opacidade()
        for i, v in enumerate(OPACIDADES):
            user32.AppendMenuW(sub, MF_STRING | (MF_CHECKED if abs(op - v) < 0.026 else 0), 20 + i, f"{int(v * 100)}%")
        user32.AppendMenuW(sub, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(sub, MF_STRING | MF_GRAYED, 0, "Ajuste fino: Ctrl + rodinha do mouse")
        user32.AppendMenuW(m, MF_STRING | MF_POPUP, sub, f"Opacidade ({int(round(op * 100))}%)")
        user32.AppendMenuW(m, MF_STRING | (MF_CHECKED if autostart_ativo() else 0), 4, "Abrir junto com o Windows")
        user32.AppendMenuW(m, MF_STRING, 5, "Conectar ao GitHub (colar chave)…")
        user32.AppendMenuW(m, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(m, MF_STRING, 9, "Sair")
        pt = wt.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(self.hwnd)
        cmd = user32.TrackPopupMenu(m, TPM_RETURNCMD | TPM_RIGHTBUTTON, pt.x, pt.y, 0, self.hwnd, None)
        user32.DestroyMenu(m)
        if cmd == 1:
            abrir_app()
        elif cmd == 2:
            self._atualizar_ja = True
        elif cmd == 3:
            self.clima.trocar()
        elif cmd == 4:
            definir_autostart(not autostart_ativo())
        elif cmd == 5:
            threading.Thread(target=lambda: pedir_token() and setattr(self, "_atualizar_ja", True), daemon=True).start()
        elif cmd in (10, 11, 12):
            self.cfg["tamanho"] = (0.75, 1.0, 1.2)[cmd - 10]
            gravar_config(self.cfg)
            self._ajustar()
        elif 20 <= cmd < 20 + len(OPACIDADES):
            self.mudar_opacidade(OPACIDADES[cmd - 20])
        elif cmd == 9:
            user32.DestroyWindow(self.hwnd)

    def rodar(self):
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))


# ====================================================================== abrir o app
# O clique abre o Mapa Mental instalado (app do Chrome/Edge), não uma aba do navegador.
# Se a janela do app já estiver aberta, só a traz para a frente.
_ATALHO_APP = None
_WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


def _janela_do_app():
    achou = []

    def ver(h, _):
        if not user32.IsWindowVisible(h):
            return True
        cls = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(h, cls, 64)
        if cls.value != "Chrome_WidgetWin_1":
            return True
        tit = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(h, tit, 256)
        t = tit.value
        # janela de app instalado tem só o título da página; abas comuns terminam com o nome do navegador
        if t.startswith("Mapa Mental") and not t.endswith(("Google Chrome", "Microsoft Edge", "Edge")):
            achou.append(h)
            return False
        return True

    user32.EnumWindows(_WNDENUMPROC(ver), 0)
    return achou[0] if achou else None


def _atalho_do_app():
    global _ATALHO_APP
    if _ATALHO_APP and os.path.exists(_ATALHO_APP):
        return _ATALHO_APP
    perfil = os.environ.get("USERPROFILE", "")
    pastas = [os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs"),
              os.path.join(os.environ.get("ProgramData", ""), r"Microsoft\Windows\Start Menu\Programs"),
              os.path.join(perfil, "Desktop"), os.path.join(perfil, "OneDrive", "Desktop"),
              os.path.join(perfil, "OneDrive", "Área de Trabalho")]
    for pasta in pastas:
        for raiz, _, arquivos in os.walk(pasta):
            if "Mapa Mental.lnk" in arquivos:
                _ATALHO_APP = os.path.join(raiz, "Mapa Mental.lnk")
                return _ATALHO_APP
    return None


def abrir_app():
    h = _janela_do_app()
    if h:
        if user32.IsIconic(h):
            user32.ShowWindow(h, 9)          # SW_RESTORE
        user32.SetForegroundWindow(h)
        return
    lnk = _atalho_do_app()
    if lnk:
        os.startfile(lnk)
        return
    for exe in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"):
        if os.path.exists(exe):              # sem o app instalado: abre em janela própria, sem barra do navegador
            subprocess.Popen([exe, "--app=" + APP_URL])
            return
    webbrowser.open(APP_URL)


# ====================================================================== atalhos
def _pasta_especial(nome):
    return subprocess.run(["powershell", "-NoProfile", "-Command", f"[Environment]::GetFolderPath('{nome}')"],
                          capture_output=True, text=True, creationflags=0x08000000).stdout.strip()


def _atalho_inicio():
    return os.path.join(_pasta_especial("Startup"), "Plantinha de Estudos.lnk")


def _criar_atalho(caminho):
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    script = os.path.abspath(__file__)
    cmd = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{caminho}');"
           f"$s.TargetPath='{pyw}';$s.Arguments='\"{script}\"';$s.WorkingDirectory='{os.path.dirname(script)}';"
           f"$s.Description='Plantinha de Estudos';$s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-Command", cmd], creationflags=0x08000000)


def autostart_ativo():
    return os.path.exists(_atalho_inicio())


def definir_autostart(ativo):
    alvo = _atalho_inicio()
    if ativo:
        _criar_atalho(alvo)
    elif os.path.exists(alvo):
        os.remove(alvo)


def instalar():
    definir_autostart(True)
    menu = os.path.join(_pasta_especial("Programs"), "Plantinha de Estudos.lnk")
    _criar_atalho(menu)
    print("Abre junto com o Windows:", _atalho_inicio())
    print("Atalho no menu Iniciar:", menu)


def desinstalar():
    for p in (_atalho_inicio(), os.path.join(_pasta_especial("Programs"), "Plantinha de Estudos.lnk")):
        if os.path.exists(p):
            os.remove(p)
            print("removido:", p)


def main():
    if "--instalar" in sys.argv:
        return instalar()
    if "--desinstalar" in sys.argv:
        return desinstalar()
    if "--testar" in sys.argv:          # só calcula e mostra o estado (sem janela)
        t = obter_token()
        bruto = baixar_estudos(t) if t else ler_cache()
        e = calcular(bruto)
        print(json.dumps({k: e[k] for k in ("g", "saude", "estagio_nome", "score_hoje", "sequencia")}, ensure_ascii=False))
        return
    if "--foto" in sys.argv:            # desenha um quadro num PNG (para conferir sem abrir a janela)
        c = clima_mod.Clima()
        e = calcular(ler_cache())
        sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, 620, 440)
        cr = cairo.Context(sup)
        g = float(sys.argv[sys.argv.index("--foto") + 1]) if len(sys.argv) > sys.argv.index("--foto") + 1 else e["g"]
        RenderizadorPlanta().desenhar(cr, 1.0, g, 90, c.est, c.ipe, 0.0)
        sup.write_to_png(os.path.join(LOCAL, "foto.png"))
        print(os.path.join(LOCAL, "foto.png"))
        return
    mutex = kernel32.CreateMutexW(None, False, "PlantinhaEstudosWindows")
    if ctypes.get_last_error() == 183 or kernel32.GetLastError() == 183:       # já está aberta
        return
    _dpi()
    Plantinha().rodar()
    del mutex


if __name__ == "__main__":
    main()
