# 🌱 Plantinha de Estudos

Uma árvore que nasce de uma semente na borda de baixo da sua tela e cresce
até a metade da altura conforme você **conclui** seus estudos para o concurso.
Se você para de estudar, ela murcha, amarela, perde folhas e encolhe, e isso
acontece mais rápido do que o crescimento.

> **Desde 25/12/2026 a Plantinha faz parte do Mapa Mental.** Ela aparece dentro do app
> (Estudos → 🌱 Plantinha) e cresce com o que você registra em Estudos.
> No Windows, a planta da área de trabalho é `windows/plantinha_windows.py`
> (`python windows/plantinha_windows.py --instalar` cria os atalhos).
> O que vem abaixo é a versão original, para Linux.

## Instalar

```bash
cd /home/felipe-m/SSD_1TB/Arquivos/Projetos/PlantinhaEstudos
./instalar.sh
```

O instalador cria o atalho no menu de aplicativos, ativa a abertura automática
ao ligar o computador e já abre a árvore na área de trabalho.
Para remover: `./desinstalar.sh` (seus registros continuam na pasta `dados/`).

## Como usar

- **Clique na árvore** (ou na plaquinha) para abrir o painel.
- **Botão direito** na árvore: menu (registrar, calendário, metas, clima, tamanho, destravar para mover, sair).
- Por padrão ela fica **fixa** na borda de baixo, por trás das outras janelas, em todas as áreas de trabalho.
  As partes transparentes deixam o clique passar para a área de trabalho.
- Passe o mouse na copa: ela balança e solta folhas.

### Painel

| Aba | O que tem |
|---|---|
| 🌱 Hoje | Registrar atividade concluída (categoria, tipo, título, descrição, minutos/questões), lista do dia, agenda, pendências e anotações. Dá para registrar também o que esqueceu de **ontem**. |
| 📅 Calendário | Mês colorido pelo desempenho de cada dia, bolinhas com as categorias estudadas, ◆ agenda, ▶/🚩 início e prazo de metas. Clique em um dia para ver ou planejar. |
| 🎯 Metas | Metas escritas, com data de início e prazo opcionais, contagem de dias e barra de tempo. Concluir uma meta dá bônus de crescimento. |
| 📊 Evolução | Totais, sequência de dias, gráfico dos últimos 30 dias, tempo por categoria e a jornada da árvore. |
| ⚙️ Ajustes | Modo livre ou metas numéricas, dias de folga, categorias (ícone, nome, grupo, cor), abrir com o computador, animações, lembrete diário, tamanho. |

## Regras de crescimento

- Só cresce com **atividades concluídas**. Agenda planejada não conta.
- **Modo livre** (padrão, sem metas numéricas): o dia é medido pelas atividades concluídas (referência: 4)
  e pela variedade de categorias (referência: 3). **Metas numéricas** (opcional): tempo, questões e revisões.
- O crescimento é lento e não linear: metade do dia rende cerca de 1/3. Batendo 100% todo dia,
  ela leva uns **5 meses** para virar árvore frondosa.
- Dias abaixo de 35% fazem a árvore **murchar e encolher**, e cada dia seguido parado pesa mais.
  Uma semana parada depois de um mês bom desfaz cerca de 2/3 do crescimento.
- As flores aparecem aos poucos a partir da fase de arbusto, até a copa ficar toda florida.

## Estações e clima (Anápolis/GO)

Verão chuvoso; outono com folhas alaranjadas; inverno seco com a copa mais rala,
ipê-roxo em junho e julho e ipê-amarelo em agosto e setembro; primavera com flores brancas e borboletas.
O clima muda sozinho de tempos em tempos: sol, nuvens, garoa, chuva (que sai das nuvens), tempestade
com raios, ventania e arco-íris depois da chuva. À noite aparecem lua, estrelas e vagalumes.

## Arquivos

- `plantinha.py`: app e widget da área de trabalho
- `painel.py`: painel (Hoje, Calendário, Metas, Evolução, Ajustes)
- `motor.py`: dados, pontuação, crescimento e decaimento
- `desenho.py`: desenho procedural da árvore
- `clima.py`: estações e clima
- `estilo.css`: visual do painel
- `dados/estudos.json`: seus registros (com backup diário em `dados/backups/`)

Requer Python 3 com GTK 3 (`python3-gi`, `gir1.2-gtk-3.0`, `python3-gi-cairo`), que o Ubuntu já traz.
