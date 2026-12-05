# Documentação Final — StockFlow

**Projeto:** Previsão de demanda e reposição de estoque para pequenos negócios
**Disciplina:** Projetos 5 — CESAR School, 2026.2
**Trilha:** Ciência da Computação — Análise e Visualização de Dados
**Entrega:** Requisito 9 — Documentação Final (com base na Sprint 9)
**Data:** dezembro de 2026

**Integrantes:** Alan Matos, Arthur Xavier, Gabriela Monteiro, João Lucas Veiga, Julia Maria Teixeira e Nathália de Mello.

---

## Sumário

1. [Sumário executivo](#1-sumário-executivo)
2. [Problema e persona](#2-problema-e-persona)
3. [Visão geral da solução](#3-visão-geral-da-solução)
4. [Dados e preparação](#4-dados-e-preparação)
5. [Histórico de decisões](#5-histórico-de-decisões)
6. [Principais insights](#6-principais-insights)
7. [Modelagem e previsão](#7-modelagem-e-previsão)
8. [Cálculo de reposição](#8-cálculo-de-reposição)
9. [Produto final e comunicação visual](#9-produto-final-e-comunicação-visual)
10. [Qualidade e testes](#10-qualidade-e-testes)
11. [Limitações](#11-limitações)
12. [Próximos passos](#12-próximos-passos)
13. [Índice de documentos e evidências](#13-índice-de-documentos-e-evidências)

---

## 1. Sumário executivo

O StockFlow é uma aplicação de análise e apoio à decisão para pequenos varejistas.
A partir de um histórico de vendas e estoque, ela mostra o comportamento da demanda,
estima as vendas dos próximos dias e recomenda **quando e quanto repor** cada produto.

O projeto percorreu o ciclo completo de análise de dados:

1. seleção e preparação de uma base de 76 mil registros (arquitetura medallion);
2. análise exploratória com estatística descritiva, testes de hipótese, distribuições,
   correlações e outliers;
3. comparação de sete métodos de previsão em validação temporal;
4. cálculo de reposição com estoque de segurança e backtest;
5. construção de dois produtos em Streamlit — um dashboard analítico e uma aplicação
   web com contas, importação de planilhas, previsão e recomendação;
6. testes automatizados, correções e organização da documentação.

**Resultado principal:** a regressão linear com variáveis de calendário ficou praticamente
empatada com a Ridge no menor erro (WAPE de 25,3% em 7 dias, 12,9% em 14 dias e 12,5%
em 30 dias) e foi escolhida pela explicabilidade. A regra de reposição reduziu a ruptura
simulada de 14,3% (base) para 0,6% a 3,4%, dependendo do intervalo de revisão.

---

## 2. Problema e persona

**Persona de referência:** Renata Souza, gestora de uma loja de produtos físicos.
Renata registra as vendas no sistema, mas decide a reposição pela experiência. Isso
gera dois problemas recorrentes:

- **excesso de estoque**, que imobiliza capital e ocupa espaço;
- **falta de produto**, que perde vendas e prejudica a experiência do cliente.

**Pergunta de negócio:** como usar o histórico de vendas e estoque para estimar a
demanda futura e recomendar a quantidade de reposição de forma simples e explicável?

**Escopo do MVP:** previsão de demanda por loja × produto e uma recomendação de compra
com nível de serviço ajustável. Ficaram fora do escopo RFM (não há identificação de
cliente), fontes externas reais, escala de equipe por turno e um classificador de ruptura.

---

## 3. Visão geral da solução

```
Planilha de vendas
        │
        ▼
Bronze ──► Silver ──► Gold (análise, previsão e reposição)
                          │
                          ├──► Dashboard analítico (Panorama + Reposição)
                          └──► Aplicação web (contas, importação, previsão, compra)
```

- **Notebooks** fazem o tratamento, a EDA, a modelagem e o cálculo de reposição,
  gravando as tabelas da camada Gold.
- **Dashboard analítico** lê a Gold e mostra panorama histórico e recomendações.
- **Aplicação web** permite que cada usuário importe sua própria planilha e receba
  previsões e sugestões individualizadas, com dados isolados por conta.

Não existe API própria para os modelos: o dashboard e o app consomem diretamente as
tabelas Gold e as funções de `stockflow_final/core.py`.

---

## 4. Dados e preparação

### 4.1 Fonte

Base pública **Retail Store Inventory and Demand Forecasting** (Kaggle), com dados
**sintéticos**:

| Item | Valor |
|---|---|
| Registros | 76.000 linhas |
| Colunas originais | 16 |
| Período | 01/01/2022 a 30/01/2024 (760 dias) |
| Lojas | 5 |
| Produtos | 20 |
| Séries loja × produto | 100 |
| Chave | data × loja × produto, sem duplicidade |

### 4.2 Camadas

| Camada | Arquivo | Formato | Conteúdo |
|---|---|---|---|
| Bronze | `data/bronze/sales_data.csv` | CSV | Dado original, nunca editado |
| Silver | `data/silver/vendas_tratadas.parquet` | Parquet | 76.000 × 21, tipos corrigidos e marcações |
| Gold análise | `data/gold/vendas_analise.parquet` | Parquet | 76.000 × 37, variáveis derivadas |
| Gold reposição | `data/gold/reposicao.parquet` | Parquet | 100 × 22, recomendação por item |
| Gold previsão diária | `data/gold/reposicao_previsao_diaria.parquet` | Parquet | 3.000 × 5, 30 dias por item |

### 4.3 O que foi tratado

- padronização de nomes e textos, conversão de tipos e verificação da chave;
- **0 nulos, 0 duplicados e 0 combinações data × loja × produto ausentes**;
- análise do mecanismo de falta: venda zero só ocorre quando o estoque é zero,
  portanto é consequência da ruptura, não falha de registro;
- marcação de **venda censurada**: 8.654 dias com venda igual ao estoque (11,4%),
  10.394 com demanda acima do estoque (13,7%) e 11.200 no total (14,7%);
- 21.000 linhas (27,6%) com venda maior que a demanda, marcadas e não removidas,
  porque não é possível saber qual valor está errado;
- outliers univariados (IQR por loja × produto) e bivariados (Mahalanobis) **marcados,
  não removidos** — os extremos de demanda coincidem com promoções;
- criação de calendário, defasagens, médias móveis, preço com desconto, diferença para
  o concorrente, cobertura de estoque e rótulo de ruptura.

O detalhamento linha a linha está em [`log_tratamento.md`](log_tratamento.md).

### 4.4 Qualidade dos dados

| Verificação | Resultado |
|---|---|
| Nulos | 0 |
| Duplicados na chave | 0 |
| Linhas ausentes | 0 |
| Venda acima do estoque | 0 |
| Negativos, preço ≤ 0 ou desconto inválido | 0 |
| Estação compatível com o mês | 100% das linhas |
| Categoria fixa por loja × produto | Sim (o mesmo `produto_id` muda de categoria entre lojas) |

---

## 5. Histórico de decisões

As decisões foram tomadas sprint a sprint e estão registradas em
[`planejamento.md`](planejamento.md) e [`log_tratamento.md`](log_tratamento.md).
As principais:

| Momento | Decisão | Justificativa |
|---|---|---|
| Sprint 1 | Base Kaggle de inventário e demanda | Volume, granularidade loja × produto e variedade de variáveis |
| Sprint 2 | Arquitetura medallion Bronze → Silver → Gold | Rastreabilidade e reprodutibilidade |
| Sprint 2 | Marcar outliers em vez de remover | Extremos de demanda são picos reais de promoção |
| Sprint 3 | Rótulo de ruptura = venda ≥ estoque ou demanda > estoque | Única regra possível em planilha real, que não tem `demanda`; prioriza recall |
| Sprint 3 | Alvo da regressão = `demanda` | Menos assimétrica e não censurada; `unidades_vendidas` fica como teste de robustez |
| Sprint 3 | Estação no lugar de mês; sem dia da semana | Não há padrão semanal; mês e estação explicam o mesmo sem epidemia |
| Sprint 3 | Promoção no lugar de desconto | Demanda ~95 sem promoção e ~123 com promoção, independentemente do desconto |
| Sprint 3 | Preço do dia fora do modelo principal | Relação preço–demanda exata demais no dado sintético |
| Sprint 4 | Regressão linear com calendário como modelo principal | Menor erro e interpretabilidade; empata com a Ridge |
| Sprint 5 | Streamlit como ferramenta de publicação | Requisito 5 aceita; os apps já estavam em Streamlit |
| Sprint 6 | Reposição com L = 1 dia, R = 7 dias e nível de 95% | Comportamento de entrega da base; parâmetros ajustáveis na interface |
| Sprint 6 | Estoque de segurança com ajuste AR(1) | Erros diários são autocorrelacionados (ρ mediano 0,20) |
| Sprint 6 | Alerta de ruptura como regra de ponto de pedido | Bônus já atendido pela regressão; classificador saiu do escopo |
| Sprint 9 | Cálculo de reposição compartilhado entre notebook e dashboard | Evita divergência e permite testar a mesma conta nos dois lugares |

---

## 6. Principais insights

### 6.1 Quase 15% dos dias têm ruptura

11.200 dos 76.000 registros (14,7%) estão em dias de venda censurada. Nesses dias, a
venda registrada não representa toda a demanda: o estoque limitou a venda. Ignorar
isso subestima a demanda e, por consequência, a reposição.

### 6.2 Promoção eleva a demanda em cerca de 28 unidades

| Condição | Demanda média |
|---|---:|
| Sem promoção | 95,0 |
| Com promoção | 123,3 |

O desconto isolado não explica a diferença: sem promoção, a demanda fica perto de 95
com qualquer faixa de desconto. Por isso a variável usada nos modelos é `promocao`,
e não `desconto`.

### 6.3 O período de epidemia derruba a demanda

| Condição | Demanda média | Venda média |
|---|---:|---:|
| Com epidemia | 70,2 | 60,9 |
| Sem epidemia | 112,9 | 95,8 |

A epidemia ocupa 20% das linhas (152 dias em 6 blocos). É a principal causa de
autocorrelação no erro do modelo e precisa ser considerada na leitura dos resultados.

### 6.4 Não há padrão semanal relevante

A demanda média varia apenas entre 103,4 e 105,2 ao longo dos dias da semana
(t de Welch p = 0,82). Por isso dia da semana e fim de semana ficaram fora dos modelos.

### 6.5 A cobertura de estoque é o melhor sinal de risco

| Cobertura | Probabilidade de ruptura |
|---|---:|
| Menos de 1 dia | 84% |
| Menos de 2 dias | concentra 95% das rupturas |

A cobertura mediana da base é de **2,8 dias**. Itens com menos de dois dias de
cobertura concentram a maior parte do risco — é exatamente o que a página de
reposição destaca.

### 6.6 A ruptura não é igual entre categorias

| Categoria | Participação na demanda | Taxa de ruptura |
|---|---:|---:|
| Groceries | 46,4% | 14,4% |
| Clothing | 17,3% | **20,9%** |
| Furniture | 12,7% | 8,5% |
| Toys | 12,4% | 16,4% |
| Electronics | 11,2% | 15,0% |

Groceries domina o volume, mas Clothing tem a maior taxa de ruptura. A priorização
de compra não pode olhar só o volume: precisa combinar giro e risco.

### 6.7 O dado sintético tem artefatos que precisam ser declarados

- Dentro de cada item e faixa de desconto, o preço explica de 92% a 98% da demanda
  (R² mediano 0,965) — relação exata demais para uma loja real.
- Entre itens, a correlação preço–demanda é −0,51; dentro do item, é +0,81.
- A coluna `demanda` é uma estimativa disponibilizada pelo dataset, não a observação
  de todos os clientes interessados.

Esses pontos estão documentados para que os resultados não sejam superinterpretados.

---

## 7. Modelagem e previsão

### 7.1 Como foi avaliado

- **100 séries** loja × produto, **5 janelas históricas** por série.
- Horizontes de **7, 14 e 30 dias**.
- Divisão **temporal** (nunca aleatória).
- Previsões comparadas como **totais por janela**, não acerto diário.
- Métricas: MAE, RMSE e **WAPE** (menor é melhor). `100 − WAPE` **não é taxa de acerto**.

Sete métodos comparados: média móvel de 7 dias, média de períodos, Holt/Holt-Winters,
regressão linear com calendário, regressão Ridge, ingênua (último dia) e ingênua
sazonal (7 dias). Na aplicação web também há ARIMA (1,1,1) e a opção
“Automático (melhor por produto)”, que escolhe o método por backtest temporal.

### 7.2 Resultado (alvo `demanda`, sem sazonalidade semanal)

| Método | WAPE 7d | WAPE 14d | WAPE 30d |
|---|---:|---:|---:|
| **Regressão linear (calendário)** | **25,28%** | **12,90%** | **12,51%** |
| Regressão Ridge | 25,27% | 12,88% | 12,46% |
| Média de períodos | 27,32% | 13,29% | 12,61% |
| Holt / Holt-Winters | 27,24% | 15,65% | 16,09% |
| Média móvel (7d) | 29,15% | 19,13% | 17,33% |
| Ingênua sazonal (7d) | 29,15% | 19,13% | 17,04% |
| Ingênua (último dia) | 35,93% | 32,42% | 35,71% |

**Leitura:** a regressão linear com calendário e a Ridge empatam tecnicamente (diferença
de até 0,05 ponto percentual). A regressão linear foi escolhida por ser **explicável** e
usar apenas variáveis de calendário, conhecidas no futuro. Em negrito está o modelo
adotado, não necessariamente o menor WAPE de cada linha. Os métodos ingênuos são
claramente piores, o que mostra que o calendário agrega informação.

### 7.3 O que o modelo usa e o que não usa

- Usa: tendência, dia da semana e mês em seno/cosseno (variáveis de calendário).
- Não usa: promoção futura, venda futura, demanda futura ou preço do dia.
- O erro é analisado por item, com checagem de normalidade e autocorrelação.

---

## 8. Cálculo de reposição

### 8.1 Parâmetros padrão

| Parâmetro | Valor | Origem |
|---|---|---|
| Prazo de entrega (L) | 1 dia | Comportamento de entrega da base |
| Período de revisão (R) | 7 dias (semanal) | Equilíbrio entre falta e número de pedidos |
| Nível de serviço | 95% (z = 1,645) | Resíduo aproximadamente normal |

Os três são ajustáveis no dashboard.

### 8.2 Fórmulas

```
σ_período = σ · sqrt(n + 2 · Σ (n−k) · ρ^k)     (erro AR(1))
ES = z · σ(L+R)                                  (estoque de segurança)
PP = D(L) + z · σ(L)                             (ponto de pedido)
Q  = max(0, D(L+R) + ES − estoque_atual)         (quantidade sugerida)
```

Alerta: **Crítico** se estoque < D(L); **Pedir agora** se estoque < PP; caso contrário,
**OK**.

### 8.3 Resultados

- σ mediano do erro: **43 unidades/dia**.
- ρ mediano: **0,20**; **92%** dos itens com ρ > 0.
- Teste da regra: **92,9%** de cobertura sem o ajuste AR(1) e **95,9%** com o ajuste,
  confirmando o nível de serviço prometido.
- Recomendação de 30/01/2024: **11 itens críticos, 26 pedir agora e 63 OK**.

### 8.4 Backtest

Simulação dia a dia de 07/11/2023 a 30/01/2024, com a demanda real:

| Cenário | Ruptura | Estoque médio |
|---|---:|---:|
| Base (sem StockFlow) | 14,3% | 298 |
| StockFlow R = 1 dia | 3,4% | 226 |
| StockFlow R = 3 dias | 1,3% | 393 |
| StockFlow R = 7 dias | 0,6% | 694 |

A regra reduz a ruptura, mas exige mais estoque quanto maior o intervalo de revisão.
O backtest supõe entrega integral no prazo e não considera custo de pedido nem espaço.

---

## 9. Produto final e comunicação visual

### 9.1 Dashboard analítico

Duas páginas:

- **Panorama:** indicadores de demanda e vendas, evolução temporal, distribuição por
  categoria e loja, padrão semanal e síntese. Filtros de loja, categoria, produto,
  período e agrupamento.
- **Reposição:** o que comprar, itens abaixo do ponto de pedido, lista de compras com
  quantidade e valor, a conta de cada item e o backtest. Prazo, revisão e nível de
  serviço ajustáveis, com recálculo imediato.

![Panorama da demanda e das vendas](img/dashboard_panorama.png)

![Página de reposição](img/dashboard_reposicao.png)

### 9.2 Aplicação web

Fluxo do usuário:

1. **Entrar ou criar conta** (senha com hash PBKDF2-SHA256 e sal individual).
2. **Visão geral** dos dados da própria conta.
3. **Importar dados** em CSV, Excel ou Parquet (até 25 MB e 100.000 linhas), com
   validação, detecção de arquivo duplicado e exportação em CSV/Parquet.
4. **Previsões e reposição**: escolher produto, horizonte (7, 14 ou 30 dias) e método;
   ver a validação dos métodos e a recomendação de compra.
5. **Excluir importação**, com remoção em cascata das vendas associadas.

![Tela de acesso do app web](img/web_login.png)

### 9.3 Decisões de comunicação visual

- **Identidade:** tema claro com verde StockFlow (`#1f6b4f`).
- **Séries:** verde para demanda (`#0f8a5f`) e azul para vendas (`#2a78d6`), par
  validado para daltonismo.
- **Alertas:** vermelho (`#d03b3b`) e âmbar (`#c98500`) reservados para estoque,
  sempre acompanhados de rótulo — a cor nunca é o único canal.
- **Hierarquia:** narrativa panorama → evolução → distribuição → comportamento
  semanal → conclusões.
- **Usabilidade:** filtros em uma única barra lateral, unidades sempre nomeadas e
  avisos sobre limitações dos dados sintéticos.
- **Consistência:** cores, fontes e estilo centralizados em
  `experiments/dashboard_inicial/tema.py`.

### 9.4 Publicação

A ferramenta escolhida é o **Streamlit Community Cloud**, com o código no GitHub.
A publicação efetiva e o link público fazem parte do fechamento da Sprint 10; até
lá, as capturas acima são a evidência visual da versão quase final.

---

## 10. Qualidade e testes

A Sprint 9 consolidou **33 testes automatizados**, todos passando:

| Área | Cobertura |
|---|---|
| Contas e segurança | cadastro, duplicidade, hash com sal, isolamento entre usuários |
| Importação | CSV/XLSX/Parquet, arquivo vazio, extensão, datas inválidas, colunas equivalentes, duplicidade, exclusão em cascata |
| Previsão | horizontes válidos, métodos, lacunas na série, ARIMA e escolha automática |
| Reposição | classificação de alertas, custo, quantidade não negativa e aderência ao notebook |
| Dados Gold | 76.000 linhas, 760 dias, 100 séries, regra de ruptura, defasagens sem vazamento, 30 dias de previsão |
| Interfaces | dashboard, Panorama, Reposição e tela de acesso abrindo sem exceção |

Relatório completo, correções e evidências: [`relatorio_testes.md`](relatorio_testes.md).

---

## 11. Limitações

- Os dados são **sintéticos**; os números servem para demonstrar o método, não para
  prever uma loja real específica.
- A coluna `demanda` é uma estimativa do dataset, não a demanda observada de todos os
  clientes. A diferença entre demanda e venda não prova venda perdida.
- O dashboard analítico lê a Gold estática; ele não importa planilhas novas.
- A página de reposição usa as tabelas geradas pelo notebook; se a base mudar, o
  notebook precisa ser executado novamente.
- O app web usa SQLite local, adequado à demonstração acadêmica, não a produção
  multiusuário.
- A reposição do app web é uma **regra simplificada**; o modelo probabilístico com
  σ e ρ está no notebook `03_reposicao.ipynb` e no dashboard.
- O backtest supõe entrega integral no prazo e não considera custo de pedido, espaço
  ou perdas.

---

## 12. Próximos passos

Para a Sprint 10 (07/12 a 11/12/2026):

- revisão final de textos, telas e identidade visual;
- peça narrativa e pitch (Requisito 8), com curadoria dos gráficos mais relevantes;
- publicação no Streamlit Community Cloud e inclusão do link público;
- captura dos fluxos de importação e previsão;
- síntese final dos insights e fechamento da documentação.

---

## 13. Índice de documentos e evidências

| Documento | Conteúdo |
|---|---|
| [`README.md`](../README.md) | Visão geral, estrutura, como executar e capturas |
| [`planejamento.md`](planejamento.md) | Cronograma, decisões e detalhamento por sprint |
| [`plano_preparacao_dados.md`](plano_preparacao_dados.md) | Plano de preparação de dados |
| [`log_tratamento.md`](log_tratamento.md) | Registro detalhado do tratamento e decisões da EDA e da reposição |
| [`pesquisa_metodos_previsao.md`](pesquisa_metodos_previsao.md) | Métodos de previsão, métricas e cálculo de compra |
| [`relatorio_testes.md`](relatorio_testes.md) | Testes, correções, roteiro de uso e capturas (Sprint 9) |
| [`requisitos_cc_sr2.md`](requisitos_cc_sr2.md) | Requisitos oficiais da trilha |
| `notebooks/01_tratamento.ipynb` | Bronze → Silver |
| `notebooks/02_eda.ipynb` | Análise exploratória |
| `notebooks/03_reposicao.ipynb` | Modelo, estoque de segurança, ponto de pedido e backtest |
| `experiments/sprint4_previsao/` | Comparação dos sete métodos |
| `experiments/dashboard_inicial/` | Dashboard Panorama + Reposição |
| `stockflow_final/` | Aplicação web |
| `tests/` | Suíte automatizada |
| `docs/img/` | Capturas de tela usadas nesta documentação |
