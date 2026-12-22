# Archetype4Rec — Algoritmo Base (Caso III) e evidências experimentais

Material complementar do Trabalho de Conclusão de Curso **"Archetype4Rec – Análise de Perfis Arquetípicos para Recomendação de Jogos"**, de Vitor Manoel Gonçalves Teixeira, orientado pelo Prof. Dr. Adriano Mendonça Rocha (Faculdade de Computação, Universidade Federal de Uberlândia, 2026).

Este repositório reúne, como anexo do TCC:

1. o código do **Algoritmo Base (Caso III)**: um recomendador de jogos da Steam determinístico, em Python puro, que transforma as respostas a um questionário de 12 questões num perfil de quatro arquétipos (Herói, Bobo, Explorador e Sábio) e ranqueia o catálogo por esse perfil, sem nenhum modelo de linguagem na execução;
2. os **dados** de que ele precisa (catálogo da Steam processado e planilha de mapeamento de *tags*);
3. os **resultados e evidências dos três casos experimentais**, incluindo os registros das conversas com o Gemini nos Casos I e II.

**Versão web:** o mesmo algoritmo pode ser usado no navegador, sem instalar nada, em **<https://archetype4rec.phylactery.com.br>**.

---

## Sumário

- [Os três casos experimentais](#os-três-casos-experimentais)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Origem dos dados](#origem-dos-dados)
- [Personas sintéticas](#personas-sintéticas)
- [Instalação](#instalação)
- [Como usar](#como-usar)
- [Como reproduzir os resultados do TCC](#como-reproduzir-os-resultados-do-tcc)
- [Arquitetura do algoritmo](#arquitetura-do-algoritmo)
- [Licença](#licença)

---

## Os três casos experimentais

O TCC compara três formas de mediação algorítmica na recomendação de jogos. Nos três casos, os questionários foram respondidos pelas mesmas **quatro personas sintéticas puras**, uma por arquétipo, e cada persona respondeu a 4 questionários por caso: **16 testes por caso e 48 no total**.

| Caso | Mediação | Onde estão as evidências |
|---|---|---|
| **I. Curadoria Generativa às Cegas** | O Gemini, na interface web pública, recebe só a instrução de atuar como curador de jogos da Steam, cria as 12 perguntas e recomenda 3 jogos. | [`casos/caso1/`](casos/caso1/) |
| **II. Recomendador Generativo Autônomo** | O Gemini é instruído a montar a própria matriz entre os quatro temperamentos de Hipócrates e quatro arquétipos junguianos, fazer 12 perguntas e calcular as 3 recomendações. | [`casos/caso2/`](casos/caso2/) |
| **III. Algoritmo Base Determinístico** | O código deste repositório processa as respostas sobre o catálogo de 53.357 jogos da Steam. | [`casos/caso3/`](casos/caso3/) e o código em [`caso3/`](caso3/) |

Os *prompts* exatos dos Casos I e II estão no Capítulo 3 do TCC, e a primeira mensagem de cada conversa aparece nos PDFs.

**Métrica.** A comparação usa a **precisão arquetípica do Top 3**: a fração dos jogos recomendados cujo arquétipo dominante, calculado pelas *tags* do próprio jogo na Steam com a mesma fórmula nos três casos, coincide com o arquétipo-alvo da persona. Resultado: Caso I, 62,5% (30/48); Caso II, 50,0% (24/48); Caso III, 75,0% (36/48). O detalhamento por caso, persona, questionário e posição está em [`casos/precisao_arquetipica_casos.xlsx`](casos/precisao_arquetipica_casos.xlsx).

### Casos I e II: conversas com o Gemini

Os questionários e as recomendações dos Casos I e II foram produzidos **diretamente na interface web pública do Gemini, em sessões de navegação anônima**, para não haver histórico do usuário:

1. o *prompt* do caso foi enviado e o modelo gerou um questionário de 12 perguntas com 4 alternativas. Isso foi feito 4 vezes, uma por questionário (`questionarioN.txt`);
2. as respostas de cada persona a esse questionário, geradas antes pelas simulações *stateless* ([Personas sintéticas](#personas-sintéticas)), foram coladas no chat (`respostas_casoN/respostas_PNN_questionarioQ.txt`, com `PNN` = persona e `Q` = questionário);
3. para avaliar as quatro personas no mesmo questionário sem contaminação entre elas, a mensagem com as respostas foi **editada na própria conversa**, o que faz o modelo regerar o Top 3 só a partir daquele ponto;
4. cada conversa foi salva em PDF pela impressão do navegador (`resultados_casoN/`).

Os PDFs se chamam `<arquétipo>_Q<questionário>_C<caso>.pdf`, com `H` = Herói (P01), `B` = Bobo (P02), `E` = Explorador (P03) e `S` = Sábio (P04). Por exemplo, `E_Q3_C2.pdf` é a conversa do Caso II em que a persona Explorador respondeu ao questionário 3.

Os jogos citados pelo Gemini foram associados ao catálogo e pontuados com a mesma fórmula do Caso III por [`experimentos/precompute_cases_archetypes.py`](experimentos/precompute_cases_archetypes.py), e a tabela resultante está em `casos/casoN/recomendacoes_casoN.*`. Dois títulos recomendados no Caso I (*Fall Guys* e *S.T.A.L.K.E.R. 2: Heart of Chornobyl*) não estão no recorte do catálogo: eles foram pontuados com as *tags* da página da loja Steam, registradas no próprio script. Três jogos citados que não existem na Steam (*VALORANT*, *Pikmin 4* e *WarioWare: Move It!*) aparecem só como menções bônus, que ficam fora do Top 3 e da métrica.

### Caso III: Algoritmo Base

O Caso III tem quatro questionários com o mesmo desenho: 12 questões com 4 alternativas, sendo 8 de ordenação, em que o jogador ordena as alternativas de 1º a 4º e pode anular até 2, e 4 de escolha única.

| Questionário | Origem | Questões de escolha única |
|---|---|---|
| 1 | Instrumento original (Apêndice A do TCC) | 6, 8, 10, 11 |
| 2 | [`casos/caso3/Novos Questionários.pdf`](casos/caso3/Novos%20Questionários.pdf) | 6, 8, 10, 11 |
| 3 | idem | 4, 6, 9, 10 |
| 4 | idem | 4, 9, 10, 11 |

As 48 alternativas de cada questionário, com as *tags* de cada uma, estão em [`caso3/questionnaire_data.py`](caso3/questionnaire_data.py). As respostas das personas ficam em [`dados/personas/respostas/caso3_qN/`](dados/personas/respostas/), e os resultados de cada questionário em `casos/caso3/qN/`.

---

## Estrutura do repositório

```
caso3/                      Algoritmo Base (Caso III): só biblioteca padrão, determinístico
interface/cli.py            Questionário no terminal e reprodução de respostas (--replay)
experimentos/               Scripts que executam o Caso III nas personas e calculam a precisão dos três casos
dados/
  catalogo_processado_tcc.csv   Catálogo da Steam processado (53.406 jogos)
  steam_tags_mapeadas.xlsx      Mapeamento das tags da Steam para as tags do algoritmo
  personas/                     Fichas das 4 personas e respostas congeladas aos questionários do Caso III
  origem/                       Script que gera o catálogo a partir do dataset original da Steam
casos/
  caso1/                        Caso I: questionários, respostas, PDFs das conversas e recomendações
  caso2/                        Caso II: idem
  caso3/                        Caso III: resultados por questionário (q1 a q4) e recomendações
  precisao_arquetipica_*        Precisão arquetípica dos três casos (.xlsx, .csv, .tex)
  recomendacoes_casos1_e_2*     Todos os jogos recomendados nos Casos I e II, com a pontuação arquetípica
  jogos_empatados_topo.csv      Jogos do catálogo com empate no arquétipo dominante e como cada empate foi resolvido
tests/                      Testes automatizados (unittest)
```

### Em cada pasta de caso

Os questionários, as respostas e os PDFs dos Casos I e II estão descritos em [Casos I e II: conversas com o Gemini](#casos-i-e-ii-conversas-com-o-gemini). Os demais arquivos são:

| Arquivo | Conteúdo |
|---|---|
| `casos/casoN/recomendacoes_casoN.csv` / `.xlsx` | Cada jogo recomendado, com o *app id* na Steam, as pontuações nos 4 arquétipos e o arquétipo dominante. |
| `casos/caso3/qN/resultados.json` | Execução completa do Caso III para as 4 personas no questionário N: perfil calculado, funil de filtragem e Top 10 com a decomposição da pontuação. |
| `casos/caso3/qN/relatorio_personas_caso3.md` | O mesmo resultado em leitura rápida, com a ficha de cada persona. |
| `casos/caso3/qN/metricas_personas_caso3.csv`, `tabelas_resultados.tex`, `fig_alinhamento_arquetipos.png` | Métricas por persona, tabela LaTeX (abnTeX2) e gráfico da composição do vetor arquetípico. |
| `casos/caso3/fig_composicao_vetor_q1-q4.png` | Figura do TCC com a composição do vetor nos 4 questionários. |

Em `casos/jogos_empatados_topo.csv`, `dominante_depois` é o arquétipo dominante usado no TCC e no catálogo: o empate é decidido pela maior quantidade de SEMANTIC-TAGs, depois de MOD-TAGs e depois de CTG-TAGs. `dominante_antes` mostra, para comparação, qual seria o dominante sem esse critério, só pela ordem fixa Herói, Bobo, Explorador e Sábio. Essa ordem ainda decide os empates que persistem nos três critérios, marcados como `residual`.

---

## Origem dos dados

### Catálogo da Steam

O catálogo vem do dataset público **Steam Catalog Insights (outubro de 2024)**, disponível em <https://github.com/NewbieIndieGameDev/steam-insights>: são tabelas exportadas de um banco SQL com jogos, gêneros, *tags*, avaliações e categorias da Steam.

O script [`dados/origem/preparar_dados.py`](dados/origem/preparar_dados.py) gera o catálogo a partir de `games.csv`, `reviews.csv` e `tags.csv` do dataset:

1. mantém só os registros do tipo `game` (122.172);
2. junta a cada jogo a nota e a contagem de avaliações (`review_score`, `positive`, `negative`, `total`) e calcula a porcentagem de avaliações positivas (`pos_ratio`);
3. agrupa as *tags* comunitárias de cada jogo numa lista separada por `|` (`tags_list`);
4. descarta jogos sem *tags*, sem avaliações ou com menos de 10 avaliações (restam 59.944);
5. exclui todo título que tenha ao menos uma destas 19 *tags* (restam **53.406**):

| Grupo | *Tags* |
|---|---|
| Conteúdo adulto | `Hentai`, `NSFW` |
| Software e ferramentas | `Utilities`, `Design & Illustration`, `Software`, `Animation & Modeling`, `Video Production`, `Audio Production`, `Software Training`, `Photo Editing`, `Web Publishing` |
| Hardware e *benchmark* | `Benchmark`, `Hardware`, `Steam Machine` |
| Filmes e vídeos | `Movie`, `Documentary`, `Feature Film` |
| *Engines* de criação | `RPGMaker`, `GameMaker` |

Na Steam, as *tags* de *engine* marcam os jogos feitos com ela, então esse grupo remove esses jogos (1.183 títulos saem só por ele). As *tags* `Sexual Content`, `Nudity` e `Mature`, sozinhas, não excluem o jogo.

O catálogo usado no TCC, [`dados/catalogo_processado_tcc.csv`](dados/catalogo_processado_tcc.csv), tem esses 53.406 jogos. As colunas `score_heroi`, `score_bobo`, `score_explorador`, `score_sabio`, `arquetipo_dominante` e `arquetipos_empatados_topo` são a pontuação arquetípica de cada jogo, pré-calculada por `python3 -m caso3.precompute_catalog_archetypes`. Ao carregar o catálogo, o algoritmo descarta os jogos sem nenhuma *tag* reconhecida pela planilha de mapeamento e fica com **53.357 jogos válidos**.

O script de origem depende de `pandas` e espera, na pasta em que é executado, os CSVs do dataset extraídos dos `.zip`. Ele só é necessário para refazer a extração, já que o algoritmo usa o catálogo já processado. Para refazer o catálogo inteiro:

```bash
cd <pasta com os CSVs>
python3 <repositório>/dados/origem/preparar_dados.py          # gera catalogo_processado_tcc.csv (11 colunas)
cd <repositório>
python3 -m caso3.precompute_catalog_archetypes --catalog-csv <pasta com os CSVs>/catalogo_processado_tcc.csv
```

O resultado é idêntico, byte a byte, a `dados/catalogo_processado_tcc.csv`.

### Planilha de mapeamento de *tags*

[`dados/steam_tags_mapeadas.xlsx`](dados/steam_tags_mapeadas.xlsx) é a matriz de correspondência desenvolvida na pesquisa. Ela traduz as *tags* comunitárias da Steam para o vocabulário do algoritmo, em três camadas por arquétipo:

- **SEMANTIC-TAGs**: descritores de experiência, gênero, mecânica e atmosfera (11 do Explorador e 10 de cada um dos demais, 41 no total);
- **MOD-TAGs**: modificadores de ritmo e modalidade (4 por arquétipo);
- **CTG-TAGs**: categorias amplas de *design* (3 por arquétipo).

A distribuição desigual (o Explorador tem mais *tags*) é uma escolha da parametrização, discutida no Capítulo 4 do TCC.

---

## Personas sintéticas

As quatro personas são **puras**, ou seja, cada uma representa um único arquétipo:

| ID | Persona | Arquétipo / temperamento-alvo |
|---|---|---|
| P01 | Rafael Oliveira | Herói / Colérico |
| P02 | Gabriel Martins | Bobo / Sanguíneo |
| P03 | Marina Alcântara | Explorador / Melancólico |
| P04 | Eduardo Vasconcelos | Sábio / Fleumático |

As personas foram simuladas com o modelo **Gemini 4 Argon** (raciocínio *high*) no ambiente Antigravity: um chat orquestrador disparou **subagentes *stateless***, todos com o mesmo modelo e sem memória entre si, e cada subagente simulou uma persona respondendo a um questionário de um caso. Foram **48 subagentes, um por teste**. Assim, nenhuma resposta foi influenciada por outra execução, e o pesquisador não escolheu as respostas.

As fichas psicológicas (biografia, hábitos, restrições e preferências de preço e de avaliações) não mencionam os arquétipos nem os temperamentos, para que as respostas não fossem guiadas pelos nomes das categorias.

Os dados das personas estão **congelados** em [`dados/personas/`](dados/personas/):

- `PNN.json`: a ficha da persona;
- `respostas/caso3_qN/PNN.json`: as respostas dela ao questionário N do Caso III. O campo `ficha_sha256` aponta a ficha usada, e `replay_string` traz as respostas no formato compacto do CLI;
- `manifesto.json`: o SHA-256 de cada arquivo. Os testes conferem esses *hashes*, e qualquer edição nos dados faz os testes falharem.

---

## Instalação

O algoritmo usa **só a biblioteca padrão do Python** (lê `.csv` e `.xlsx` sem pacotes externos).

**Requisitos:** Python 3.10 ou mais recente e Git.

```bash
git clone https://github.com/Vitor-Tx/Archetype4Rec-anexo.git archetype4rec
cd archetype4rec
python3 --version        # precisa ser 3.10 ou mais recente
```

No Linux e no macOS, não há nada a instalar para usar o algoritmo. Os itens abaixo só são necessários em cada caso:

| Para | Instale |
|---|---|
| Responder ao questionário ou usar o `--replay` no Windows (`interface.cli`), porque o Python para Windows não inclui o módulo `curses` | `pip install windows-curses` |
| Regerar os gráficos PNG (`experimentos.export_results`) | `pip install matplotlib` |
| Refazer a extração do dataset original (`dados/origem/preparar_dados.py`) | `pip install pandas` |

No Windows, use `python` ou `py` no lugar de `python3`. Rode todos os comandos **a partir da raiz do repositório**.

---

## Como usar

### Responder ao questionário no terminal

```bash
python3 -m interface.cli                     # questionário 1 (original)
python3 -m interface.cli --questionario 3    # um dos 4 questionários do Caso III
python3 -m interface.cli --top-k 5           # quantos jogos mostrar
```

O questionário é interativo: nas questões de ordenação, você reordena as alternativas pelo teclado e pode anular até duas; nas de escolha única, escolhe uma. `[B]` ou `[←]` voltam à questão anterior. No fim, o programa mostra o perfil calculado, o funil de filtragem e os jogos recomendados, além de um comando `--replay` que reproduz exatamente as mesmas respostas.

### Reproduzir um conjunto de respostas

```bash
python3 -m interface.cli --questionario 1 --top-k 5 --replay "1:2,1,3,4!3,4;2:1,3,2,4!2,4;3:2,1,3,4!4;4:1,2,4,3!3;5:1,2,3,4!3,4;6:2,3,1,4!3,1,4;7:1,4,2,3!3;8:1,2,3,4!2,3,4;9:2,4,3,1!3,1;10:1,2,3,4!2,3,4;11:4,1,3,2!1,3,2;12:1,3,2,4!2,4"
```

Formato: `questão:ordem!anuladas`, com as questões separadas por `;`. Esse exemplo é a resposta da persona P01 ao questionário 1. Como o algoritmo é determinístico, a mesma entrada dá sempre o mesmo resultado.

### Demonstração e uso como biblioteca

```bash
python3 -m caso3.pipeline              # submissão de demonstração e relatório completo
python3 -m caso3.pipeline --top-k 10
```

```python
from caso3.pipeline import Case3RecommendationPipeline, format_tcc_audit_report
from caso3.submission import parse_replay_submission

pipeline = Case3RecommendationPipeline.from_csv_files(
    mapping_csv_path="dados/steam_tags_mapeadas.xlsx",
    catalog_csv_path="dados/catalogo_processado_tcc.csv",
)
submission = parse_replay_submission("1:1,2,3,4;2:1,2,3,4;3:1,2,3,4;4:1,2,3,4;5:1,2,3,4;6:1,2,3,4;"
                                     "7:1,2,3,4;8:1,2,3,4;9:1,2,3,4;10:1,2,3,4;11:1,2,3,4;12:1,2,3,4", 1)
report = pipeline.recommend_from_submission(submission, top_k=3)
print(format_tcc_audit_report(report))
```

O segundo argumento de `parse_replay_submission` é o número do questionário (1 a 4). Nas questões de escolha única, vale a primeira alternativa da ordem.

---

## Como reproduzir os resultados do TCC

```bash
# Caso III: executa o algoritmo sobre as respostas congeladas das 4 personas (questionários 1 a 4)
for q in 1 2 3 4; do python3 -m experimentos.personas_experiment --questionario $q; done

# Relatório Markdown, tabela LaTeX, CSV e gráfico de cada questionário (o gráfico precisa do matplotlib)
for q in 1 2 3 4; do python3 -m experimentos.export_results --questionario $q; done
python3 -m experimentos.export_results --grade-composicao

# Pontuação arquetípica dos jogos recomendados nos três casos e precisão arquetípica
python3 -m experimentos.precompute_cases_archetypes
python3 -m experimentos.compute_cases_accuracy
```

Os comandos regravam os arquivos de `casos/`. Com `git status` ou `git diff`, dá para confirmar que os resultados reproduzidos são iguais aos publicados. Só mudam:

- o campo `updated_at_utc` dos `resultados.json`;
- no `q1/resultados.json`, também dois campos descritivos: `experiment` perde o sufixo `_4Puras`, e `model_and_effort` não é gravado. A quebra de linha no fim do arquivo também some;
- a data de gravação dentro dos `.xlsx`, sem alterar o conteúdo das planilhas;
- os gráficos PNG, se a versão do matplotlib não for a 3.11.2, usada nos publicados.

### Testes

```bash
python3 -m unittest      # cerca de 1 minuto
```

Os testes conferem o perfil, o funil e o Top 10 da submissão de demonstração, as regras do questionário (anulações, escolha única, contradições entre respostas), a pré-computação do catálogo e, para cada persona e questionário, se o algoritmo ainda reproduz o resultado guardado em `casos/caso3/qN/resultados.json`.

---

## Arquitetura do algoritmo

```
respostas (12 questões)
   │
   ▼
profile_builder ─── perfil do jogador: pontuação nos 4 arquétipos, MOD-TAGs, CTG-TAGs, filtros e exclusões
   │
   ▼
filter_engine ───── exclusões invioláveis (EXCLUDE-*) e filtros positivos com relaxamento progressivo
   │                até restarem pelo menos 100 candidatos
   ▼
matching_engine ─── pontuação de cada jogo e Constante de Proximidade (C_prox) entre os 4 arquétipos
   │                do jogador e os 4 arquétipos do jogo
   ▼
Top-K com desempate determinístico
```

| Arquivo | Papel |
|---|---|
| [`caso3/weights_config.py`](caso3/weights_config.py) | Todos os pesos, limiares e hiperparâmetros do algoritmo, num só lugar. |
| [`caso3/questionnaire_data.py`](caso3/questionnaire_data.py) | Os 4 questionários (12 questões, 48 alternativas cada) com as *tags* de cada alternativa e a matriz dos 4 arquétipos. |
| [`caso3/models.py`](caso3/models.py) | Estruturas de dados imutáveis: questões, respostas, perfil do jogador. |
| [`caso3/scoring_rules.py`](caso3/scoring_rules.py) | Regras de pontuação: peso por posição (1,0; 0,75; 0,50; 0,25), decaimento por repetição de *tag* e multiplicadores arquetípicos. |
| [`caso3/profile_builder.py`](caso3/profile_builder.py) | Valida as respostas e calcula o perfil do jogador, incluindo escolha única, anulações e anulação por contradição entre respostas. |
| [`caso3/submission.py`](caso3/submission.py) | Leitura e escrita das respostas no formato compacto (`--replay`). |
| [`caso3/steam_mapper.py`](caso3/steam_mapper.py) | Lê a planilha de mapeamento e traduz as *tags* da Steam de cada jogo. |
| [`caso3/catalog_loader.py`](caso3/catalog_loader.py) | Carrega o catálogo e os arquétipos pré-calculados de cada jogo. |
| [`caso3/precompute_catalog_archetypes.py`](caso3/precompute_catalog_archetypes.py) | Pré-calcula a pontuação de cada jogo em cada arquétipo: $3 \cdot N_{sem} \cdot (1 + N_{mod}) \cdot (1 + N_{ctg})$. |
| [`caso3/filter_engine.py`](caso3/filter_engine.py) | Funil de elegibilidade do catálogo. |
| [`caso3/matching_engine.py`](caso3/matching_engine.py) | Pontuação, $C_{prox}$ e ranqueamento. |
| [`caso3/pipeline.py`](caso3/pipeline.py) | Orquestra as etapas e gera o relatório de auditoria. |

A formalização matemática completa (pontuação das *tags*, pesos posicionais, multiplicadores, funil e $C_{prox}$) está no Capítulo 3 do TCC.

---

## Licença

[MIT](LICENSE): você pode usar, alterar e redistribuir este material, desde que mantenha o aviso de direitos autorais com o nome do autor. A licença não cobre os dados de terceiros, como as informações dos jogos, que vêm da Steam e do dataset Steam Catalog Insights.
