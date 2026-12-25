#!/usr/bin/env python3
"""
Monitor de concursos - área de Química (Química Industrial) - Brasil inteiro
Alvo principal: PF, PCDF, PCMG e PM  +  varredura nos 27 estados.

Uso:
    pip install requests beautifulsoup4
    python3 monitor_concursos.py             # busca, gera relatorio_concursos.html e abre
    python3 monitor_concursos.py --sem-abrir
    python3 monitor_concursos.py --demo      # relatório de EXEMPLO (dados fictícios, sem internet)

Os dados vêm de notícias (Bing News + Google News) e são extraídos por padrões de
texto. Sempre confirme no edital oficial antes de decidir.
"""
import base64
import html
import json
import re
import sys
import time
import unicodedata
import webbrowser
import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote, urlparse, parse_qs
import xml.etree.ElementTree as ET

import requests
from bs4 import BeautifulSoup

# ----------------------------- CONFIGURAÇÃO -----------------------------
ALVO = {
    "PF - Polícia Federal": {"uf": "BR", "consultas": [
        "concurso Polícia Federal perito criminal química",
        "concurso PF perito criminal federal edital"]},
    "PCDF - Polícia Civil do DF": {"uf": "DF", "consultas": [
        "concurso PCDF perito criminal química",
        "concurso PCDF perito edital"]},
    "PCMG - Polícia Civil de MG": {"uf": "MG", "consultas": [
        "concurso PCMG perito criminal química",
        "concurso Polícia Civil Minas Gerais perito edital"]},
    "PM - Polícias Militares": {"uf": None, "consultas": [
        "concurso PM oficial químico",
        "concurso Polícia Militar químico industrial edital"]},
}
BRASIL_GERAL = [
    "concurso químico inscrições abertas",
    "concurso química industrial edital",
    "concurso perito criminal química edital",
    "concurso químico nível superior edital",
]
VARRER_ESTADOS = True            # uma busca "concurso químico <estado>" por UF
ESTADOS = {
    "AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia",
    "CE": "Ceará", "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás",
    "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul", "MG": "Minas Gerais",
    "PA": "Pará", "PB": "Paraíba", "PR": "Paraná", "PE": "Pernambuco", "PI": "Piauí",
    "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte", "RS": "Rio Grande do Sul",
    "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo",
    "SE": "Sergipe", "TO": "Tocantins",
}
LINKS_OFICIAIS = {
    "PF - Polícia Federal": "https://www.gov.br/pf/pt-br/assuntos/concursos",
    "PCDF - Polícia Civil do DF": "https://www.pcdf.df.gov.br/",
    "PCMG - Polícia Civil de MG": "https://www.policiacivil.mg.gov.br/",
}
JANELA_DIAS = 90                 # só notícias dos últimos N dias
MAX_ITENS_ALVO = 8               # por órgão-alvo
MAX_ITENS_BRASIL = 150
MAX_PAGINAS_LIDAS = 100          # por grupo (limita o tempo de execução)
PASTA = Path(__file__).parent
ARQ_HISTORICO = PASTA / "historico_concursos.json"
ARQ_RELATORIO = PASTA / "relatorio_concursos.html"
ARQ_DEMO = PASTA / "relatorio_exemplo.html"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:120.0) Gecko/20100101 Firefox/120.0"}
# -------------------------------------------------------------------------

STATUS = {  # chave: (rótulo, ordem)
    "aberta": ("Inscrições abertas", 0),
    "edital": ("Edital publicado", 1),
    "banca": ("Banca definida", 2),
    "autorizado": ("Autorizado / previsto", 3),
    "sem_info": ("Sem informação clara", 4),
    "encerrada": ("Inscrições encerradas", 5),
}
STATUS_REGRAS = [
    ("encerrada", re.compile(r"inscri[çc][õo]es?\s+(?:foram\s+)?encerrad", re.I)),
    ("aberta", re.compile(r"inscri[çc][õo]es?\s+(?:est[aã]o\s+)?abert|inscreva-se|inscri[çc][õo]es?\s+at[eé]", re.I)),
    ("edital", re.compile(r"edital\s+(?:foi\s+)?(?:publicado|divulgado|oficial)|publica(?:ou|do)\s+o\s+edital|edital\s+j[aá]\s+saiu|inscri[çc][õo]es?\s+(?:de|a\s+partir\s+de)\s+\d", re.I)),
    ("banca", re.compile(r"banca\s+(?:definida|contratada|escolhida)|comiss[ãa]o\s+(?:formada|organizadora)", re.I)),
    ("autorizado", re.compile(r"autoriz|aprovad[oa]\s+(?:o\s+)?concurso|concurso\s+(?:foi\s+)?aprovad|previs[ãa]o|prev[êe]|(?:deve|pode|vai)\s+sair|edital\s+previsto|expectativa", re.I)),
]
RE_QUIMICA = re.compile(r"qu[ií]mic", re.I)
RE_QUIM_IND = re.compile(r"qu[ií]mica industrial|qu[ií]mico industrial", re.I)
RE_PERITO = re.compile(r"perito|per[ií]cia", re.I)
RE_SALARIO = re.compile(r"R\$\s?\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?(?:\s*mil\b)?", re.I)
RE_AGREGADOR = re.compile(r"concursos\s+(?:p[úu]blicos\s+)?(?:abertos|em\s+aberto|previstos)|veja\s+os\s+concursos|lista\s+de\s+concursos|concursos\s+p[úu]blicos\s+(?:em|no|na)\b"
    r"|editais\s+(?:abertos|previstos)|concursos\s+(?:\w+\s+)?20\d\d\b|vagas\s+em\s+editais", re.I)
RE_POS = re.compile(r"convoca[çc][ãa]o|excedentes|nomead|nomea[çc]|resultado\s+(?:final|preliminar|da)|gabarito"
                    r"|homologa|aprovados", re.I)
RE_NUM = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b")
RE_EXT = re.compile(r"\b(\d{1,2})\s*[º°]?\s+de\s+([a-zçã]+)(?:\s+de\s+(\d{4}))?", re.I)
MESES = {m: i for i, m in enumerate(
    ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
     "setembro", "outubro", "novembro", "dezembro"], 1)}
MESES["marco"] = 3


# ------------------------------- datas ----------------------------------
def _mk(d, m, y, hoje):
    try:
        if y is None:
            x = dt.date(hoje.year, m, d)
            if x < hoje - dt.timedelta(days=180):
                x = dt.date(hoje.year + 1, m, d)
            return x
        y = int(y)
        return dt.date(y + 2000 if y < 100 else y, m, d)
    except ValueError:
        return None


def parse_datas(texto, hoje):
    achados = []
    for m in RE_NUM.finditer(texto):
        x = _mk(int(m.group(1)), int(m.group(2)), m.group(3), hoje)
        if x:
            achados.append((m.start(), x))
    for m in RE_EXT.finditer(texto):
        mes = MESES.get(m.group(2).lower())
        if mes:
            x = _mk(int(m.group(1)), mes, m.group(3), hoje)
            if x:
                achados.append((m.start(), x))
    return [x for _, x in sorted(achados)]


def fmt(d):
    return d.strftime("%d/%m/%Y") if d else ""


# ----------------------------- extração ---------------------------------
def sentencas(texto):
    return re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", texto))


def trechos(texto, palavra, limite=2):
    achados = []
    for s in sentencas(texto):
        if re.search(palavra, s, re.I) and (RE_NUM.search(s) or RE_EXT.search(s)):
            achados.append(s.strip()[:260])
        if len(achados) >= limite:
            break
    return achados


def janela_inscricao(trechos_, hoje):
    for s in trechos_:
        m = re.search(r"inscri", s, re.I)
        seg = s[m.start():] if m else s
        corte = re.search(r"prova", seg, re.I)
        if corte:
            seg = seg[:corte.start()]
        datas = parse_datas(seg, hoje)
        if not datas:
            continue
        if len(datas) >= 2:
            return min(datas), max(datas)
        if re.search(r"a\s+partir|in[ií]ci|come[çc]|abrem|abertura", seg, re.I):
            return datas[0], None
        return None, datas[0]
    return None, None


def data_prova(trechos_, hoje):
    for s in trechos_:
        m = re.search(r"\bprovas?\b", s, re.I)
        seg = s[m.start():] if m else s
        datas = parse_datas(seg, hoje)
        if datas:
            futuras = [d for d in datas if d >= hoje]
            return min(futuras) if futuras else max(datas)
    return None


def valor(s):
    try:
        n = float(re.sub(r"[^\d,]", "", s.replace(".", "")).replace(",", "."))
        return n * 1000 if re.search(r"mil\b", s, re.I) else n
    except ValueError:
        return 0.0


def detectar_uf(texto):
    melhor, tam = None, 0
    for sigla, nome in ESTADOS.items():
        if re.search(r"\b" + re.escape(nome) + r"\b", texto, re.I) and len(nome) > tam:
            melhor, tam = sigla, len(nome)
    return melhor


def uf_do_titulo(titulo):
    achados = {u for u in re.findall(r"\b([A-Z]{2})\b", titulo) if u in ESTADOS}
    return achados.pop() if len(achados) == 1 else None


def refinar_status(status, ini, fim, hoje):
    if status not in ("aberta", "edital", "sem_info"):
        return status
    if fim and fim < hoje:
        return "encerrada"
    if ini and fim and ini <= hoje <= fim:
        return "aberta"
    if ini and ini > hoje and status in ("aberta", "sem_info"):
        return "edital"
    return status


def classificar(texto):
    for chave, rx in STATUS_REGRAS:
        if rx.search(texto):
            return chave
    return "sem_info"


def extrair_dados(titulo, descricao, corpo, hoje):
    texto = ". ".join([titulo, descricao, corpo])
    status = classificar(". ".join([titulo, descricao]))
    do_titulo = status != "sem_info"
    if not do_titulo:
        status = classificar(corpo[:3000])
    if RE_POS.search(titulo):
        status = "encerrada"          # convocações, resultados, gabaritos: concurso já em fase final
    insc = trechos(texto, r"inscri")
    prova = trechos(texto, r"\bprovas?\b")
    ini, fim = janela_inscricao(insc, hoje)
    salarios = sorted({x.strip() for x in RE_SALARIO.findall(texto) if valor(x) >= 1000},
                      key=valor, reverse=True)[:3]
    return {
        "abrange_quimica": bool(RE_QUIMICA.search(texto)),
        "quimica_industrial": bool(RE_QUIM_IND.search(texto)),
        "perito": bool(RE_PERITO.search(texto)),
        "agregador": bool(RE_AGREGADOR.search(titulo)),
        "status_do_titulo": do_titulo,
        "remuneracao": salarios,
        "status": refinar_status(status, ini, fim, hoje),
        "inscricao": insc, "prova": prova,
        "insc_ini": ini, "insc_fim": fim, "prova_data": data_prova(prova, hoje),
    }


# ------------------------------- coleta ---------------------------------
def _rss_bing(consulta):
    url = "https://www.bing.com/news/search?q=" + quote(consulta) + "&format=rss&mkt=pt-BR&setlang=pt-BR"
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    itens = []
    for it in ET.fromstring(r.content).iter("item"):
        link = (it.findtext("link") or "").strip()
        real = parse_qs(urlparse(link).query).get("url", [link])[0]
        fonte = next((c.text for c in it if c.tag.lower().endswith("source")), "") or ""
        itens.append({"titulo": (it.findtext("title") or "").strip(), "link": real,
                      "data": it.findtext("pubDate") or "", "fonte": fonte,
                      "descricao": (it.findtext("description") or "").strip()})
    return itens


def _rss_google(consulta):
    url = ("https://news.google.com/rss/search?q=" + quote(f"{consulta} when:{JANELA_DIAS}d")
           + "&hl=pt-BR&gl=BR&ceid=BR:pt-419")
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    itens = []
    for it in ET.fromstring(r.content).iter("item"):
        desc = BeautifulSoup(it.findtext("description") or "", "html.parser").get_text(" ")
        itens.append({"titulo": (it.findtext("title") or "").strip(),
                      "link": (it.findtext("link") or "").strip(),
                      "data": it.findtext("pubDate") or "", "fonte": (it.findtext("source") or "").strip(),
                      "descricao": desc.strip()})
    return itens


def buscar_noticias(consulta):
    todos = []
    for fn in (_rss_bing, _rss_google):
        try:
            todos += fn(consulta)
        except Exception as e:
            print(f"   [aviso] {fn.__name__[5:]} falhou em '{consulta}': {str(e)[:90]}", file=sys.stderr)
    return todos


def data_noticia(txt):
    try:
        return parsedate_to_datetime(txt).date()
    except Exception:
        return None


def decodificar_google(url, timeout=15):
    """Descobre o endereço real de uma matéria a partir do link do Google News."""
    p = urlparse(url)
    partes = p.path.split("/")
    if p.hostname != "news.google.com" or len(partes) < 2 or partes[-2] not in ("articles", "read"):
        return None
    b64 = partes[-1]
    try:
        bruto = base64.urlsafe_b64decode(b64 + "==").decode("latin1")
        if bruto.startswith("\x08\x13\x22"):
            bruto = bruto[3:]
        if bruto.endswith("\xd2\x01\x00"):
            bruto = bruto[:-3]
        n = ord(bruto[0])
        bruto = bruto[2:n + 1] if n >= 0x80 else bruto[1:n + 1]
        if not bruto.startswith("AU_yqL"):
            return bruto if bruto.startswith("http") else None
    except Exception:
        pass
    r = requests.get(f"https://news.google.com/rss/articles/{b64}", headers=HEADERS, timeout=timeout)
    div = BeautifulSoup(r.text, "html.parser").select_one("c-wiz > div[jscontroller]")
    if not div or not div.get("data-n-a-sg") or not div.get("data-n-a-ts"):
        return None
    req = ["Fbv4je", '["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],'
           '"X","X",1,[1,1,1],1,1,null,0,0,null,0],"%s",%s,"%s"]' % (b64, div["data-n-a-ts"], div["data-n-a-sg"])]
    resp = requests.post("https://news.google.com/_/DotsSplashUi/data/batchexecute",
                         headers={**HEADERS, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"},
                         data="f.req=" + quote(json.dumps([[req]])), timeout=timeout)
    dados = json.loads(resp.text.split("\n\n")[1])[:-2]
    return json.loads(dados[0][2])[1]


def resolver_e_ler(link):
    real = link
    if "news.google.com" in link:
        try:
            real = decodificar_google(link) or link
        except Exception:
            real = link
        time.sleep(0.4)
    if "news.google.com" in real:
        return real, ""
    return real, ler_pagina(real)


def ler_pagina(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=15, allow_redirects=True)
        if r.status_code != 200 or "news.google.com" in r.url:
            return ""
        soup = BeautifulSoup(r.content, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        arts = soup.find_all("article")
        node = max(arts, key=lambda a: len(a.get_text())) if arts else (soup.find("main") or soup.body or soup)
        txt = node.get_text(" ")
        if len(txt) < 400:
            txt = (soup.body or soup).get_text(" ")
        return txt[:6000]
    except Exception:
        return ""


def chave_titulo(t):
    t = re.sub(r"\s[-–|]\s[^-–|]{2,40}$", "", t.lower())
    return re.sub(r"\W+", "", t)[:80]


def ordenar(itens):
    return sorted(itens, key=lambda x: (STATUS[x["status"]][1], not x["quimica_industrial"],
                                        not x["abrange_quimica"], x["insc_fim"] or dt.date.max))


def coletar_grupo(consultas, vistos, historico, hoje, max_itens, filtrar_quimica):
    brutos = []
    limite = hoje - dt.timedelta(days=JANELA_DIAS)
    for consulta, uf in consultas:
        for it in buscar_noticias(consulta):
            k = chave_titulo(it["titulo"])
            d = data_noticia(it["data"])
            if k in vistos or (d and d < limite):
                continue
            vistos.add(k)
            it["uf"] = uf
            it["data_dt"] = d
            brutos.append(it)
        time.sleep(0.6)
    alvo = brutos[:MAX_PAGINAS_LIDAS]
    with ThreadPoolExecutor(max_workers=6) as ex:
        resolvidos = list(ex.map(lambda i: resolver_e_ler(i["link"]), alvo))
    saida = []
    for it, (real, corpo) in zip(alvo, resolvidos):
        it["link"] = real
        it.update(extrair_dados(it["titulo"], it["descricao"], corpo, hoje))
        # "aberta/edital" sem nenhuma data confirmada e notícia antiga: não dá para afirmar
        sem_datas = not (it["insc_ini"] or it["insc_fim"])
        antiga = it["data_dt"] is None or (hoje - it["data_dt"]).days > 14
        if it["status"] in ("aberta", "edital") and sem_datas and (antiga or not it["status_do_titulo"]):
            it["status_original"] = it["status"]
            it["status"] = "sem_info"
        if it["uf"] != "BR":
            it["uf"] = (uf_do_titulo(it["titulo"])
                        or detectar_uf(" ".join([it["titulo"], it["descricao"], corpo[:1500]]))
                        or it["uf"])
        if filtrar_quimica and not (it["abrange_quimica"] or it["perito"]):
            continue
        it["novo"] = it["link"] not in historico
        saida.append(it)
    return ordenar(saida)[:max_itens]


def coletar(hoje):
    historico = set()
    if ARQ_HISTORICO.exists():
        try:
            historico = set(json.loads(ARQ_HISTORICO.read_text(encoding="utf-8")))
        except Exception:
            pass
    vistos, grupos = set(), {}
    for nome, cfg in ALVO.items():
        print(f"Buscando: {nome} ...")
        cons = [(q, cfg["uf"]) for q in cfg["consultas"]]
        grupos[nome] = coletar_grupo(cons, vistos, historico, hoje, MAX_ITENS_ALVO, False)
    print("Buscando: Brasil (geral) ...")
    cons = [(q, None) for q in BRASIL_GERAL]
    if VARRER_ESTADOS:
        cons += [(f"concurso químico {nome} edital", uf) for uf, nome in ESTADOS.items()]
    grupos["Brasil - todos os estados"] = coletar_grupo(cons, vistos, historico, hoje, MAX_ITENS_BRASIL, True)
    todos = {i["link"] for g in grupos.values() for i in g}
    ARQ_HISTORICO.write_text(json.dumps(sorted(historico | todos)), encoding="utf-8")
    return grupos


# ------------------------------- demo -----------------------------------
def demo_dados(hoje):
    f = lambda n: fmt(hoje + dt.timedelta(days=n))
    base = [
        ("PF - Polícia Federal", "BR", "[EXEMPLO] Concurso fictício A - perito criminal, área química industrial",
         f"Edital publicado. Salário de R$ 26.036,00. As inscrições vão de {f(-5)} a {f(3)}. A prova objetiva será em {f(40)}."),
        ("PCDF - Polícia Civil do DF", "DF", "[EXEMPLO] Concurso fictício B - perito criminal (química)",
         f"Concurso autorizado, previsão de edital para o próximo trimestre. Remuneração de R$ 24.500,00."),
        ("PCMG - Polícia Civil de MG", "MG", "[EXEMPLO] Concurso fictício C - perito químico",
         f"Edital publicado: inscrições de {f(6)} a {f(36)}. Prova em {f(75)}. Salário R$ 14.300,00. Vagas para química industrial."),
        ("PM - Polícias Militares", "SP", "[EXEMPLO] Concurso fictício D - oficial químico",
         f"As inscrições foram encerradas em {f(-12)}. Prova em {f(15)}. Salário de R$ 9.800,00. Cargo de químico."),
        ("Brasil - todos os estados", "GO", "[EXEMPLO] Concurso fictício E - químico, nível superior",
         f"Inscrições abertas até {f(20)}. Remuneração de R$ 7.250,00. A prova será aplicada em {f(52)}. Exige graduação em química industrial."),
        ("Brasil - todos os estados", "BA", "[EXEMPLO] Concurso fictício F - químico (banca definida)",
         "Banca definida. Concurso para químico ainda sem data de edital."),
        ("Brasil - todos os estados", "PE", "[EXEMPLO] Concurso fictício G - perito criminal",
         f"Inscrições abertas até {f(2)}. Salário de R$ 12.000,00. Prova em {f(28)}. Perito criminal em várias áreas."),
    ]
    grupos = {n: [] for n in list(ALVO) + ["Brasil - todos os estados"]}
    for grupo, uf, titulo, texto in base:
        it = {"titulo": titulo, "link": "#", "data": "", "fonte": "dados fictícios", "descricao": "",
              "uf": uf, "data_dt": hoje, "novo": True}
        it.update(extrair_dados(titulo, "", texto, hoje))
        grupos[grupo].append(it)
    return {k: ordenar(v) for k, v in grupos.items()}


# ------------------------------- HTML -----------------------------------
STOP = set("""concurso concursos edital editais publicado publicados publica abre abrem abertas abertos aberta aberto
inscricoes inscricao inscreva inscrever vagas vaga salarios salario ate mil para com por uma das dos que sai saiu novo
nova confira veja saiba mais blog publico publicos cargo cargos nivel superior medio cadastro reserva urgente prazo
ultimos dias hoje termina terminam neste domingo oferece oferta iniciais inicial remuneracao estudar disputar conheca
principais datas cronograma quais como quem pode fazer sobre estrategia diversos diversas""".split())


ETAPA = {"sem_info": 0, "autorizado": 1, "banca": 2, "edital": 3, "aberta": 4, "encerrada": 5}


def tokens_chave(titulo):
    t = unicodedata.normalize("NFKD", titulo.lower()).encode("ascii", "ignore").decode()
    t = re.sub(r"\s[-|]\s[^-|]{2,40}$", "", t)
    ufs = {u.lower() for u in ESTADOS}
    return {x for x in re.findall(r"[a-z0-9]{2,}", t)
            if x not in STOP and x not in ufs and not re.fullmatch(r"20\d\d|\d{1,2}|r\d*", x)}


def agrupar(itens):
    """Junta matérias do mesmo concurso (mesmo fim de inscrição + palavra-chave em comum)."""
    clusters = []
    for it in itens:
        toks = tokens_chave(it["titulo"])
        alvo = None
        for c in clusters:
            r = c["rep"]
            if not (c["toks"] & toks):
                continue
            a, b = r.get("insc_fim"), it.get("insc_fim")
            mesma_uf = bool(r.get("uf")) and r.get("uf") == it.get("uf")
            if (a and b and (a == b or (abs((a - b).days) <= 2 and mesma_uf))) or ((not a or not b) and mesma_uf):
                alvo = c
                break
        if alvo is None:
            clusters.append({"rep": it, "toks": set(toks), "membros": [it]})
        else:
            alvo["membros"].append(it)
            alvo["toks"] |= toks
    saida = []
    for c in clusters:
        m = c["membros"]
        orig = max(m, key=lambda x: (x["quimica_industrial"], x["abrange_quimica"], bool(x["prova_data"]),
                                     bool(x["remuneracao"]), bool(x["insc_ini"])))
        rep = dict(orig)
        for campo in ("prova_data", "uf", "remuneracao", "insc_ini"):
            if not rep.get(campo):
                rep[campo] = next((x[campo] for x in m if x.get(campo)), rep.get(campo))
        rep["quimica_industrial"] = any(x["quimica_industrial"] for x in m)
        rep["abrange_quimica"] = any(x["abrange_quimica"] for x in m)
        rep["extras"] = [x for x in m if x is not orig]
        datados = [x for x in m if x.get("insc_fim")]
        if datados:        # matérias do mesmo concurso: vale a etapa mais avançada entre as que têm data
            rep["status"] = max((x["status"] for x in datados), key=lambda k: ETAPA[k])
        saida.append(rep)
    return saida


def mais(it):
    n = len(it.get("extras") or [])
    return f" <small class='nd'>+{n} matéria{'s' if n != 1 else ''}</small>" if n else ""


def esc(x):
    return html.escape(str(x))


def badge(txt, cls):
    return f"<span class='bd {cls}'>{esc(txt)}</span>"


def badge_insc(it, hoje):
    if it["status"] == "encerrada":
        return badge("encerrada", "mut")
    if it["insc_fim"]:
        n = (it["insc_fim"] - hoje).days
        if n < 0:
            return badge("encerrada", "mut")
        if n == 0:
            return badge("encerra HOJE", "urg")
        if n <= 7:
            return badge(f"encerra em {n} dia{'s' if n != 1 else ''}", "urg")
        return badge(f"{n} dias restantes", "ok")
    return ""


def badge_prova(it, hoje):
    d = it["prova_data"]
    if not d:
        return ""
    n = (d - hoje).days
    if n < 0:
        return badge("já realizada", "mut")
    if n == 0:
        return badge("prova HOJE", "urg")
    if n <= 7:
        return badge(f"em {n} dia{'s' if n != 1 else ''}", "urg")
    if n <= 30:
        return badge(f"em {n} dias", "warn")
    return badge(f"em {n} dias", "mut")


def texto_insc(it):
    if it["insc_ini"] and it["insc_fim"]:
        return f"{fmt(it['insc_ini'])} a {fmt(it['insc_fim'])}"
    if it["insc_fim"]:
        return f"até {fmt(it['insc_fim'])}"
    if it["insc_ini"]:
        return f"a partir de {fmt(it['insc_ini'])}"
    return ""


def tags_quimica(it):
    if it["quimica_industrial"]:
        return badge("Química Industrial", "qi")
    if it["abrange_quimica"]:
        return badge("Cita química", "qs")
    if it["perito"]:
        return badge("Perito: ver áreas no edital", "mut")
    return badge("Química não citada", "mut")


def card(it, hoje):
    rot = STATUS[it["status"]][0]
    sal = it["remuneracao"]
    sal_html = (f"<div class='sal'>{esc(sal[0])}" +
                (f" <small>(+ {esc(', '.join(sal[1:]))})</small>" if len(sal) > 1 else "") + "</div>"
                ) if sal else "<div class='sal nd'>remuneração não encontrada</div>"
    ti = texto_insc(it)
    insc_html = (f"<b>{esc(ti)}</b> {badge_insc(it, hoje)}" if ti else "<span class='nd'>não encontrada</span>")
    if it["inscricao"]:
        insc_html += f"<div class='sn'>{esc(it['inscricao'][0])}</div>"
    pv = fmt(it["prova_data"])
    prova_html = (f"<b>{esc(pv)}</b> {badge_prova(it, hoje)}" if pv else "<span class='nd'>não encontrada</span>")
    if it["prova"] and not pv:
        prova_html += f"<div class='sn'>{esc(it['prova'][0])}</div>"
    novo = badge("NOVO", "urg") if it.get("novo") else ""
    ex = it.get("extras") or []
    ex_html = ""
    if ex:
        lis = "".join(f"<li><a href='{esc(x['link'])}' target='_blank' rel='noopener'>{esc(x['titulo'])}</a></li>"
                      for x in ex)
        ex_html = (f"<details class='ex'><summary>+{len(ex)} matéria{'s' if len(ex) != 1 else ''} "
                   f"sobre o mesmo concurso</summary><ul>{lis}</ul></details>")
    uf = f"<span class='uf'>{esc(it['uf'])}</span>" if it.get("uf") else ""
    meta = " - ".join(x for x in [it["fonte"], fmt(it.get("data_dt"))] if x)
    return (f"<article class='card s-{it['status']}' data-s='{it['status']}' "
            f"data-q='{1 if it['abrange_quimica'] else 0}'>"
            f"<div class='top'><span class='pill'>{esc(rot)}</span>{uf}{novo}{tags_quimica(it)}"
            f"{badge('Lista de concursos', 'mut') if it.get('agregador') else ''}"
            f"{badge('Datas não confirmadas (indício: ' + STATUS[it['status_original']][0].lower() + ')', 'warn') if it.get('status_original') else ''}</div>"
            f"<h3><a href='{esc(it['link'])}' target='_blank' rel='noopener'>{esc(it['titulo'])}</a></h3>"
            f"<div class='meta'>{esc(meta)}</div>{sal_html}"
            f"<dl><dt>Inscrição</dt><dd>{insc_html}</dd><dt>Prova</dt><dd>{prova_html}</dd></dl>{ex_html}</article>")


def em_aberto(it, hoje):
    if it.get("agregador") or not (it["abrange_quimica"] or it["perito"]):
        return False
    if it["status"] == "aberta":
        return True
    return it["status"] == "edital" and not (it["insc_fim"] and it["insc_fim"] < hoje)


CSS = """
:root{--bg:#f6f7f9;--card:#fff;--txt:#1f2328;--mut:#656d76;--bd:#d8dee4;
--ok:#1a7f37;--okb:#e6f6ea;--ed:#0b5cad;--edb:#e7f1fb;--pr:#9a6700;--prb:#fff4d6;
--enc:#6e7781;--encb:#eceff2;--urg:#cf222e;--urgb:#ffebe9;--warn:#bc4c00;--warnb:#fff1e5}
@media(prefers-color-scheme:dark){:root{--bg:#0d1117;--card:#161b22;--txt:#e6edf3;--mut:#8b949e;--bd:#30363d;
--ok:#3fb950;--okb:#12261a;--ed:#58a6ff;--edb:#0f2237;--pr:#d29922;--prb:#2a2108;
--enc:#8b949e;--encb:#1c2128;--urg:#ff7b72;--urgb:#3a1618;--warn:#ffa657;--warnb:#2f1d0c}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:15px/1.45 system-ui,sans-serif}
main{max-width:1200px;margin:0 auto;padding:20px 16px 60px}
h1{margin:0}.sub{color:var(--mut);margin:4px 0 16px}a{color:var(--ed)}
.demo{background:var(--urgb);color:var(--urg);border:1px solid var(--urg);padding:10px 14px;border-radius:8px;margin-bottom:16px;font-weight:600}
.stats{display:flex;gap:10px;flex-wrap:wrap;margin:12px 0}
.stat{flex:1;min-width:150px;border-radius:10px;padding:12px 14px;border:1px solid var(--bd);border-left:6px solid var(--c);background:var(--cb)}
.stat b{display:block;font-size:28px;color:var(--c);line-height:1.1}
.s-aberta{--c:var(--ok);--cb:var(--okb)}.s-edital{--c:var(--ed);--cb:var(--edb)}
.s-banca,.s-autorizado{--c:var(--pr);--cb:var(--prb)}.s-sem_info,.s-encerrada{--c:var(--enc);--cb:var(--encb)}
h2{margin:30px 0 10px;font-size:20px}h2 small{color:var(--mut);font-weight:400;font-size:14px}
.tabela{overflow-x:auto;border:1px solid var(--bd);border-radius:10px;background:var(--card)}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{padding:8px 10px;text-align:left;border-bottom:1px solid var(--bd);vertical-align:top}
th{color:var(--mut);font-weight:600;font-size:12px;text-transform:uppercase}
tr:last-child td{border-bottom:0}td.st{border-left:6px solid var(--c);background:var(--cb);white-space:nowrap}
.filtros{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0 4px;align-items:center}
.chip{cursor:pointer;border:1px solid var(--c,var(--bd));background:var(--cb,var(--card));color:var(--c,var(--txt));
padding:5px 12px;border-radius:999px;font-size:13px;font-weight:600;user-select:none}
.chip.off{opacity:.4;background:transparent}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--bd);border-left:6px solid var(--c);border-radius:10px;padding:12px 14px}
.card.s-sem_info{border-left-style:dashed}.card.s-encerrada{opacity:.75}
.card[hidden]{display:none}
.top{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-bottom:6px}
.pill{background:var(--c);color:#fff;border-radius:999px;padding:2px 10px;font-size:12px;font-weight:700}
.s-banca .pill,.s-autorizado .pill{color:#1b1400}
.uf{border:1px solid var(--bd);border-radius:6px;padding:1px 7px;font-size:12px;font-weight:700}
.card h3{font-size:15px;margin:2px 0;line-height:1.3}.card h3 a{color:var(--txt);text-decoration:none}
.card h3 a:hover{text-decoration:underline}.meta{color:var(--mut);font-size:12px}
.sal{font-size:20px;font-weight:700;color:var(--c);margin:8px 0}.sal small{font-size:12px;color:var(--mut);font-weight:400}
.nd{color:var(--mut);font-weight:400;font-size:13px}.sal.nd{font-size:13px;color:var(--mut)}
dl{display:grid;grid-template-columns:70px 1fr;gap:4px 8px;margin:6px 0 0}dt{color:var(--mut);font-size:13px}dd{margin:0}
.sn{font-size:12px;color:var(--mut);margin-top:2px}
.bd{display:inline-block;border-radius:6px;padding:1px 8px;font-size:12px;font-weight:700;margin-left:2px}
.bd.ok{background:var(--okb);color:var(--ok)}.bd.urg{background:var(--urgb);color:var(--urg)}
.bd.warn{background:var(--warnb);color:var(--warn)}.bd.mut{background:var(--encb);color:var(--enc)}
.bd.qi{background:var(--ed);color:#fff}.bd.qs{background:var(--edb);color:var(--ed)}
.vazio{padding:16px;color:var(--mut)}
.ex{margin-top:8px;font-size:12px;color:var(--mut)}.ex summary{cursor:pointer}.ex ul{margin:4px 0 0 16px;padding:0}
[hidden]{display:none!important}
"""

JS = """
const off=new Set(['encerrada']);let soQ=false;
function aplicar(){document.querySelectorAll('.card').forEach(c=>{
 c.hidden=off.has(c.dataset.s)||(soQ&&c.dataset.q!=='1');});
 document.querySelectorAll('.grupo').forEach(g=>{const cs=g.querySelectorAll('.card');
  g.hidden=cs.length>0&&[...cs].every(c=>c.hidden);});}
document.querySelectorAll('.chip[data-f]').forEach(ch=>{
 if(off.has(ch.dataset.f))ch.classList.add('off');
 ch.onclick=()=>{const f=ch.dataset.f;off.has(f)?off.delete(f):off.add(f);ch.classList.toggle('off');aplicar();};});
document.getElementById('soq').onclick=function(){soQ=!soQ;this.classList.toggle('off',!soQ);aplicar();};
aplicar();
"""


def gerar_html(grupos, hoje, demo=False):
    todos = [i for g in grupos.values() for i in g]
    for g, itens in grupos.items():           # marca o grupo para a tabela
        for i in itens:
            i["grupo"] = g
    abertos = agrupar(sorted([i for i in todos if em_aberto(i, hoje)],
                             key=lambda x: (x["insc_fim"] or dt.date.max, not x["abrange_quimica"])))
    cont = {k: len(agrupar([i for i in todos if i["status"] == k])) for k in STATUS}
    p = [f"<!doctype html><html lang='pt-BR'><meta charset='utf-8'>"
         f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
         f"<title>Concursos - Química</title><style>{CSS}</style><main>"]
    if demo:
        p.append("<div class='demo'>RELATÓRIO DE EXEMPLO: dados totalmente fictícios, só para mostrar o visual.</div>")
    p.append(f"<h1>Concursos - área de Química</h1><p class='sub'>Atualizado em "
             f"{dt.datetime.now().strftime('%d/%m/%Y %H:%M')} - dados extraídos de notícias; "
             f"confirme sempre no edital oficial.</p>")
    p.append("<div class='stats'>")
    for k in ("aberta", "edital", "autorizado", "encerrada"):
        n = cont[k] + (cont["banca"] if k == "autorizado" else 0)
        rot = "Autorizado / previsto" if k == "autorizado" else STATUS[k][0]
        p.append(f"<div class='stat s-{k}'><b>{n}</b>{esc(rot)}</div>")
    p.append("</div>")

    p.append(f"<h2>Em aberto agora <small>({len(abertos)} - inscrições abertas ou edital publicado, só química/perito, "
             f"ordenado pelo prazo)</small></h2>")
    if abertos:
        p.append("<div class='tabela'><table><tr><th>Status</th><th>Concurso</th><th>UF</th>"
                 "<th>Remuneração</th><th>Inscrição</th><th>Prova</th><th>Química</th></tr>")
        for i in abertos:
            ti = texto_insc(i) or "-"
            pv = fmt(i["prova_data"]) or "-"
            sal = i["remuneracao"][0] if i["remuneracao"] else "-"
            p.append(f"<tr><td class='st s-{i['status']}'><b style='color:var(--c)'>{esc(STATUS[i['status']][0])}</b></td>"
                     f"<td><a href='{esc(i['link'])}' target='_blank' rel='noopener'>{esc(i['titulo'])}</a>{mais(i)}</td>"
                     f"<td>{esc(i.get('uf') or '-')}</td><td>{esc(sal)}</td>"
                     f"<td>{esc(ti)} {badge_insc(i, hoje)}</td><td>{esc(pv)} {badge_prova(i, hoje)}</td>"
                     f"<td>{tags_quimica(i)}</td></tr>")
        p.append("</table></div>")
    else:
        p.append("<div class='tabela vazio'>Nenhum concurso aberto encontrado nesta busca.</div>")

    p.append("<h2>Todos os resultados</h2><div class='filtros'><span class='nd'>Mostrar:</span>")
    for k in ("aberta", "edital", "banca", "autorizado", "sem_info", "encerrada"):
        p.append(f"<span class='chip s-{k}' data-f='{k}'>{esc(STATUS[k][0])} ({cont[k]})</span>")
    p.append("<span class='chip' id='soq'>Só os que citam química</span></div>")
    for nome, itens in grupos.items():
        of = LINKS_OFICIAIS.get(nome)
        link = f" <small><a href='{esc(of)}' target='_blank' rel='noopener'>site oficial</a></small>" if of else ""
        p.append(f"<section class='grupo'><h2>{esc(nome)}{link}</h2>")
        if itens:
            p.append("<div class='grid'>" + "".join(card(i, hoje) for i in agrupar(itens)) + "</div>")
        else:
            p.append("<div class='tabela vazio'>Nenhuma notícia recente encontrada.</div>")
        p.append("</section>")
    p.append(f"</main><script>{JS}</script></html>")
    return "".join(p)


def _item_json(it):
    """Versão em JSON de um concurso (para a aba Concursos do Mapa Mental)."""
    d = lambda x: x.isoformat() if isinstance(x, dt.date) else None  # noqa: E731
    out = {
        "titulo": it.get("titulo", ""), "link": it.get("link", ""), "uf": it.get("uf") or "",
        "status": it["status"], "status_rotulo": STATUS[it["status"]][0],
        "insc_ini": d(it.get("insc_ini")), "insc_fim": d(it.get("insc_fim")), "prova_data": d(it.get("prova_data")),
        "remuneracao": it.get("remuneracao") or [], "quimica_industrial": bool(it.get("quimica_industrial")),
        "abrange_quimica": bool(it.get("abrange_quimica")), "perito": bool(it.get("perito")),
        "novo": bool(it.get("novo")), "noticia": d(it.get("data_dt")), "grupo": it.get("grupo", ""),
    }
    ex = it.get("extras") or []
    if ex:
        out["extras"] = [{"titulo": x.get("titulo", ""), "link": x.get("link", "")} for x in ex]
    return out


def gerar_json(grupos, hoje, demo=False):
    todos = [i for g in grupos.values() for i in g]
    for g, itens in grupos.items():
        for i in itens:
            i["grupo"] = g
    abertos = agrupar(sorted([i for i in todos if em_aberto(i, hoje)],
                             key=lambda x: (x["insc_fim"] or dt.date.max, not x["abrange_quimica"])))
    return {
        "versao": 1, "demo": demo,
        "atualizado": dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).isoformat(timespec="minutes"),
        "contagem": {k: len(agrupar([i for i in todos if i["status"] == k])) for k in STATUS},
        "abertos": [_item_json(i) for i in abertos],
        "grupos": [{"nome": nome, "site_oficial": LINKS_OFICIAIS.get(nome, ""),
                    "itens": [_item_json(i) for i in agrupar(itens)]} for nome, itens in grupos.items()],
    }


def main():
    hoje = dt.date.today()
    demo = "--demo" in sys.argv
    if demo:
        saida, grupos = ARQ_DEMO, demo_dados(hoje)
    else:
        saida, grupos = ARQ_RELATORIO, coletar(hoje)
    saida.write_text(gerar_html(grupos, hoje, demo), encoding="utf-8")
    if "--json" in sys.argv:
        destino = Path(sys.argv[sys.argv.index("--json") + 1])
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(gerar_json(grupos, hoje, demo), ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"JSON gerado: {destino}")
    n_ab = len(agrupar([i for g in grupos.values() for i in g if em_aberto(i, hoje)]))
    print(f"Relatório gerado: {saida}  ({n_ab} em aberto)")
    if "--sem-abrir" not in sys.argv:
        webbrowser.open(saida.as_uri())


if __name__ == "__main__":
    main()
