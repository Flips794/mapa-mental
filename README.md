# Mapa Mental

Mapas mentais e documentos **100% no navegador**. Sem login, sem servidor, sem mensalidade: tudo fica salvo no seu computador.

🌐 **Endereço principal:** https://flips794.github.io/mapa-mental/
Os mapas, documentos e PDFs ficam no repositório **privado** [`Flips794/mapa-mental-dados`](https://github.com/Flips794/mapa-mental-dados) — online e iguais em qualquer aparelho.

## 📲 Instalar como aplicativo (PC e celular)

O Mapa Mental pode ser instalado como **aplicativo**: ganha ícone próprio, abre em janela/tela cheia e **funciona sem internet**. É o mesmo app no PC e no celular, sempre na versão mais nova, e todos os aparelhos ficam ligados ao mesmo repositório de dados.

| Onde | Como instalar |
|---|---|
| **PC** (Chrome ou Edge) | abra https://flips794.github.io/mapa-mental/ e clique em **Instalar app** (no topo do site) ou no ícone de instalar na barra de endereço. Ele aparece na área de trabalho e no menu Iniciar como um programa. |
| **Android** (Chrome) | abra o site e toque em **Instalar app** (ou menu ⋮ → **Instalar app**). O ícone vai para a tela inicial. |
| **iPhone / iPad** (Safari) | abra o site, toque em **Compartilhar** (↑) → **Adicionar à Tela de Início**. |

**Na primeira vez** que abrir o app em cada aparelho, cole a **chave do GitHub** (o repositório já vem preenchido). Depois ele **já abre conectado**, sem pedir de novo. No Android e no PC a chave colada no navegador já vale para o app; no iPhone o app instalado pede a chave uma vez.

## ☁️ Dados no GitHub

Na primeira vez em cada aparelho, o site pede uma **chave de acesso** (token) com permissão só para o repositório de dados:

1. Abra https://github.com/settings/personal-access-tokens/new
2. **Repository access** → *Only select repositories* → `mapa-mental-dados`
3. **Permissions → Repository permissions → Contents** → *Read and write*
4. **Generate token**, copie e cole no site.

A chave fica guardada só naquele navegador. Clique no status (canto superior direito, "GitHub ✓") para abrir o repositório ou desconectar o aparelho.

### 👥 Mesmo mapa em vários aparelhos (e pessoas)
- **Quem tiver a chave** abre o site, cola a chave (o repositório já vem preenchido) e vê **os mesmos mapas, documentos e estudos**.
- **Com internet**: cada alteração é salva no aparelho e sobe sozinha para o GitHub em poucos segundos.
- **Sem internet**: o site abre com a cópia guardada no aparelho (todos os mapas e documentos são baixados automaticamente enquanto há conexão). Tudo o que você fizer fica salvo no aparelho — mesmo fechando a aba — e **sobe sozinho quando a internet voltar**.
- **Dois aparelhos alterando o mesmo mapa**: as alterações são **juntadas tópico a tópico** (nada é sobrescrito). Se o mesmo texto foi mudado nos dois, vale o do aparelho que enviou por último. Documentos alterados nos dois ao mesmo tempo: fica a versão de um e a do outro vira uma cópia "(versão de outro aparelho)".
- O status mostra a situação: **Salvo no GitHub ✓**, **Enviando…** ou **📴 Sem internet · N alterações guardadas no aparelho** (no celular, um ícone ✓ / ⇡ / 📴 — toque nele para ver).
- ⚠ Dar a chave a alguém é dar acesso de leitura **e escrita** ao repositório de dados. Use validade (*Expiration*) e, se precisar cortar o acesso, apague a chave no GitHub e crie outra.

### 📱 No celular
- Toque para selecionar; **toque duplo** edita o texto; arraste para mover a tela; **dois dedos** para zoom.
- Para **mover um tópico**, segure o dedo sobre ele por meio segundo e arraste.
- Com um tópico selecionado aparece a barra **＋ Filho · ＋ Irmão · ✎ · 📝 · 🗑** (no lugar das teclas Tab, Enter e Delete).
- As abas (Mapas, Documentos, Cards, Estudos, Concursos) ficam embaixo, ao alcance do polegar.
- A lista de mapas e o painel abrem pelos botões do topo e fecham sozinhos; documentos abrem ajustados à largura da tela.

No repositório de dados:

| Pasta | Conteúdo |
|---|---|
| `ws.json` | lista de mapas e documentos |
| `mapas/`, `documentos/`, `pdfs/` | cada mapa, documento e PDF |
| `texto/` | cópia legível `.md` de cada mapa |
| `lixeira/` | o que foi excluído (e todo salvamento também fica no histórico do repositório) |

## 🖥️ Servidor local (opcional, sem internet)

```bash
bash server/instalar-servico.sh     # instala e liga (inicia sozinho ao entrar no computador)
systemctl --user status mapa-mental # ver se está rodando
journalctl --user -u mapa-mental    # ver o registro
systemctl --user disable --now mapa-mental   # desligar
```

Sem instalar: `node server/server.js` e abra http://localhost:4580.

| Pasta | Conteúdo |
|---|---|
| `dados/ws.json` | lista de mapas e documentos |
| `dados/mapas/` | cada mapa (com anexos) |
| `dados/documentos/`, `dados/pdfs/` | documentos e PDFs originais |
| `dados/lixeira/` | o que foi excluído pelo app (nada é apagado de verdade; para recuperar, mova o arquivo de volta) |
| `dados/texto/` | cópia legível `.md` de cada mapa (atualizada a cada salvamento; editar ali não altera o mapa) |

Faça backup copiando a pasta `dados/`, ou pelo app: **Exportar → Tudo**. Para trazer dados de outro navegador: abra o app nele, **Exportar → Tudo**, e depois **Importar** esse arquivo em http://localhost:4580.

O servidor só aceita conexões deste computador.

## ✨ Funcionalidades

### 📝 O mapa é um texto simples
O conteúdo de cada mapa é um texto leve (estilo Markdown), visível na aba **📝 Texto** do painel direito. O desenho do mapa é só a apresentação desse texto: edite o texto e o mapa se atualiza; mexa no mapa e o texto acompanha. Clicar em um tópico destaca a linha dele no texto, e colocar o cursor numa linha seleciona o tópico.

```markdown
# Tópico central
> anotação do tópico central
- Tópico principal {verde, direita}
  - Sub-tópico
    > anotação do sub-tópico
  - Sub-tópico com link para documento [[Contrato#3]]
- Outro tópico principal {azul, esquerda}
  - Ramo fechado {recolhido}
```

| Escrita | Significado |
|---|---|
| `# texto` | tópico central de uma árvore (cada `#` começa uma árvore nova no mesmo mapa) |
| `- texto` | tópico; **2 espaços** de recuo = um nível abaixo (`Tab` / `Shift+Tab`) |
| `> texto` | anotação do tópico logo acima |
| `{cor, lado, recolhido}` | opcional: azul, vermelho, verde, roxo, laranja, turquesa, rosa, amarelo, anil, celeste, cinza · esquerda/direita · recolhido |
| `[[Documento#N]]` | link para a página N de um documento |
| `**negrito**` `*itálico*` `~~tachado~~` `[texto](https://…)` | formatação |

Também são aceitos títulos `##`, listas numeradas e recuo com tab — o que facilita colar textos vindos de outras ferramentas.

### 🤖 Com Claude ou ChatGPT
Botão **🤖 IA** (aba Texto): escreva o que quer ("crie um mapa sobre…", "expanda o ramo X"), clique em **Copiar prompt** e cole no Claude ou no ChatGPT. Depois cole a resposta na mesma janela e escolha **Aplicar neste mapa** ou **Criar como novo mapa**. Sem chave de API e sem custo; o bloco do mapa é encontrado automaticamente na resposta. `Ctrl+Z` desfaz.

Exportar → **Texto (.md)** gera um arquivo que qualquer IA ou editor lê; Importar aceita `.md`, `.txt` e `.json`.

### 🌙 Tema escuro
O app é sempre escuro, inclusive as páginas dos documentos e dos PDFs (as imagens mantêm as cores originais; o PDF exportado continua com fundo branco).

### 🧠 Mapas mentais
- Vários mapas, listados na barra lateral esquerda (criar, renomear, duplicar, excluir). O **nome do mapa** é independente do texto dos tópicos centrais das árvores
- **Várias árvores no mesmo mapa** (como no Whimsical): botão **＋ Árvore** na barra de zoom; arraste o tópico central para mover a árvore inteira; arraste um tópico para outra árvore, ou solte-o no vazio para virar uma árvore nova
- Tópico central com ramos dos dois lados, cada ramo com sua cor
- Canvas livre: arraste o fundo (ou use a roda do mouse) para mover; `Ctrl + roda` para zoom
- Arraste e solte tópicos para reorganizar; desfazer / refazer
- **Recolher tudo / Expandir tudo** (barra de zoom, canto inferior): recolher deixa só o tópico central e os ramos principais, cada um mostrando quantos tópicos esconde
- Painel de edição à direita com **negrito**, *itálico*, sublinhado, tachado, listas e links
- **Link para página de documento**: no painel, use *📄 Vincular*, escolha o documento e a página. No mapa aparece um selo curto (`📄 p.3`); um clique abre o documento direto nessa página
- Anotações, imagens e arquivos anexos; busca; backup completo em `.json` (inclui anexos)

### 📄 Documentos
- Documentos em páginas A4, com escrita como no Word: títulos, tamanho e cor da fonte, marca-texto, alinhamento, listas e links
- Quando o texto enche a página, ele continua automaticamente na próxima
- **Abrir PDF**: as páginas aparecem como no original; dê **duplo clique** (ou use *Caixa de texto*) para escrever por cima
- Inserir páginas em branco entre as páginas do PDF, mover e excluir páginas
- **Exportar PDF**: gera o documento final (páginas do PDF + o que você escreveu + páginas novas)

### 🃏 Flashcards (aba Cards)
Cada **categoria** é um texto simples, como no mapa: escreva ou cole na aba **Editar** e os cards aparecem prontos, com frente e verso.

```markdown
# Título
## Subtítulo
P: pergunta (frente)
R: resposta (verso)
- pode ter várias linhas e listas

pergunta curta :: resposta curta
```

- **Escolher o que estudar**: na lista lateral, marque categorias, títulos, subtítulos ou cards soltos; tocar no nome estuda só aquilo; **Tudo misturado** embaralha todas as categorias
- Os cards ficam numa lista que rola; toque para virar. O card cresce conforme o tamanho da resposta
- **🤖 IA**: copia um pedido pronto (pode usar o mapa aberto como base) para o Claude ou o ChatGPT
- Salvos junto com os mapas (`outros/flashcards.json`), funcionam sem internet e juntam as alterações de vários aparelhos. Entram no backup completo

### 📅 Estudos (calendário de revisões)
Botão **Estudos** no topo. Tudo fica junto com os mapas (no GitHub, em `estudos/`).
- **Registrar estudo**: escolha o tópico do mapa (ou um assunto livre), métodos, questões feitas/acertos, explicação sem consulta (com conferência pelos sub-tópicos do mapa), dificuldade percebida e tempo (opcional, ou pelo **cronômetro**, que sobrevive a recarregar a página)
- **Revisões automáticas**: escada 1 · 7 · 15 · 30 · 60 dias (mais curta para assuntos marcados como difíceis), ajustada pelo resultado de cada revisão; revisões baixas seguidas recomendam **estudar de novo** em vez de revisar cada vez mais perto
- **Domínio** (o quanto você sabe, com peso para o mais recente) e **retenção** (o quanto você lembra nas revisões) são medidos separados; só são classificados com evidência mínima (Excelente ≥ 90 · Bom ≥ 75 · Regular ≥ 60 · Crítico)
- **Hoje**: atrasadas, para hoje, para estudar de novo, planejado do dia e próximos 7 dias · **Calendário** do mês
- **Planejamento** semanal com metas de tempo e questões; planejado × realizado (só conta como feito com estudo registrado); reagendar ou cancelar
- **Banco de erros** por motivo (desconhecimento, esquecimento, interpretação, cálculo, confusão conceitual, desatenção), com filtros e estatísticas
- **Simulados** com nota pelo critério da banca (Cebraspe: cada erro anula um acerto; sem penalidade; ou critérios próprios) e evolução
- **Desempenho**: horas, questões, taxa de acerto, tempo por questão, gráficos por dia, por matéria e por assunto, evolução mensal e pontos fracos
- **Ajustes**: todos os parâmetros (escada, limites, pesos) com "restaurar padrões"; o histórico é sempre recalculado, nada é apagado
- Editar ou excluir um registro recalcula tudo e guarda as versões anteriores. Sem internet, o registro fica no navegador e sobe sozinho depois; dois aparelhos podem registrar ao mesmo tempo sem perder nada
- O backup completo (`.json`) inclui os Estudos
- Pendências e próximas melhorias: [docs/pendencias-estudos.md](docs/pendencias-estudos.md)

### 🌱 Plantinha (dentro de Estudos)
A antiga Plantinha de Estudos agora mora aqui, com o mesmo desenho e as mesmas regras de crescimento.
- Cresce com o que você registra em Estudos (tempo, questões, acertos, revisões em dia, metas cumpridas) e murcha nos dias sem estudo
- Botão 🌱 no topo mostra o estágio e o quanto do dia já foi feito; um toque abre a aba **Plantinha** (Evolução, Metas e Ajustes)
- **Um calendário só**: o calendário de Estudos mostra as revisões, a saúde da planta em cada dia e as metas com prazo
- Configuração em `estudos/plantinha.json` e metas em `estudos/metas.json`, no mesmo repositório de dados dos mapas
- No Windows, a planta também fica na área de trabalho: `plantinha/windows/plantinha_windows.py` (lê os mesmos dados do GitHub)

### 🏛️ Concursos
Botão **Concursos** no topo: lista de concursos em aberto, com filtros (situação, só química, UF, busca) e o botão **🎯 Virar meta com prazo**, que cria uma meta na Plantinha com a data de fim das inscrições.
- A lista é atualizada todo dia às 06:17 pelo GitHub Actions (`.github/workflows/concursos.yml`), que roda `concursos/monitor_concursos.py` e salva `concursos/dados.json`
- Para atualizar na hora: aba **Actions** do repositório → *Atualizar concursos* → *Run workflow*

## ⌨️ Atalhos do mapa

| Tecla | Ação |
|---|---|
| `Tab` | Novo sub-tópico |
| `Enter` | Novo tópico irmão |
| Digitar | Edita o texto no painel |
| `F2` / duplo clique | Editar direto no mapa |
| Setas | Navegar entre tópicos |
| `Espaço` | Recolher / expandir |
| `Delete` | Excluir tópico |
| `Ctrl+B` / `Ctrl+I` / `Ctrl+U` | Negrito / itálico / sublinhado |
| `Ctrl+K` | Inserir link |
| `Ctrl+0` | Ajustar à tela |

## 🗂️ Estrutura

```
index.html          página principal
css/app.css         estilos
js/util.js          armazenamento, HTML seguro, utilidades
js/sincronia.js     GitHub: salva no aparelho, envia quando há internet
js/mescla.js        junta versões de aparelhos diferentes (mapas tópico a tópico)
js/map.js           editor de mapa mental
js/docs.js          editor de documentos / PDF
js/outline.js       formato de texto do mapa, painel Texto e IA
js/estudos-core.js  Estudos: regras (revisões, domínio, retenção, estatísticas, simulados)
js/estudos-dados.js Estudos: gravação mesclada entre aparelhos + cópia local de segurança
js/estudos.js       Estudos: telas
js/plantinha-*.js   Plantinha: regras (core), desenho, clima e telas
js/concursos.js     aba Concursos
plantinha/          Plantinha para a área de trabalho (windows/plantinha_windows.py) e a versão original para Linux
concursos/          monitor de concursos (roda todo dia no GitHub Actions) e a lista dados.json
tests/              testes automáticos (node --test tests/)
js/flash-core.js    Flashcards: texto → cards, seleção e mistura
js/flash.js         Flashcards: telas
js/app.js           barra lateral, modos e inicialização
server/server.js    servidor local (Node, sem dependências) + instalar-servico.sh
vendor/pdfjs/       PDF.js 3.11.174 (Mozilla, Apache 2.0) para ler PDFs
```

Funciona também abrindo o `index.html` direto do disco (duplo clique).

## 🛠️ Tecnologia

HTML, CSS e JavaScript puro. A única biblioteca é o [PDF.js](https://mozilla.github.io/pdf.js/), incluída no projeto. Nada é enviado para a internet: mapas, documentos e PDFs ficam no IndexedDB do navegador.

## 📄 Licença

Projeto pessoal. Use e modifique à vontade. O PDF.js segue a licença Apache 2.0 (`vendor/pdfjs/LICENSE`).
