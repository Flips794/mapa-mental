# -*- coding: utf-8 -*-
"""Painel principal: Hoje, Calendário, Evolução e Ajustes."""
import datetime as dt
import math
import os
import subprocess

from gi.repository import Gdk, GLib, Gtk, Pango
import cairo

import motor
from motor import TIPOS, data_extenso, fmt_min
from desenho import RenderizadorPlanta, _ret_arredondado, hex_rgb

V = Gtk.Orientation.VERTICAL
Hz = Gtk.Orientation.HORIZONTAL


# ====================================================================== helpers
def cls(w, *cs):
    ctx = w.get_style_context()
    for c in cs:
        if c:
            ctx.add_class(c)
    return w


def L(txt="", *classes, x=0.0, wrap=False, markup=False, elip=False, larg=None):
    lb = Gtk.Label()
    if markup:
        lb.set_markup(txt)
    else:
        lb.set_text(txt)
    lb.set_xalign(x)
    if wrap:
        lb.set_line_wrap(True)
        lb.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        lb.set_max_width_chars(larg or 70)
    if elip:
        lb.set_ellipsize(Pango.EllipsizeMode.END)
    return cls(lb, *classes)


def esc(t):
    return GLib.markup_escape_text(t or "")


def num(x, casas=1):
    return f"{x:.{casas}f}".replace(".", ",")


def caixa(orient=Hz, esp=8, *classes):
    return cls(Gtk.Box(orientation=orient, spacing=esp), *classes)


def cartao(titulo=None, sub=None, extra=None, *classes):
    c = caixa(V, 12, "cartao", *classes)
    if titulo:
        topo = caixa(Hz, 10)
        tb = caixa(V, 3)
        tb.pack_start(L(titulo, "titulo-cartao"), False, False, 0)
        if sub:
            tb.pack_start(L(sub, "sub", wrap=True), False, False, 0)
        topo.pack_start(tb, True, True, 0)
        if extra:
            extra.set_valign(Gtk.Align.START)
            topo.pack_end(extra, False, False, 0)
        c.pack_start(topo, False, False, 0)
    return c


def limpar(box):
    for ch in box.get_children():
        ch.destroy()


def mostrar(w, vis):
    """Mostra/esconde respeitando widgets marcados com no_show_all."""
    if vis:
        nsa = w.get_no_show_all()
        w.set_no_show_all(False)
        w.show_all()
        w.set_no_show_all(nsa)
    else:
        w.hide()


def spin(minimo, maximo, passo, valor=0):
    s = Gtk.SpinButton.new_with_range(minimo, maximo, passo)
    s.set_value(valor)
    s.set_numeric(True)
    s.set_width_chars(5)
    return s


def campo(rotulo, widget):
    b = caixa(V, 4)
    b.pack_start(L(rotulo, "campo"), False, False, 0)
    b.pack_start(widget, False, False, 0)
    return b


def botao(txt, *classes, cb=None):
    b = cls(Gtk.Button(label=txt), *classes)
    if cb:
        b.connect("clicked", lambda *_a: cb())
    return b


def botao_remover(cb, texto="Remover este registro?"):
    mb = cls(Gtk.MenuButton(), "plano")
    mb.add(L("🗑", x=0.5))
    mb.set_tooltip_text("Remover")
    pop = Gtk.Popover()
    pb = caixa(V, 8)
    pb.set_border_width(10)
    pb.pack_start(L(texto, "item-titulo"), False, False, 0)
    ok = botao("Sim, remover", "destructive-action")

    def confirmar(*_a):
        pop.popdown()
        GLib.idle_add(lambda: (cb(), False)[1])

    ok.connect("clicked", confirmar)
    pb.pack_start(ok, False, False, 0)
    pb.show_all()
    pop.add(pb)
    mb.set_popover(pop)
    mb.set_valign(Gtk.Align.CENTER)
    return mb


def detalhes_item(item):
    partes = []
    if item.get("tipo") == "questoes" and item.get("questoes"):
        q, a = item["questoes"], item.get("acertos", 0)
        partes.append(f"{q} questões · {a} acertos ({int(round(100 * a / q))}%)")
    if item.get("minutos"):
        partes.append("⏱ " + fmt_min(item["minutos"]))
    return "  ·  ".join(partes)


# ====================================================================== lateral
class Lateral(Gtk.Box):
    def __init__(self, app):
        Gtk.Box.__init__(self, orientation=V, spacing=12)
        cls(self, "lateral")
        self.app = app
        self.render = RenderizadorPlanta()
        self._clima_txt = ""

        self.area = Gtk.DrawingArea()
        self.area.set_size_request(300, 213)
        self.area.set_halign(Gtk.Align.CENTER)
        self.area.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        self.area.connect("draw", self._desenhar)
        self.area.connect("motion-notify-event", self._moveu)
        self.area.connect("button-press-event", self._clicou)
        self.area.set_tooltip_text("Passe o mouse para balançar · clique para mudar o clima")
        self._mouse = None
        self.pack_start(self.area, False, False, 0)

        self.toast_lb = L("", x=0.5)
        self.toast_box = caixa(Hz, 0, "toast")
        self.toast_box.pack_start(self.toast_lb, True, True, 0)
        self.toast = Gtk.Revealer()
        self.toast.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.toast.add(self.toast_box)
        self._toast_id = None
        self.pack_start(self.toast, False, False, 0)

        cab = caixa(V, 2)
        self.l_estagio = L("", "estagio")
        self.l_desc = L("", "estagio-desc", wrap=True, larg=36)
        self.l_clima = L("", "clima")
        cab.pack_start(self.l_estagio, False, False, 0)
        cab.pack_start(self.l_desc, False, False, 0)
        cab.pack_start(self.l_clima, False, False, 4)
        self.pack_start(cab, False, False, 0)

        # saúde e estágio
        b1 = caixa(V, 6, "bloco")
        r = caixa(Hz, 6)
        r.pack_start(L("SAÚDE", "rotulo"), True, True, 0)
        self.l_saude = L("", "valor", x=1)
        r.pack_end(self.l_saude, False, False, 0)
        b1.pack_start(r, False, False, 0)
        self.pb_saude = cls(Gtk.ProgressBar(), "b-saude")
        b1.pack_start(self.pb_saude, False, False, 0)
        r2 = caixa(Hz, 6)
        r2.pack_start(L("PRÓXIMO ESTÁGIO", "rotulo"), True, True, 0)
        self.l_prox = L("", "valor", x=1)
        r2.pack_end(self.l_prox, False, False, 0)
        b1.pack_start(r2, False, False, 4)
        self.pb_estagio = cls(Gtk.ProgressBar(), "b-estagio")
        b1.pack_start(self.pb_estagio, False, False, 0)
        self.l_dica = L("", "estagio-desc", wrap=True, larg=36)
        b1.pack_start(self.l_dica, False, False, 0)
        self.pack_start(b1, False, False, 0)

        # meta de hoje
        b2 = caixa(V, 8, "bloco")
        r3 = caixa(Hz, 6)
        tb = caixa(V, 0)
        tb.pack_start(L("META DE HOJE", "rotulo"), False, False, 0)
        self.l_meta = L("0%", "meta-grande")
        tb.pack_start(self.l_meta, False, False, 0)
        r3.pack_start(tb, True, True, 0)
        self.l_ganho = L("", "estagio-desc", x=1, wrap=True, larg=18)
        self.l_ganho.set_valign(Gtk.Align.END)
        r3.pack_end(self.l_ganho, False, False, 0)
        b2.pack_start(r3, False, False, 0)
        self.metricas = caixa(V, 8)
        b2.pack_start(self.metricas, False, False, 0)
        self.pack_start(b2, False, False, 0)

        self.chips = caixa(Hz, 6)
        self.pack_start(self.chips, False, False, 0)
        self.l_frase = L("", "frase", wrap=True, larg=36)
        self.pack_start(self.l_frase, False, False, 0)

    # ---------- cena
    def _desenhar(self, w, cr):
        a = w.get_allocation()
        k = a.width / 620.0
        _ret_arredondado(cr, 0, 0, a.width, a.height, 20)
        cr.clip()
        cr.scale(k, a.height / 440.0)
        px = k * w.get_scale_factor()
        self.app.desenhar_cena(cr, px, self.render, opaco=True, toque=self._toque())
        return True

    def _toque(self):
        if self._mouse is None:
            return 0.0
        cx, cy = self.app.clima.centro_copa
        r = self.app.clima.raio_copa + 30
        dx, dy = self._mouse[0] - cx, self._mouse[1] - cy
        d = math.hypot(dx, dy)
        return 0.0 if d > r else -(dx / r) * 0.035 * (1 - d / r)

    def _moveu(self, w, ev):
        a = w.get_allocation()
        x, y = ev.x * 620.0 / a.width, ev.y * 440.0 / a.height
        if self._mouse:
            vel = math.hypot(x - self._mouse[0], y - self._mouse[1])
            self.app.anim["agito"] = min(1.0, self.app.anim["agito"] + vel * 0.008)
        self._mouse = (x, y)
        GLib.timeout_add(600, self._esquecer_mouse, (x, y))

    def _esquecer_mouse(self, pos):
        if self._mouse == pos:
            self._mouse = None
        return False

    def _clicou(self, *_a):
        self.app.clima.trocar()
        self.atualizar_clima()

    def atualizar_clima(self):
        c = self.app.clima
        ne, ie = c.nome_estacao()
        nc, ic = c.nome()
        per = {"noite": "🌙 noite", "amanhecer": "🌅 amanhecer", "entardecer": "🌇 entardecer"}.get(c.per, "")
        txt = f"{ie} {ne}  ·  {ic} {nc}" + (f"  ·  {per}" if per else "")
        if c.ipe and c.est == "inverno":
            txt += "  ·  🌼 época dos ipês"
        if txt != self._clima_txt:
            self._clima_txt = txt
            self.l_clima.set_text(txt)

    # ---------- toast
    def mostrar_toast(self, txt, ruim=False):
        self.toast_lb.set_text(txt)
        ctx = self.toast_box.get_style_context()
        (ctx.add_class if ruim else ctx.remove_class)("ruim")
        self.toast.show_all()
        self.toast.set_reveal_child(True)
        if self._toast_id:
            GLib.source_remove(self._toast_id)
        self._toast_id = GLib.timeout_add(3400, self._fechar_toast)

    def _fechar_toast(self):
        self._toast_id = None
        self.toast.set_reveal_child(False)
        return False

    # ---------- dados
    def atualizar(self, e):
        self.l_estagio.set_text(f"🌱 {e['estagio_nome']}")
        self.l_desc.set_text(e["estagio_desc"])
        nome_s, ico_s = motor.nome_saude(e["saude"])
        self.l_saude.set_text(f"{ico_s} {nome_s} · {int(round(e['saude']))}%")
        self.pb_saude.set_fraction(e["saude"] / 100.0)
        ctx = self.pb_saude.get_style_context()
        for c_ in ("media", "baixa"):
            ctx.remove_class(c_)
        if e["saude"] < 35:
            ctx.add_class("baixa")
        elif e["saude"] < 70:
            ctx.add_class("media")
        if e["prox_nome"]:
            self.l_prox.set_text(f"→ {e['prox_nome']}")
            dias = max(1, math.ceil(e["dias_para_prox"]))
            self.l_dica.set_text(f"Falta {num(e['falta'], 1)} de crescimento ≈ {dias} dia(s) batendo 100% "
                                 f"das metas com a planta saudável.")
        else:
            self.l_prox.set_text("máximo! 🌳")
            self.l_dica.set_text("Estágio máximo. Agora o desafio é mantê-la viva e florida.")
        self.pb_estagio.set_fraction(e["progresso_estagio"])

        self.l_meta.set_text(f"{int(round(e['score_hoje'] * 100))}%")
        self.l_ganho.set_text(f"+{num(e['ganho_hoje'], 2)} hoje" if e["ganho_hoje"] > 0 else "nada regado hoje")
        limpar(self.metricas)
        nomes = {"minutos": ("⏱", "Tempo", "b-min"), "questoes": ("✅", "Questões", "b-q"),
                 "revisoes": ("🔁", "Revisões", "b-rev"), "atividades": ("📋", "Atividades concluídas", "b-min"),
                 "categorias": ("🏷️", "Categorias diferentes", "b-q")}
        if e["hoje"].get("metas"):
            self.metricas.pack_start(L(f"🎯 {e['hoje']['metas']} meta(s) concluída(s) hoje: bônus!", "valor"),
                                     False, False, 0)
        for (nome, valor, meta, _p, f) in e["componentes_hoje"]:
            ico, rot, classe = nomes[nome]
            linha = caixa(V, 4)
            r = caixa(Hz, 6)
            r.pack_start(L(f"{ico}  {rot}"), True, True, 0)
            if nome == "minutos":
                txt = f"{fmt_min(valor)} / {fmt_min(meta)}"
            else:
                txt = f"{valor} / {meta}"
            r.pack_end(L(txt, "valor", x=1), False, False, 0)
            linha.pack_start(r, False, False, 0)
            pb = cls(Gtk.ProgressBar(), classe)
            pb.set_fraction(min(1.0, f))
            linha.pack_start(pb, False, False, 0)
            self.metricas.pack_start(linha, False, False, 0)
        self.metricas.show_all()

        limpar(self.chips)
        self.chips.pack_start(L(f"🔥 {e['sequencia']} dia(s) seguidos", "chip-escuro"), False, False, 0)
        self.chips.pack_start(L(f"🏆 recorde {e['melhor_sequencia']}", "chip-escuro"), False, False, 0)
        if e["dias_fracos"] >= 1:
            self.chips.pack_start(L(f"⚠️ {e['dias_fracos']} sem regar", "chip-escuro"), False, False, 0)
        self.chips.show_all()
        self.l_frase.set_text(f"“{e['frase']}”")
        self.atualizar_clima()


# ====================================================================== formulário
class FormAtividade(Gtk.Box):
    def __init__(self, app, modo, ao_enviar):
        Gtk.Box.__init__(self, orientation=V, spacing=10)
        self.app, self.modo, self.ao_enviar = app, modo, ao_enviar

        self.store = Gtk.ListStore(str, str, bool)
        self.combo = Gtk.ComboBox.new_with_model(self.store)
        cel = Gtk.CellRendererText()
        cel.set_property("ellipsize", Pango.EllipsizeMode.END)
        self.combo.pack_start(cel, True)
        self.combo.add_attribute(cel, "markup", 1)
        self.combo.add_attribute(cel, "sensitive", 2)
        self.combo.set_id_column(0)
        self.combo.set_hexpand(True)
        self.combo.set_size_request(220, -1)

        self.tipo = "estudo"
        self.botoes_tipo = {}
        seg = caixa(Hz, 0, "segmento", "linked")
        for k, t in TIPOS.items():
            b = Gtk.ToggleButton(label=f"{t['icone']} {t['nome']}")
            b.connect("toggled", self._tipo_mudou, k)
            seg.pack_start(b, False, False, 0)
            self.botoes_tipo[k] = b

        self.e_titulo = Gtk.Entry()
        self.e_titulo.set_placeholder_text("Ex.: Titulação ácido-base / Art. 5º da CF / Simulado PF nº 3")
        self.e_desc = Gtk.Entry()
        self.e_desc.set_placeholder_text("Breve descrição: fonte, páginas, aula, dúvidas que ficaram…")
        for e in (self.e_titulo, self.e_desc):
            e.connect("activate", lambda *_a: self.enviar())

        self.s_min = spin(0, 900, 5, 0)
        self.s_q = spin(0, 3000, 1, 0)
        self.s_a = spin(0, 3000, 1, 0)
        self.c_min = campo("⏱ MINUTOS" + (" PLANEJADOS" if modo == "agendar" else ""), self.s_min)
        self.c_q = campo("QUESTÕES", self.s_q)
        self.c_a = campo("ACERTOS", self.s_a)
        for c in (self.c_q, self.c_a):
            c.set_no_show_all(True)

        rotulo = "✔  Concluir" if modo == "concluir" else "📌  Agendar"
        self.btn = botao(rotulo, "primario", cb=self.enviar)
        self.btn.set_valign(Gtk.Align.END)

        g = Gtk.Grid(column_spacing=14, row_spacing=10)
        g.attach(campo("CATEGORIA", self.combo), 0, 0, 2, 1)
        g.attach(campo("TIPO", seg), 0, 1, 2, 1)
        g.attach(campo("TÍTULO DA ATIVIDADE", self.e_titulo), 0, 2, 2, 1)
        g.attach(campo("DESCRIÇÃO BREVE", self.e_desc), 0, 3, 2, 1)
        nums = caixa(Hz, 12)
        nums.pack_start(self.c_min, False, False, 0)
        nums.pack_start(self.c_q, False, False, 0)
        nums.pack_start(self.c_a, False, False, 0)
        nums.pack_end(self.btn, False, False, 0)
        g.attach(nums, 0, 4, 2, 1)
        self.pack_start(g, False, False, 0)
        self.erro = L("", "erro")
        self.erro.set_no_show_all(True)
        self.pack_start(self.erro, False, False, 0)

        self.recarregar_categorias()
        self.botoes_tipo["estudo"].set_active(True)

    def _tipo_mudou(self, b, k):
        if b.get_active():
            self.tipo = k
            for k2, b2 in self.botoes_tipo.items():
                if k2 != k and b2.get_active():
                    b2.set_active(False)
            q = k == "questoes"
            mostrar(self.c_q, q)
            mostrar(self.c_a, q)
        elif all(not x.get_active() for x in self.botoes_tipo.values()):
            b.set_active(True)

    def recarregar_categorias(self):
        atual = self.combo.get_active_id() or self.app.dados.cfg.get("ultima_categoria")
        self.store.clear()
        grupos = {}
        for c in self.app.dados.categorias():
            grupos.setdefault(c.get("grupo", "Atividade"), []).append(c)
        titulos = {"Matéria": "MATÉRIAS", "Atividade": "OUTRAS ATIVIDADES"}
        ordem = [g for g in ("Matéria", "Atividade") if g in grupos] + \
                [g for g in grupos if g not in ("Matéria", "Atividade")]
        for gname in ordem:
            self.store.append(["", f'<span size="small" weight="heavy" foreground="#8a9a90">'
                                   f'{esc(titulos.get(gname, gname.upper()))}</span>', False])
            for c in grupos[gname]:
                self.store.append([c["id"], f'<span foreground="{c["cor"]}">●</span>  {esc(c["icone"])}  '
                                            f'{esc(c["nome"])}', True])
        if not (atual and self.combo.set_active_id(atual)):
            it = self.store.get_iter_first()
            while it is not None and not self.store[it][2]:
                it = self.store.iter_next(it)
            if it is not None:
                self.combo.set_active_iter(it)

    def _erro(self, msg):
        self.erro.set_text("⚠️  " + msg)
        mostrar(self.erro, True)
        return None

    def coletar(self):
        cid = self.combo.get_active_id()
        if not cid:
            return self._erro("Escolha uma categoria.")
        titulo = self.e_titulo.get_text().strip()
        if not titulo:
            self.e_titulo.grab_focus()
            return self._erro("Dê um título para a atividade.")
        m, q, a = int(self.s_min.get_value()), int(self.s_q.get_value()), int(self.s_a.get_value())
        if self.modo == "concluir" and self.app.dados.cfg.get("metas_numericas"):
            if self.tipo == "questoes":
                if q <= 0:
                    return self._erro("Quantas questões você resolveu?")
            elif m <= 0:
                self.s_min.grab_focus()
                return self._erro("Quantos minutos durou? Só cresce com tempo de verdade.")
        if a > q:
            return self._erro("Os acertos não podem passar do total de questões.")
        mostrar(self.erro, False)
        return {"categoria": cid, "tipo": self.tipo, "titulo": titulo,
                "descricao": self.e_desc.get_text().strip(), "minutos": m, "questoes": q, "acertos": a}

    def enviar(self):
        item = self.coletar()
        if item is None:
            return
        self.app.dados.cfg["ultima_categoria"] = item["categoria"]
        try:
            self.ao_enviar(item)
        except ValueError as ex:
            self._erro(str(ex))
            return
        self.e_titulo.set_text("")
        self.e_desc.set_text("")
        for s in (self.s_min, self.s_q, self.s_a):
            s.set_value(0)
        self.e_titulo.grab_focus()


# ====================================================================== editor de dia
class EditorDia(Gtk.Box):
    def __init__(self, app, alternar=False):
        Gtk.Box.__init__(self, orientation=V, spacing=6)
        self.app = app
        self.data = motor.hoje()
        self._nota_id = None
        self._carregando = False

        cab = caixa(Hz, 12)
        tb = caixa(V, 2)
        self.l_data = L("", "titulo-pagina")
        self.l_sub = L("", "sub-pagina")
        tb.pack_start(self.l_data, False, False, 0)
        tb.pack_start(self.l_sub, False, False, 0)
        cab.pack_start(tb, True, True, 0)
        self.l_score = L("", "chip-claro")
        self.l_score.set_valign(Gtk.Align.CENTER)
        cab.pack_end(self.l_score, False, False, 0)
        if alternar:
            seg = caixa(Hz, 0, "segmento", "linked")
            seg.set_valign(Gtk.Align.CENTER)
            self.b_hoje = Gtk.ToggleButton(label="Hoje")
            self.b_ontem = Gtk.ToggleButton(label="Ontem")
            self.b_hoje.set_active(True)
            self.b_hoje.connect("toggled", self._alternar, 0)
            self.b_ontem.connect("toggled", self._alternar, 1)
            seg.pack_start(self.b_ontem, False, False, 0)
            seg.pack_start(self.b_hoje, False, False, 0)
            cab.pack_end(seg, False, False, 0)
        self.pack_start(cab, False, False, 6)

        self.aviso = caixa(Hz, 6, "aviso")
        self.l_aviso = L("", wrap=True)
        self.aviso.pack_start(self.l_aviso, True, True, 0)
        self.aviso.set_no_show_all(True)
        self.pack_start(self.aviso, False, False, 4)

        self.c_reg = cartao("✍️  Registrar atividade concluída",
                            "A plantinha só cresce com o que você concluiu de verdade.", None, "destaque")
        self.form = FormAtividade(app, "concluir", self._concluir)
        self.c_reg.pack_start(self.form, False, False, 0)
        self.c_reg.set_no_show_all(True)
        self.pack_start(self.c_reg, False, False, 0)

        self.l_qtd = L("", "chip-claro")
        self.c_feitos = cartao("✅  Concluído", None, self.l_qtd)
        self.lista_feitos = caixa(V, 8)
        self.c_feitos.pack_start(self.lista_feitos, False, False, 0)
        self.pack_start(self.c_feitos, False, False, 0)

        self.c_agenda = cartao("📅  Agenda", "Planejado não faz crescer: conclua a atividade para contar.")
        self.lista_agenda = caixa(V, 8)
        self.c_agenda.pack_start(self.lista_agenda, False, False, 0)
        self.exp = Gtk.Expander(label="＋  Planejar uma atividade")
        self.form_ag = FormAtividade(app, "agendar", self._agendar)
        self.form_ag.set_margin_top(10)
        self.exp.add(self.form_ag)
        self.exp.set_no_show_all(True)
        self.c_agenda.pack_start(self.exp, False, False, 0)
        self.c_agenda.set_no_show_all(True)
        self.pack_start(self.c_agenda, False, False, 0)

        self.c_pend = cartao("⏳  Pendências de dias anteriores",
                             "Atividades agendadas que ficaram para trás.")
        self.lista_pend = caixa(V, 8)
        self.c_pend.pack_start(self.lista_pend, False, False, 0)
        self.c_pend.set_no_show_all(True)
        self.pack_start(self.c_pend, False, False, 0)

        self.c_metas = cartao("🎯  Metas neste dia")
        self.lista_metas = caixa(V, 6)
        self.c_metas.pack_start(self.lista_metas, False, False, 0)
        self.c_metas.set_no_show_all(True)
        self.pack_start(self.c_metas, False, False, 0)

        self.c_nota = cartao("🗒️  Anotações do dia", "Dúvidas, ideias, o que revisar depois…")
        self.tv = Gtk.TextView()
        self.tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.tv.set_size_request(-1, 90)
        self.tv.get_buffer().connect("changed", self._nota_mudou)
        self.c_nota.pack_start(self.tv, False, False, 0)
        self.pack_start(self.c_nota, False, False, 0)

    # ---------- ações
    def _alternar(self, b, qual):
        if not b.get_active():
            if not self.b_hoje.get_active() and not self.b_ontem.get_active():
                b.set_active(True)
            return
        outro = self.b_ontem if qual == 0 else self.b_hoje
        if outro.get_active():
            outro.set_active(False)
        self.definir_data(motor.hoje() - dt.timedelta(days=qual))

    def definir_data(self, d):
        self.data = d
        self.recarregar()

    def _resultado(self, antes, ok_txt):
        depois = self.app.atualizar(origem="editor")
        dif = depois["g"] - antes
        lat = self.app.painel.lateral if self.app.painel else None
        if lat:
            if dif > 0.0005:
                lat.mostrar_toast(f"🌱 +{num(dif, 2)} de crescimento!  {ok_txt}")
            else:
                lat.mostrar_toast(f"✔ {ok_txt}")

    def _concluir(self, item):
        antes = self.app.estado["g"]
        self.app.dados.adicionar_concluido(self.data, item)
        self._resultado(antes, "Atividade concluída.")

    def _agendar(self, item):
        self.app.dados.adicionar_agenda(self.data, item)
        self.app.atualizar(origem="editor", feedback=False)
        if self.app.painel:
            self.app.painel.lateral.mostrar_toast("📌 Agendado. Agora é cumprir!")

    def _remover_feito(self, iid):
        try:
            self.app.dados.remover_concluido(self.data, iid)
        except ValueError:
            return
        self.app.atualizar(origem="editor")

    def _remover_agenda(self, d, iid):
        self.app.dados.remover_agenda(d, iid)
        self.app.atualizar(origem="editor", feedback=False)

    def _trazer(self, d, iid):
        self.app.dados.mover_agenda(d, motor.hoje(), iid)
        self.app.atualizar(origem="editor", feedback=False)

    def _nota_mudou(self, buf):
        if self._carregando:
            return
        if self._nota_id:
            GLib.source_remove(self._nota_id)
        d = self.data
        self._nota_id = GLib.timeout_add(800, self._salvar_nota, d)

    def _salvar_nota(self, d):
        self._nota_id = None
        buf = self.tv.get_buffer()
        txt = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        if d == self.data:
            self.app.dados.definir_nota(d, txt)
        return False

    # ---------- linhas
    def _linha(self, item, botoes=(), feito=True):
        cat = self.app.dados.categoria(item.get("categoria"))
        row = caixa(Hz, 12, "item", "feito" if feito else None)
        barra = cls(Gtk.Box(), "barra-cor", self.app.classe_cat(cat["id"]))
        barra.set_size_request(5, -1)
        row.pack_start(barra, False, False, 0)
        selo = cls(L(cat["icone"], x=0.5), "selo", self.app.classe_cat(cat["id"], suave=True))
        selo.set_size_request(40, 40)
        selo.set_valign(Gtk.Align.CENTER)
        row.pack_start(selo, False, False, 0)
        meio = caixa(V, 2)
        t = TIPOS.get(item.get("tipo"), TIPOS["outro"])
        meio.pack_start(L(item.get("titulo") or cat["nome"], "item-titulo", elip=True), False, False, 0)
        meta = f"{cat['nome']}  ·  {t['icone']} {t['nome']}"
        det = detalhes_item(item)
        if det:
            meta += "  ·  " + det
        if item.get("hora"):
            meta += f"  ·  às {item['hora']}"
        meio.pack_start(L(meta, "item-meta", elip=True), False, False, 0)
        if item.get("descricao"):
            meio.pack_start(L(item["descricao"], "item-desc", wrap=True), False, False, 0)
        row.pack_start(meio, True, True, 0)
        for b in reversed(list(botoes)):
            row.pack_end(b, False, False, 0)
        return row

    def _botao_concluir_agenda(self, ag):
        mb = cls(Gtk.MenuButton(), "secundario")
        mb.add(L("Concluir ✓", x=0.5))
        mb.set_valign(Gtk.Align.CENTER)
        pop = Gtk.Popover()
        pb = caixa(V, 10)
        pb.set_border_width(12)
        pb.pack_start(L("Quanto você realmente fez?", "item-titulo"), False, False, 0)
        s_min = spin(0, 900, 5, ag.get("minutos", 0))
        linha = caixa(Hz, 10)
        linha.pack_start(campo("⏱ MINUTOS", s_min), False, False, 0)
        s_q = spin(0, 3000, 1, ag.get("questoes", 0))
        s_a = spin(0, 3000, 1, ag.get("acertos", 0))
        if ag.get("tipo") == "questoes":
            linha.pack_start(campo("QUESTÕES", s_q), False, False, 0)
            linha.pack_start(campo("ACERTOS", s_a), False, False, 0)
        pb.pack_start(linha, False, False, 0)
        err = L("", "erro")
        pb.pack_start(err, False, False, 0)
        ok = botao("✔  Confirmar conclusão", "primario")

        def confirmar(*_a):
            m, q, a = int(s_min.get_value()), int(s_q.get_value()), int(s_a.get_value())
            if ag.get("tipo") == "questoes":
                if q <= 0:
                    err.set_text("⚠️ Informe quantas questões.")
                    return
                if a > q:
                    err.set_text("⚠️ Acertos maiores que o total.")
                    return
            elif m <= 0:
                err.set_text("⚠️ Informe os minutos.")
                return
            pop.popdown()
            antes = self.app.estado["g"]
            d = self.data

            def fazer():
                self.app.dados.concluir_agenda(d, ag["id"], {"minutos": m, "questoes": q, "acertos": a})
                self._resultado(antes, "Agenda cumprida!")
                return False

            GLib.idle_add(fazer)

        ok.connect("clicked", confirmar)
        pb.pack_start(ok, False, False, 0)
        pb.show_all()
        pop.add(pb)
        mb.set_popover(pop)
        return mb

    # ---------- recarregar
    def recarregar(self):
        d, h = self.data, motor.hoje()
        dados = self.app.dados
        dia = dados.dia(d)
        self.l_data.set_text(data_extenso(d, com_ano=d.year != h.year))
        if d == h:
            sub = "Hoje"
        elif d == h - dt.timedelta(days=1):
            sub = "Ontem · ainda dá para registrar o que você esqueceu"
        elif d > h:
            sub = f"Daqui a {(d - h).days} dia(s)"
        else:
            sub = f"Há {(h - d).days} dias"
        self.l_sub.set_text(sub)

        if d <= h:
            sc = dados.pontuacao(dados.resumo(dia, d))
            self.l_score.set_text(f"🎯 {int(round(sc * 100))}% da meta")
        else:
            self.l_score.set_text(f"📌 {len(dia['agenda'])} planejada(s)")

        pode_c = dados.pode_concluir(d)
        pode_a = dados.pode_agendar(d)
        if not pode_c:
            if d > h:
                self.l_aviso.set_text("📌 Dia futuro: use a agenda para planejar. A plantinha só cresce quando "
                                      "você conclui a atividade no dia.")
            else:
                self.l_aviso.set_text("🔒 Este dia já fechou. Dá para ver o que foi feito, mas só é possível "
                                      "registrar atividades de hoje e de ontem.")
        mostrar(self.aviso, not pode_c)
        mostrar(self.c_reg, pode_c)
        if pode_c:
            q = self.form.tipo == "questoes"
            mostrar(self.form.c_q, q)
            mostrar(self.form.c_a, q)
            mostrar(self.form.erro, False)

        # concluídos
        limpar(self.lista_feitos)
        feitos = dia["concluido"]
        r = dados.resumo(dia, d)
        self.l_qtd.set_text(f"{len(feitos)} atividade(s) · {fmt_min(r['minutos'])}")
        if not feitos:
            self.lista_feitos.pack_start(L("Nada concluído neste dia ainda." if d <= h else
                                           "Os registros aparecem aqui quando o dia chegar.", "vazio"),
                                         False, False, 0)
        for item in reversed(feitos):
            bts = [botao_remover(lambda i=item["id"]: self._remover_feito(i))] if pode_c else []
            self.lista_feitos.pack_start(self._linha(item, bts), False, False, 0)
        self.lista_feitos.show_all()

        # agenda
        limpar(self.lista_agenda)
        agenda = dia["agenda"]
        mostrar(self.c_agenda, pode_a or bool(agenda))
        mostrar(self.exp, pode_a)
        if pode_a:
            q = self.form_ag.tipo == "questoes"
            mostrar(self.form_ag.c_q, q)
            mostrar(self.form_ag.c_a, q)
            mostrar(self.form_ag.erro, False)
        if not agenda:
            self.lista_agenda.pack_start(L("Nenhuma atividade planejada.", "vazio"), False, False, 0)
        for ag in agenda:
            bts = []
            if ag.get("concluida"):
                bts.append(L("✔ Concluída", "ok"))
            elif pode_c:
                bts.append(self._botao_concluir_agenda(ag))
            if not ag.get("concluida") and d >= h:
                bts.append(botao_remover(lambda i=ag["id"]: self._remover_agenda(d, i),
                                         "Remover da agenda?"))
            self.lista_agenda.pack_start(self._linha(ag, bts, feito=bool(ag.get("concluida"))),
                                         False, False, 0)
        self.lista_agenda.show_all()

        # pendências
        limpar(self.lista_pend)
        pend = dados.pendencias() if d == h else []
        mostrar(self.c_pend, bool(pend))
        for (d0, ag) in pend:
            bts = [botao("Trazer para hoje", "secundario", cb=lambda d0=d0, i=ag["id"]: self._trazer(d0, i)),
                   botao_remover(lambda d0=d0, i=ag["id"]: self._remover_agenda(d0, i), "Descartar?")]
            for b in bts:
                b.set_valign(Gtk.Align.CENTER)
            linha = self._linha(ag, bts, feito=False)
            linha.get_children()[2].pack_start(
                L(f"era para {data_extenso(d0).lower()}", "item-meta"), False, False, 0)
            self.lista_pend.pack_start(linha, False, False, 0)
        self.lista_pend.show_all()

        # metas que começam / vencem / foram concluídas no dia
        limpar(self.lista_metas)
        md = dados.metas_do_dia(d)
        mostrar(self.c_metas, bool(md))
        rot = {"inicio": "▶ começa", "prazo": "🚩 prazo", "concluida": "🏁 concluída"}
        for (m, marcas) in md:
            linha = caixa(Hz, 10, "item")
            linha.pack_start(L("🎯", "stat-icone"), False, False, 0)
            tb = caixa(V, 2)
            tb.pack_start(L(m["titulo"], "item-titulo", wrap=True), False, False, 0)
            tb.pack_start(L("  ·  ".join(rot[x] for x in marcas) + "  ·  " + texto_prazo(m)[0],
                            "item-meta", wrap=True), False, False, 0)
            linha.pack_start(tb, True, True, 0)
            self.lista_metas.pack_start(linha, False, False, 0)
        self.lista_metas.show_all()

        # nota
        self._carregando = True
        self.tv.get_buffer().set_text(dia.get("nota", ""))
        self._carregando = False

    def recarregar_categorias(self):
        self.form.recarregar_categorias()
        self.form_ag.recarregar_categorias()


def rolagem(w):
    sw = Gtk.ScrolledWindow()
    sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    cls(w, "conteudo")
    sw.add(w)
    return sw



class SeletorData(Gtk.MenuButton):
    """Botão que abre um calendário para escolher uma data (opcional)."""

    def __init__(self, vazio="sem data"):
        Gtk.MenuButton.__init__(self)
        cls(self, "secundario")
        self.vazio = vazio
        self.data = None
        self.lb = L("📅 " + vazio, x=0.5)
        self.add(self.lb)
        pop = Gtk.Popover()
        bx = caixa(V, 8)
        bx.set_border_width(10)
        self.cal = Gtk.Calendar()
        bx.pack_start(self.cal, False, False, 0)
        bts = caixa(Hz, 6)
        bts.pack_start(botao("Limpar", "plano", cb=lambda: (self.definir(None), pop.popdown())), False, False, 0)
        bts.pack_end(botao("Usar esta data", "primario", cb=lambda: (self._usar(), pop.popdown())), False, False, 0)
        bx.pack_start(bts, False, False, 0)
        bx.show_all()
        pop.add(bx)
        self.cal.connect("day-selected-double-click", lambda *_a: (self._usar(), pop.popdown()))
        self.set_popover(pop)

    def _usar(self):
        y, m, d = self.cal.get_date()
        self.definir(dt.date(y, m + 1, d))

    def definir(self, d):
        self.data = d
        self.lb.set_text("📅 " + (d.strftime("%d/%m/%Y") if d else self.vazio))
        if d:
            self.cal.select_month(d.month - 1, d.year)
            self.cal.select_day(d.day)


def texto_prazo(m):
    h = motor.hoje()
    partes = []
    ini = motor.data_de(m["inicio"]) if m.get("inicio") else None
    fim = motor.data_de(m["prazo"]) if m.get("prazo") else None
    if ini and fim:
        partes.append(f"de {ini.strftime('%d/%m/%Y')} até {fim.strftime('%d/%m/%Y')}")
    elif ini:
        partes.append(f"começa em {ini.strftime('%d/%m/%Y')}")
    elif fim:
        partes.append(f"prazo {fim.strftime('%d/%m/%Y')}")
    atrasada = False
    if m.get("concluida_em"):
        partes.append(f"✔ concluída em {motor.data_de(m['concluida_em']).strftime('%d/%m/%Y')}")
    elif fim:
        dias = (fim - h).days
        if dias > 1:
            partes.append(f"faltam {dias} dias")
        elif dias == 1:
            partes.append("vence amanhã")
        elif dias == 0:
            partes.append("vence hoje!")
        else:
            partes.append(f"atrasada há {-dias} dia(s)")
            atrasada = True
    elif ini and ini > h:
        partes.append(f"daqui a {(ini - h).days} dia(s)")
    return "  ·  ".join(partes), atrasada


class PaginaMetas(Gtk.Box):
    def __init__(self, app):
        Gtk.Box.__init__(self, orientation=V, spacing=8)
        self.app = app
        self.pack_start(L("Metas", "titulo-pagina"), False, False, 0)
        self.pack_start(L("Escreva suas metas do jeito que quiser: com ou sem datas, com ou sem categoria. "
                          "Concluir uma meta dá um bônus de crescimento no dia.", "sub-pagina", wrap=True),
                        False, False, 6)

        c = cartao("✍️  Nova meta", None, None, "destaque")
        self.e_tit = Gtk.Entry()
        self.e_tit.set_placeholder_text("Ex.: Fechar o edital de Química Analítica / Prova da PF / 500 questões de Orgânica")
        self.e_desc = Gtk.Entry()
        self.e_desc.set_placeholder_text("Detalhes (opcional)")
        self.e_tit.connect("activate", lambda *_a: self._criar())
        c.pack_start(campo("META", self.e_tit), False, False, 0)
        c.pack_start(campo("DESCRIÇÃO", self.e_desc), False, False, 0)
        linha = caixa(Hz, 12)
        self.cat = Gtk.ComboBoxText()
        linha.pack_start(campo("CATEGORIA (OPCIONAL)", self.cat), False, False, 0)
        self.d_ini = SeletorData("sem data")
        self.d_fim = SeletorData("sem prazo")
        linha.pack_start(campo("QUANDO COMEÇA / QUANDO SERÁ", self.d_ini), False, False, 0)
        linha.pack_start(campo("QUANDO VAI TERMINAR (PRAZO)", self.d_fim), False, False, 0)
        b = botao("＋  Criar meta", "primario", cb=self._criar)
        b.set_valign(Gtk.Align.END)
        linha.pack_end(b, False, False, 0)
        c.pack_start(linha, False, False, 0)
        self.erro = L("", "erro")
        c.pack_start(self.erro, False, False, 0)
        self.pack_start(c, False, False, 0)

        self.c_and = cartao("🚀  Em andamento")
        self.lista_and = caixa(V, 8)
        self.c_and.pack_start(self.lista_and, False, False, 0)
        self.pack_start(self.c_and, False, False, 0)
        self.c_ok = cartao("🏁  Concluídas")
        self.lista_ok = caixa(V, 8)
        self.c_ok.pack_start(self.lista_ok, False, False, 0)
        self.pack_start(self.c_ok, False, False, 0)
        self.recarregar_categorias()

    def recarregar_categorias(self):
        atual = self.cat.get_active_id()
        self.cat.remove_all()
        self.cat.append("", "— sem categoria —")
        for c in self.app.dados.categorias():
            self.cat.append(c["id"], f"{c['icone']}  {c['nome']}")
        if not (atual and self.cat.set_active_id(atual)):
            self.cat.set_active(0)

    def _criar(self):
        t = self.e_tit.get_text().strip()
        if not t:
            self.erro.set_text("⚠️  Escreva a meta.")
            self.e_tit.grab_focus()
            return
        ini, fim = self.d_ini.data, self.d_fim.data
        if ini and fim and fim < ini:
            self.erro.set_text("⚠️  O prazo não pode ser antes do início.")
            return
        self.erro.set_text("")
        self.app.dados.adicionar_meta(t, self.e_desc.get_text(), self.cat.get_active_id() or "", ini, fim)
        self.e_tit.set_text("")
        self.e_desc.set_text("")
        self.d_ini.definir(None)
        self.d_fim.definir(None)
        self.app.atualizar(origem="metas", feedback=False)
        if self.app.painel:
            self.app.painel.lateral.mostrar_toast("🎯 Meta criada!")

    def _concluir(self, mid, sim=True):
        antes = self.app.estado["g"]
        self.app.dados.concluir_meta(mid, sim)
        depois = self.app.atualizar(origem="metas")
        if sim and self.app.painel:
            dif = depois["g"] - antes
            self.app.painel.lateral.mostrar_toast(
                f"🏁 Meta concluída!" + (f"  🌱 +{num(dif, 2)}" if dif > 0.0005 else ""))

    def _linha(self, m):
        feita = bool(m.get("concluida_em"))
        row = caixa(Hz, 12, "item", "feito" if feita else None)
        if m.get("categoria"):
            cat = self.app.dados.categoria(m["categoria"])
            barra = cls(Gtk.Box(), "barra-cor", self.app.classe_cat(cat["id"]))
            barra.set_size_request(5, -1)
            row.pack_start(barra, False, False, 0)
            selo = cls(L(cat["icone"], x=0.5), "selo", self.app.classe_cat(cat["id"], suave=True))
        else:
            cat = None
            selo = cls(L("🎯", x=0.5), "selo", "chip-claro")
        selo.set_size_request(40, 40)
        selo.set_valign(Gtk.Align.CENTER)
        row.pack_start(selo, False, False, 0)
        meio = caixa(V, 2)
        meio.pack_start(L(m["titulo"], "item-titulo", wrap=True), False, False, 0)
        txt, atrasada = texto_prazo(m)
        meta = (cat["nome"] + "  ·  " if cat else "") + (txt or "sem datas")
        lm = L(meta, "item-meta", wrap=True)
        if atrasada:
            cls(lm, "erro")
        meio.pack_start(lm, False, False, 0)
        if m.get("descricao"):
            meio.pack_start(L(m["descricao"], "item-desc", wrap=True), False, False, 0)
        if m.get("inicio") and m.get("prazo") and not feita:
            ini, fim = motor.data_de(m["inicio"]), motor.data_de(m["prazo"])
            tot = max(1, (fim - ini).days)
            pb = cls(Gtk.ProgressBar(), "b-estagio")
            pb.set_fraction(max(0.0, min(1.0, (motor.hoje() - ini).days / tot)))
            pb.set_margin_top(4)
            meio.pack_start(pb, False, False, 0)
        row.pack_start(meio, True, True, 0)
        if feita:
            b = botao("Reabrir", "plano", cb=lambda: self._concluir(m["id"], False))
        else:
            b = botao("Concluir ✓", "secundario", cb=lambda: self._concluir(m["id"], True))
        b.set_valign(Gtk.Align.CENTER)
        rem = botao_remover(lambda: (self.app.dados.remover_meta(m["id"]),
                                     self.app.atualizar(origem="metas", feedback=False)), "Remover esta meta?")
        row.pack_end(rem, False, False, 0)
        row.pack_end(b, False, False, 0)
        return row

    def recarregar(self):
        metas = self.app.dados.metas()
        abertas = [m for m in metas if not m.get("concluida_em")]
        feitas = [m for m in metas if m.get("concluida_em")]
        abertas.sort(key=lambda m: (m.get("prazo") or "9999", m.get("inicio") or "9999"))
        feitas.sort(key=lambda m: m["concluida_em"], reverse=True)
        limpar(self.lista_and)
        limpar(self.lista_ok)
        if not abertas:
            self.lista_and.pack_start(L("Nenhuma meta em andamento. Que tal escrever a primeira?", "vazio"),
                                      False, False, 0)
        for m in abertas:
            self.lista_and.pack_start(self._linha(m), False, False, 0)
        if not feitas:
            self.lista_ok.pack_start(L("As metas concluídas aparecem aqui.", "vazio"), False, False, 0)
        for m in feitas:
            self.lista_ok.pack_start(self._linha(m), False, False, 0)
        self.lista_and.show_all()
        self.lista_ok.show_all()


# ====================================================================== calendário
class PaginaCalendario(Gtk.Box):
    def __init__(self, app):
        Gtk.Box.__init__(self, orientation=Hz, spacing=0)
        self.app = app
        h = motor.hoje()
        self.mes = dt.date(h.year, h.month, 1)
        self.sel = h

        esq = caixa(V, 6, "conteudo")
        esq.set_size_request(420, -1)
        card = cartao()
        topo = caixa(Hz, 6)
        b_ant = botao("‹", "secundario", cb=lambda: self._mudar_mes(-1))
        b_prox = botao("›", "secundario", cb=lambda: self._mudar_mes(1))
        self.l_mes = L("", "cal-titulo", x=0.5)
        topo.pack_start(b_ant, False, False, 0)
        topo.pack_start(self.l_mes, True, True, 0)
        topo.pack_start(b_prox, False, False, 0)
        topo.pack_start(botao("Hoje", "secundario", cb=self._ir_hoje), False, False, 6)
        card.pack_start(topo, False, False, 0)

        sem = Gtk.Grid(column_homogeneous=True, column_spacing=6)
        for i, n in enumerate(motor.DIAS_SEMANA_CURTO):
            sem.attach(L(n, "cal-semana", x=0.5), i, 0, 1, 1)
        card.pack_start(sem, False, False, 0)
        self.grade = Gtk.Grid(column_homogeneous=True, row_homogeneous=True, column_spacing=6, row_spacing=6)
        card.pack_start(self.grade, False, False, 0)

        leg = Gtk.FlowBox()
        leg.set_selection_mode(Gtk.SelectionMode.NONE)
        leg.set_max_children_per_line(3)
        for classe, txt in (("n4", "100% do dia"), ("n3", "≥ 60%"), ("n2", "≥ 35%"),
                            ("n1", "fraco"), ("n0", "sem estudo"), ("folga", "folga")):
            b = caixa(Hz, 6)
            q = cls(Gtk.Box(), "leg", classe)
            q.set_size_request(12, 12)
            q.set_valign(Gtk.Align.CENTER)
            b.pack_start(q, False, False, 0)
            b.pack_start(L(txt, "mini"), False, False, 0)
            leg.add(b)
        card.pack_start(leg, False, False, 4)
        esq.pack_start(card, False, False, 0)

        self.c_mes = cartao("📈  Resumo do mês")
        self.l_resumo = L("", "sub", wrap=True)
        self.c_mes.pack_start(self.l_resumo, False, False, 0)
        esq.pack_start(self.c_mes, False, False, 0)
        dica = L("Clique em um dia para ver o que foi feito. Nos próximos dias você pode montar a agenda; "
                 "hoje e ontem você pode concluir atividades.", "mini", wrap=True, larg=60)
        esq.pack_start(dica, False, False, 6)

        sw_esq = Gtk.ScrolledWindow()
        sw_esq.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw_esq.add(esq)
        sw_esq.set_size_request(440, -1)
        self.pack_start(sw_esq, False, False, 0)

        self.editor = EditorDia(app)
        self.pack_start(rolagem(self.editor), True, True, 0)

    def _mudar_mes(self, k):
        m = self.mes.month - 1 + k
        self.mes = dt.date(self.mes.year + m // 12, m % 12 + 1, 1)
        self.recarregar()

    def _ir_hoje(self):
        h = motor.hoje()
        self.mes = dt.date(h.year, h.month, 1)
        self._selecionar(h)

    def _selecionar(self, d):
        self.sel = d
        if (d.year, d.month) != (self.mes.year, self.mes.month):
            self.mes = dt.date(d.year, d.month, 1)
        self.recarregar()

    def _classe_dia(self, d, por_dia, h, inicio):
        if d > h:
            return "futuro"
        if d < inicio:
            return "antes"
        info = por_dia.get(motor.chave(d))
        sc = info["score"] if info else 0.0
        if info and info["status"] == "folga":
            return "folga"
        if sc >= 1.0:
            return "n4"
        if sc >= 0.6:
            return "n3"
        if sc >= 0.35:
            return "n2"
        if sc > 0:
            return "n1"
        return "futuro" if d == h else "n0"

    def recarregar(self):
        dados = self.app.dados
        estado = self.app.estado
        h, inicio = motor.hoje(), dados.inicio
        self.l_mes.set_text(f"{motor.MESES[self.mes.month - 1].capitalize()} {self.mes.year}")
        limpar(self.grade)
        primeiro = self.mes - dt.timedelta(days=self.mes.weekday())
        tot_min = tot_q = metas = 0
        for i in range(42):
            d = primeiro + dt.timedelta(days=i)
            dia = dados.dia(d)
            classe = self._classe_dia(d, estado["por_dia"], h, inicio)
            b = cls(Gtk.Button(), "dia", classe)
            if d.month != self.mes.month:
                cls(b, "fora")
            if d == h:
                cls(b, "hoje")
            if d == self.sel:
                cls(b, "sel")
            cats = []
            for x in dia["concluido"]:
                if x.get("categoria") not in cats:
                    cats.append(x.get("categoria"))
            pontos = "".join(f'<span foreground="{dados.categoria(c)["cor"]}">●</span>' for c in cats[:4])
            pend = [a for a in dia["agenda"] if not a.get("concluida")]
            if pend:
                pontos += '<span foreground="#2563eb">◆</span>'
            md = dados.metas_do_dia(d)
            if any("prazo" in mk for _m, mk in md):
                pontos += "🚩"
            elif any("inicio" in mk for _m, mk in md):
                pontos += '<span foreground="#7c3aed">▶</span>'
            elif any("concluida" in mk for _m, mk in md):
                pontos += "🏁"
            bx = caixa(V, 0)
            bx.pack_start(L(f"<b>{d.day}</b>", x=0.5, markup=True), False, False, 0)
            bx.pack_start(L(f'<span size="x-small">{pontos or " "}</span>', x=0.5, markup=True), False, False, 0)
            b.add(bx)
            r = dados.resumo(dia, d)
            sc = dados.pontuacao(r)
            tip = data_extenso(d)
            if d <= h:
                tip += f"\n🎯 {int(round(sc * 100))}% da meta · {r['itens']} atividade(s) · {fmt_min(r['minutos'])}"
                if r["questoes"]:
                    tip += f" · {r['questoes']} questões"
            if pend:
                tip += f"\n📌 {len(pend)} na agenda"
            for (m, mk) in md:
                tip += f"\n🎯 {m['titulo']} ({', '.join({'inicio': 'começa', 'prazo': 'prazo', 'concluida': 'concluída'}[x] for x in mk)})"
            b.set_tooltip_text(tip)
            b.connect("clicked", lambda _b, d=d: self._selecionar(d))
            self.grade.attach(b, i % 7, i // 7, 1, 1)
            if d.month == self.mes.month and d <= h:
                tot_min += r["minutos"]
                tot_q += r["questoes"]
                metas += 1 if sc >= 1.0 else 0
        self.grade.show_all()
        self.l_resumo.set_markup(
            f"🎯 <b>{metas}</b> dia(s) cheios (100%)\n⏱ <b>{fmt_min(tot_min)}</b> de estudo no mês\n"
            f"✅ <b>{tot_q}</b> questões resolvidas")
        self.editor.definir_data(self.sel)


# ====================================================================== evolução
class PaginaEvolucao(Gtk.Box):
    def __init__(self, app):
        Gtk.Box.__init__(self, orientation=V, spacing=8)
        self.app = app
        self.stats = None
        self.pack_start(L("Sua evolução", "titulo-pagina"), False, False, 0)
        self.pack_start(L("Tudo o que você concluiu desde que plantou a semente.", "sub-pagina"), False, False, 6)
        self.grade = Gtk.Grid(column_homogeneous=True, column_spacing=6, row_spacing=6)
        self.pack_start(self.grade, False, False, 4)

        c = cartao("📊  Últimos 30 dias", "Percentual da meta diária concluído em cada dia (linha = 100%).")
        self.graf = Gtk.DrawingArea()
        self.graf.set_size_request(-1, 210)
        self.graf.connect("draw", self._grafico)
        c.pack_start(self.graf, False, False, 0)
        self.pack_start(c, False, False, 0)

        self.c_cat = cartao("🧭  Por categoria", "Onde o seu tempo está indo.")
        self.lista_cat = caixa(V, 10)
        self.c_cat.pack_start(self.lista_cat, False, False, 0)
        self.pack_start(self.c_cat, False, False, 0)

        self.c_est = cartao("🌳  Jornada da planta", "Cada estágio exige mais constância que o anterior.")
        self.fb = Gtk.FlowBox()
        self.fb.set_selection_mode(Gtk.SelectionMode.NONE)
        self.fb.set_max_children_per_line(5)
        self.fb.set_column_spacing(6)
        self.fb.set_row_spacing(6)
        self.c_est.pack_start(self.fb, False, False, 0)
        self.pack_start(self.c_est, False, False, 0)

    def _stat(self, ico, valor, rot):
        b = caixa(V, 2, "stat")
        b.pack_start(L(ico, "stat-icone"), False, False, 0)
        b.pack_start(L(valor, "stat-valor", elip=True), False, False, 0)
        b.pack_start(L(rot, "stat-rotulo"), False, False, 0)
        return b

    def recarregar(self):
        st = self.app.dados.estatisticas()
        self.stats = st
        e = self.app.estado
        t = st["total"]
        pct = f"{int(round(100 * t['acertos'] / t['questoes']))}%" if t["questoes"] else "—"
        cards = [
            ("⏱", fmt_min(t["minutos"]), "tempo total"),
            ("✅", str(t["questoes"]), f"questões · {pct} de acerto"),
            ("🔁", str(t["revisoes"]), "revisões"),
            ("📅", str(t["dias"]), "dias estudados"),
            ("🔥", str(e["sequencia"]), "dias seguidos"),
            ("🏆", str(e["melhor_sequencia"]), "melhor sequência"),
            ("🌱", e["estagio_nome"], f"crescimento {num(e['g'], 1)}"),
            ("📈", f"{int(round(st['media7'] * 100))}%", "média da meta (7 dias)"),
        ]
        limpar(self.grade)
        for i, (ico, v, r) in enumerate(cards):
            self.grade.attach(self._stat(ico, v, r), i % 4, i // 4, 1, 1)
        self.grade.show_all()

        limpar(self.lista_cat)
        pc = st["por_categoria"]
        if not pc:
            self.lista_cat.pack_start(L("Assim que você concluir atividades, elas aparecem aqui.", "vazio"),
                                      False, False, 0)
        maior = max([v["minutos"] for v in pc.values()] + [1])
        for cid, v in sorted(pc.items(), key=lambda kv: -kv[1]["minutos"]):
            cat = self.app.dados.categoria(cid)
            row = caixa(Hz, 12)
            selo = cls(L(cat["icone"], x=0.5), "selo", self.app.classe_cat(cid, suave=True))
            selo.set_size_request(38, 38)
            row.pack_start(selo, False, False, 0)
            meio = caixa(V, 4)
            topo = caixa(Hz, 6)
            topo.pack_start(L(cat["nome"], "item-titulo"), True, True, 0)
            det = [fmt_min(v["minutos"])]
            if v["questoes"]:
                det.append(f"{v['questoes']} questões ({int(round(100 * v['acertos'] / v['questoes']))}%)")
            if v["revisoes"]:
                det.append(f"{v['revisoes']} revisões")
            topo.pack_end(L("  ·  ".join(det), "item-meta", x=1), False, False, 0)
            meio.pack_start(topo, False, False, 0)
            pb = cls(Gtk.ProgressBar(), "pb-" + self.app.classe_cat(cid)[4:])
            pb.set_fraction(v["minutos"] / maior)
            meio.pack_start(pb, False, False, 0)
            row.pack_start(meio, True, True, 0)
            self.lista_cat.pack_start(row, False, False, 0)
        self.lista_cat.show_all()

        for ch in self.fb.get_children():
            ch.destroy()
        for i, (lim, nome, _d) in enumerate(motor.ESTAGIOS):
            classe = "atual" if i == e["estagio"] else ("feita" if i < e["estagio"] else "")
            et = cls(caixa(V, 0), "etapa", classe)
            et.pack_start(L(("✔ " if i < e["estagio"] else "") + nome, x=0.5), False, False, 0)
            et.pack_start(L(f'<span size="x-small">a partir de {lim}</span>', x=0.5, markup=True), False, False, 0)
            self.fb.add(et)
        self.fb.show_all()
        self.graf.queue_draw()

    def _grafico(self, w, cr):
        if not self.stats:
            return
        a = w.get_allocation()
        W, H = a.width, a.height
        pl, pb, pt, pr = 38, 24, 10, 8
        gw, gh = W - pl - pr, H - pb - pt
        ymax = 1.25
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(10)
        for v in (0, 0.5, 1.0):
            y = pt + gh * (1 - v / ymax)
            cr.set_source_rgba(0.12, 0.25, 0.18, 0.10 if v != 1.0 else 0.0)
            cr.set_line_width(1)
            cr.move_to(pl, y)
            cr.line_to(W - pr, y)
            cr.stroke()
            cr.set_source_rgb(0.48, 0.55, 0.51)
            cr.move_to(4, y + 3)
            cr.show_text(f"{int(v * 100)}%")
        y100 = pt + gh * (1 - 1.0 / ymax)
        cr.set_dash([5, 4])
        cr.set_source_rgba(0.18, 0.62, 0.38, 0.8)
        cr.set_line_width(1.4)
        cr.move_to(pl, y100)
        cr.line_to(W - pr, y100)
        cr.stroke()
        cr.set_dash([])
        ult = self.stats["ultimos"]
        n = len(ult)
        passo = gw / n
        bw = passo * 0.64
        for i, (d, sc) in enumerate(ult):
            x = pl + i * passo + (passo - bw) / 2
            v = min(ymax, sc)
            hh = max(3.0, gh * v / ymax)
            y = pt + gh - hh
            _ret_arredondado(cr, x, y, bw, hh, min(5, bw / 2))
            if sc <= 0:
                cr.set_source_rgba(0.85, 0.35, 0.35, 0.35)
            else:
                lg = cairo.LinearGradient(0, y, 0, y + hh)
                if sc >= 1:
                    lg.add_color_stop_rgb(0, 0.20, 0.75, 0.42)
                    lg.add_color_stop_rgb(1, 0.10, 0.55, 0.32)
                elif sc >= 0.35:
                    lg.add_color_stop_rgb(0, 0.55, 0.85, 0.62)
                    lg.add_color_stop_rgb(1, 0.30, 0.68, 0.45)
                else:
                    lg.add_color_stop_rgb(0, 0.99, 0.80, 0.45)
                    lg.add_color_stop_rgb(1, 0.95, 0.62, 0.25)
                cr.set_source(lg)
            cr.fill()
            if i % 5 == 4 or i == n - 1:
                cr.set_source_rgb(0.48, 0.55, 0.51)
                txt = "hoje" if i == n - 1 else f"{d.day:02d}/{d.month:02d}"
                ext = cr.text_extents(txt)
                cr.move_to(x + bw / 2 - ext.width / 2, H - 6)
                cr.show_text(txt)


# ====================================================================== ajustes
class PaginaAjustes(Gtk.Box):
    def __init__(self, app, autostart_ativo, definir_autostart):
        Gtk.Box.__init__(self, orientation=V, spacing=8)
        self.app = app
        self._autostart_ativo = autostart_ativo
        self._definir_autostart = definir_autostart
        self._sync = False
        self._cat_ids = {}
        cfg = app.dados.cfg
        self.pack_start(L("Ajustes", "titulo-pagina"), False, False, 0)
        self.pack_start(L("Metas, categorias e comportamento do widget.", "sub-pagina"), False, False, 6)

        # modo de crescimento
        c = cartao("🌱  Como a árvore cresce", "Escolha se quer metas numéricas diárias ou o modo livre.")
        self.sw_num = self._linha_switch(c, "Usar metas numéricas diárias",
                                         "Desligado = modo livre: cresce pelas atividades concluídas e pela "
                                         "variedade de categorias, sem números para cumprir.", self._modo)
        self.box_livre = caixa(V, 6)
        gl = Gtk.Grid(column_spacing=18, row_spacing=8)
        self.s_ref_a = spin(1, 20, 1, cfg.get("ref_atividades", 4))
        self.s_ref_c = spin(1, 10, 1, cfg.get("ref_categorias", 3))
        self.s_ref_a.connect("value-changed", self._meta, "ref_atividades")
        self.s_ref_c.connect("value-changed", self._meta, "ref_categorias")
        gl.attach(campo("📋 ATIVIDADES CONCLUÍDAS = DIA CHEIO", self.s_ref_a), 0, 0, 1, 1)
        gl.attach(campo("🏷️ CATEGORIAS DIFERENTES = DIA CHEIO", self.s_ref_c), 1, 0, 1, 1)
        self.box_livre.pack_start(gl, False, False, 0)
        self.box_livre.pack_start(L("Referência do modo livre (não é obrigação): menos que isso cresce menos; "
                                    "abaixo de 35% o dia conta como fraco.", "mini", wrap=True), False, False, 0)
        self.box_livre.set_no_show_all(True)
        c.pack_start(self.box_livre, False, False, 0)
        self.pack_start(c, False, False, 0)

        # metas
        c = cartao("🎯  Metas diárias numéricas", "Bater 100% de todas as metas rende o crescimento máximo do dia. "
                                                  "Abaixo de 35%, o dia conta como fraco e a planta murcha.")
        self.c_num = c
        c.set_no_show_all(True)
        g = Gtk.Grid(column_spacing=18, row_spacing=8)
        self.s_min = spin(0, 900, 15, cfg["meta_minutos"])
        self.s_q = spin(0, 1000, 5, cfg["meta_questoes"])
        self.s_rev = spin(0, 30, 1, cfg["meta_revisoes"])
        for i, (rot, s, chave) in enumerate((("⏱ MINUTOS DE ESTUDO POR DIA", self.s_min, "meta_minutos"),
                                             ("✅ QUESTÕES POR DIA", self.s_q, "meta_questoes"),
                                             ("🔁 REVISÕES POR DIA", self.s_rev, "meta_revisoes"))):
            s.connect("value-changed", self._meta, chave)
            g.attach(campo(rot, s), i, 0, 1, 1)
        c.pack_start(g, False, False, 0)
        c.pack_start(L("Use 0 para desligar uma meta. O tempo conta todas as atividades concluídas; "
                       "revisões contam pelo tipo “Revisão”.", "mini", wrap=True), False, False, 0)
        self.pack_start(c, False, False, 0)

        # folga
        c = cartao("😴  Dias de folga", "Nos dias marcados a planta não cresce nem murcha (se estudar, conta normal).")
        seg = caixa(Hz, 0, "segmento", "linked")
        self.b_folga = []
        for i, n in enumerate(motor.DIAS_SEMANA_CURTO):
            b = Gtk.ToggleButton(label=n)
            b.connect("toggled", self._folga)
            seg.pack_start(b, False, False, 0)
            self.b_folga.append(b)
        c.pack_start(seg, False, False, 0)
        self.pack_start(c, False, False, 0)

        # categorias
        c = cartao("🏷️  Categorias", "Matérias e outras atividades. Mude ícone, nome, grupo e cor quando quiser.")
        nova = caixa(Hz, 8)
        self.n_ico = Gtk.Entry()
        self.n_ico.set_width_chars(3)
        self.n_ico.set_text("📌")
        self.n_nome = Gtk.Entry()
        self.n_nome.set_placeholder_text("Nova categoria (ex.: Química Ambiental, Inglês, Lei 11.343)")
        self.n_nome.set_hexpand(True)
        self.n_grupo = Gtk.ComboBoxText()
        for gr in motor.GRUPOS:
            self.n_grupo.append(gr, gr)
        self.n_grupo.set_active(0)
        self.n_cor = Gtk.ColorButton.new_with_rgba(self._rgba("#22c55e"))
        add = botao("＋ Adicionar", "primario", cb=self._nova_cat)
        self.n_nome.connect("activate", lambda *_a: self._nova_cat())
        for w in (self.n_ico, self.n_nome, self.n_grupo, self.n_cor, add):
            nova.pack_start(w, w is self.n_nome, w is self.n_nome, 0)
        c.pack_start(nova, False, False, 0)
        self.lista_cat = caixa(V, 6)
        c.pack_start(self.lista_cat, False, False, 0)
        self.pack_start(c, False, False, 0)

        # widget e sistema
        c = cartao("🪴  Widget e sistema")
        self.sw_auto = self._linha_switch(c, "Abrir junto com o computador", "Mostra a plantinha ao entrar no Ubuntu.",
                                          self._autostart)
        self.sw_trava = self._linha_switch(c, "Fixar a árvore no lugar", "Ela fica presa na borda de baixo da tela. "
                                                                          "Destrave para arrastá-la para os lados.",
                                           self._trava)
        self.sw_anim = self._linha_switch(c, "Animações e clima", "Vento, chuva, sol, estrelas e borboletas.",
                                          self._anim)
        self.sw_lemb = self._linha_switch(c, "Lembrete diário", "Notifica se nada foi registrado até o horário.",
                                          self._lembrete)
        lh = caixa(Hz, 10)
        lh.pack_start(L("Horário do lembrete", "item-titulo"), True, True, 0)
        self.s_hora = spin(6, 23, 1, cfg.get("hora_lembrete", 20))
        self.s_hora.connect("value-changed", self._hora)
        lh.pack_end(self.s_hora, False, False, 0)
        c.pack_start(lh, False, False, 0)
        lt = caixa(Hz, 10)
        lt.pack_start(L("Tamanho do widget", "item-titulo"), False, False, 0)
        self.esc_tam = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 60, 140, 5)
        self.esc_tam.set_value(cfg.get("tamanho_widget", 1.0) * 100)
        self.esc_tam.set_hexpand(True)
        self.esc_tam.connect("value-changed", self._tam)
        self.esc_tam.add_mark(100, Gtk.PositionType.BOTTOM, "metade da tela")
        lt.pack_start(self.esc_tam, True, True, 0)
        c.pack_start(lt, False, False, 0)
        bts = caixa(Hz, 8)
        bts.pack_start(botao("📂 Abrir pasta de dados", "secundario",
                             cb=lambda: subprocess.Popen(["xdg-open", motor.PASTA_DADOS])), False, False, 0)
        bts.pack_start(botao("🌦️ Mudar o clima agora", "secundario", cb=self.app.clima.trocar), False, False, 0)
        c.pack_start(bts, False, False, 4)
        self.pack_start(c, False, False, 0)

        # regras
        c = cartao("📖  Como a plantinha funciona")
        c.pack_start(L(
            "• Ela <b>só cresce com atividades concluídas</b>. A agenda serve para planejar e não conta até você "
            "concluir.\n"
            "• No <b>modo livre</b> (padrão) não há metas numéricas: o dia é medido pelas atividades concluídas e "
            "pela variedade de categorias. Com metas numéricas, mistura tempo (45%), questões (35%) e revisões "
            "(20%). Em ambos há bônus até 125%, e cada meta escrita concluída vale +25% no dia.\n"
            "• O crescimento é <b>lento e não linear</b>: metade da meta rende só cerca de 1/3 do crescimento. "
            "Uma planta doente cresce mais devagar.\n"
            "• Dias com menos de 35% da meta fazem a planta <b>encolher, amarelar e secar</b>, e cada dia "
            "seguido sem estudar pesa mais que o anterior. Murchar é mais rápido que crescer.\n"
            "• Só dá para registrar atividades de <b>hoje e de ontem</b>. Dias antigos ficam fechados.\n"
            "• As estações seguem o hemisfério sul (Cerrado goiano): verão chuvoso, outono com folhas "
            "alaranjadas, inverno seco com ipês em agosto e setembro, primavera com flores e borboletas. "
            "O clima muda sozinho de tempos em tempos.\n"
            "• Dados e backups diários ficam na pasta <i>dados</i> do projeto.",
            "sub", wrap=True, markup=True, larg=90), False, False, 0)
        self.pack_start(c, False, False, 0)

    # ---------- helpers
    @staticmethod
    def _rgba(hx):
        r = Gdk.RGBA()
        r.parse(hx)
        return r

    @staticmethod
    def _hex(rgba):
        return "#{:02x}{:02x}{:02x}".format(int(rgba.red * 255), int(rgba.green * 255), int(rgba.blue * 255))

    def _linha_switch(self, cartao_, titulo, sub, cb):
        row = caixa(Hz, 10)
        tb = caixa(V, 1)
        tb.pack_start(L(titulo, "item-titulo"), False, False, 0)
        tb.pack_start(L(sub, "mini", wrap=True), False, False, 0)
        row.pack_start(tb, True, True, 0)
        sw = Gtk.Switch()
        sw.set_valign(Gtk.Align.CENTER)
        sw.connect("notify::active", lambda s, _p: None if self._sync else cb(s.get_active()))
        row.pack_end(sw, False, False, 0)
        cartao_.pack_start(row, False, False, 0)
        return sw

    def _salvar(self, recalcular=True):
        self.app.dados.salvar()
        if recalcular:
            self.app.atualizar(origem="ajustes", feedback=False)

    # ---------- callbacks
    def _meta(self, s, chave):
        if self._sync:
            return
        self.app.dados.cfg[chave] = int(s.get_value())
        self._salvar()

    def _modo(self, v):
        self.app.dados.cfg["metas_numericas"] = v
        mostrar(self.c_num, v)
        mostrar(self.box_livre, not v)
        self._salvar()

    def _folga(self, *_a):
        if self._sync:
            return
        self.app.dados.cfg["dias_folga"] = [i for i, b in enumerate(self.b_folga) if b.get_active()]
        self._salvar()

    def _autostart(self, v):
        self._definir_autostart(v)

    def _trava(self, v):
        self.app.dados.cfg["travar_posicao"] = v
        self._salvar(False)

    def _anim(self, v):
        self.app.dados.cfg["animacao"] = v
        self._salvar(False)

    def _lembrete(self, v):
        self.app.dados.cfg["lembrete_ativo"] = v
        self._salvar(False)

    def _hora(self, s):
        if not self._sync:
            self.app.dados.cfg["hora_lembrete"] = int(s.get_value())
            self._salvar(False)

    def _tam(self, s):
        if not self._sync:
            self.app.mudar_tamanho(round(s.get_value() / 100.0, 2))

    def _nova_cat(self):
        nome = self.n_nome.get_text().strip()
        if not nome:
            self.n_nome.grab_focus()
            return
        self.app.dados.adicionar_categoria(nome, self.n_grupo.get_active_id() or "Matéria",
                                           self._hex(self.n_cor.get_rgba()), self.n_ico.get_text().strip() or "📌")
        self.n_nome.set_text("")
        self._categorias_mudaram(reconstruir=True)

    def _categorias_mudaram(self, reconstruir=False):
        self.app.atualizar_css_categorias()
        if self.app.painel:
            self.app.painel.recarregar_categorias()
        if reconstruir:
            self._montar_categorias()
        self.app.atualizar(origem="ajustes", feedback=False)

    def _editar_cat(self, cid, **campos):
        key = (cid, tuple(campos))
        if key in self._cat_ids:
            GLib.source_remove(self._cat_ids[key])

        def aplicar():
            self._cat_ids.pop(key, None)
            self.app.dados.editar_categoria(cid, **campos)
            self._categorias_mudaram()
            return False

        self._cat_ids[key] = GLib.timeout_add(500, aplicar)

    def _remover_cat(self, cid):
        self.app.dados.remover_categoria(cid)
        self._categorias_mudaram(reconstruir=True)

    def _montar_categorias(self):
        limpar(self.lista_cat)
        for cat in self.app.dados.categorias():
            row = caixa(Hz, 8, "item")
            ico = Gtk.Entry()
            ico.set_width_chars(3)
            ico.set_text(cat["icone"])
            ico.connect("changed", lambda e, cid=cat["id"]: self._editar_cat(cid, icone=e.get_text().strip() or "•"))
            nome = Gtk.Entry()
            nome.set_text(cat["nome"])
            nome.set_hexpand(True)
            nome.connect("changed", lambda e, cid=cat["id"]:
                         e.get_text().strip() and self._editar_cat(cid, nome=e.get_text().strip()))
            grupo = Gtk.ComboBoxText()
            for gr in motor.GRUPOS:
                grupo.append(gr, gr)
            grupo.set_active_id(cat.get("grupo", "Matéria"))
            grupo.connect("changed", lambda cb, cid=cat["id"]: self._editar_cat(cid, grupo=cb.get_active_id()))
            cor = Gtk.ColorButton.new_with_rgba(self._rgba(cat["cor"]))
            cor.connect("color-set", lambda b, cid=cat["id"]: self._editar_cat(cid, cor=self._hex(b.get_rgba())))
            rem = botao_remover(lambda cid=cat["id"]: self._remover_cat(cid),
                                "Remover a categoria? (os registros antigos ficam como “Sem categoria”)")
            for w in (ico, nome, grupo, cor, rem):
                row.pack_start(w, w is nome, w is nome, 0)
            self.lista_cat.pack_start(row, False, False, 0)
        self.lista_cat.show_all()

    def recarregar(self, origem=None):
        cfg = self.app.dados.cfg
        self._sync = True
        self.s_min.set_value(cfg["meta_minutos"])
        self.s_q.set_value(cfg["meta_questoes"])
        self.s_rev.set_value(cfg["meta_revisoes"])
        self.s_ref_a.set_value(cfg.get("ref_atividades", 4))
        self.s_ref_c.set_value(cfg.get("ref_categorias", 3))
        self.sw_num.set_active(bool(cfg.get("metas_numericas")))
        mostrar(self.c_num, bool(cfg.get("metas_numericas")))
        mostrar(self.box_livre, not cfg.get("metas_numericas"))
        for i, b in enumerate(self.b_folga):
            b.set_active(i in cfg.get("dias_folga", []))
        self.sw_auto.set_active(self._autostart_ativo())
        self.sw_trava.set_active(bool(cfg.get("travar_posicao")))
        self.sw_anim.set_active(bool(cfg.get("animacao", True)))
        self.sw_lemb.set_active(bool(cfg.get("lembrete_ativo", True)))
        self.s_hora.set_value(cfg.get("hora_lembrete", 20))
        self.esc_tam.set_value(cfg.get("tamanho_widget", 1.0) * 100)
        self._sync = False
        if origem != "ajustes":
            self._montar_categorias()


# ====================================================================== janela
class Painel(Gtk.Window):
    def __init__(self, app):
        Gtk.Window.__init__(self, application=app, title="Plantinha de Estudos")
        cls(self, "plantinha")
        self.app = app
        try:
            disp = Gdk.Display.get_default()
            wa = (disp.get_primary_monitor() or disp.get_monitor(0)).get_workarea()
            self.set_default_size(min(1320, wa.width - 40), min(880, wa.height - 40))
        except Exception:
            self.set_default_size(1280, 820)
        self.set_position(Gtk.WindowPosition.CENTER)
        self._primeira = True
        self._quadro = 0

        hb = Gtk.HeaderBar()
        hb.set_show_close_button(True)
        marca = caixa(Hz, 8)
        marca.pack_start(L("🌱", x=0.5), False, False, 0)
        tb = caixa(V, 0)
        tb.set_valign(Gtk.Align.CENTER)
        tb.pack_start(L("Plantinha de Estudos", "marca"), False, False, 0)
        tb.pack_start(L("constância que vira aprovação", "marca-sub"), False, False, 0)
        marca.pack_start(tb, False, False, 0)
        hb.pack_start(marca)
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(160)
        sw = Gtk.StackSwitcher()
        sw.set_stack(self.stack)
        hb.set_custom_title(sw)
        self.set_titlebar(hb)

        from plantinha import autostart_ativo, definir_autostart
        corpo = caixa(Hz, 0)
        self.lateral = Lateral(app)
        sl = Gtk.ScrolledWindow()
        sl.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sl.add(self.lateral)
        sl.set_size_request(340, -1)
        corpo.pack_start(sl, False, False, 0)

        self.hoje = EditorDia(app, alternar=True)
        self.cal = PaginaCalendario(app)
        self.evo = PaginaEvolucao(app)
        self.aj = PaginaAjustes(app, autostart_ativo, definir_autostart)
        self.stack.add_titled(rolagem(self.hoje), "hoje", "🌱  Hoje")
        self.stack.add_titled(self.cal, "calendario", "📅  Calendário")
        self.metas = PaginaMetas(app)
        self.stack.add_titled(rolagem(self.metas), "metas", "🎯  Metas")
        self.stack.add_titled(rolagem(self.evo), "evolucao", "📊  Evolução")
        self.stack.add_titled(rolagem(self.aj), "ajustes", "⚙️  Ajustes")
        corpo.pack_start(self.stack, True, True, 0)
        self.add(corpo)

        self.connect("delete-event", lambda *_a: self.hide() or True)
        self.connect("key-press-event", self._tecla)

    def _tecla(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.hide()
            return True
        return False

    def mostrar(self, aba="hoje"):
        if self._primeira:
            self._primeira = False
            self.show_all()
            self.atualizar(self.app.estado)
        if aba in ("hoje", "calendario", "metas", "evolucao", "ajustes"):
            self.stack.set_visible_child_name(aba)
        self.present()

    def redesenhar_cena(self):
        self.lateral.area.queue_draw()
        self._quadro += 1
        if self._quadro % 40 == 0:
            self.lateral.atualizar_clima()

    def recarregar_categorias(self):
        self.hoje.recarregar_categorias()
        self.cal.editor.recarregar_categorias()
        self.metas.recarregar_categorias()

    def atualizar(self, estado, origem=None):
        if self._primeira:
            return
        self.lateral.atualizar(estado)
        self.hoje.recarregar()
        self.cal.recarregar()
        self.metas.recarregar()
        self.evo.recarregar()
        self.aj.recarregar(origem)
