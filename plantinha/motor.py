# -*- coding: utf-8 -*-
"""
Motor da Plantinha de Estudos
-----------------------------
Guarda os registros (JSON), calcula a pontuação de cada dia em relação às
metas e simula o crescimento / decaimento da planta.

Regras principais
  * Só cresce com atividades CONCLUÍDAS (agenda planejada não conta).
  * Crescimento lento e não linear: pontuação^1.6 (pouco esforço = pouco ganho).
  * Planta doente cresce mais devagar (ganho x 0.5..1.0 conforme a saúde).
  * Dia fraco (< 35% da meta) faz a planta encolher e perder saúde, e a perda
    aumenta a cada dia seguido sem estudar. O decaimento é bem mais rápido
    que o crescimento.
  * Só é possível registrar atividades concluídas de HOJE e de ONTEM.
"""
import copy
import datetime as dt
import json
import os
import random
import shutil
import uuid

PASTA_APP = os.path.dirname(os.path.abspath(__file__))
PASTA_DADOS = os.path.join(PASTA_APP, "dados")
ARQUIVO = os.path.join(PASTA_DADOS, "estudos.json")

# ------------------------------------------------------------------ constantes
TIPOS = {
    "estudo":   {"nome": "Estudo",   "icone": "📚"},
    "revisao":  {"nome": "Revisão",  "icone": "🔁"},
    "questoes": {"nome": "Questões", "icone": "✅"},
    "outro":    {"nome": "Outra",    "icone": "⭐"},
}

GRUPOS = ["Matéria", "Atividade"]

CATEGORIAS_PADRAO = [
    # Matérias
    ("Química Geral",            "Matéria",   "#4f8cff", "🧪"),
    ("Química Orgânica",         "Matéria",   "#8e6cf0", "🧬"),
    ("Química Analítica",        "Matéria",   "#14b8a6", "⚗️"),
    ("Físico-Química",           "Matéria",   "#ff8a3d", "🌡️"),
    ("Química Inorgânica",       "Matéria",   "#38bdf8", "💎"),
    ("Toxicologia",              "Matéria",   "#e2557a", "☣️"),
    ("Criminalística",           "Matéria",   "#6366f1", "🔍"),
    ("Língua Portuguesa",        "Matéria",   "#f2a516", "📖"),
    ("Raciocínio Lógico",        "Matéria",   "#ec4899", "🧩"),
    ("Informática",              "Matéria",   "#0ea5e9", "💻"),
    ("Direito Constitucional",   "Matéria",   "#a855f7", "⚖️"),
    ("Direito Administrativo",   "Matéria",   "#7c83ff", "🏛️"),
    ("Direito Penal",            "Matéria",   "#ef4444", "🔒"),
    ("Direito Processual Penal", "Matéria",   "#fb7f5c", "📜"),
    ("Legislação Especial",      "Matéria",   "#b7794a", "📑"),
    # Outras atividades
    ("Simulado",                 "Atividade", "#f43f5e", "📝"),
    ("Videoaula",                "Atividade", "#3b82f6", "🎥"),
    ("Resumo / Mapa mental",     "Atividade", "#10b981", "🗺️"),
    ("Flashcards",               "Atividade", "#f59e0b", "🃏"),
    ("Leitura de lei seca",      "Atividade", "#5b7cfa", "📘"),
    ("Discursiva / Redação",     "Atividade", "#c084fc", "✍️"),
    ("Planejamento / Edital",    "Atividade", "#64748b", "🗂️"),
]

CONFIG_PADRAO = {
    "metas_numericas": False,  # False = modo livre: cresce pelas atividades e categorias
    "ref_atividades": 4,       # modo livre: atividades concluídas para 100% do dia
    "ref_categorias": 3,       # modo livre: categorias diferentes para 100% do dia
    "meta_minutos": 180,
    "meta_questoes": 30,
    "meta_revisoes": 2,
    "dias_folga": [],          # 0 = segunda ... 6 = domingo
    "lembrete_ativo": True,
    "hora_lembrete": 20,
    "animacao": True,
    "tamanho_widget": 1.0,
    "widget_x": None,
    "widget_y": None,
    "travar_posicao": True,     # fixa na tela (destrave pelo menu para mover)
}

# (limiar de crescimento, nome, descrição)
ESTAGIOS = [
    (0,   "Semente",         "Uma sementinha esperando o primeiro estudo."),
    (2,   "Germinando",      "A casca rachou! Algo está nascendo."),
    (6,   "Broto",           "O primeiro broto saiu da terra."),
    (14,  "Muda",            "Uma muda frágil, precisa de constância."),
    (26,  "Plantinha",       "Folhas novas a cada semana de foco."),
    (42,  "Arbusto",         "O caule ficou lenhoso. Raízes firmes!"),
    (62,  "Arvoreta",        "Já dá para chamar de árvore pequena."),
    (88,  "Árvore jovem",    "Copa crescendo, galhos se abrindo."),
    (120, "Árvore",          "Uma árvore de verdade. Começam as flores."),
    (150, "Árvore frondosa", "Copa cheia e florida. Disciplina de aprovado!"),
]
G_MAX = 160.0

LIMIAR_DIA = 0.35        # abaixo disso o dia é "fraco" e a planta decai
GANHO_MAX = 1.0          # ganho em um dia com 100% das metas e saúde cheia
EXP_GANHO = 1.6          # curva: pouco esforço rende pouco
SAUDE_INICIAL = 80.0

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]
DIAS_SEMANA = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
DIAS_SEMANA_CURTO = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]

FRASES = {
    "otimo": [
        "Raízes fortes! A constância está te levando longe.",
        "Hoje a plantinha agradece: meta batida.",
        "É assim que se constrói uma aprovação: um dia de cada vez.",
    ],
    "bom": [
        "Bom ritmo! Mais um pouco e a meta de hoje fecha.",
        "Cada questão é uma gota d'água para a sua árvore.",
        "Você já começou, agora é só regar mais um pouco.",
    ],
    "sede": [
        "A plantinha está com sede... que tal 25 minutos de estudo?",
        "Nenhum registro hoje ainda. Bora começar pelo mais fácil?",
        "Um bloco de questões já muda o dia dela.",
    ],
    "mal": [
        "Ela está secando. Volte hoje e ela começa a se recuperar.",
        "Recomeçar também é disciplina. Uma revisão curta já ajuda.",
        "As folhas caíram, mas as raízes ainda estão aí. Volta!",
    ],
}


# ------------------------------------------------------------------ utilidades
def hoje():
    return dt.date.today()


def chave(d):
    return d.isoformat()


def data_de(s):
    return dt.date.fromisoformat(s)


def data_extenso(d, com_ano=False):
    txt = f"{DIAS_SEMANA[d.weekday()]}, {d.day} de {MESES[d.month - 1]}"
    if com_ano:
        txt += f" de {d.year}"
    return txt[0].upper() + txt[1:]


def fmt_min(minutos):
    minutos = int(round(minutos))
    if minutos < 60:
        return f"{minutos} min"
    h, m = divmod(minutos, 60)
    return f"{h}h{m:02d}" if m else f"{h}h"


def novo_id():
    return uuid.uuid4().hex[:10]


def _slug(txt):
    base = "".join(c.lower() if c.isalnum() else "-" for c in txt)
    while "--" in base:
        base = base.replace("--", "-")
    return base.strip("-")[:30] or novo_id()


def estagio_de(g):
    idx = 0
    for i, (lim, _n, _d) in enumerate(ESTAGIOS):
        if g >= lim:
            idx = i
    return idx


def nome_saude(s):
    if s >= 75:
        return "Saudável", "💚"
    if s >= 50:
        return "Com sede", "💧"
    if s >= 25:
        return "Murchando", "🍂"
    if s > 5:
        return "Secando", "🥀"
    return "Seca", "🪵"


# ------------------------------------------------------------------ dados
class Dados:
    def __init__(self, caminho=ARQUIVO):
        self.caminho = caminho
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        self.d = self._carregar()

    # ---------- persistência
    def _novo(self):
        return {
            "versao": 1,
            "inicio": chave(hoje()),
            "config": copy.deepcopy(CONFIG_PADRAO),
            "categorias": [
                {"id": _slug(n), "nome": n, "grupo": g, "cor": c, "icone": i}
                for (n, g, c, i) in CATEGORIAS_PADRAO
            ],
            "dias": {},
            "metas": [],
            "ultimo_visto": None,
            "lembrete_enviado": "",
        }

    def _carregar(self):
        if os.path.exists(self.caminho):
            try:
                with open(self.caminho, "r", encoding="utf-8") as f:
                    d = json.load(f)
                base = self._novo()
                for k, v in base.items():
                    d.setdefault(k, v)
                for k, v in CONFIG_PADRAO.items():
                    d["config"].setdefault(k, v)
                return d
            except (OSError, ValueError):
                # arquivo corrompido: guarda uma cópia e recomeça
                shutil.copy(self.caminho, self.caminho + ".corrompido")
        d = self._novo()
        self._gravar(d)
        return d

    def _gravar(self, d):
        tmp = self.caminho + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.caminho)

    def salvar(self):
        self._gravar(self.d)
        self._backup_diario()

    def _backup_diario(self):
        pasta = os.path.join(os.path.dirname(self.caminho), "backups")
        os.makedirs(pasta, exist_ok=True)
        alvo = os.path.join(pasta, f"estudos-{chave(hoje())}.json")
        if not os.path.exists(alvo):
            shutil.copy(self.caminho, alvo)
            antigos = sorted(f for f in os.listdir(pasta) if f.startswith("estudos-"))
            for f in antigos[:-14]:
                try:
                    os.remove(os.path.join(pasta, f))
                except OSError:
                    pass

    # ---------- acesso
    @property
    def cfg(self):
        return self.d["config"]

    @property
    def inicio(self):
        return data_de(self.d["inicio"])

    def dia(self, d, criar=False):
        k = chave(d)
        if k not in self.d["dias"]:
            if not criar:
                return {"concluido": [], "agenda": [], "nota": ""}
            self.d["dias"][k] = {"concluido": [], "agenda": [], "nota": ""}
        return self.d["dias"][k]

    def categorias(self):
        return self.d["categorias"]

    def categoria(self, cid):
        for c in self.d["categorias"]:
            if c["id"] == cid:
                return c
        return {"id": cid, "nome": "Sem categoria", "grupo": "Atividade",
                "cor": "#94a3b8", "icone": "•"}

    # ---------- permissões
    @staticmethod
    def pode_concluir(d):
        h = hoje()
        return h - dt.timedelta(days=1) <= d <= h

    @staticmethod
    def pode_agendar(d):
        return d >= hoje()

    # ---------- edição de registros
    def _limpar_item(self, item):
        tipo = item.get("tipo", "estudo")
        q = max(0, int(item.get("questoes", 0) or 0))
        a = max(0, min(q, int(item.get("acertos", 0) or 0)))
        return {
            "id": item.get("id") or novo_id(),
            "categoria": item.get("categoria", ""),
            "tipo": tipo if tipo in TIPOS else "outro",
            "titulo": (item.get("titulo") or "").strip(),
            "descricao": (item.get("descricao") or "").strip(),
            "minutos": max(0, int(item.get("minutos", 0) or 0)),
            "questoes": q if tipo == "questoes" else 0,
            "acertos": a if tipo == "questoes" else 0,
        }

    def adicionar_concluido(self, d, item, origem=None):
        if not self.pode_concluir(d):
            raise ValueError("Só dá para registrar atividades de hoje ou de ontem.")
        novo = self._limpar_item(item)
        novo["id"] = novo_id()
        novo["origem"] = origem
        novo["hora"] = dt.datetime.now().strftime("%H:%M")
        self.dia(d, criar=True)["concluido"].append(novo)
        if d < self.inicio:
            self.d["inicio"] = chave(d)
        self.salvar()
        return novo

    def remover_concluido(self, d, iid):
        dia = self.dia(d, criar=True)
        alvo = next((x for x in dia["concluido"] if x["id"] == iid), None)
        if alvo is None:
            return
        if not self.pode_concluir(d):
            raise ValueError("Dias anteriores a ontem ficam fechados.")
        dia["concluido"].remove(alvo)
        if alvo.get("origem"):
            for ag in dia["agenda"]:
                if ag["id"] == alvo["origem"]:
                    ag["concluida"] = False
        self.salvar()

    def adicionar_agenda(self, d, item):
        if not self.pode_agendar(d):
            raise ValueError("A agenda é para hoje ou para os próximos dias.")
        novo = self._limpar_item(item)
        novo["id"] = novo_id()
        novo["concluida"] = False
        self.dia(d, criar=True)["agenda"].append(novo)
        self.salvar()
        return novo

    def remover_agenda(self, d, iid):
        dia = self.dia(d, criar=True)
        dia["agenda"] = [x for x in dia["agenda"] if x["id"] != iid]
        self.salvar()

    def concluir_agenda(self, d, iid, ajustes=None):
        dia = self.dia(d, criar=True)
        ag = next((x for x in dia["agenda"] if x["id"] == iid), None)
        if ag is None or ag.get("concluida"):
            return None
        item = dict(ag)
        if ajustes:
            item.update(ajustes)
        novo = self.adicionar_concluido(d, item, origem=iid)
        ag["concluida"] = True
        self.salvar()
        return novo

    def mover_agenda(self, de, para, iid):
        origem = self.dia(de, criar=True)
        ag = next((x for x in origem["agenda"] if x["id"] == iid), None)
        if ag is None:
            return
        origem["agenda"].remove(ag)
        ag = dict(ag)
        ag["concluida"] = False
        self.dia(para, criar=True)["agenda"].append(ag)
        self.salvar()

    def pendencias(self, dias=21):
        """Itens da agenda de dias passados que não foram concluídos."""
        h = hoje()
        out = []
        for i in range(1, dias + 1):
            d = h - dt.timedelta(days=i)
            for ag in self.dia(d)["agenda"]:
                if not ag.get("concluida"):
                    out.append((d, ag))
        return out

    def definir_nota(self, d, texto):
        self.dia(d, criar=True)["nota"] = texto
        self.salvar()

    # ---------- categorias
    def adicionar_categoria(self, nome, grupo="Matéria", cor="#22c55e", icone="📌"):
        cid = _slug(nome)
        ids = {c["id"] for c in self.d["categorias"]}
        while cid in ids:
            cid = f"{cid}-{novo_id()[:3]}"
        cat = {"id": cid, "nome": nome, "grupo": grupo, "cor": cor, "icone": icone}
        self.d["categorias"].append(cat)
        self.salvar()
        return cat

    def editar_categoria(self, cid, **campos):
        for c in self.d["categorias"]:
            if c["id"] == cid:
                c.update({k: v for k, v in campos.items() if v is not None})
        self.salvar()

    def remover_categoria(self, cid):
        self.d["categorias"] = [c for c in self.d["categorias"] if c["id"] != cid]
        self.salvar()

    # ---------- cálculo
    def resumo(self, dia, d=None):
        r = {"minutos": 0, "questoes": 0, "acertos": 0, "revisoes": 0, "itens": 0, "categorias": 0, "metas": 0}
        cats = set()
        for x in dia.get("concluido", []):
            cats.add(x.get("categoria"))
            r["itens"] += 1
            r["minutos"] += x.get("minutos", 0)
            r["questoes"] += x.get("questoes", 0)
            r["acertos"] += x.get("acertos", 0)
            if x.get("tipo") == "revisao":
                r["revisoes"] += 1
        r["categorias"] = len(cats)
        if d is not None:
            k = chave(d)
            r["metas"] = sum(1 for m in self.d.get("metas", []) if m.get("concluida_em") == k)
        return r

    def componentes(self, r):
        c = self.cfg
        out = []
        if c.get("metas_numericas"):
            itens = (("minutos", r["minutos"], c["meta_minutos"], 0.45),
                     ("questoes", r["questoes"], c["meta_questoes"], 0.35),
                     ("revisoes", r["revisoes"], c["meta_revisoes"], 0.20))
        else:
            itens = (("atividades", r["itens"], max(1, int(c.get("ref_atividades", 4))), 0.6),
                     ("categorias", r["categorias"], max(1, int(c.get("ref_categorias", 3))), 0.4))
        for nome, valor, meta, peso in itens:
            if meta and meta > 0:
                out.append((nome, valor, meta, peso, min(valor / meta, 1.25)))
        return out

    def pontuacao(self, r):
        comps = self.componentes(r)
        base = 0.0
        if comps:
            total = sum(p for *_x, p, _f in comps)
            base = sum(p * f for *_x, p, f in comps) / total
        # cada meta escrita concluída no dia vale um bônus
        return min(1.25, base + 0.25 * r.get("metas", 0))

    @staticmethod
    def _ganho(score, saude):
        if score <= 0:
            return 0.0
        return GANHO_MAX * (score ** EXP_GANHO) * (0.5 + 0.5 * saude / 100.0)

    def simular(self):
        h = hoje()
        d = self.inicio
        g, s = 0.0, SAUDE_INICIAL
        seq = melhor = fracos = 0
        por_dia = {}
        folga = set(self.cfg.get("dias_folga", []))

        while d < h:
            r = self.resumo(self.dia(d), d)
            sc = self.pontuacao(r)
            k = chave(d)
            if d.weekday() in folga and sc < LIMIAR_DIA:
                por_dia[k] = {"score": sc, "status": "folga"}
            elif sc >= LIMIAR_DIA:
                fracos = 0
                g += self._ganho(sc, s)
                s = min(100.0, s + 22.0 * sc)
                seq += 1
                melhor = max(melhor, seq)
                por_dia[k] = {"score": sc, "status": "bom" if sc >= 1.0 else "parcial"}
            else:
                fracos += 1
                fator = 1.0 - sc / LIMIAR_DIA
                perda = min(1.2 + 0.6 * (fracos - 1), 4.0) * fator
                g = g + self._ganho(sc, s) - perda
                s -= min(12.0 + 8.0 * (fracos - 1), 40.0) * fator
                seq = 0
                por_dia[k] = {"score": sc, "status": "fraco" if sc > 0 else "vazio"}
            g = max(0.0, min(G_MAX, g))
            s = max(0.0, min(100.0, s))
            d += dt.timedelta(days=1)

        # hoje: conta o ganho em tempo real, sem aplicar decaimento
        r_hoje = self.resumo(self.dia(h), h)
        sc_hoje = self.pontuacao(r_hoje)
        g_ontem, s_ontem = g, s
        ganho_hoje = self._ganho(sc_hoje, s)
        g = min(G_MAX, g + ganho_hoje)
        if sc_hoje >= LIMIAR_DIA:
            s = min(100.0, s + 22.0 * sc_hoje)
            seq += 1
            melhor = max(melhor, seq)
        por_dia[chave(h)] = {"score": sc_hoje, "status": "hoje"}

        idx = estagio_de(g)
        lim_atual = ESTAGIOS[idx][0]
        if idx + 1 < len(ESTAGIOS):
            lim_prox = ESTAGIOS[idx + 1][0]
            prog = (g - lim_atual) / (lim_prox - lim_atual)
            falta = lim_prox - g
            prox_nome = ESTAGIOS[idx + 1][1]
        else:
            lim_prox, prog, falta, prox_nome = G_MAX, (g - lim_atual) / (G_MAX - lim_atual), 0.0, None

        return {
            "g": g, "saude": s, "g_ontem": g_ontem, "saude_ontem": s_ontem,
            "estagio": idx, "estagio_nome": ESTAGIOS[idx][1],
            "estagio_desc": ESTAGIOS[idx][2],
            "prox_nome": prox_nome, "progresso_estagio": max(0.0, min(1.0, prog)),
            "falta": max(0.0, falta),
            "dias_para_prox": (falta / self._ganho(1.0, 100.0)) if falta > 0 else 0,
            "sequencia": seq, "melhor_sequencia": melhor, "dias_fracos": fracos,
            "hoje": r_hoje, "score_hoje": sc_hoje, "ganho_hoje": ganho_hoje,
            "componentes_hoje": self.componentes(r_hoje),
            "por_dia": por_dia,
            "frase": self._frase(sc_hoje, s),
        }

    @staticmethod
    def _frase(score, saude):
        rnd = random.Random(chave(hoje()) + str(int(score * 10)))
        if score >= 1.0:
            grupo = "otimo"
        elif score > 0:
            grupo = "bom"
        elif saude >= 40:
            grupo = "sede"
        else:
            grupo = "mal"
        return rnd.choice(FRASES[grupo])

    def estatisticas(self):
        tot = {"minutos": 0, "questoes": 0, "acertos": 0, "revisoes": 0, "itens": 0, "dias": 0}
        por_cat = {}
        for k, dia in self.d["dias"].items():
            if dia.get("concluido"):
                tot["dias"] += 1
            for x in dia.get("concluido", []):
                tot["itens"] += 1
                tot["minutos"] += x.get("minutos", 0)
                tot["questoes"] += x.get("questoes", 0)
                tot["acertos"] += x.get("acertos", 0)
                if x.get("tipo") == "revisao":
                    tot["revisoes"] += 1
                pc = por_cat.setdefault(x.get("categoria", ""), {
                    "minutos": 0, "questoes": 0, "acertos": 0, "revisoes": 0, "itens": 0})
                pc["itens"] += 1
                pc["minutos"] += x.get("minutos", 0)
                pc["questoes"] += x.get("questoes", 0)
                pc["acertos"] += x.get("acertos", 0)
                if x.get("tipo") == "revisao":
                    pc["revisoes"] += 1
        h = hoje()
        ultimos = []
        for i in range(29, -1, -1):
            d = h - dt.timedelta(days=i)
            ultimos.append((d, self.pontuacao(self.resumo(self.dia(d), d))))
        media7 = sum(s for _d, s in ultimos[-7:]) / 7.0
        return {"total": tot, "por_categoria": por_cat, "ultimos": ultimos, "media7": media7}

    # ---------- metas escritas (com datas opcionais)
    def metas(self):
        return self.d.setdefault("metas", [])

    def adicionar_meta(self, titulo, descricao="", categoria="", inicio=None, prazo=None):
        m = {"id": novo_id(), "titulo": titulo.strip(), "descricao": (descricao or "").strip(),
             "categoria": categoria or "", "inicio": chave(inicio) if inicio else None,
             "prazo": chave(prazo) if prazo else None, "criada": chave(hoje()), "concluida_em": None}
        self.metas().append(m)
        self.salvar()
        return m

    def editar_meta(self, mid, **campos):
        for m in self.metas():
            if m["id"] == mid:
                for k, v in campos.items():
                    if k in ("inicio", "prazo"):
                        v = chave(v) if v else None
                    m[k] = v
        self.salvar()

    def remover_meta(self, mid):
        self.d["metas"] = [m for m in self.metas() if m["id"] != mid]
        self.salvar()

    def concluir_meta(self, mid, concluir=True):
        for m in self.metas():
            if m["id"] == mid:
                m["concluida_em"] = chave(hoje()) if concluir else None
        self.salvar()

    def metas_do_dia(self, d):
        """Metas que começam, vencem ou foram concluídas no dia d."""
        k = chave(d)
        out = []
        for m in self.metas():
            marcas = []
            if m.get("inicio") == k:
                marcas.append("inicio")
            if m.get("prazo") == k:
                marcas.append("prazo")
            if m.get("concluida_em") == k:
                marcas.append("concluida")
            if marcas:
                out.append((m, marcas))
        return out

    # ---------- estado visto / lembrete
    def marcar_visto(self, g, s):
        uv = self.d.get("ultimo_visto") or {}
        if abs(uv.get("g", -1) - g) > 0.0005 or abs(uv.get("saude", -1) - s) > 0.05:
            self.d["ultimo_visto"] = {"g": round(g, 4), "saude": round(s, 2)}
            self._gravar(self.d)
