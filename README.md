# StockFlow

O StockFlow é uma ferramenta de previsão de demanda e reposição de estoque para pequenos negócios de varejo. A partir do histórico de vendas e de estoque, o objetivo é estimar a demanda futura dos produtos e indicar quando e quanto repor, ajudando a evitar falta ou excesso de mercadoria.

Projeto acadêmico desenvolvido em grupo na CESAR School.

📄 **Documentação final consolidada:** [docs/documentacao_final.md](docs/documentacao_final.md)

## Integrantes

- Alan Matos
- Arthur Xavier
- Gabriela Monteiro
- João Lucas Veiga
- Julia Maria Teixeira
- Nathália de Mello

## Estrutura do repositório

```
StockFlow-main/
├── data/
│   ├── bronze/   # dado original (CSV do Kaggle), nunca editado
│   ├── silver/   # dado tratado
│   └── gold/     # tabelas finais para modelos e dashboard
├── notebooks/    # notebooks de tratamento, análise e reposição
├── docs/         # documentação, relatório de testes e capturas de tela
│   └── img/      # capturas das telas para a documentação
├── stockflow_final/      # aplicação web (login, importação, previsão, reposição)
├── tests/                # suíte automatizada (pytest)
└── experiments/
    ├── sprint4_previsao/   # comparação de métodos de previsão (Sprint 4)
    └── dashboard_inicial/  # dashboard em Streamlit, com a página de reposição (Sprint 6)
```

### Camadas de dados

Os dados seguem três camadas:

- **Bronze**: o dado original, exatamente como foi baixado. Não é alterado.
- **Silver**: o dado tratado (tipos corrigidos, duplicados e ausentes resolvidos, colunas padronizadas).
- **Gold**: tabelas finais, prontas para os modelos de previsão e para o dashboard.

Cada etapa lê da camada anterior e grava na seguinte. As decisões de tratamento ficam registradas em `docs/log_tratamento.md`.

## Documentação

- [docs/documentacao_final.md](docs/documentacao_final.md) — documentação final consolidada (problema, decisões, insights, modelagem, telas)
- [docs/planejamento.md](docs/planejamento.md) — decisões, cronograma e etapas
- [docs/plano_preparacao_dados.md](docs/plano_preparacao_dados.md) — plano de preparação de dados
- [docs/requisitos_cc_sr2.md](docs/requisitos_cc_sr2.md) — requisitos da trilha de CC
- [docs/log_tratamento.md](docs/log_tratamento.md) — registro do tratamento dos dados
- [docs/pesquisa_metodos_previsao.md](docs/pesquisa_metodos_previsao.md) — métodos de previsão e sugestão de compra
- [docs/relatorio_testes.md](docs/relatorio_testes.md) — testes, correções e capturas de tela (Sprint 9)

## Como executar

Requisitos: Python 3.12. Na raiz do projeto, no PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

### Dashboard analítico (Panorama e Reposição)

```powershell
streamlit run experiments/dashboard_inicial/app.py
```

### Aplicação web (login, importação, previsão e reposição)

```powershell
streamlit run stockflow_final/app.py
```

O banco local fica em `db/stockflow_web.sqlite3` e pode ser trocado com a
variável de ambiente `STOCKFLOW_DB`.

### Estudo comparativo de previsão (Sprint 4)

```powershell
streamlit run experiments/sprint4_previsao/app.py
```

## Qualidade e testes

A suíte cobre contas e isolamento, validação de planilhas, previsão, reposição,
integridade da camada Gold e abertura das interfaces:

```powershell
python -m pytest tests -q
```

Resultado da Sprint 9: **33 testes passando**. Detalhes, correções e evidências
visuais em [docs/relatorio_testes.md](docs/relatorio_testes.md).

## Capturas de tela

| Panorama | Reposição |
|---|---|
| ![Panorama](docs/img/dashboard_panorama.png) | ![Reposição](docs/img/dashboard_reposicao.png) |

![Tela de acesso do app web](docs/img/web_login.png)

## Stack

- **Dados e modelos**: Python e pandas no Google Colab
- **Dashboard**: Streamlit, lendo os Parquet da camada Gold
- **Aplicação web**: Streamlit + SQLite local (contas, importações e previsões)
- **Publicação**: Streamlit Community Cloud
