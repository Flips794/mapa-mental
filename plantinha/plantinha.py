#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Plantinha de Estudos — widget motivacional para concurseiros.

Uso:
  python3 plantinha.py            abre o widget e o painel
  python3 plantinha.py --fundo    só o widget (usado na inicialização)
  python3 plantinha.py --instalar / --desinstalar
"""
import datetime as dt
import math
import os
import subprocess
import sys
import time

# No GNOME/Wayland o widget roda via XWayland: só assim ele pode ficar fixo,
# abaixo das outras janelas e fora da barra de tarefas.
os.environ.setdefault("GDK_BACKEND", "x11,wayland")

PASTA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PASTA)

import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import GLib  # noqa: E402

GLib.set_prgname("plantinha-estudos")
GLib.set_application_name("Plantinha de Estudos")

from gi.repository import Gdk, Gio, Gtk, Pango, PangoCairo  # noqa: E402
import cairo  # noqa: E402

import clima as clima_mod  # noqa: E402
import motor  # noqa: E402
from desenho import (RenderizadorPlanta, cor_folha, cores_flor, fracao_flores,  # noqa: E402
                     _ret_arredondado, W as W_CENA, H as H_CENA)

APP_ID = "br.felipe.PlantinhaEstudos"
ICONE = os.path.join(PASTA, "icone.svg")
AUTOSTART = os.path.expanduser("~/.config/autostart/plantinha-estudos.desktop")
LANCADOR = os.path.expanduser("~/.local/share/applications/plantinha-estudos.desktop")


# ====================================================================== sistema
def _aspas(txt):
    return '"' + "".join("\\" + c if c in '"`$\\' else c for c in txt) + '"'


def _python():
    return "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else sys.executable


def _entrada_desktop(fundo):
    exec_ = f"{_aspas(_python())} {_aspas(os.path.join(PASTA, 'plantinha.py'))}"
    if fundo:
        exec_ += " --fundo"
    linhas = [
        "[Desktop Entry]",
        "Type=Application",
        "Name=Plantinha de Estudos",
        "Comment=Sua plantinha cresce quando você estuda para o concurso",
        f"Exec={exec_}",
        f"Icon={ICONE}",
        "Terminal=false",
        "Categories=Education;Utility;",
        "StartupWMClass=plantinha-estudos",
        "StartupNotify=false",
    ]
    if fundo:
        linhas += ["X-GNOME-Autostart-enabled=true", "X-GNOME-Autostart-Delay=6"]
    return "\n".join(linhas) + "\n"


def autostart_ativo():
    return os.path.exists(AUTOSTART)


def definir_autostart(ativo):
    if ativo:
        os.makedirs(os.path.dirname(AUTOSTART), exist_ok=True)
        with open(AUTOSTART, "w", encoding="utf-8") as f:
            f.write(_entrada_desktop(True))
    elif os.path.exists(AUTOSTART):
        os.remove(AUTOSTART)


def instalar():
    definir_autostart(True)
    os.makedirs(os.path.dirname(LANCADOR), exist_ok=True)
    with open(LANCADOR, "w", encoding="utf-8") as f:
        f.write(_entrada_desktop(False))
    subprocess.call(["update-desktop-database", os.path.dirname(LANCADOR)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("✔ Inicialização automática:", AUTOSTART)
    print("✔ Atalho no menu de aplicativos:", LANCADOR)


def desinstalar():
    for p in (AUTOSTART, LANCADOR):
        if os.path.exists(p):
            os.remove(p)
            print("✔ removido:", p)


def notificar(titulo, corpo):
    try:
        subprocess.Popen(["notify-send", "-a", "Plantinha de Estudos", "-i", ICONE, titulo, corpo],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def num(x, casas=2):
    return f"{x:.{casas}f}".replace(".", ",")


# ====================================================================== widget
class WidgetPlanta(Gtk.Window):
    """Janela transparente ancorada na borda de baixo da tela.
    A árvore nasce no limite da tela e, adulta, chega à metade da altura.
    Só a área da planta e a plaquinha recebem cliques; o resto deixa passar."""
    CENA_W, CENA_H = W_CENA, H_CENA
    ALTURA_ARVORE = 392.0      # unidades da cena ocupadas pela árvore adulta (= metade da tela)
    PLACA = (95.0, 372.0, 112.0, 42.0)

    def __init__(self, app):
        Gtk.Window.__init__(self, application=app, title="Plantinha de Estudos")
        self.app = app
        self.render = RenderizadorPlanta()
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_below(True)
        self.set_accept_focus(False)
        self.set_focus_on_map(False)
        self.stick()
        self.set_app_paintable(True)
        tela = self.get_screen()
        visual = tela.get_rgba_visual()
        self.transparente = bool(visual is not None and tela.is_composited())
        if self.transparente:
            self.set_visual(visual)

        self.area = Gtk.DrawingArea()
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                             Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK |
                             Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.area.connect("draw", self._desenhar)
        self.area.connect("button-press-event", self._apertou)
        self.area.connect("button-release-event", self._soltou)
        self.area.connect("motion-notify-event", self._moveu)
        self.area.connect("enter-notify-event", self._entrou)
        self.area.connect("leave-notify-event", self._saiu)
        self.add(self.area)

        self.hover = False
        self.mouse = None
        self._press = None
        self._arrastando = False
        self._forma = None
        self.k = 1.0
        self.ajustar_tamanho()
        self.connect("map-event", self._mapeou)

    def _mapeou(self, *_a):
        self.set_keep_below(True)
        self.stick()
        self.atualizar_forma(forcar=True)
        try:
            self.get_window().set_cursor(Gdk.Cursor.new_from_name(self.get_display(), "pointer"))
        except Exception:
            pass

    # ---------- geometria
    def _monitor(self):
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        return mon.get_geometry(), mon.get_workarea()

    def ajustar_tamanho(self):
        geo, wa = self._monitor()
        fator = max(0.6, min(1.4, float(self.app.dados.cfg.get("tamanho_widget", 1.0))))
        self.k = (geo.height * 0.5 / self.ALTURA_ARVORE) * fator
        w, h = int(self.CENA_W * self.k), int(self.CENA_H * self.k)
        self.area.set_size_request(w, h)
        self.resize(w, h)
        x = self.app.dados.cfg.get("widget_x")
        if x is None:
            x = wa.x + wa.width - w - 10
        x = max(wa.x - w // 3, min(int(x), wa.x + wa.width - (2 * w) // 3))
        self._y = wa.y + wa.height - h          # encostada no limite de baixo
        self.move(int(x), int(self._y))
        self._forma = None

    def atualizar_forma(self, forcar=False):
        """Região clicável = árvore + plaquinha (o resto é 'vazado')."""
        x0, y0, x1, y1 = self.render.caixa
        px, py, pw, ph = self.PLACA
        k = self.k
        chave = (round(x0), round(y0), round(x1), round(k, 3))
        if chave == self._forma and not forcar:
            return
        self._forma = chave
        try:
            reg = cairo.Region(cairo.RectangleInt(int(x0 * k), int(y0 * k),
                                                  int((x1 - x0) * k) + 1, int((y1 - y0) * k) + 6))
            reg.union(cairo.RectangleInt(int(px * k), int(py * k), int(pw * k) + 1,
                                         int((self.CENA_H - py) * k) + 1))
            self.input_shape_combine_region(reg)
        except Exception:
            pass

    def _cena(self, x, y):
        return x / self.k, y / self.k

    # ---------- eventos
    def _apertou(self, _w, ev):
        if ev.button == 1 and ev.type == Gdk.EventType.BUTTON_PRESS:
            self._press = (ev.x_root, ev.y_root, self.get_position()[0])
            self._arrastando = False
        elif ev.button == 3:
            self._menu(ev)
        return True

    def _soltou(self, _w, ev):
        if ev.button == 1 and self._press:
            if self._arrastando:
                self.app.dados.cfg["widget_x"] = self.get_position()[0]
                self.app.dados.salvar()
            else:
                self.app.clima.soltar_folhas(2)
                self.app.anim["agito"] = 1.0
                self.app.abrir_painel()
        self._press = None
        self._arrastando = False
        return True

    def _moveu(self, _w, ev):
        x, y = self._cena(ev.x, ev.y)
        if self.mouse is not None:
            vel = math.hypot(x - self.mouse[0], y - self.mouse[1])
            self.app.anim["agito"] = min(1.0, self.app.anim["agito"] + vel * 0.008)
            cx, cy = self.app.clima.centro_copa
            if vel > 8 and math.hypot(x - cx, y - cy) < self.app.clima.raio_copa and \
                    self.app.clima.rng.random() < 0.2:
                self.app.clima.soltar_folhas(1, x, y)
        self.mouse = (x, y)
        if self._press and not self.app.dados.cfg.get("travar_posicao"):
            dx = ev.x_root - self._press[0]
            if self._arrastando or abs(dx) > 6:
                self._arrastando = True
                self.move(int(self._press[2] + dx), int(self._y))
        return True

    def _entrou(self, *_a):
        self.hover = True
        self.area.queue_draw()

    def _saiu(self, *_a):
        self.hover = False
        self.mouse = None
        self.area.queue_draw()

    def toque(self):
        """Inclinação extra quando o mouse 'encosta' na copa."""
        if not self.hover or self.mouse is None:
            return 0.0
        cx, cy = self.app.clima.centro_copa
        r = self.app.clima.raio_copa + 30
        dx, dy = self.mouse[0] - cx, self.mouse[1] - cy
        d = math.hypot(dx, dy)
        if d > r:
            return 0.0
        return -(dx / r) * 0.035 * (1 - d / r)

    # ---------- menu
    def _menu(self, ev):
        m = Gtk.Menu()

        def item(txt, cb):
            it = Gtk.MenuItem(label=txt)
            it.connect("activate", lambda *_a: cb())
            m.append(it)

        item("🌱  Registrar estudo", lambda: self.app.abrir_painel("hoje"))
        item("📅  Calendário e agenda", lambda: self.app.abrir_painel("calendario"))
        item("🎯  Metas", lambda: self.app.abrir_painel("metas"))
        item("📊  Evolução", lambda: self.app.abrir_painel("evolucao"))
        m.append(Gtk.SeparatorMenuItem())
        item("🌦️  Mudar o clima", lambda: self.app.clima.trocar())
        tam = Gtk.MenuItem(label="🔍  Tamanho")
        sub = Gtk.Menu()
        atual = float(self.app.dados.cfg.get("tamanho_widget", 1.0))
        for nome, v in (("Menor", 0.75), ("Metade da tela", 1.0), ("Maior", 1.2)):
            it = Gtk.MenuItem(label=("● " if abs(atual - v) < 0.01 else "   ") + nome)
            it.connect("activate", lambda _i, v=v: self.app.mudar_tamanho(v))
            sub.append(it)
        tam.set_submenu(sub)
        m.append(tam)
        travado = bool(self.app.dados.cfg.get("travar_posicao"))
        item("🔓  Destravar para mover (arraste para os lados)" if travado else "🔒  Fixar no lugar",
             self.app.alternar_trava)
        m.append(Gtk.SeparatorMenuItem())
        item("⚙️  Ajustes", lambda: self.app.abrir_painel("ajustes"))
        item("Sair", self.app.quit)
        m.show_all()
        m.popup_at_pointer(ev)

    # ---------- desenho
    def _desenhar(self, _w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        if not self.transparente:
            cr.set_source_rgb(0.12, 0.20, 0.15)
            cr.paint()
        cr.scale(self.k, self.k)
        px = self.k * self.get_scale_factor()
        if self.app.desenhar_cena(cr, px, self.render, opaco=False, toque=self.toque()):
            GLib.idle_add(lambda: (self.atualizar_forma(), False)[1])
        self._placa(cr)
        return True

    def _placa(self, cr):
        """Plaquinha de madeira fincada no chão com o estágio e a meta de hoje."""
        est = self.app.estado
        x, y, w, h = self.PLACA
        # estaca
        cr.rectangle(x + w / 2 - 3, y + h - 2, 6, self.CENA_H - (y + h) + 4)
        cr.set_source_rgb(0.42, 0.27, 0.15)
        cr.fill()
        # sombra + tábua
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
        for i, yy in enumerate((y + 12, y + 26)):
            cr.move_to(x + 6, yy)
            cr.curve_to(x + w * 0.35, yy - 2 + i, x + w * 0.65, yy + 2 - i, x + w - 6, yy)
            cr.set_source_rgba(0.35, 0.20, 0.10, 0.18)
            cr.set_line_width(1)
            cr.stroke()
        for px_ in (x + 6, x + w - 6):
            cr.arc(px_, y + 6, 1.6, 0, 2 * math.pi)
            cr.set_source_rgb(0.30, 0.28, 0.26)
            cr.fill()

        lay = PangoCairo.create_layout(cr)
        lay.set_width(int((w - 10) * Pango.SCALE))
        lay.set_alignment(Pango.Alignment.CENTER)
        lay.set_ellipsize(Pango.EllipsizeMode.END)
        cor_txt = (1.0, 0.97, 0.90)
        if self.hover:
            lay.set_font_description(Pango.FontDescription("Sans Bold 7.5"))
            lay.set_text("clique para\nregistrar ✍️", -1)
            cr.move_to(x + 5, y + 7)
            cr.set_source_rgb(*cor_txt)
            PangoCairo.show_layout(cr, lay)
            return
        lay.set_font_description(Pango.FontDescription("Sans Bold 7.5"))
        _n, ico = motor.nome_saude(self.app.anim["s"])
        lay.set_text(f"{est['estagio_nome']} {ico}", -1)
        cr.move_to(x + 5, y + 5)
        cr.set_source_rgb(*cor_txt)
        PangoCairo.show_layout(cr, lay)
        sc = est["score_hoje"]
        bx, by, bw, bh = x + 9, y + 26, w - 44, 6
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
        lay2 = PangoCairo.create_layout(cr)
        lay2.set_font_description(Pango.FontDescription("Sans Bold 7"))
        lay2.set_text(f"{int(round(sc * 100))}%", -1)
        cr.move_to(bx + bw + 4, by - 4)
        cr.set_source_rgb(*cor_txt)
        PangoCairo.show_layout(cr, lay2)


# ====================================================================== app
class App(Gtk.Application):
    def __init__(self):
        Gtk.Application.__init__(self, application_id=APP_ID,
                                 flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.widget = None
        self.painel = None
        self.estado = None

    # ---------- ciclo de vida
    def do_startup(self):
        Gtk.Application.do_startup(self)
        cfg_gtk = Gtk.Settings.get_default()
        tema = "Yaru" if os.path.isdir("/usr/share/themes/Yaru") else "Adwaita"
        cfg_gtk.set_property("gtk-theme-name", tema)
        cfg_gtk.set_property("gtk-application-prefer-dark-theme", False)

        css = Gtk.CssProvider()
        css.load_from_path(os.path.join(PASTA, "estilo.css"))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.css_cat = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.css_cat,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        try:
            Gtk.Window.set_default_icon_from_file(ICONE)
        except Exception:
            pass

        self.dados = motor.Dados()
        self.clima = clima_mod.Clima()
        self.estado = self.dados.simular()
        uv = self.dados.d.get("ultimo_visto") or {}
        self.anim = {
            "g": float(uv.get("g", self.estado["g"])),
            "s": float(uv.get("saude", self.estado["saude"])),
            "agito": 0.0,
        }
        if self.estado["g"] < self.anim["g"] - 0.05:
            GLib.timeout_add(1200, lambda: (self.clima.soltar_folhas(6), False)[1])
        self._dia = motor.hoje()
        self._t_ant = time.monotonic()
        self._quadro = 0
        self.atualizar_css_categorias()
        GLib.timeout_add(60, self._tick)
        GLib.timeout_add_seconds(30, self._minuto)

    def do_command_line(self, linha):
        args = linha.get_arguments()[1:]
        if self.widget is None:
            self.widget = WidgetPlanta(self)
            self.widget.show_all()
            self.widget.set_keep_below(True)
            self.widget.stick()
        if "--fundo" not in args:
            aba = next((a[6:] for a in args if a.startswith("--aba=")), "hoje")
            self.abrir_painel(aba)
        return 0

    # ---------- ações
    def abrir_painel(self, aba="hoje"):
        if self.painel is None:
            from painel import Painel
            self.painel = Painel(self)
        self.painel.mostrar(aba)

    def mudar_tamanho(self, v):
        self.dados.cfg["tamanho_widget"] = v
        self.dados.salvar()
        if self.widget:
            self.widget.ajustar_tamanho()

    def alternar_trava(self):
        cfg = self.dados.cfg
        cfg["travar_posicao"] = not cfg.get("travar_posicao")
        self.dados.salvar()
        if self.painel:
            self.painel.atualizar(self.estado, origem="trava")

    def atualizar(self, origem=None, feedback=True):
        antigo = self.estado
        self.estado = self.dados.simular()
        if feedback and antigo:
            dif = self.estado["g"] - antigo["g"]
            if dif > 0.0005:
                self.clima.brilhar(18)
                self.anim["agito"] = 1.0
            elif dif < -0.0005:
                self.clima.soltar_folhas(4)
        if self.painel:
            self.painel.atualizar(self.estado, origem=origem)
        if self.widget:
            self.widget.area.queue_draw()
        return self.estado

    def atualizar_css_categorias(self):
        regras = []
        for c in self.dados.categorias():
            cid = "".join(ch if ch.isalnum() else "-" for ch in c["id"])
            cor = c.get("cor", "#94a3b8")
            regras.append(f".cat-{cid} {{ background-color: {cor}; }}")
            regras.append(f".catsoft-{cid} {{ background-color: alpha({cor}, 0.16); }}")
            regras.append(f"progressbar.pb-{cid} progress {{ background-image: none; background-color: {cor}; }}")
        self.css_cat.load_from_data("\n".join(regras).encode("utf-8"))

    @staticmethod
    def classe_cat(cid, suave=False):
        base = "".join(ch if ch.isalnum() else "-" for ch in (cid or "nada"))
        return ("catsoft-" if suave else "cat-") + base

    # ---------- animação
    def _tick(self):
        agora = time.monotonic()
        dts = agora - self._t_ant
        self._t_ant = agora
        animar = bool(self.dados.cfg.get("animacao", True))
        self._quadro += 1
        if animar:
            self.clima.passo(dts)
        elif self._quadro % 250 == 0:
            self.clima.passo(0.0)

        alvo_g, alvo_s = self.estado["g"], self.estado["saude"]
        a = self.anim
        mudou = abs(alvo_g - a["g"]) > 0.0005 or abs(alvo_s - a["s"]) > 0.05
        if mudou:
            k = min(1.0, dts * 1.4)
            a["g"] += (alvo_g - a["g"]) * k
            a["s"] += (alvo_s - a["s"]) * k
            if abs(alvo_g - a["g"]) < 0.002:
                a["g"] = alvo_g
            if abs(alvo_s - a["s"]) < 0.1:
                a["s"] = alvo_s
                self.dados.marcar_visto(a["g"], a["s"])
        elif self._quadro % 500 == 0:
            self.dados.marcar_visto(a["g"], a["s"])
        a["agito"] = max(0.0, a["agito"] - dts * 0.6)
        c = self.clima
        caixa = self.widget.render.caixa if self.widget else None
        c.definir_planta(a["g"], a["s"], cor_folha(a["s"] / 100.0), caixa,
                         cores_flor(c.est, c.ipe)[0], fracao_flores(a["g"], a["s"] / 100.0, c.ipe))

        if animar or mudou or self._quadro % 50 == 0:
            if self.widget:
                self.widget.area.queue_draw()
            if self.painel and self.painel.get_mapped():
                self.painel.redesenhar_cena()
        return True

    def inclinacao(self, toque=0.0):
        a, c = self.anim, self.clima
        t = c.t
        amp = 0.008 + 0.030 * c.vento + 0.030 * a["agito"]
        incl = math.sin(t * 1.5) * amp + math.sin(t * 3.7) * amp * 0.25
        incl += c.dir_vento * c.vento * 0.04 + toque
        if a["g"] < 6:
            incl *= 0.35
        return incl

    def desenhar_cena(self, cr, px, render, opaco=False, toque=0.0):
        """Desenha clima + árvore na cena 400x440. Devolve True se a árvore foi refeita."""
        c = self.clima
        c.desenhar_fundo(cr, opaco=opaco)
        mudou = render.desenhar(cr, px, self.anim["g"], self.anim["s"], c.est, c.ipe, self.inclinacao(toque))
        c.desenhar_frente(cr)
        return mudou

    def _minuto(self):
        if motor.hoje() != self._dia:
            self._dia = motor.hoje()
            self.atualizar(feedback=False)
        cfg = self.dados.cfg
        agora = dt.datetime.now()
        hoje_k = motor.chave(motor.hoje())
        if cfg.get("lembrete_ativo") and agora.hour >= int(cfg.get("hora_lembrete", 20)) \
                and self.dados.d.get("lembrete_enviado") != hoje_k and self.estado["score_hoje"] <= 0:
            self.dados.d["lembrete_enviado"] = hoje_k
            self.dados.salvar()
            notificar("🌱 Sua plantinha está com sede",
                      "Você ainda não registrou nenhum estudo hoje. Bora regar?")
        return True


def main():
    if "--instalar" in sys.argv:
        instalar()
        return 0
    if "--desinstalar" in sys.argv:
        desinstalar()
        return 0
    app = App()
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
