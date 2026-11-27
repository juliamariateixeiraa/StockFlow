# StockFlow

O StockFlow é uma ferramenta de previsão de demanda e reposição de estoque para pequenos negócios de varejo. A partir do histórico de vendas e de estoque, o objetivo é estimar a demanda futura dos produtos e indicar quando e quanto repor, ajudando a evitar falta ou excesso de mercadoria.

Projeto acadêmico desenvolvido em grupo na CESAR School.

## Integrantes

- Alan Matos
- Arthur Xavier
- Gabriela Monteiro
- João Lucas Veiga
- Julia Maria Teixeira
- Nathália de Mello

## Estrutura do repositório

```
stockflow/
├── data/
│   ├── bronze/   # dado original (CSV do Kaggle), nunca editado
│   ├── silver/   # dado tratado
│   └── gold/     # tabelas finais para modelos e dashboard
├── notebooks/    # notebooks de tratamento e análise
├── docs/         # documentação, incluindo o log de tratamento
├── stockflow_final/  # dashboard consolidado em Streamlit (Sprint 8)
├── tests/        # testes do modelo e da leitura de planilhas
└── experiments/
    ├── sprint4_previsao/   # comparação de métodos de previsão (Sprint 4)
    └── dashboard_inicial/  # versão inicial do dashboard (Sprints 5 a 7)
```

## Dashboard

O app fica em `stockflow_final/` e tem três páginas:

- **Panorama**: visão histórica da base, com filtros de loja, categoria, produto e período.
- **Reposição**: o que comprar hoje, com prazo, revisão e nível de serviço ajustáveis.
- **Teste com seus dados**: envia uma planilha de vendas e aplica o mesmo modelo, sem salvar nada.

A previsão e a reposição ficam em `stockflow_final/modelo.py`, com as mesmas contas de `notebooks/03_reposicao.ipynb`. Os testes conferem que o módulo reproduz as tabelas Gold do notebook.

```bash
cd stockflow_final
python -m pip install -r requirements.txt
streamlit run app.py      # abre em http://localhost:8501
python -m pytest ../tests  # testes
```

Se a pasta do projeto estiver sincronizada com o iCloud, crie o ambiente virtual fora dela: o iCloud tira os arquivos do `.venv` do disco e o Python trava ao importar.

### Camadas de dados

Os dados seguem três camadas:

- **Bronze**: o dado original, exatamente como foi baixado. Não é alterado.
- **Silver**: o dado tratado (tipos corrigidos, duplicados e ausentes resolvidos, colunas padronizadas).
- **Gold**: tabelas finais, prontas para os modelos de previsão e para o dashboard.

Cada etapa lê da camada anterior e grava na seguinte. As decisões de tratamento ficam registradas em `docs/log_tratamento.md`.

## Documentação

- [docs/planejamento.md](docs/planejamento.md) — decisões, cronograma e etapas
- [docs/plano_preparacao_dados.md](docs/plano_preparacao_dados.md) — plano de preparação de dados
- [docs/requisitos_cc_sr2.md](docs/requisitos_cc_sr2.md) — requisitos da trilha de CC
- [docs/log_tratamento.md](docs/log_tratamento.md) — registro do tratamento dos dados
- [docs/pesquisa_metodos_previsao.md](docs/pesquisa_metodos_previsao.md) — métodos de previsão e sugestão de compra
- [docs/dashboard_consolidado.md](docs/dashboard_consolidado.md) — dashboard consolidado: integração, decisões visuais e insights (Sprint 8)

## Stack

- **Dados e modelos**: Python e pandas no Google Colab
- **Dashboard**: Streamlit (`stockflow_final/`), lendo os Parquet da camada Gold
- **Publicação**: Streamlit Community Cloud — https://avdstockflow.streamlit.app/
